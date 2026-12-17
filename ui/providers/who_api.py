"""Fetching data directly from the WHO's Global Health Observatory OData API (https://ghoapi.azureedge.net/api).
No database, no Shiny.

The GHO OData API is WHO's documented public data API (https://www.who.int/data/gho/info/gho-odata-api), needs no
key and in December 2026 carries every GHO indicator (about 3,100). WHO's newer platform data.who.int has no
documented API: its pages read an undocumented data mart (https://xmart-api-public.who.int, OData with internal
tables such as RELAY_MAY2023 or …_UAT) that covers only about 70 indicators; its downloads are read by the provider
module, but fetching goes through the GHO.

- the catalogue (`Indicator`): every indicator with code and English name. Its topics come from the GHO website,
  whose content API (https://www.who.int/api/news, Sitefinity OData, address INTSTAT_WHO_TOPICS_API) files
  indicators under themes (51, e.g. HIV or Health workforce) and their topics, through indicator groups:
  `themes?$expand=Topics($expand=IndicatorGroups)` and `indicatorgroups?$expand=Indicators($expand=
  IndicatorDefinition)` (100 per page). About a third of the indicators are filed; the others are mostly archived.
  The topics are an extra: if the website doesn't answer, the catalogue comes without them,
- the structure (`<code>?$filter=Dim1Type ne null&$top=1` … for each breakdown slot, `DIMENSION/<type>/
  DimensionValues` for codes and labels, `$count=true` and `$orderby=TimeDim` for size and years): the API offers
  no aggregation, so the codes are all codes of the breakdown's type, not only those the indicator uses,
- the data (`<code>?$filter=…`): OData JSON, the same the provider module reads as a file. Chosen codes become
  `SpatialDim in (…)`, `(Dim1Type eq 'SEX' and Dim1 in (…)) or …`, `TimeDim ge <since>`. The API answers in one
  piece, without pages.

Dataset codes are 'WHO:<IndicatorCode>', e.g. 'WHO:WHOSIS_000001'. The API has English only. The address can be
changed with INTSTAT_WHO_API.
"""
from __future__ import annotations

import json
import math
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import quote, urlencode

import pandas as pd

from providers import api, who
from providers.api import LARGE_SELECTION, ApiError, NoData, Structure, TooLarge, search  # noqa: F401 (part of the interface)
from providers.base import Dataset

KEY: str = "who"
NAME: str = who.NAME
NAMES = getattr(who, "NAMES", {})
DEFAULT_URL: str = "https://ghoapi.azureedge.net/api"
DEFAULT_TOPICS_URL: str = "https://www.who.int/api/news"
LANGUAGES: Tuple[str, ...] = ("en",)
CATALOGUE_HAS_SIZES: bool = False
# the website's content API gives at most 100 entries per request
TOPICS_PAGE: int = 100
TOPICS_TIMEOUT_S: int = 90
# a breakdown type with more codes (DATASOURCE has 9,000) lists only the codes the indicator uses
MAX_CODES: int = 1000
STRUCTURE_MAX_AGE_S: int = 3600
_structures: Dict[str, Tuple[float, "WhoStructure"]] = {}
_dimension_titles: Dict[str, str] = {}


@dataclass
class WhoStructure(Structure):
    """A Structure with what the API tells about the size: values in total, first and last year."""
    values: Optional[int] = None
    first: Optional[int] = None
    last: Optional[int] = None
    # dimension -> the GHO's breakdown type (sex -> SEX)
    types: Dict[str, str] = field(default_factory=dict)


def owns(reference_code: str) -> bool:
    """Whether a dataset code from a source identifier is the WHO's ('WHO:WHOSIS_000001', any case)."""
    return bool(re.fullmatch(r"who:[a-z0-9_.\-]+", reference_code.strip().lower()))


def base_url() -> str:
    return os.environ.get("INTSTAT_WHO_API", DEFAULT_URL).rstrip("/")


def topics_url() -> str:
    return os.environ.get("INTSTAT_WHO_TOPICS_API", DEFAULT_TOPICS_URL).rstrip("/")


def _check_code(code: str) -> str:
    """'WHO:WHOSIS_000001' -> 'WHOSIS_000001'; anything that isn't a GHO code is refused."""
    indicator = who.indicator_code(code)
    if not re.fullmatch(r"[A-Za-z0-9_.\-]+", indicator):
        raise ApiError(f"„{code}“")
    return indicator


def _json(url: str) -> dict:
    """An OData answer; error answers ({"error": {"message": …}}, 404 for an unknown indicator) become ApiError."""
    response = api.get(url)
    try:
        data = json.loads(response.content.decode("utf-8-sig"))
    except ValueError:
        if response.status_code != 200:
            raise ApiError(api.plain_error(response))
        raise api.FormatChanged(api.plain_error(response))
    if isinstance(data, dict) and isinstance(data.get("error"), dict):
        raise ApiError(str(data["error"].get("message") or f"HTTP {response.status_code}")[:300])
    if response.status_code != 200:
        raise ApiError(api.plain_error(response))
    if not isinstance(data, dict) or not isinstance(data.get("value"), list):
        raise api.FormatChanged(str(data)[:300])
    return data


def _query(params: Dict[str, str]) -> str:
    # OData wants $ and the operators' spaces as they are; quote the rest
    return urlencode(params, quote_via=quote, safe="$(),'")


# the catalogue

def parse_catalogue(data: dict, topics: Optional[Dict[str, List[api.Topic]]] = None) -> pd.DataFrame:
    records = [{
        "code": who.dataset_code(str(r.get("IndicatorCode"))), "title": (r.get("IndicatorName") or "").strip(),
        "kind": "indicator", "updated": "", "start": "", "end": "", "values": None,
        "topics": (topics or {}).get(str(r.get("IndicatorCode")).upper(), []),
    } for r in data.get("value") or [] if r.get("IndicatorCode")]
    records.sort(key=lambda r: r["code"])
    return api.catalogue_table(records)


def parse_topics(themes: List[dict], groups: List[dict]) -> Dict[str, List[api.Topic]]:
    """GHO code (upper case) -> (theme, topic) from the website's themes and indicator groups.

    A topic named like its theme (the theme has only this one) is filed directly under the theme.
    """
    codes_of: Dict[str, List[str]] = {}
    for group in groups:
        codes_of[str(group.get("Id"))] = [
            str((i.get("IndicatorDefinition") or {}).get("Code") or "").strip().upper()
            for i in group.get("Indicators") or []
        ]
    result: Dict[str, List[api.Topic]] = {}
    for theme in sorted(themes, key=lambda t: str(t.get("Title") or "")):
        category = str(theme.get("Title") or "").strip()
        for topic in theme.get("Topics") or []:
            subcategory = str(topic.get("Title") or "").strip()
            pair = (category, "" if subcategory == category else subcategory)
            for group in topic.get("IndicatorGroups") or []:
                for code in codes_of.get(str(group.get("Id")), []):
                    if code and pair not in result.setdefault(code, []):
                        result[code].append(pair)
    return result


def _pages(path: str, params: Dict[str, str]) -> List[dict]:
    """All entries of a website list, 100 per request; the pages after the first are asked for together."""
    def page(skip: int) -> dict:
        query = {**params, "$top": str(TOPICS_PAGE), "$skip": str(skip)}
        if skip == 0:
            query["$count"] = "true"
        return _json(f"{topics_url()}/{path}?{_query(query)}")

    first = page(0)
    total = int(first.get("@odata.count") or len(first["value"]))
    skips = list(range(TOPICS_PAGE, total, TOPICS_PAGE))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rest = list(pool.map(page, skips))
    return first["value"] + [entry for answer in rest for entry in answer["value"]]


def load_topics() -> Dict[str, List[api.Topic]]:
    """The website's filing of indicators; empty if it can't be had (the catalogue works without)."""
    try:
        themes = _pages("themes", {"$select": "Title", "$expand": "Topics($select=Title;$expand=IndicatorGroups($select=Id))"})
        groups = _pages("indicatorgroups", {
            "$select": "Id", "$expand": "Indicators($select=Id;$expand=IndicatorDefinition($select=Code))",
        })
        return parse_topics(themes, groups)
    except (ApiError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def catalogue(lang: str) -> pd.DataFrame:
    def load() -> pd.DataFrame:
        with ThreadPoolExecutor(max_workers=1) as pool:
            topics = pool.submit(load_topics)
            data = _json(f"{base_url()}/Indicator")
            filed = topics.result()
        try:
            return api.checked_catalogue(parse_catalogue(data, filed))
        except ApiError:
            raise
        except Exception as e:
            raise api.FormatChanged(str(e)) from e

    return api.cached_catalogue(KEY, "en", load)


# the structure

def _titles() -> Dict[str, str]:
    """The API's titles of its dimension types (SEX -> Sex), loaded once."""
    if not _dimension_titles:
        for row in _json(f"{base_url()}/Dimension")["value"]:
            if row.get("Code"):
                _dimension_titles[str(row["Code"]).upper()] = str(row.get("Title") or row["Code"])
    return _dimension_titles


def _first(indicator: str, params: Dict[str, str]) -> Tuple[Optional[dict], Optional[int]]:
    data = _json(f"{base_url()}/{quote(indicator)}?{_query({**params, '$top': '1'})}")
    count = data.get("@odata.count")
    return (data["value"][0] if data["value"] else None), (int(count) if count is not None else None)


def _dimension_values(kind: str) -> Dict[str, str]:
    data = _json(f"{base_url()}/DIMENSION/{quote(kind)}/DimensionValues")
    return {str(r["Code"]): str(r.get("Title") or r["Code"]) for r in data["value"] if r.get("Code")}


def _used_codes(indicator: str, column: str) -> List[str]:
    data = _json(f"{base_url()}/{quote(indicator)}?{_query({'$select': column})}")
    return sorted({str(r.get(column)) for r in data["value"] if r.get(column)})


def structure(code: str, lang: str) -> WhoStructure:
    indicator = _check_code(code)
    cached = _structures.get(indicator.upper())
    if cached and time.time() - cached[0] < STRUCTURE_MAX_AGE_S:
        return cached[1]
    found = _json(f"{base_url()}/Indicator?{_query({'$filter': f'IndicatorCode eq {_literal(indicator)}'})}")["value"]
    if not found:
        raise ApiError(f"„{code}“: unknown indicator")
    indicator = str(found[0].get("IndicatorCode") or indicator)
    title = str(found[0].get("IndicatorName") or "").strip()
    last_row, values = _first(indicator, {"$count": "true", "$orderby": "TimeDim desc", "$select": "TimeDim"})
    first_row, _ = _first(indicator, {"$orderby": "TimeDim asc", "$select": "TimeDim"})
    titles = _titles()
    dimensions: Dict[str, str] = {"country": who.COUNTRY_TITLE}
    codes: Dict[str, Dict[str, str]] = {"country": _dimension_values("COUNTRY")}
    types: Dict[str, str] = {}
    for type_column, code_column in who.SLOTS:
        row, _ = _first(indicator, {"$filter": f"{type_column} ne null", "$select": type_column})
        kind = str((row or {}).get(type_column) or "").upper()
        if not kind or kind.lower() in dimensions:
            continue
        dimension = kind.lower()
        dimensions[dimension] = titles.get(kind, kind.capitalize())
        types[dimension] = kind
        known = _dimension_values(kind)
        if len(known) > MAX_CODES:
            known = {c: known.get(c, c) for c in _used_codes(indicator, code_column)}
        codes[dimension] = known
    struct = WhoStructure(
        code=who.dataset_code(indicator), title=title, dimensions=dimensions, codes=codes, geo="country",
        preferred=who.PREFERRED_CODES, values=values, first=_year(first_row), last=_year(last_row), types=types,
    )
    _structures[indicator.upper()] = (time.time(), struct)
    return struct


def _year(row: Optional[dict]) -> Optional[int]:
    try:
        return int((row or {}).get("TimeDim"))
    except (TypeError, ValueError):
        return None


# the data

def _literal(text: str) -> str:
    return "'" + str(text).replace("'", "''") + "'"


def data_filter(choices: Dict[str, Sequence[str]], since: Optional[int]) -> str:
    """The OData $filter of a selection: countries, breakdown codes (in whichever slot the type is), years."""
    parts = []
    for dimension, chosen in sorted(choices.items()):
        if not chosen:
            continue
        listed = ",".join(_literal(c) for c in chosen)
        if dimension == "country":
            parts.append(f"SpatialDim in ({listed})")
            continue
        kind = _literal(dimension.upper())
        slots = " or ".join(f"({t} eq {kind} and {c} in ({listed}))" for t, c in who.SLOTS)
        parts.append(f"({slots})")
    if since:
        parts.append(f"TimeDim ge {int(since)}")
    return " and ".join(parts)


def data_url(code: str, choices: Dict[str, Sequence[str]], since: Optional[int]) -> str:
    condition = data_filter(choices, since)
    query = f"?{_query({'$filter': condition})}" if condition else ""
    return f"{base_url()}/{quote(_check_code(code))}{query}"


def estimate(struct: Structure, choices: Dict[str, Sequence[str]], start: str, end: str, since: Optional[int]) -> Optional[int]:
    """The indicator's values, reduced by the share of the codes chosen and of the years since `since`."""
    values = getattr(struct, "values", None)
    if values is None:
        return api.estimate(struct, choices, start, end, since)
    share = 1.0
    for dimension, chosen in choices.items():
        known = struct.codes.get(dimension) or {}
        if chosen and known:
            share *= min(1.0, len(chosen) / len(known))
    first, last = getattr(struct, "first", None), getattr(struct, "last", None)
    if since and first is not None and last is not None:
        share *= max(0, last - max(first, int(since)) + 1) / max(1, last - first + 1)
    return int(math.ceil(values * share))


def fetch(code: str, choices: Dict[str, Sequence[str]], since: Optional[int], lang: str) -> Dataset:
    """The selection as OData JSON, read like a downloaded file; labels and title from the structure, if known."""
    import providers

    indicator = _check_code(code)
    url = data_url(indicator, choices, since)
    response = api.get(url)
    if response.status_code == 404:
        raise ApiError(f"„{code}“: unknown indicator")
    if response.status_code != 200:
        try:
            message = json.loads(response.content.decode("utf-8-sig"))["error"]["message"]
        except (ValueError, KeyError, TypeError):
            message = api.plain_error(response)
        raise ApiError(str(message)[:300])
    try:
        rows = json.loads(response.content.decode("utf-8-sig")).get("value")
    except (ValueError, AttributeError) as e:
        raise api.FormatChanged(api.plain_error(response)) from e
    if rows == []:
        raise NoData(code)
    dataset = api.read_answer(lambda: providers.read_as(KEY, response.content, f"{indicator}.json"),
                              expected=[d for d, c in choices.items() if c])
    cached = _structures.get(indicator.upper())
    if cached:
        struct = cached[1]
        dataset.title = dataset.title or struct.title
        for dimension, labels in dataset.codes.items():
            known = struct.codes.get(dimension, {})
            dataset.codes[dimension] = {c: known.get(c, label) for c, label in labels.items()}
            if dimension in struct.dimensions:
                dataset.dimensions[dimension] = struct.dimensions[dimension]
    dataset.code = dataset.code or who.dataset_code(indicator)
    dataset.origin = url
    dataset.filters = {d: list(c) for d, c in choices.items() if c}
    dataset.language = "en"
    return dataset
