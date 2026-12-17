"""Eurostat downloads: TSV, SDMX-CSV 1.0 and 2.0, JSON-stat 2.0.

These are the formats of the Eurostat dissemination API (https://ec.europa.eu/eurostat/api/dissemination), which
the Data Browser also offers for download:
- TSV: `sdmx/2.1/data/<dataset>?format=TSV[&compressed=true]`, the old bulk download format. One line per series,
  one column per period, flags after the value ('74794 e'), ':' for no value, codes only.
- SDMX-CSV 1.0: `sdmx/2.1/data/<dataset>?format=SDMX-CSV[&labels=both]`. One line per observation;
  columns DATAFLOW, LAST UPDATE, the dimensions, TIME_PERIOD, OBS_VALUE, OBS_FLAG, CONF_STATUS.
- SDMX-CSV 2.0: `sdmx/3.0/data/dataflow/ESTAT/<dataset>/1.0?format=csvdata&formatVersion=2.0[&labels=both|name]`.
  Like 1.0, but starting with STRUCTURE, STRUCTURE_ID (and STRUCTURE_NAME with labels=name).
  labels=both writes 'code: label' into header and cells, labels=name adds a label column after each code column.
- JSON-stat 2.0: `statistics/1.0/data/<dataset>?lang=de|en|fr`, with labels in the chosen language.
- SDMX-ML 2.1 (`sdmx/2.1/data/<dataset>/<key>`, GenericData by default or with Accept
  'application/vnd.sdmx.genericdata+xml;version=2.1', StructureSpecificData with
  'application/vnd.sdmx.structurespecificdata+xml;version=2.1') and SDMX-ML 3.0 (`sdmx/3.0/data/dataflow/ESTAT/
  <dataset>/1.0/*?c[geo]=…`, structure-specific), read by providers.sdmx_ml. Codes only, like SDMX-CSV 1.0. An error
  answer saved as a file (a SOAP <Fault>) raises ProviderMessage. Eurostat offers no SDMX-JSON.
"""
from __future__ import annotations

import io
import json
import re
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from providers import sdmx
from providers.base import Dataset, ProviderMessage, make_dataset

NAME: str = "Eurostat"
# the short names a source of this provider may have in quellen
SOURCE_NAMES: Tuple[str, ...] = ("Eurostat", "ESTAT")
# Eurostat publishes its data under CC BY 4.0 (copyright notice of the European Commission); name as in lizenzen.name
LICENCE: str = "CC BY 4.0"
# the reporting countries; Comext datasets call them reporter
GEO_DIMENSIONS: Tuple[str, ...] = ("geo", "reporter")
# dimensions that can fill an indicator's breakdown (one breakdown value per code)
BREAKDOWN_DIMENSIONS: Tuple[str, ...] = ("partner", "geo_partner", "c_dest", "c_orig", "citizen", "c_birth")
# preselected codes: annual data and totals
PREFERRED_CODES: Dict[str, Tuple[str, ...]] = {
    "freq": ("A",),
    "sex": ("T",),
    "age": ("TOTAL", "Y_GE15", "Y15-64"),
    "s_adj": ("NSA",),
}

# codes that differ from ISO 3166-1 alpha-2 (China without Hong Kong is ISO's CN, Hong Kong has its own code)
GEO_TO_ISO: Dict[str, str] = {"EL": "GR", "UK": "GB", "CN_X_HK": "CN"}
GEO_CODE = re.compile(r"^[A-Z]{2}$")
# two letters, but no country: euro area and European Union with changing composition
AGGREGATES: Tuple[str, ...] = ("EA", "EU")

# single flag letters (Eurostat combines them, e.g. 'ep' = estimated, provisional); c is confidential and has no value
FLAGS: Dict[str, Tuple[str, str]] = {
    "b": ("Bruch in der Zeitreihe", "break in time series"),
    "c": ("vertraulich", "confidential"),
    "d": ("Definition weicht ab", "definition differs"),
    "e": ("geschätzt", "estimated"),
    "f": ("Prognose", "forecast"),
    "n": ("nicht signifikant", "not significant"),
    "p": ("vorläufig", "provisional"),
    "u": ("geringe Zuverlässigkeit", "low reliability"),
    "z": ("nicht zutreffend", "not applicable"),
}
# flag letter -> footnote (metadaten.kuerzel) it becomes unless chosen otherwise
DEFAULT_FOOTNOTES: Dict[str, str] = {"b": "b", "e": "s", "f": "p", "p": "v", "u": "u"}

MISSING = ":"
JSON_STAT = re.compile(r'"class"\s*:\s*"dataset"')


def country_code(code: str) -> Optional[str]:
    """ISO alpha-2 for a country code; None for aggregates (EU27_2020, EA20), regions (DE1) and the like."""
    code = str(code).strip().upper()
    code = GEO_TO_ISO.get(code, code)
    return code if GEO_CODE.match(code) and code not in AGGREGATES else None


def detect(content: bytes, filename: str) -> bool:
    head = content[:4000].decode("utf-8-sig", errors="replace").lstrip()
    first_line = head.split("\n", 1)[0]
    if sdmx.message_kind(content) in ("xml", "json"):
        # SDMX-ML/SDMX-JSON of Eurostat, or an error answer that names no agency
        return sdmx.owner(content) in ("", "ESTAT")
    if head.startswith("{"):
        return bool(JSON_STAT.search(head))
    if "\\TIME_PERIOD" in first_line or "\\time" in first_line.lower():
        return True
    # SDMX-CSV of Eurostat, or without an agency (SDMX-CSV 1.0 of the Data Browser names only the dataset)
    return sdmx.is_sdmx_csv(content) and sdmx.agency_of(content) in ("", "ESTAT")


def read(content: bytes, filename: str) -> Dataset:
    if sdmx.message_kind(content) in ("xml", "json"):
        return _from_parsed(sdmx.read_message(content))
    text = content.decode("utf-8-sig", errors="replace")
    stripped = text.lstrip()
    if stripped.startswith("{"):
        return _read_json_stat(json.loads(stripped))
    first_line = stripped.split("\n", 1)[0]
    if "\\" in first_line.split("\t", 1)[0]:
        return _read_tsv(text, filename)
    return _read_sdmx_csv(text)


# TSV

TSV_CELL = r"^\s*(?P<value>[^\s]*)\s*(?P<flag>[a-z]*)\s*$"


def _read_tsv(text: str, filename: str) -> Dataset:
    r"""Header 'freq,unit,geo\TIME_PERIOD<tab>2015 <tab>2016 …', then one line per series."""
    frame = pd.read_csv(io.StringIO(text), sep="\t", dtype=str, keep_default_na=False)
    key_column = frame.columns[0]
    dimensions = [d.strip().lower() for d in key_column.split("\\")[0].split(",")]
    periods = {c: c.strip() for c in frame.columns[1:]}
    keys = frame[key_column].str.split(",", expand=True)
    keys.columns = dimensions
    long = pd.concat([keys, frame[list(periods)]], axis=1).melt(id_vars=dimensions, var_name="period", value_name="cell")
    long["period"] = long["period"].map(periods)
    cells = long.pop("cell").str.extract(TSV_CELL)
    long["value"] = _numbers(cells["value"])
    long["flag"] = cells["flag"].fillna("")
    code = re.sub(r"(\.tsv)?(\.gz)?$", "", filename.rsplit("/", 1)[-1], flags=re.I)
    # Data Browser files are named e.g. estat_tps00001.tsv or tps00001_tabular.tsv
    code = re.sub(r"^estat_|(__custom_\w*|_tabular|_linear|\$\w*)$", "", code, flags=re.I).lower()
    return _dataset("TSV", code, "", "", {d: d for d in dimensions}, long, {})


# SDMX-CSV 1.0 and 2.0 (read by providers.sdmx, shared with the OECD), SDMX-ML (providers.sdmx_ml)

def _read_sdmx_csv(text: str) -> Dataset:
    return _from_parsed(sdmx.read(text))


def _from_parsed(parsed: sdmx.Parsed) -> Dataset:
    """SDMX-CSV, SDMX-ML or SDMX-JSON: flags in lower case, the dataset code as the API knows it (tps00001)."""
    parsed.long["flag"] = parsed.long["flag"].str.lower()
    return _dataset(parsed.file_format, parsed.flow.lower(), parsed.title, parsed.updated, parsed.dimensions, parsed.long, parsed.codes)


# JSON-stat 2.0

def _read_json_stat(data: dict) -> Dataset:
    """The 'value' and 'status' objects map the position in the cube (row-major over `id`/`size`) to a value or flag."""
    if "error" in data:
        raise ProviderMessage(str(data["error"]))
    ids: List[str] = data["id"]
    sizes: List[int] = data["size"]
    categories = []
    for dimension in ids:
        category = data["dimension"][dimension]["category"]
        index = category.get("index", {})
        order = sorted(index, key=index.get) if isinstance(index, dict) else list(index or category.get("label", {}))
        categories.append(order)
    total = int(np.prod(sizes)) if sizes else 0
    values = data.get("value", {})
    status = data.get("status", {})
    positions = range(total) if isinstance(values, list) else sorted({int(k) for k in values} | {int(k) for k in status})
    positions = np.array(list(positions), dtype=np.int64)
    long = pd.DataFrame(index=range(len(positions)))
    remainder = positions.copy()
    strides = [int(np.prod(sizes[i + 1:])) for i in range(len(sizes))]
    for dimension, stride, order in zip(ids, strides, categories):
        long[dimension.lower()] = np.array(order, dtype=object)[remainder // stride]
        remainder = remainder % stride

    def at(source, position: int):
        return source[position] if isinstance(source, list) else source.get(str(position))

    long["value"] = [at(values, int(p)) for p in positions]
    long["value"] = pd.to_numeric(long["value"], errors="coerce")
    long["flag"] = [str(at(status, int(p)) or "").strip().lower() for p in positions]
    time = next((d for d in ids if d.lower() in ("time", "time_period")), ids[-1]).lower()
    long = long.rename(columns={time: "period"})
    dimensions = {d.lower(): data["dimension"][d].get("label", d) for d in ids if d.lower() != time}
    codes = {
        d.lower(): {c: data["dimension"][d]["category"].get("label", {}).get(c, c) for c in order}
        for d, order in zip(ids, categories) if d.lower() != time
    }
    extension = data.get("extension", {})
    code = str(extension.get("id", "")).lower()
    return _dataset("JSON-stat 2.0", code, data.get("label", ""), data.get("updated", ""), dimensions, long, codes)


# common

def _numbers(text: pd.Series) -> pd.Series:
    return sdmx.numbers(text)


def _dataset(
    file_format: str, code: str, title: str, updated: str,
    dimensions: Dict[str, str], long: pd.DataFrame, codes: Dict[str, Dict[str, str]],
) -> Dataset:
    return make_dataset("eurostat", GEO_DIMENSIONS, file_format, code, title, updated, dimensions, long, codes)
