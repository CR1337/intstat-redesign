"""ILOSTAT downloads (International Labour Organization): bulk CSV/TSV/JSON and SDMX-CSV of the Data Explorer.

ILOSTAT (https://ilostat.ilo.org) offers its data in these forms:
- Bulk download (ilostat.ilo.org/data/bulk, the data catalogue's download links and the API
  https://rplumber.ilo.org/data/indicator/?id=<indicator>_<freq>&format=.csv): one line per observation with the
  columns ref_area, source, indicator, sex, classif1, (classif2,) time, obs_value, obs_status and the notes
  note_classif, note_indicator, note_source. With `type=both` a `<column>.label` column follows every code column
  (labels in English, French or Spanish: `lang=en|fr|es`). The same table comes as .csv.gz (the bulk files), .tsv,
  .csv2 (';' and a decimal comma) and .json (a list of records; empty attributes are left out).
  `type=label` (labels only, no codes) is not read: countries couldn't be matched by code.
- SDMX-CSV of the ILO's SDMX service (https://sdmx.ilo.org/rest), which the Data Explorer (https://data.ilo.org)
  downloads: `format=csvfilewithlabels` (SDMX-CSV 2.0, a label column after every code), `format=csvfile`
  (SDMX-CSV 1.0, codes) and labels=both ('DEU: Germany'). Dataflows are named DF_<indicator> and have FREQ and
  MEASURE as dimensions and the classifications by their type (SEX, AGE, ECO …); SOURCE is an attribute.
- SDMX-CSV of the API's SDMX facade (https://rplumber.ilo.org/sdmx/v2/data/dataflow/ILO/<id>/1.0?format=csv):
  SDMX-CSV 2.0 with <COLUMN>_LABEL columns, SOURCE as a dimension, the dataflow named DF_<indicator>_<freq>.
  With format=json the same table as a JSON list of records, read alike.
- SDMX-ML and SDMX-JSON (read by providers.sdmx_ml and providers.sdmx_json): the SDMX service with Accept
  'application/vnd.sdmx.genericdata+xml;version=2.1' or '…structurespecificdata+xml;version=2.1' (SDMX-ML 2.1),
  'application/vnd.sdmx.data+json; charset=utf-8; version=1.0' or '…version=2.0.0' (SDMX-JSON), or with
  format=structurespecificdata/genericdata; the API's SDMX facade with format=sdmx-ml (SDMX-ML 3.1) or
  format=sdmx-json (SDMX-JSON 2.1). The SDMX service names only the data structure (UNE_DEAP_SEX_AGE_RT), which is
  the indicator just as the dataflow DF_UNE_DEAP_SEX_AGE_RT.
The bulk table as .xlsx (`format=.xlsx`) and the Data Explorer's *Table in Excel* are read through providers.excel;
Stata/SPSS/R files are not read.

Every format becomes the same Dataset: dataset code 'ILO:<indicator>' (without the frequency, e.g.
'ILO:UNE_DEAP_SEX_AGE_RT'), dimensions ref_area, freq, sex and one per classification, named by the type its codes
start with (classif1 'AGE_YTHADULT_YGE15' -> age), as in the SDMX dataflows. ILOSTAT keeps one 'best' source per
country, so the source is no dimension (choosing one would drop the other countries). Countries are ISO 3166
alpha-3 codes (Kosovo KOS); the ILO's regions and income groups X01 (World) … XA1 are aggregates. Classifications
with countries (country of birth CBR_BRT_DEU, citizenship CCT_CTZ_…, destination CDS_DES_…, previous residence
CPR_PRV_…, residence CRS_RES_…) can be an indicator's breakdown.
"""
from __future__ import annotations

import csv
import io
import json
import re
from typing import Dict, List, Optional, Tuple

import pandas as pd

from providers import sdmx
from providers.base import Dataset, ProviderMessage, make_dataset

NAME: str = "ILOSTAT"
# the short names a source of this provider may have in quellen
SOURCE_NAMES: Tuple[str, ...] = ("ILOSTAT", "ILO", "IAO")
# ILO databases and datasets are published under CC BY 4.0 since 3 May 2023
# (https://www.ilo.org/rights-and-permissions); name as in lizenzen.name
LICENCE: str = "CC BY 4.0"
# the language of the labels in downloaded files (the bulk files and the Data Explorer default to English)
FILE_LANGUAGE: str = "en"
GEO_DIMENSIONS: Tuple[str, ...] = ("ref_area",)
# classifications whose codes end in a country: birth, citizenship, destination, previous residence, residence
BREAKDOWN_DIMENSIONS: Tuple[str, ...] = ("cbr", "cct", "cds", "cpr", "crs")
COUNTRY_CLASSIFICATIONS = re.compile(r"^(?:CBR_BRT|CCT_CTZ|CDS_DES|CPR_PRV|CRS_RES)_([A-Z]{3})$")

# totals of the classifications, the broad version first (ILOSTAT's code lists, metadata/dic?var=classif1|classif2)
TOTALS: Tuple[str, ...] = (
    "AGE_YTHADULT_YGE15", "AGE_AGGREGATE_YGE15", "AGE_10YRBANDS_YGE15", "AGE_5YRBANDS_YGE15",
    "CAR_CARE_TOTAL", "CAT_UNE_TOTAL", "CBR_BIR_TOTAL", "CBR_BRT_TOTAL", "CCT_CIT_TOTAL", "CCT_CTZ_TOTAL",
    "CDS_DES_TOTAL", "CHL_AGET6_TOTAL", "CHL_NUMLT6_TOTAL", "CLA_ECOCLA_TOTAL", "CPR_PRV_TOTAL", "CRS_RES_TOTAL",
    "DSB_STATUS_TOTAL", "DUR_AGGREGATE_TOTAL", "DUR_DETAILS_TOTAL", "EC2_ISIC4_TOTAL", "EC2_ISIC3_TOTAL",
    "ECO_SECTOR_TOTAL", "ECO_AGGREGATE_TOTAL", "ECO_ISIC4_TOTAL", "ECO_ISIC4_T", "ECO_ISIC3_TOTAL", "ECO_ISIC2_TOTAL",
    "EDU_AGGREGATE_TOTAL", "EDU_ISCED11_TOTAL", "EDU_ISCED97_TOTAL", "EST_AGGREGATE_TOTAL", "EST_DETAILS_TOTAL",
    "GAI_GRADIENT_TOTAL", "GEO_COV_NAT", "GOV_LVL_TOTAL", "HHT_AGGREGATE_TOTAL", "HHT_CHILDLT6_TOTAL",
    "HOW_BANDS_TOTAL", "IFL_NATURE_TOTAL", "IND_SECTOR_TOTAL", "INJ_INCAPACITY_TOTAL", "INS_SECTOR_TOTAL",
    "JBC_CONTRACT_TOTAL", "JBT_TIME_TOTAL", "LMS_STATUS_TOTAL", "MIG_STATUS_TOTAL", "MJH_AGGREGATE_TOTAL",
    "MTS_AGGREGATE_TOTAL", "MTS_DETAILS_TOTAL", "OC2_ISCO08_TOTAL", "OC2_ISCO88_TOTAL", "OCU_SKILL_TOTAL",
    "OCU_ISCO08_TOTAL", "OCU_ISCO88_TOTAL", "OCU_ISCO68_TOTAL", "SKN_NORM_TOTAL", "SKS_STAT_TOTAL",
    "SOC_CONTIG_TOTAL", "STE_AGGREGATE_TOTAL", "STE_ICSE93_TOTAL", "STE_ICSE18_TOTAL", "STE_ICSE18A_TOTAL",
    "STE_ICSE18ABROAD_TOTAL", "STE_ICSE18R_TOTAL", "STE_ICSE18RBROAD_TOTAL", "STU_EDU_TOTAL", "TRA_FORMS_TOTAL",
    "TRS_STAGE_TOTAL", "VOL_TYPE_TOTAL", "WBL_AGGREGATE_TOTAL", "WBL_DETAILS_TOTAL", "WBL_PMT_TOTAL",
)


def _preferred() -> Dict[str, Tuple[str, ...]]:
    result: Dict[str, Tuple[str, ...]] = {"freq": ("A",), "sex": ("SEX_T",)}
    for code in TOTALS:
        dimension = code.split("_", 1)[0].lower()
        result[dimension] = result.get(dimension, ()) + (code,)
    return result


# preselected codes: annual data and totals
PREFERRED_CODES: Dict[str, Tuple[str, ...]] = _preferred()

# titles of the dimensions where the file has none (the bulk files name the columns only)
TITLES: Dict[str, str] = {
    "ref_area": "Reference area", "freq": "Frequency", "indicator": "Indicator", "sex": "Sex", "age": "Age",
    "eco": "Economic activity", "ec2": "Economic activity (second job)", "ocu": "Occupation",
    "oc2": "Occupation (second job)", "edu": "Education", "geo": "Area type", "ste": "Status in employment",
    "dsb": "Disability status", "mts": "Marital status", "ins": "Institutional sector", "cbr": "Place of birth",
    "cct": "Citizenship", "cds": "Destination", "cpr": "Previous residence", "crs": "Residence", "how": "Hours",
}
FREQUENCIES: Dict[str, str] = {"A": "Annual", "Q": "Quarterly", "M": "Monthly"}

ISO3 = re.compile(r"^[A-Z]{3}$")
# the ILO's regions and income groups: X01 World, X06 Africa … XA1
AGGREGATE = re.compile(r"^X[0-9A-Z]{2}$")
# ILOSTAT codes that are no ISO codes
TO_ISO3: Dict[str, str] = {"KOS": "XKX"}

# obs_status (metadata/dic?var=obs_status); R 'real value' marks observed values among modelled estimates: no flag
FLAGS: Dict[str, Tuple[str, str]] = {
    "A": ("bereinigt", "adjusted"),
    "B": ("Bruch in der Zeitreihe", "break in series"),
    "I": ("imputiert", "imputation"),
    "M": ("modellgestützte Fortschreibung", "model-based extrapolation"),
    "U": ("unzuverlässig", "unreliable"),
}
DEFAULT_FOOTNOTES: Dict[str, str] = {"B": "b", "I": "s", "M": "s", "U": "u"}
NORMAL = "R"

BULK_COLUMNS = ("ref_area", "time", "obs_value")
CLASSIFICATION_COLUMNS = ("sex", "classif1", "classif2")
# periods of the bulk files: 2024, 2024Q1, 2024M01; of SDMX: 2024, 2024-Q1, 2024-01
QUARTER = re.compile(r"^\d{4}-?Q[1-4]$")
MONTH = re.compile(r"^\d{4}-?M?\d{2}$")
FREQ_SUFFIX = re.compile(r"_([AQM])$")


def country_code(code: str) -> Optional[str]:
    """The ISO alpha-3 code to look the country up by, also of a country classification (CBR_BRT_DEU -> DEU);
    None for the ILO's aggregates (X01 World …) and the totals or rests of classifications."""
    code = str(code).strip().upper()
    match = COUNTRY_CLASSIFICATIONS.match(code)
    if match:
        code = match.group(1)
    code = TO_ISO3.get(code, code)
    if code == "XKX":
        return code
    return code if ISO3.match(code) and not AGGREGATE.match(code) else None


def _header(content: bytes) -> Tuple[str, List[str]]:
    """The delimiter and the column names of a bulk file's first line."""
    line = content[:4000].decode("utf-8-sig", errors="replace").lstrip().split("\n", 1)[0].strip()
    delimiter = "\t" if "\t" in line else ";" if line.count(";") > line.count(",") else ","
    return delimiter, [c.strip().strip('"') for c in next(csv.reader([line], delimiter=delimiter))]


def detect(content: bytes, filename: str) -> bool:
    head = content[:4000].decode("utf-8-sig", errors="replace").lstrip()
    if sdmx.message_kind(content) in ("xml", "json"):
        return sdmx.owner(content).upper() == "ILO"
    if head.startswith("["):
        if _is_facade_json(head):
            return True
        return '"ref_area"' in head and '"obs_value"' in head
    if sdmx.is_sdmx_csv(content):
        return sdmx.agency_of(content).upper() == "ILO"
    _, columns = _header(content)
    return all(c in columns for c in BULK_COLUMNS) and ("indicator" in columns or "source" in columns)


def read(content: bytes, filename: str) -> Dataset:
    if sdmx.message_kind(content) in ("xml", "json"):
        return _from_parsed(sdmx.read_message(content))
    text = content.decode("utf-8-sig", errors="replace")
    stripped = text.lstrip()
    if stripped.startswith("[") and _is_facade_json(stripped[:4000]):
        return _read_facade_json(json.loads(stripped))
    if stripped.startswith("[") or stripped.startswith("{"):
        return _read_json(json.loads(stripped))
    if sdmx.is_sdmx_csv(content):
        return _read_sdmx(text)
    delimiter, _ = _header(content)
    frame = pd.read_csv(io.StringIO(text), sep=delimiter, dtype=str, keep_default_na=False)
    frame.columns = [c.strip() for c in frame.columns]
    names = {",": "CSV", ";": "CSV (;)", "\t": "TSV"}
    return _read_table(frame, names[delimiter], decimal_comma=delimiter == ";")


def _frequency(period: str) -> str:
    return "Q" if QUARTER.match(period) else "M" if MONTH.match(period) else "A"


def _read_json(data) -> Dataset:
    if isinstance(data, dict):
        raise ProviderMessage(str(data.get("error") or data)[:300])
    frame = pd.DataFrame([{k: "" if v is None else str(v) for k, v in row.items()} for row in data], dtype=str)
    return _read_table(frame.fillna(""), "JSON", decimal_comma=False)


def _read_table(frame: pd.DataFrame, file_format: str, decimal_comma: bool) -> Dataset:
    """The bulk table (codes, optionally with .label columns) as a Dataset."""
    missing = [c for c in BULK_COLUMNS if c not in frame]
    if missing:
        raise ValueError(f"missing columns: {', '.join(missing)}")
    frame = frame[frame["ref_area"].str.strip() != ""]

    def labels(column: str) -> Dict[str, str]:
        if f"{column}.label" not in frame:
            return {}
        return {c: (l or c) for c, l in zip(frame[column].str.strip(), frame[f"{column}.label"].str.strip())}

    long = pd.DataFrame(index=frame.index)
    dimensions: Dict[str, str] = {}
    codes: Dict[str, Dict[str, str]] = {}
    long["ref_area"] = frame["ref_area"].str.strip()
    dimensions["ref_area"], codes["ref_area"] = TITLES["ref_area"], labels("ref_area")
    periods = frame["time"].str.strip()
    long["freq"] = periods.map(_frequency)
    dimensions["freq"], codes["freq"] = TITLES["freq"], dict(FREQUENCIES)
    indicators = sorted(set(frame["indicator"].str.strip())) if "indicator" in frame else []
    if len(indicators) > 1:
        # a file with several indicators (download by country): the indicator is chosen like a dimension
        long["indicator"] = frame["indicator"].str.strip()
        dimensions["indicator"], codes["indicator"] = TITLES["indicator"], labels("indicator")
    for column in CLASSIFICATION_COLUMNS:
        if column not in frame:
            continue
        values = frame[column].str.strip()
        filled = values[values != ""]
        if filled.empty:
            continue
        dimension = "sex" if column == "sex" else filled.iloc[0].split("_", 1)[0].lower() or column
        long[dimension] = values.where(values != "", "_Z")
        dimensions[dimension] = TITLES.get(dimension, dimension.upper())
        codes[dimension] = {**labels(column), "_Z": "not applicable"}
    long["period"] = periods
    cell = frame["obs_value"].str.strip()
    if decimal_comma:
        cell = cell.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    long["value"] = pd.to_numeric(cell, errors="coerce")
    flags = frame["obs_status"].str.strip().str.upper() if "obs_status" in frame else pd.Series("", index=frame.index)
    long["flag"] = flags.where(flags != NORMAL, "")
    long = long.drop_duplicates(list(dimensions) + ["period"]).reset_index(drop=True)
    title = ""
    if len(indicators) == 1:
        title = labels("indicator").get(indicators[0], "")
    code = f"ILO:{indicators[0]}" if len(indicators) == 1 else "ILO:"
    return _dataset(file_format, code, title, "", dimensions, long, codes)


def _is_facade_json(head: str) -> bool:
    """The SDMX facade's format=json: [{"STRUCTURE": "dataflow", "STRUCTURE_ID": "ILO:DF_…(1.0)", …}, …]."""
    return bool(re.match(r'\[\s*\{\s*"STRUCTURE"\s*:', head)) and '"STRUCTURE_ID":"ILO:' in head.replace(" ", "")


def _read_facade_json(records: List[dict]) -> Dataset:
    """The facade's JSON records are its SDMX-CSV 2.0 rows: written back as CSV and read as such."""
    columns = list(dict.fromkeys(k for record in records for k in record))
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(columns)
    for record in records:
        writer.writerow(["" if record.get(c) is None else str(record.get(c)) for c in columns])
    parsed = sdmx.read(out.getvalue())
    parsed.file_format = "JSON (SDMX-CSV 2.0)"
    return _from_parsed(parsed)


def _read_sdmx(text: str) -> Dataset:
    return _from_parsed(sdmx.read(text))


def _from_parsed(parsed: sdmx.Parsed) -> Dataset:
    """SDMX-CSV, SDMX-ML or SDMX-JSON: SOURCE and a single MEASURE are no dimensions, the code is 'ILO:<indicator>'."""
    long = parsed.long
    dimensions = {d: t for d, t in parsed.dimensions.items() if d != "source"}
    # MEASURE is the indicator without its classifications; one per dataflow
    if "measure" in dimensions and long["measure"].nunique() <= 1:
        del dimensions["measure"]
    for dimension, title in dimensions.items():
        if not title or title.upper().endswith("_LABEL") or title.lower() == dimension:
            dimensions[dimension] = TITLES.get(dimension, dimension.upper())
    flow = re.sub(r"^DF_", "", parsed.flow)
    frequencies = set(long["freq"]) if "freq" in long else set()
    suffix = FREQ_SUFFIX.search(flow)
    if suffix and frequencies == {suffix.group(1)}:
        # the API's SDMX facade names a dataflow per frequency: DF_UNE_DEAP_SEX_AGE_RT_A
        flow = flow[: suffix.start()]
    flags = long["flag"].str.strip().str.upper()
    long["flag"] = flags.where(flags != NORMAL, "")
    long = long.drop_duplicates(list(dimensions) + ["period"]).reset_index(drop=True)
    long["period"] = long["period"].str.replace(r"^(\d{4})-(Q\d)$", r"\1\2", regex=True)
    codes = {d: parsed.codes.get(d, {}) for d in dimensions}
    return _dataset(parsed.file_format, f"ILO:{flow}", parsed.title, parsed.updated, dimensions, long, codes)


def _dataset(file_format: str, code: str, title: str, updated: str, dimensions: Dict[str, str], long: pd.DataFrame,
             codes: Dict[str, Dict[str, str]]) -> Dataset:
    long = long[list(dimensions) + ["period", "value", "flag"]].copy()
    return make_dataset("ilo", GEO_DIMENSIONS, file_format, code, title, updated, dimensions, long, codes)
