"""Fetching data directly from the ILOSTAT API (https://rplumber.ilo.org). No database, no Shiny.

The ILO has two services: the SDMX service of its Data Explorer (https://sdmx.ilo.org/rest) and the ILOSTAT API
behind the bulk download (https://rplumber.ilo.org, documented at /__docs__/). The SDMX service sits behind a bot
protection that answers most requests without a browser with 403 (or 503), so the import uses the ILOSTAT API,
which is public, needs no key and answers reliably:

- the catalogue (`metadata/toc/indicator/?lang=<en|fr|es>&format=.csv`): one row per indicator and frequency (id
  UNE_DEAP_SEX_AGE_RT_A, …_Q, …_M) with name, years, number of values, last update and ILOSTAT's grouping by
  subject (e.g. 'Unemployment and labour underutilization') and database (e.g. 'Labour Force Statistics (LFS)');
  the catalogue lists one entry per indicator, its topic is (subject, database). No German: English is the fallback,
- the structure of an indicator (`metadata/dataset?id=<id>&var=<ref_area|sex|classif1|classif2>&format=.csv`): the
  codes it uses per variable; the frequencies come from the catalogue. Classifications become dimensions named by
  the type their codes start with (classif1 AGE_YTHADULT_YGE15 -> age), as in the provider module,
- the data (`data/indicator/?id=<id>&format=.csv&type=both&lang=…&timefrom=…&ref_area=DEU+FRA&sex=…&classif1=…`):
  the bulk CSV with labels, one request per chosen frequency, read like a downloaded file. An unknown id gives
  HTTP 400 with {"error": …}; no values a CSV with only its header.

A dataset is named 'ILO:<indicator>' without the frequency, e.g. 'ILO:UNE_DEAP_SEX_AGE_RT'; the frequency is the
dimension freq. The address can be changed with INTSTAT_ILO_API.
"""
from __future__ import annotations

import io
import json
import os
import re
import time
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlencode

import pandas as pd

from providers import api, ilo
from providers.api import LARGE_SELECTION, ApiError, NoData, Structure, TooLarge, search  # noqa: F401 (part of the interface)
from providers.base import Dataset

KEY: str = "ilo"
NAME: str = ilo.NAME
NAMES = getattr(ilo, "NAMES", {})
DEFAULT_URL: str = "https://rplumber.ilo.org"
LANGUAGES: Tuple[str, ...] = ("en", "fr", "es")
CATALOGUE_HAS_SIZES: bool = True
PREFIX: str = "ILO:"
# frequencies in the order one is chosen for the catalogue's years and the structure
FREQUENCIES: Tuple[str, ...] = ("A", "Q", "M")
CLASSIFICATIONS: Tuple[str, ...] = ("sex", "classif1", "classif2")
STRUCTURE_MAX_AGE_S: int = 3600
_structures: Dict[Tuple[str, str], Tuple[float, Structure, Dict[str, str]]] = {}


def owns(reference_code: str) -> bool:
    """Whether a dataset code from a source identifier is ILOSTAT's ('ILO:<indicator>', any case)."""
    return bool(re.fullmatch(r"ilo:[a-z0-9_]+", reference_code.strip(), re.I))


def base_url() -> str:
    return os.environ.get("INTSTAT_ILO_API", DEFAULT_URL).rstrip("/")


def _indicator(code: str) -> str:
    """'ILO:UNE_DEAP_SEX_AGE_RT' (or lower case, or without the prefix) -> 'UNE_DEAP_SEX_AGE_RT'; refuses others."""
    text = code.strip()
    if text.upper().startswith(PREFIX):
        text = text[len(PREFIX):]
    text = text.upper()
    if not re.fullmatch(r"[A-Z0-9_]+", text):
        raise ApiError(f"„{code}“")
    return text


def _get(url: str):
    """The answer; error answers ({"error": …}) become ApiError."""
    response = api.get(url)
    if response.status_code == 200:
        return response
    try:
        message = json.loads(response.content.decode("utf-8-sig")).get("error")
    except (ValueError, AttributeError):
        message = None
    raise ApiError(str(message) if message else api.plain_error(response))


def _table(content: bytes) -> pd.DataFrame:
    """A CSV answer; anything else is FormatChanged."""
    try:
        return pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except Exception as e:
        raise api.FormatChanged(f"{type(e).__name__}: {e}"[:300]) from e


# the catalogue

TOC_COLUMNS = ("id", "indicator", "indicator.label", "freq")


def _iso_date(text: str) -> str:
    """'13/12/2026 07:41:05' (day first) -> '2026-12-13'; anything else as it is."""
    match = re.match(r"^(\d{2})/(\d{2})/(\d{4})", text)
    return f"{match.group(3)}-{match.group(2)}-{match.group(1)}" if match else text


def parse_catalogue(toc: pd.DataFrame) -> pd.DataFrame:
    """One entry per indicator from the table of contents (one row per indicator and frequency)."""
    missing = [c for c in TOC_COLUMNS if c not in toc]
    if missing:
        raise api.FormatChanged(f"missing columns: {', '.join(missing)}")
    toc = toc[toc["indicator"].str.strip() != ""].copy()
    toc["_order"] = toc["freq"].map(lambda f: FREQUENCIES.index(f) if f in FREQUENCIES else len(FREQUENCIES))
    toc = toc.sort_values(["indicator", "_order"], kind="stable")

    def cell(row, column: str) -> str:
        return str(row.get(column, "") or "").strip()

    records = []
    for _, row in toc.drop_duplicates("indicator").iterrows():
        values = cell(row, "n.records")
        subject, database = cell(row, "subject.label"), cell(row, "database.label")
        records.append({
            "code": PREFIX + cell(row, "indicator"), "title": cell(row, "indicator.label"), "kind": "indicator",
            "updated": _iso_date(cell(row, "last.update")), "start": cell(row, "data.start"), "end": cell(row, "data.end"),
            "values": int(values) if values.isdigit() else None,
            "topics": [(subject, database)] if subject else ([(database, "")] if database else []),
        })
    records.sort(key=lambda r: r["code"])
    return api.catalogue_table(records)


def frequencies(toc: pd.DataFrame) -> Dict[str, List[str]]:
    """indicator -> its frequencies (A, Q, M), in that order."""
    result: Dict[str, List[str]] = {}
    for indicator, freq in zip(toc["indicator"].str.strip(), toc["freq"].str.strip()):
        found = result.setdefault(indicator, [])
        if freq and freq not in found:
            found.append(freq)
    return {i: sorted(f, key=lambda x: FREQUENCIES.index(x) if x in FREQUENCIES else 9) for i, f in result.items()}


_frequencies: Dict[str, List[str]] = {}


def catalogue(lang: str) -> pd.DataFrame:
    lang = api.language(lang, LANGUAGES)

    def load() -> pd.DataFrame:
        response = _get(f"{base_url()}/metadata/toc/indicator/?{urlencode({'lang': lang, 'format': '.csv'})}")
        toc = _table(response.content)
        table = api.checked_catalogue(parse_catalogue(toc))
        _frequencies.update(frequencies(toc))
        return table

    return api.cached_catalogue(KEY, lang, load)


# the structure of an indicator

def _codes(dataset_id: str, var: str, lang: str) -> Dict[str, str]:
    url = f"{base_url()}/metadata/dataset?{urlencode({'id': dataset_id, 'var': var, 'lang': lang, 'format': '.csv'})}"
    table = _table(_get(url).content)
    if table.empty:
        return {}
    if "code" not in table:
        raise api.FormatChanged(f"metadata/dataset {var}: {list(table.columns)[:5]}")
    labels = table["label"] if "label" in table else table["code"]
    return {c.strip(): (l.strip() or c.strip()) for c, l in zip(table["code"], labels) if c.strip()}


def _structure(code: str, lang: str) -> Tuple[Structure, Dict[str, str]]:
    """The structure and, per classification dimension, the API's parameter for it (sex, classif1, classif2)."""
    lang = api.language(lang, LANGUAGES)
    indicator = _indicator(code)
    cached = _structures.get((indicator, lang))
    if cached and time.time() - cached[0] < STRUCTURE_MAX_AGE_S:
        return cached[1], cached[2]
    table = catalogue(lang)
    found = table[table["code"] == PREFIX + indicator]
    if found.empty or indicator not in _frequencies:
        api._catalogues.pop((KEY, lang), None)  # the catalogue may be older than the indicator
        table = catalogue(lang)
        found = table[table["code"] == PREFIX + indicator]
        if found.empty:
            raise ApiError(f"„{code}“")
    freqs = _frequencies.get(indicator) or ["A"]
    dataset_id = f"{indicator}_{freqs[0]}"
    dimensions: Dict[str, str] = {"ref_area": ilo.TITLES["ref_area"], "freq": ilo.TITLES["freq"]}
    codes: Dict[str, Dict[str, str]] = {
        "ref_area": _codes(dataset_id, "ref_area", lang),
        "freq": {f: ilo.FREQUENCIES.get(f, f) for f in freqs},
    }
    params: Dict[str, str] = {}
    for var in CLASSIFICATIONS:
        found_codes = _codes(dataset_id, var, lang)
        if not found_codes:
            continue
        dimension = "sex" if var == "sex" else next(iter(found_codes)).split("_", 1)[0].lower() or var
        dimensions[dimension] = ilo.TITLES.get(dimension, dimension.upper())
        codes[dimension] = found_codes
        params[dimension] = var
    struct = Structure(code=PREFIX + indicator, title=str(found["title"].iloc[0]), dimensions=dimensions, codes=codes,
                       geo="ref_area", preferred=ilo.PREFERRED_CODES)
    _structures[(indicator, lang)] = (time.time(), struct, params)
    return struct, params


def structure(code: str, lang: str) -> Structure:
    return _structure(code, lang)[0]


# the data

def data_url(struct: Structure, params: Dict[str, str], freq: str, choices: Dict[str, Sequence[str]],
             since: Optional[int], lang: str) -> str:
    query: List[Tuple[str, str]] = [
        ("id", f"{_indicator(struct.code)}_{freq}"), ("format", ".csv"), ("type", "both"), ("lang", lang),
    ]
    if since:
        query.append(("timefrom", str(int(since))))
    if choices.get("ref_area"):
        query.append(("ref_area", "+".join(choices["ref_area"])))
    for dimension, var in params.items():
        if choices.get(dimension):
            query.append((var, "+".join(choices[dimension])))
    return f"{base_url()}/data/indicator/?{urlencode(query, safe='+')}"


def estimate(struct: Structure, choices: Dict[str, Sequence[str]], start: str, end: str, since: Optional[int]) -> Optional[int]:
    """Series × years from the catalogue (quarters and months count as years: an estimate for annual data)."""
    return api.estimate(struct, choices, start, end, since)


def fetch(code: str, choices: Dict[str, Sequence[str]], since: Optional[int], lang: str) -> Dataset:
    """The selection as a Dataset, exactly as if the bulk CSV with labels had been downloaded.

    Each chosen frequency (all, if none is chosen) is its own dataset at ILOSTAT; their answers are joined.
    """
    import providers

    lang = api.language(lang, LANGUAGES)
    struct, params = _structure(code, lang)
    freqs = [f for f in (choices.get("freq") or list(struct.codes["freq"]))]
    unknown = [f for f in freqs if f not in struct.codes["freq"]]
    if unknown:
        raise ApiError(f"freq={'+'.join(unknown)}")
    urls = [data_url(struct, params, f, choices, since, lang) for f in freqs]
    frames = []
    for url in urls:
        frames.append(_table(_get(url).content))
    if not any(len(frame) for frame in frames):
        raise NoData(struct.code)
    joined = pd.concat([f for f in frames if len(f)], ignore_index=True).fillna("")
    content = joined.to_csv(index=False).encode("utf-8")
    dataset = api.read_answer(lambda: providers.read_as(KEY, content, f"{_indicator(struct.code)}.csv"),
                              expected=[d for d, c in choices.items() if c], known=list(struct.dimensions))
    dataset.origin = urls[0]
    dataset.language = lang
    dataset.filters = {d: list(c) for d, c in choices.items() if c}
    if not dataset.title:
        dataset.title = struct.title
    return dataset
