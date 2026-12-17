"""OECD downloads: SDMX-CSV from the OECD Data Explorer and its API (https://sdmx.oecd.org/public/rest).

The Data Explorer's *Download* → *Table in CSV* / *Full data in CSV* gives SDMX-CSV 2.0 with labels (labels=name),
the API the same with `format=csvfilewithlabels`, or without labels with `format=csvfile`. STRUCTURE_ID names the
agency and the dataflow, e.g. 'OECD.ELS.SAE:DSD_POPULATION@DF_POP_HIST(1.0)'. Countries are ISO 3166 alpha-3 codes
(REF_AREA), aggregates such as OECD, EA20 or EU27_2020 are none. OBS_STATUS is one SDMX code per value (A = normal).

The API also gives SDMX-ML and SDMX-JSON (read by providers.sdmx_ml and providers.sdmx_json): `format=genericdata`,
`format=structurespecificdata` (SDMX-ML 2.1), Accept 'application/vnd.sdmx.data+xml;version=3.0.0' (SDMX-ML 3.0),
`format=jsondata` (SDMX-JSON 1.0) and Accept 'application/vnd.sdmx.data+json;version=2.0.0' (SDMX-JSON 2.0, also the
default of the 3.0 API `…/public/rest/v2/data/dataflow/…`). SDMX-JSON 1.0 names only the data structure
(DSD_POPULATION), not the dataflow (DSD_POPULATION@DF_POP_HIST): its dataset code is then agency and data structure.
"""
from __future__ import annotations

import re
from typing import Dict, Optional, Tuple

from providers import sdmx
from providers.base import Dataset, make_dataset

NAME: str = "OECD"
# the short names a source of this provider may have in quellen
SOURCE_NAMES: Tuple[str, ...] = ("OECD",)
# since July 2024 the OECD publishes its data under CC BY 4.0; name as in lizenzen.name
LICENCE: str = "CC BY 4.0"
# the language of the labels in downloaded files (the Data Explorer and the World Bank default to English)
FILE_LANGUAGE: str = "en"
GEO_DIMENSIONS: Tuple[str, ...] = ("ref_area",)
BREAKDOWN_DIMENSIONS: Tuple[str, ...] = ("counterpart_area", "partner_area")
# preselected codes: annual data and totals (_T)
PREFERRED_CODES: Dict[str, Tuple[str, ...]] = {
    "freq": ("A",),
    "sex": ("_T",),
    "age": ("_T",),
    "adjustment": ("N", "_Z"),
}

ISO3 = re.compile(r"^[A-Z]{3}$")
# three letters, but no country
AGGREGATES: Tuple[str, ...] = ("EUZ", "OEU", "WLD", "OAV", "EUR")

# SDMX observation status codes (A = normal value has no flag)
FLAGS: Dict[str, Tuple[str, str]] = {
    "B": ("Bruch in der Zeitreihe", "break in time series"),
    "D": ("Definition weicht ab", "definition differs"),
    "E": ("geschätzt", "estimated"),
    "F": ("Prognose", "forecast"),
    "G": ("experimentell", "experimental"),
    "I": ("imputiert", "imputed"),
    "M": ("fehlt, kann nicht vorliegen", "missing, cannot exist"),
    "L": ("fehlt, nicht erhoben", "missing, not collected"),
    "N": ("nicht signifikant", "not significant"),
    "P": ("vorläufig", "provisional"),
    "Q": ("fehlt, unterdrückt", "missing, suppressed"),
    "R": ("revidiert", "revised"),
    "U": ("geringe Zuverlässigkeit", "low reliability"),
}
DEFAULT_FOOTNOTES: Dict[str, str] = {"B": "b", "E": "s", "F": "p", "P": "v", "R": "r", "U": "u"}
NORMAL = "A"


def country_code(code: str) -> Optional[str]:
    """The ISO alpha-3 code to look the country up by; None for aggregates (OECD, EA20, EU27_2020 …)."""
    code = str(code).strip().upper()
    return code if ISO3.match(code) and code not in AGGREGATES else None


def detect(content: bytes, filename: str) -> bool:
    if sdmx.message_kind(content) in ("xml", "json"):
        return sdmx.owner(content).upper().startswith("OECD")
    return sdmx.is_sdmx_csv(content) and sdmx.agency_of(content).upper().startswith("OECD")


def dataset_code(agency: str, flow: str) -> str:
    """'OECD.ELS.SAE', 'DSD_POPULATION@DF_POP_HIST' -> 'OECD.ELS.SAE,DSD_POPULATION@DF_POP_HIST' (without version)."""
    return f"{agency},{flow}" if agency else flow


def read(content: bytes, filename: str) -> Dataset:
    if sdmx.message_kind(content) in ("xml", "json"):
        parsed = sdmx.read_message(content)
    else:
        parsed = sdmx.read(content.decode("utf-8-sig", errors="replace"))
    long = parsed.long
    long["flag"] = long["flag"].str.upper().where(long["flag"].str.upper() != NORMAL, "")
    return make_dataset(
        "oecd", GEO_DIMENSIONS, parsed.file_format, dataset_code(parsed.agency, parsed.flow), parsed.title,
        parsed.updated, parsed.dimensions, long, parsed.codes,
    )
