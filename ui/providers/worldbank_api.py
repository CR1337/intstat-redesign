"""Fetching data directly from the World Bank's Indicators API (https://api.worldbank.org/v2). No database, no Shiny.

- the catalogue (`source/2/indicator?format=json`): the indicators of the World Development Indicators (about
  1,500) with code, name and topics (21, such as Health or Trade; an indicator may have several, some none); the
  API has no German, so names are English,
- the structure: an indicator has no dimensions to choose besides countries and years (`indicator/<code>` checks
  that it exists and gives its name),
- the data (`country/all/indicator/<code>?format=json&source=2&date=<from>:<to>`): JSON, one row per country and
  year, in pages; the pages are joined into one answer, which the provider module reads like a downloaded file.

An indicator code is the World Bank's own, e.g. SP.POP.TOTL; indicators in the database often have it already as
their code at the source. The address can be changed with INTSTAT_WORLDBANK_API.
"""
from __future__ import annotations

import json
import os
import re
from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import quote, urlencode

import pandas as pd

from providers import api, worldbank
from providers.api import LARGE_SELECTION, ApiError, NoData, Structure, TooLarge, search  # noqa: F401 (part of the interface)
from providers.base import Dataset

KEY: str = "worldbank"
NAME: str = worldbank.NAME
NAMES = getattr(worldbank, "NAMES", {})
DEFAULT_URL: str = "https://api.worldbank.org/v2"
LANGUAGES: Tuple[str, ...] = ("en",)
CATALOGUE_HAS_SIZES: bool = False
# World Development Indicators
SOURCE: str = "2"
PER_PAGE: int = 20000
MAX_PAGES: int = 50
# countries and aggregates the API delivers per indicator and year, for the estimate
COUNTRIES: int = 266
FIRST_YEAR: int = 1960


def owns(reference_code: str) -> bool:
    """Whether a dataset code from a source identifier is a World Bank indicator (e.g. SP.POP.TOTL)."""
    return bool(re.fullmatch(r"[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)+", reference_code))


def base_url() -> str:
    return os.environ.get("INTSTAT_WORLDBANK_API", DEFAULT_URL).rstrip("/")


def _json(url: str) -> list:
    """The API's JSON; its error answers ([{"message": …}]) become ApiError."""
    response = api.get(url)
    if response.status_code != 200:
        raise ApiError(api.plain_error(response))
    try:
        data = json.loads(response.content.decode("utf-8-sig"))
    except ValueError as e:
        raise ApiError(api.plain_error(response)) from e
    if isinstance(data, list) and data and isinstance(data[0], dict) and "message" in data[0]:
        messages = data[0]["message"]
        raise ApiError("; ".join(f"{m.get('key', '')}: {m.get('value', '')}" for m in messages) if isinstance(messages, list) else str(messages))
    if not isinstance(data, list):
        raise api.FormatChanged(str(data)[:300])
    return data


def _check_code(code: str) -> str:
    code = code.strip()
    if not re.fullmatch(r"[A-Za-z0-9_.]+", code):
        raise ApiError(f"„{code}“")
    return code


# the catalogue

def parse_catalogue(data: list) -> pd.DataFrame:
    rows = data[1] if len(data) > 1 and isinstance(data[1], list) else []
    records = [{
        "code": r.get("id", ""), "title": (r.get("name") or "").strip(), "kind": "indicator", "updated": "",
        "start": "", "end": "", "values": None,
        "topics": [((t.get("value") or "").strip(), "") for t in (r.get("topics") or []) if (t.get("value") or "").strip()],
    } for r in rows if r.get("id")]
    records.sort(key=lambda r: r["code"])
    return api.catalogue_table(records)


def catalogue(lang: str) -> pd.DataFrame:
    def load() -> pd.DataFrame:
        data = _json(f"{base_url()}/source/{SOURCE}/indicator?format=json&per_page={PER_PAGE}")
        try:
            return api.checked_catalogue(parse_catalogue(data))
        except ApiError:
            raise
        except Exception as e:
            raise api.FormatChanged(str(e)) from e

    return api.cached_catalogue(KEY, "en", load)


# the structure: nothing to choose but countries and years

def structure(code: str, lang: str) -> Structure:
    code = _check_code(code)
    data = _json(f"{base_url()}/indicator/{quote(code)}?format=json")
    rows = data[1] if len(data) > 1 and isinstance(data[1], list) else []
    if not rows:
        raise ApiError(f"„{code}“")
    return Structure(code=rows[0].get("id", code), title=(rows[0].get("name") or "").strip(), dimensions={}, codes={},
                     geo="country", preferred={})


# the data

def data_url(code: str, since: Optional[int], page: int = 1) -> str:
    params: List[Tuple[str, str]] = [("format", "json"), ("per_page", str(PER_PAGE)), ("source", SOURCE), ("page", str(page))]
    if since:
        params.append(("date", f"{int(since)}:{date.today().year + 10}"))
    return f"{base_url()}/country/all/indicator/{quote(_check_code(code))}?{urlencode(params)}"


def estimate(struct: Structure, choices: Dict[str, Sequence[str]], start: str, end: str, since: Optional[int]) -> Optional[int]:
    """Every country and aggregate for every year since `since` (or 1960)."""
    return COUNTRIES * max(0, date.today().year - int(since or FIRST_YEAR) + 1)


def fetch(code: str, choices: Dict[str, Sequence[str]], since: Optional[int], lang: str) -> Dataset:
    """All pages joined into one JSON answer, read like a downloaded JSON file."""
    import providers

    first = _json(data_url(code, since))
    meta = first[0] if first and isinstance(first[0], dict) else {}
    rows = list(first[1]) if len(first) > 1 and isinstance(first[1], list) else []
    pages = int(meta.get("pages") or 1)
    if pages > MAX_PAGES:
        raise TooLarge(f"{pages} pages")
    for page in range(2, pages + 1):
        more = _json(data_url(code, since, page))
        rows += list(more[1]) if len(more) > 1 and isinstance(more[1], list) else []
    if not rows:
        raise NoData(code)
    content = json.dumps([meta, rows]).encode("utf-8")
    dataset = api.read_answer(lambda: providers.read_as(KEY, content, f"{code}.json"))
    dataset.origin = data_url(code, since)
    dataset.language = "en"
    return dataset
