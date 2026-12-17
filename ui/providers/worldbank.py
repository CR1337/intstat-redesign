"""World Bank downloads of the World Development Indicators (WDI): API JSON, the bulk CSV (also as the ZIP it comes
in) and DataBank CSV exports.

- API JSON (https://api.worldbank.org/v2/country/all/indicator/<code>?format=json): a list [paging, rows], one row per
  country and year with indicator, country, countryiso3code, date, value, obs_status.
- Bulk CSV (…/v2/en/indicator/<code>?downloadformat=csv, a ZIP with API_<code>_DS2_en_csv_v2_….csv and two
  metadata files): four lines about the source, then 'Country Name, Country Code, Indicator Name, Indicator Code,
  1960, 1961 …', one line per country.
- DataBank export (databank.worldbank.org, *Download options* → CSV): 'Country Name, Country Code, Series Name,
  Series Code, 2015 [YR2015] …', '..' for no value, a few lines about the database at the end; several series possible.

Countries are ISO 3166 alpha-3 codes; the World Bank's regions and income groups (WLD, EUU, HIC …) are aggregates.
"""
from __future__ import annotations

import io
import json
import re
from typing import Dict, List, Optional, Tuple

import pandas as pd

from providers.base import Dataset, ProviderMessage, make_dataset

NAME: str = "World Bank"
# the name in the UI languages, where it differs from NAME
NAMES: Dict[str, str] = {"de": "Weltbank"}
SOURCE_NAMES: Tuple[str, ...] = ("WB", "WB-WDI", "WDI", "World Bank", "Weltbank")
# the World Bank's data are published under CC BY 4.0; name as in lizenzen.name
LICENCE: str = "CC BY 4.0"
# the language of the labels in downloaded files (the Data Explorer and the World Bank default to English)
FILE_LANGUAGE: str = "en"
GEO_DIMENSIONS: Tuple[str, ...] = ("country",)
BREAKDOWN_DIMENSIONS: Tuple[str, ...] = ()
PREFERRED_CODES: Dict[str, Tuple[str, ...]] = {}
# the API rarely sets obs_status; it has no documented code list
FLAGS: Dict[str, Tuple[str, str]] = {}
DEFAULT_FOOTNOTES: Dict[str, str] = {}

ISO3 = re.compile(r"^[A-Z]{3}$")
# regions, income and lending groups (country list of the API, region 'Aggregates')
AGGREGATES: Tuple[str, ...] = (
    "AFE", "AFR", "AFW", "ARB", "BEA", "BEC", "BHI", "BLA", "BMN", "BSS", "CAA", "CEA", "CEB", "CEU", "CLA", "CME",
    "CSA", "CSS", "DEA", "DEC", "DLA", "DMN", "DNS", "DSA", "DSF", "DSS", "EAP", "EAR", "EAS", "ECA", "ECS", "EMU",
    "EUU", "FCV", "FXS", "HIC", "HPC", "IBB", "IBD", "IBT", "IDA", "IDB", "IDX", "INX", "LAC", "LCN", "LDC", "LIC",
    "LMC", "LMY", "LTE", "MDE", "MEA", "MIC", "MNA", "NAC", "NAF", "NRS", "NXS", "OED", "OSS", "PRE", "PSS", "PST",
    "RRS", "SAS", "SSA", "SSF", "SST", "SXZ", "TEA", "TEC", "TLA", "TMN", "TSA", "TSS", "UMC", "WLD", "XZN",
)
# Kosovo and the Channel Islands have World Bank codes that are no ISO codes
TO_ISO3: Dict[str, str] = {"XKX": "XKX", "CHI": "CHI"}

BULK_HEADER = ('"Country Name","Country Code","Indicator Name","Indicator Code"', "Country Name,Country Code,Indicator Name,Indicator Code")
DATABANK_HEADER = re.compile(r'^﻿?"?Country Name"?,"?Country Code"?,"?Series Name"?,"?Series Code"?')
DATABANK_YEAR = re.compile(r"^(\d{4}) \[YR\d{4}\]$")
MISSING = ("", "..")


def country_code(code: str) -> Optional[str]:
    """The ISO alpha-3 code to look the country up by; None for the World Bank's aggregates."""
    code = str(code).strip().upper()
    code = TO_ISO3.get(code, code)
    return code if ISO3.match(code) and code not in AGGREGATES else None


def detect(content: bytes, filename: str) -> bool:
    head = content[:6000].decode("utf-8-sig", errors="replace").lstrip()
    if head.startswith("["):
        return '"countryiso3code"' in head or ('"indicator"' in head and '"country"' in head)
    return any(h in head for h in BULK_HEADER) or bool(DATABANK_HEADER.match(head))


def read(content: bytes, filename: str) -> Dataset:
    text = content.decode("utf-8-sig", errors="replace")
    if text.lstrip().startswith("["):
        return _read_json(json.loads(text))
    if DATABANK_HEADER.match(text.lstrip()):
        return _read_databank(text)
    return _read_bulk(text)


def _read_json(data: list) -> Dataset:
    if not data or (isinstance(data[0], dict) and "message" in data[0]):
        raise ProviderMessage(str(data[0].get("message") if data else "empty"))
    meta = data[0] if isinstance(data[0], dict) else {}
    rows = data[1] if len(data) > 1 and isinstance(data[1], list) else []
    records = []
    for row in rows:
        country = row.get("countryiso3code") or (row.get("country") or {}).get("id", "")
        records.append({
            "indicator": (row.get("indicator") or {}).get("id", ""),
            "country": country,
            "period": str(row.get("date", "")),
            "value": row.get("value"),
            "flag": str(row.get("obs_status") or "").strip(),
        })
    long = pd.DataFrame(records, columns=["indicator", "country", "period", "value", "flag"])
    long["value"] = pd.to_numeric(long["value"], errors="coerce")
    indicators = {(r.get("indicator") or {}).get("id", ""): (r.get("indicator") or {}).get("value", "") for r in rows}
    countries = {
        (r.get("countryiso3code") or (r.get("country") or {}).get("id", "")): (r.get("country") or {}).get("value", "")
        for r in rows
    }
    return _dataset("JSON", long, indicators, countries, str(meta.get("lastupdated", "")))


def _read_bulk(text: str) -> Dataset:
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(BULK_HEADER))
    updated = next((re.sub(r'["\s,]', "", l.split(",", 1)[1]) for l in lines[:start] if l.startswith('"Last Updated Date"')), "")
    frame = pd.read_csv(io.StringIO("\n".join(lines[start:])), dtype=str, keep_default_na=False)
    frame = frame.loc[:, [c for c in frame.columns if not c.startswith("Unnamed")]]
    years = [c for c in frame.columns if re.fullmatch(r"\d{4}", c.strip())]
    long = frame.melt(id_vars=["Country Code", "Indicator Code"], value_vars=years, var_name="period", value_name="cell")
    long = long.rename(columns={"Country Code": "country", "Indicator Code": "indicator"})
    cell = long.pop("cell").str.strip()
    long["value"] = pd.to_numeric(cell.where(~cell.isin(MISSING)), errors="coerce")
    long["flag"] = ""
    indicators = dict(zip(frame["Indicator Code"], frame["Indicator Name"]))
    countries = dict(zip(frame["Country Code"], frame["Country Name"]))
    return _dataset("CSV", long, indicators, countries, updated)


def _read_databank(text: str) -> Dataset:
    # the data end at the first empty line ('…,,,'); after it come lines about the database and, in the
    # '…_Series - Metadata.csv' of the same download, a second table describing the series
    lines = text.splitlines()
    end = next((i for i, line in enumerate(lines[1:], 1) if not line.strip(' ,;\t"')), len(lines))
    frame = pd.read_csv(io.StringIO("\n".join(lines[:end])), dtype=str, keep_default_na=False)
    # the lines about the database at the end have no country code
    frame = frame[frame["Series Code"].str.strip() != ""]
    years = {c: DATABANK_YEAR.match(c.strip()).group(1) for c in frame.columns if DATABANK_YEAR.match(c.strip())}
    long = frame.melt(id_vars=["Country Code", "Series Code"], value_vars=list(years), var_name="period", value_name="cell")
    long["period"] = long["period"].map(years)
    long = long.rename(columns={"Country Code": "country", "Series Code": "indicator"})
    cell = long.pop("cell").str.strip()
    long["value"] = pd.to_numeric(cell.where(~cell.isin(MISSING)), errors="coerce")
    long["flag"] = ""
    indicators = dict(zip(frame["Series Code"], frame["Series Name"]))
    countries = dict(zip(frame["Country Code"], frame["Country Name"]))
    return _dataset("DataBank CSV", long, indicators, countries, "")


def _dataset(file_format: str, long: pd.DataFrame, indicators: Dict[str, str], countries: Dict[str, str], updated: str) -> Dataset:
    codes = {"indicator": dict(indicators), "country": dict(countries)}
    dimensions = {"indicator": "Indicator", "country": "Country"}
    dataset = make_dataset("worldbank", GEO_DIMENSIONS, file_format, "", "", updated, dimensions, long, codes)
    # a World Bank 'dataset' is one indicator; a DataBank export with several keeps them as a dimension to choose
    found: List[str] = list(dataset.codes.get("indicator", {}))
    if len(found) == 1:
        dataset.code = found[0]
        dataset.title = dataset.codes["indicator"][found[0]]
    return dataset
