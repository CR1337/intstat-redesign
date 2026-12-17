"""IMF downloads: SDMX-CSV of the IMF's SDMX API and of its data portal (data.imf.org), and the portal's CSV.

The IMF retired its old data services (dataservices.imf.org, IFS as one big dataset) in 2025. International Financial
Statistics (IFS) now live on as topical dataflows of the agency IMF.STA (CPI, ER, IL, MFS_*, BOP, IIP, QNEA …; see
imf_api.IFS_SUCCESSORS), next to the other IMF datasets (WEO of IMF.RES, FM of IMF.FAD …). All are served by
https://api.imf.org/external/sdmx (2.1 and 3.0) and offered on data.imf.org, *Download* in the sidebar of a dataset:

- SDMX-CSV 2.0: API `3.0/data/dataflow/<agency>/<flow>/+/<key>` with Accept
  'application/vnd.sdmx.data+csv;version=2.0.0[;labels=name|both]', the portal's *File format SDMX 3.0 → SDMX-CSV*.
  First column 'STRUCTURE[;]', STRUCTURE_ID 'IMF.STA:IL(13.0.1)'; with labels=name a label column after every code.
- SDMX-CSV 1.0: API `2.1/data/<agency>,<flow>,/<key>` with Accept 'text/csv', the portal's *SDMX 2.1 → SDMX-CSV*.
  First column DATAFLOW 'IMF.STA:IL(13.0.1)', codes only, all attributes (long texts in every row).
- Portal CSV *Timeseries per row* (the portal's default download): DATASET, SERIES_CODE (the key, e.g.
  'DEU.RXF11_REVS.USD.A'), OBS_MEASURE, one column per dimension (names, or codes as 'COUNTRY.ID'), one column per
  period. It carries no flags.

The observation flag is the attribute STATUS (free text; 'B' = break in series is the only code in use) or, in a few
dataflows taken over from SDMX partners, OBS_STATUS with the SDMX codes. Only single letters are kept as flags.
Values are in units (OBS_VALUE is not scaled; SCALE only says how the portal displays them).

Countries are ISO 3166 alpha-3 codes, except Kosovo (KOS), West Bank and Gaza (WBG) and the old Timor code TMP.
Aggregates: G001 (World), G163 (Euro Area) and all other G…/GX…/U… codes, the IMF's regions (AFR, APD, EUR, MCD,
WHD, SDS) and the institutions in IL and FA (BIS, ECB, EZB, IMF …).

- SDMX-ML and SDMX-JSON (read by providers.sdmx_ml and providers.sdmx_json): API `2.1/data/…` with Accept
  'application/vnd.sdmx.structurespecificdata+xml;version=2.1' (SDMX-ML 2.1, also the default; GenericData and
  SDMX-JSON are not served there), API `3.0/data/dataflow/…` with Accept 'application/vnd.sdmx.data+xml;version=3.0.0' or
  'application/vnd.sdmx.data+json;version=2.0.0'; the portal's *SDMX 2.1 → SDMX-ML / SDMX-JSON* and *SDMX 3.0 →
  SDMX-ML / SDMX-JSON*. SDMX-ML 3.0 and the portal's SDMX-JSON 1.0 name no dataflow (only the data structure, e.g.
  DSD_IL, or nothing); the dataflow is then taken from the dataset's citation ('…/datasets/IMF.STA:IL'), the portal's
  file name (dataset_…_IMF.STA_IL_13.0.1.xml), or the data structure without 'DSD_'.

Not read: the portal's *Observation per row* CSV. Its values are divided by 10^SCALE for display (e.g. millions),
but SCALE is not in the file, and neither are the flags nor the dataset (only its file name names it). There is no
Excel download, only an Excel add-in.
"""
from __future__ import annotations

import csv
import io
import re
from typing import Dict, List, Optional, Tuple

import pandas as pd

from providers import sdmx
from providers.base import Dataset, make_dataset

NAME: str = "IMF"
# the name in the UI languages, where it differs from NAME
NAMES: Dict[str, str] = {"de": "IWF"}
# the short names a source of this provider may have in quellen
SOURCE_NAMES: Tuple[str, ...] = ("IMF", "IWF")
# the IMF's own terms (Special Terms for Statistical Data: free reuse with attribution; commercial reuse on request);
# name as in lizenzen.name
LICENCE: str = "IMF-Nutzungsbedingungen"
LICENCE_URL: str = "https://www.imf.org/en/About/copyright-and-terms"
# the language of the labels in downloaded files
FILE_LANGUAGE: str = "en"
# ISORA (tax administrations) calls its countries JURISDICTION, the SDMX partner dataflows REF_AREA
GEO_DIMENSIONS: Tuple[str, ...] = ("country", "ref_area", "jurisdiction")
# partner economies of trade (IMTS, TEG) and of investment positions (DIP, PIP)
BREAKDOWN_DIMENSIONS: Tuple[str, ...] = ("counterpart_country", "counterpart_area")
# preselected codes: annual data, totals, unadjusted, the national CPI
PREFERRED_CODES: Dict[str, Tuple[str, ...]] = {
    "frequency": ("A",),
    "freq": ("A",),
    "gender": ("_T",),
    "sex": ("_T",),
    "s_adjustment": ("NSA",),
    "coicop_1999": ("_T",),
    "index_type": ("CPI",),
}

# a dataset code in a source identifier: 'IMF:' + agency + '/' + dataflow, e.g. IMF:IMF.STA/CPI (no comma: the OECD's)
PREFIX: str = "IMF:"

ISO3 = re.compile(r"^[A-Z]{3}$")
# IMF codes that are no ISO 3166 alpha-3 codes, for countries
TO_ISO3: Dict[str, str] = {"KOS": "XKX", "WBG": "PSE", "TMP": "TLS"}
# three letters, but no country: IMF regions, Curaçao and Sint Maarten together, central banks and institutions
AGGREGATES: Tuple[str, ...] = (
    "AFR", "APD", "EUR", "MCD", "WHD", "SDS", "CWX",
    "ADB", "AFD", "AMF", "BCE", "BEA", "BIS", "ECB", "EMI", "EZB", "IDB", "IMF", "LAR", "NIB",
)

# observation flags: STATUS uses B; OBS_STATUS (SDMX code list) the others; A = normal value has no flag
FLAGS: Dict[str, Tuple[str, str]] = {
    "B": ("Bruch in der Zeitreihe", "break in time series"),
    "D": ("Definition weicht ab", "definition differs"),
    "E": ("geschätzt", "estimated"),
    "F": ("Prognose", "forecast"),
    "I": ("imputiert", "imputed"),
    "M": ("fehlt, kann nicht vorliegen", "missing, cannot exist"),
    "L": ("fehlt, nicht erhoben", "missing, not collected"),
    "P": ("vorläufig", "provisional"),
    "Q": ("fehlt, unterdrückt", "missing, suppressed"),
    "R": ("revidiert", "revised"),
    "U": ("geringe Zuverlässigkeit", "low reliability"),
}
DEFAULT_FOOTNOTES: Dict[str, str] = {"B": "b", "E": "s", "F": "p", "P": "v", "R": "r", "U": "u"}
NORMAL = "A"
FLAG = re.compile(r"^[A-Z]$")

PORTAL_HEADER = ("DATASET", "SERIES_CODE", "OBS_MEASURE")
PERIOD = re.compile(r"^\d{4}(-[A-Z]?\d{1,2}(-\d{2})?)?$")
STATUS_COLUMNS = ("STATUS", "OBS_STATUS")


def country_code(code: str) -> Optional[str]:
    """The ISO alpha-3 code to look the country up by; None for aggregates (G001, G163, AFR, BIS …)."""
    code = str(code).strip().upper()
    code = TO_ISO3.get(code, code)
    return code if ISO3.match(code) and code not in AGGREGATES else None


def dataset_code(agency: str, flow: str) -> str:
    """'IMF.STA', 'CPI' -> 'IMF:IMF.STA/CPI' (without version)."""
    return f"{PREFIX}{agency}/{flow}"


def _is_imf_agency(agency: str) -> bool:
    agency = agency.upper()
    return agency == "IMF" or agency.startswith(("IMF.", "IMF_")) or agency == "ISORA"


def _header(content: bytes) -> List[str]:
    text = content[:20000].decode("utf-8-sig", errors="replace").lstrip()
    # splitlines: a binary file (a workbook) may hold a lone '\r', which csv refuses
    rows = list(csv.reader(io.StringIO((text.splitlines() or [""])[0])))
    return rows[0] if rows else []


def _first_cell(content: bytes, column: str) -> str:
    """The first data row's cell of a column (by its code id, labels stripped), '' if none."""
    text = content[:20000].decode("utf-8-sig", errors="replace").lstrip()
    rows = list(csv.reader(io.StringIO(text)))
    if len(rows) < 2:
        return ""
    ids = [sdmx.split_label(h)[0].upper() for h in rows[0]]
    if column not in ids or len(rows[1]) <= ids.index(column):
        return ""
    return sdmx.split_label(rows[1][ids.index(column)])[0]


def _agency(structure: str) -> str:
    """'IMF.STA:IL(13.0.1)' -> 'IMF.STA'."""
    return structure.split(":", 1)[0] if ":" in structure else ""


def _is_sdmx(content: bytes) -> bool:
    header = _header(content)
    first = header[0].strip().upper() if header else ""
    return first in ("STRUCTURE[;]", "STRUCTURE", "DATAFLOW") and any(
        sdmx.split_label(h)[0].upper() == sdmx.TIME_COLUMN for h in header)


def _is_portal(content: bytes) -> bool:
    return tuple(h.strip().upper() for h in _header(content)[:3]) == PORTAL_HEADER


def detect(content: bytes, filename: str) -> bool:
    if sdmx.message_kind(content) in ("xml", "json"):
        return _is_imf_agency(sdmx.owner(content))
    if _is_sdmx(content):
        column = "DATAFLOW" if _header(content)[0].strip().upper() == "DATAFLOW" else "STRUCTURE_ID"
        return _is_imf_agency(_agency(_first_cell(content, column)))
    if _is_portal(content):
        return _is_imf_agency(_agency(_first_cell(content, "DATASET")))
    return False


def read(content: bytes, filename: str) -> Dataset:
    if sdmx.message_kind(content) in ("xml", "json"):
        return _read_message(content, filename)
    text = content.decode("utf-8-sig", errors="replace").lstrip()
    if _is_sdmx(content):
        return _read_sdmx(text)
    if _is_portal(content):
        return _read_portal(text)
    raise ValueError("no IMF file")


def _flags(raw: pd.Series) -> pd.Series:
    """Single letters as flags ('B'); free texts (FAS: 'NA', '/temp removed …') and the normal 'A' are none."""
    upper = raw.fillna("").astype(str).str.strip().str.upper()
    return upper.where(upper.str.match(FLAG) & (upper != NORMAL), "")


def _dataset(file_format: str, code: str, title: str, dimensions: Dict[str, str], long: pd.DataFrame,
             codes: Dict[str, Dict[str, str]]) -> Dataset:
    dataset = make_dataset("imf", GEO_DIMENSIONS, file_format, code, title, "", dimensions, long, codes)
    # make_dataset knows only 'freq'; most IMF dataflows call it FREQUENCY
    if "frequency" in dataset.codes and set(dataset.codes["frequency"]) - {"A"} and "not_annual" not in dataset.notes:
        dataset.notes.append("not_annual")
    return dataset


# SDMX-CSV

def _normalised_header(text: str) -> str:
    """The IMF's SDMX-CSV in the form providers.sdmx reads: 'STRUCTURE[;]' -> STRUCTURE, its flag column STATUS ->
    OBS_STATUS (unless the dataflow has OBS_STATUS itself)."""
    first, _, rest = text.partition("\n")
    header = next(csv.reader([first.rstrip("\r")]))
    ids = [sdmx.split_label(h)[0].upper() for h in header]
    for i, h in enumerate(header):
        code, label = sdmx.split_label(h)
        if code.upper() == "STRUCTURE[;]":
            header[i] = "STRUCTURE"
        elif code.upper() == "STATUS" and "OBS_STATUS" not in ids and code == code.upper():
            header[i] = "OBS_STATUS" + (f": {label}" if label else "")
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerow(header)
    return out.getvalue() + rest


def _read_sdmx(text: str) -> Dataset:
    parsed = sdmx.read(_normalised_header(text))
    long = parsed.long
    long["flag"] = _flags(long["flag"])
    return _dataset(parsed.file_format, dataset_code(parsed.agency, parsed.flow), parsed.title, parsed.dimensions,
                    long, parsed.codes)


# SDMX-ML and SDMX-JSON

# the dataset in the citation the portal's downloads carry, and in the portal's file names
CITATION = re.compile(r"data\.imf\.org/en/datasets/+(IMF(?:\.[A-Z]+)?|ISORA):([A-Za-z0-9_@]+)")
PORTAL_FILE = re.compile(r"_(IMF(?:\.[A-Z]+)?)_([A-Za-z0-9_@]+?)_\d+\.\d+\.\d+\.\w+$")


def _message_flow(parsed: sdmx.Parsed, content: bytes, filename: str) -> Tuple[str, str]:
    """Agency and dataflow of an SDMX-ML/SDMX-JSON message, also where it names only its data structure."""
    if parsed.flow_kind == "dataflow" and parsed.flow:
        return parsed.agency, parsed.flow
    match = CITATION.search(content.decode("utf-8", errors="replace")) or PORTAL_FILE.search(filename.rsplit("/", 1)[-1])
    if match:
        return match.group(1), match.group(2)
    return parsed.agency, re.sub(r"^DSD_", "", parsed.flow)


def _read_message(content: bytes, filename: str) -> Dataset:
    # STATUS is the IMF's flag, OBS_STATUS that of the dataflows taken over from SDMX partners (as in SDMX-CSV)
    parsed = sdmx.read_message(content, flags=("OBS_STATUS", "STATUS"))
    long = parsed.long
    long["flag"] = _flags(long["flag"])
    agency, flow = _message_flow(parsed, content, filename)
    return _dataset(parsed.file_format, dataset_code(agency, flow), parsed.title, parsed.dimensions, long,
                    parsed.codes)


# the portal's CSV, one time series per row

def _read_portal(text: str) -> Dataset:
    frame = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    frame.columns = [c.strip() for c in frame.columns]
    periods = [c for c in frame.columns[3:] if PERIOD.match(c)]
    described = [c for c in frame.columns[3:] if c not in periods]
    # 'COUNTRY.ID' holds codes, 'COUNTRY' names; both may be there
    order: List[str] = list(dict.fromkeys(c.split(".", 1)[0] for c in described))
    keys = frame["SERIES_CODE"].str.split(".")
    if len(order) == 0 or keys.map(len).ne(len(order)).any():
        raise ValueError("SERIES_CODE does not fit the dimension columns")
    status = frame["OBS_MEASURE"].str.upper().isin(STATUS_COLUMNS)
    values, flags = frame[~status], frame[status]
    dimensions = {d.lower(): d.title().replace("_", " ") for d in order}
    codes: Dict[str, Dict[str, str]] = {}
    for position, dimension in enumerate(order):
        code = keys[~status].map(lambda k: k[position])
        labels = values[dimension] if dimension in values else code
        codes[dimension.lower()] = {c: (l or c) for c, l in zip(code, labels)}
    long = values.melt(id_vars=["SERIES_CODE"], value_vars=periods, var_name="period", value_name="cell")
    cell = long.pop("cell").str.strip()
    long["value"] = pd.to_numeric(cell.where(cell != ""), errors="coerce")
    if len(flags):
        melted = flags.melt(id_vars=["SERIES_CODE"], value_vars=periods, var_name="period", value_name="flag")
        long = long.merge(melted, on=["SERIES_CODE", "period"], how="left")
    else:
        long["flag"] = ""
    long["flag"] = _flags(long["flag"])
    split = long["SERIES_CODE"].str.split(".")
    for position, dimension in enumerate(order):
        long[dimension.lower()] = split.map(lambda k: k[position])
    structure = str(frame["DATASET"].iloc[0]) if len(frame) else ""
    flow = re.sub(r"^.*:|\(.*\)$", "", structure)
    return _dataset("CSV", dataset_code(_agency(structure), flow), "", dimensions, long.drop(columns="SERIES_CODE"),
                    codes)

