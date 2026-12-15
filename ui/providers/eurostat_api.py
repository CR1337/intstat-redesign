"""Fetching data directly from the Eurostat dissemination API. No database, no Shiny.

Three requests, all without login:
- the catalogue (`catalogue/toc/txt`): every dataset and table with title, years and number of values, to search in,
- the structure of one dataset (`sdmx/2.1/dataflow/…?references=descendants&detail=referencepartial`): its
  dimensions and the codes it really uses, with names in German, English and French,
- the data (`statistics/1.0/data/<code>?<dimension>=<code>…`) as JSON-stat 2.0.

The data come back as the same bytes as a JSON-stat file downloaded by hand, so `providers.read` turns both into the
same Dataset; from there on the import does not know where they came from.

Eurostat answers large selections only asynchronously (HTTP 413 'ASYNCHRONOUS_RESPONSE'); the import then asks for a
narrower selection (`TooLarge`). The address can be changed with INTSTAT_EUROSTAT_API, e.g. for tests.
"""
from __future__ import annotations

import csv
import io
import os
import re
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlencode

import pandas as pd
import requests

from providers import api, eurostat
from providers.api import LARGE_SELECTION, ApiError, NoData, Structure, TooLarge, search  # noqa: F401 (part of the interface)
from providers.base import Dataset

KEY: str = "eurostat"
NAME: str = eurostat.NAME
NAMES = getattr(eurostat, "NAMES", {})
DEFAULT_URL: str = "https://ec.europa.eu/eurostat/api/dissemination"
LANGUAGES: Tuple[str, ...] = ("en", "de", "fr")
# the catalogue gives years and the number of values per dataset
CATALOGUE_HAS_SIZES: bool = True


def owns(reference_code: str) -> bool:
    """Whether a dataset code from a source identifier is one of Eurostat's (e.g. nama_10_gdp)."""
    return bool(re.fullmatch(r"[a-z0-9_$-]+", reference_code.lower()))


def base_url() -> str:
    return os.environ.get("INTSTAT_EUROSTAT_API", DEFAULT_URL).rstrip("/")


def _error_text(response: requests.Response) -> Tuple[Optional[int], str]:
    """(status, label) of a JSON or SOAP error answer."""
    try:
        data = response.json()
    except ValueError:
        return response.status_code, api.plain_error(response)
    for key in ("error", "warning"):
        item = data.get(key) if isinstance(data, dict) else None
        if isinstance(item, list):
            item = item[0] if item else {}
        if isinstance(item, dict):
            try:
                status = int(item.get("status") or response.status_code)
            except (TypeError, ValueError):
                status = response.status_code
            return status, str(item.get("label", ""))
    return response.status_code, ""


# the catalogue

def parse_catalogue(text: str) -> pd.DataFrame:
    """The table of contents (tab-separated, titles indented by their folder depth) as one row per dataset.

    Columns: code, title, kind ('dataset' or 'table'), updated, start, end, values, and as topics the folders below
    the root ('Datenbank nach Themen' → 'Bevölkerung und soziale Bedingungen' → 'Gesundheit'): theme and subtheme.
    A dataset listed in several folders appears once, with the topics of all.
    """
    rows = list(csv.reader(io.StringIO(text), delimiter="\t", quotechar='"'))
    records = []
    path: List[str] = []  # folder titles by depth
    for row in rows[1:]:
        if len(row) < 3:
            continue
        depth = (len(row[0]) - len(row[0].lstrip(" "))) // 4
        kind = row[2].strip()
        if kind == "folder":
            path = path[:depth] + [row[0].strip()]
            continue
        if len(row) < 8 or kind not in ("dataset", "table"):
            continue
        ancestors = path[:depth]
        topic = (ancestors[1], ancestors[2] if len(ancestors) > 2 else "") if len(ancestors) > 1 else None
        records.append({
            "code": row[1].strip(), "title": row[0].strip(), "kind": kind, "updated": row[3].strip(),
            "start": row[5].strip(), "end": row[6].strip(), "values": int(row[7]) if row[7].strip().isdigit() else None,
            "topics": [topic] if topic else [],
        })
    return api.catalogue_table(records)


def catalogue(lang: str) -> pd.DataFrame:
    """The catalogue in the UI language, kept for a day."""
    lang = api.language(lang, ("de", "en", "fr"))

    def load() -> pd.DataFrame:
        response = api.get(f"{base_url()}/catalogue/toc/txt?lang={lang}")
        if response.status_code != 200:
            raise ApiError(_error_text(response)[1] or f"HTTP {response.status_code}")
        try:
            return api.checked_catalogue(parse_catalogue(response.content.decode("utf-8-sig", errors="replace")))
        except ApiError:
            raise
        except Exception as e:
            raise api.FormatChanged(str(e)) from e

    return api.cached_catalogue(KEY, lang, load)


# the structure of a dataset

def parse_structure(content: bytes, code: str, lang: str) -> Structure:
    return api.parse_structure(content, code.lower(), api.language(lang, LANGUAGES), eurostat.GEO_DIMENSIONS,
                               eurostat.PREFERRED_CODES)


def structure(code: str, lang: str) -> Structure:
    code = code.strip()
    if not re.fullmatch(r"[A-Za-z0-9_$-]+", code):
        raise ApiError(f"„{code}“")
    response = api.get(f"{base_url()}/sdmx/2.1/dataflow/ESTAT/{code.upper()}/latest?references=descendants&detail=referencepartial")
    if response.status_code != 200:
        raise ApiError(_error_text(response)[1] or f"HTTP {response.status_code}")
    try:
        struct = parse_structure(response.content, code, lang)
    except Exception as e:
        raise api.FormatChanged(str(e)) from e
    if not struct.dimensions:
        raise api.FormatChanged("no dimensions")
    return struct


# the data

def data_url(code: str, choices: Dict[str, Sequence[str]], since: Optional[int], lang: str) -> str:
    """JSON-stat address; every dimension with chosen codes is filtered, the others come complete."""
    params: List[Tuple[str, str]] = [("lang", api.language(lang, ("de", "en", "fr")))]
    for dimension, chosen in choices.items():
        params += [(dimension, c) for c in chosen]
    if since:
        params.append(("sinceTimePeriod", str(int(since))))
    return f"{base_url()}/statistics/1.0/data/{code.strip().lower()}?{urlencode(params)}"


def estimate(struct: Structure, choices: Dict[str, Sequence[str]], start: str, end: str, since: Optional[int]) -> Optional[int]:
    return api.estimate(struct, choices, start, end, since)


def fetch(code: str, choices: Dict[str, Sequence[str]], since: Optional[int], lang: str) -> Dataset:
    """The selection as a Dataset, exactly as if its JSON-stat file had been uploaded."""
    import providers

    url = data_url(code, choices, since, lang)
    response = api.get(url)
    status, label = _error_text(response) if response.status_code != 200 or b'"error"' in response.content[:200] else (200, "")
    if status == 413 or "ASYNCHRONOUS" in label.upper():
        raise TooLarge(label)
    if status != 200:
        raise ApiError(label or f"HTTP {response.status_code}")
    dataset = api.read_answer(lambda: providers.read(response.content, f"{code}.json"), expected=list(choices))
    dataset.origin = url
    dataset.language = api.language(lang, ("de", "en", "fr"))
    dataset.filters = {d: list(c) for d, c in choices.items() if c}
    return dataset
