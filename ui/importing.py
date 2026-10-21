"""Reading and interpreting import files (CSV/XLSX, long or wide layout). No database, no Shiny."""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

from formatting import parse_number

YEAR_PATTERN = re.compile(r"^\s*(19|20|21)\d{2}\s*$")
MISSING_MARKERS = {"", "..", "...", "-", "–", "na", "n/a", "nan", ":", "x"}
COUNTRY_COLUMN_HINTS = ("country", "land", "staat", "geo", "iso", "code", "name")
VALUE_COLUMN_HINTS = ("value", "wert", "obs_value", "obs")
YEAR_COLUMN_HINTS = ("year", "jahr", "time", "time_period", "zeit")


def read_file(content: bytes, filename: str) -> pd.DataFrame:
    """All cells as text. Leading title lines (as in World Bank downloads) are skipped."""
    if filename.lower().endswith((".xlsx", ".xlsm", ".xls")):
        raw = pd.read_excel(io.BytesIO(content), header=None, dtype=str)
    else:
        text = content.decode("utf-8-sig", errors="replace")
        try:
            dialect = csv.Sniffer().sniff(text[:5000], delimiters=";,\t")
            separator = dialect.delimiter
        except csv.Error:
            separator = ";" if text.count(";") > text.count(",") else ","
        rows = list(csv.reader(io.StringIO(text), delimiter=separator))
        width = max((len(r) for r in rows), default=0)
        raw = pd.DataFrame([r + [""] * (width - len(r)) for r in rows], dtype=str)
    raw = raw.fillna("")
    header_row = _header_row(raw)
    frame = raw.iloc[header_row + 1:].reset_index(drop=True)
    names = [str(c).strip() or f"Spalte {i + 1}" for i, c in enumerate(raw.iloc[header_row])]
    frame.columns = _unique(names)
    # drop columns and rows that are completely empty
    frame = frame.loc[:, (frame != "").any(axis=0)]
    return frame[(frame != "").any(axis=1)].reset_index(drop=True)


def _header_row(raw: pd.DataFrame) -> int:
    """The first row that is filled across most of the table."""
    filled = (raw != "").sum(axis=1)
    target = filled.max() * 0.6
    for index, count in filled.items():
        if count >= target:
            return int(index)
    return 0


def _unique(names: List[str]) -> List[str]:
    seen: Dict[str, int] = {}
    result = []
    for name in names:
        if name in seen:
            seen[name] += 1
            result.append(f"{name} ({seen[name]})")
        else:
            seen[name] = 0
            result.append(name)
    return result


def year_columns(frame: pd.DataFrame) -> List[str]:
    return [c for c in frame.columns if YEAR_PATTERN.match(str(c))]


def detect_layout(frame: pd.DataFrame) -> str:
    """'wide' if there is one column per year (World Bank, Eurostat), else 'long'."""
    return "wide" if len(year_columns(frame)) >= 2 else "long"


def _best_column(frame: pd.DataFrame, hints: Sequence[str], exclude: Sequence[str] = ()) -> Optional[str]:
    candidates = [c for c in frame.columns if c not in exclude]
    for hint in hints:
        for column in candidates:
            if hint in str(column).lower():
                return column
    return candidates[0] if candidates else None


def guess_columns(frame: pd.DataFrame, layout: str) -> Dict[str, Optional[str]]:
    years = year_columns(frame)
    country = _best_column(frame, COUNTRY_COLUMN_HINTS, exclude=years)
    if layout == "wide":
        return {"country": country, "year": None, "value": None}
    year = _best_column(frame, YEAR_COLUMN_HINTS, exclude=[country])
    value = _best_column(frame, VALUE_COLUMN_HINTS, exclude=[country, year])
    return {"country": country, "year": year, "value": value}


def to_long(
    frame: pd.DataFrame, layout: str, country: str, year: Optional[str] = None, value: Optional[str] = None
) -> pd.DataFrame:
    """Columns: row (1-based line in the file body), country_raw, year_raw, value_raw."""
    if layout == "wide":
        years = year_columns(frame)
        long = frame[[country] + years].melt(id_vars=[country], var_name="year_raw", value_name="value_raw")
        long["row"] = list(range(1, len(frame) + 1)) * len(years)
        long = long.rename(columns={country: "country_raw"})
    else:
        long = pd.DataFrame(
            {
                "row": range(1, len(frame) + 1),
                "country_raw": frame[country].values,
                "year_raw": frame[year].values,
                "value_raw": frame[value].values,
            }
        )
    return long[["row", "country_raw", "year_raw", "value_raw"]].reset_index(drop=True)


UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})


def normalise(text: str) -> str:
    """'Österreich', 'Oesterreich' and 'OESTERREICH' all become 'oesterreich'."""
    text = str(text).casefold().translate(UMLAUTS)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", text)


def country_lookup(countries: pd.DataFrame) -> Dict[str, int]:
    """Normalised ISO codes and names (both languages) -> laender_id."""
    lookup: Dict[str, int] = {}
    for row in countries.to_dict("records"):
        for key in ("iso3", "iso2", "name_de", "name_en"):
            if row.get(key):
                lookup.setdefault(normalise(row[key]), int(row["laender_id"]))
    return lookup


def match_country(raw: str, lookup: Dict[str, int], manual: Optional[Dict[str, int]] = None) -> Optional[int]:
    if manual and raw in manual:
        return manual[raw]
    return lookup.get(normalise(raw))


def decimal_language(values: Sequence[str]) -> str:
    """'de' if the numbers use a decimal comma, 'en' for a decimal point."""
    sample = [str(v) for v in values if str(v).strip() and str(v).strip().lower() not in MISSING_MARKERS][:500]
    commas = sum(1 for v in sample if re.search(r",\d{1,2}$|,\d{4,}$", v.strip()))
    points = sum(1 for v in sample if re.search(r"\.\d{1,2}$|\.\d{4,}$", v.strip()))
    return "de" if commas > points else "en"


def parse_value(raw: str, lang: str) -> Tuple[Optional[float], bool]:
    """(value, is_missing). Raises ValueError for text that is neither a number nor a missing marker."""
    if str(raw).strip().lower() in MISSING_MARKERS:
        return None, True
    return parse_number(raw, lang), False


def parse_year(raw: str) -> Optional[int]:
    match = re.search(r"(19|20|21)\d{2}", str(raw))
    return int(match.group(0)) if match else None
