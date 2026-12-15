"""SDMX-CSV 1.0 and 2.0, the CSV of the SDMX standard that Eurostat and the OECD both deliver. No Shiny.

- 1.0: columns DATAFLOW, (LAST UPDATE,) the dimensions, TIME_PERIOD, OBS_VALUE, then attributes such as OBS_FLAG.
- 2.0: starts with STRUCTURE, STRUCTURE_ID (agency:flow(version)), with labels=name also STRUCTURE_NAME and a label
  column after every code column; with labels=both 'code: label' in header and cells.

The observation flag is OBS_FLAG (Eurostat: letters like 'ep') or OBS_STATUS (OECD: one SDMX code such as 'E').
`read` gives the parts a provider module turns into its Dataset.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import pandas as pd

STRUCTURE_COLUMNS = ("DATAFLOW", "LAST UPDATE", "STRUCTURE", "STRUCTURE_ID", "STRUCTURE_NAME", "ACTION")
FIRST_COLUMNS = ("DATAFLOW", "STRUCTURE")
TIME_COLUMN = "TIME_PERIOD"
FLAG_COLUMNS = ("OBS_FLAG", "OBS_STATUS")
MISSING = ":"


@dataclass
class Parsed:
    file_format: str
    agency: str            # e.g. ESTAT, OECD.ELS.SAE; empty if the file doesn't say
    flow: str              # the dataflow id as written, e.g. DEMO_PJAN, DSD_POPULATION@DF_POP_HIST
    title: str
    updated: str
    dimensions: Dict[str, str]           # id (lower case) -> title
    codes: Dict[str, Dict[str, str]]     # id -> code -> label
    long: pd.DataFrame                   # dimension columns, period, value, flag


def first_line(content: bytes) -> str:
    return content[:4000].decode("utf-8-sig", errors="replace").lstrip().split("\n", 1)[0]


def is_sdmx_csv(content: bytes) -> bool:
    line = first_line(content)
    first = line.split(",", 1)[0].strip().strip('"').upper()
    return first in FIRST_COLUMNS and TIME_COLUMN in line.upper()


def agency_of(content: bytes) -> str:
    """The agency of the first data row ('ESTAT' of 'ESTAT:DEMO_PJAN(1.0)' or 'ESTAT:DEMO_PJAN'), '' if none."""
    text = content[:20000].decode("utf-8-sig", errors="replace").lstrip()
    rows = list(csv.reader(io.StringIO(text)))
    if len(rows) < 2 or len(rows[1]) < 2:
        return ""
    header = [h.split(": ", 1)[0].strip().upper() for h in rows[0]]
    column = "STRUCTURE_ID" if "STRUCTURE_ID" in header else "DATAFLOW"
    if column not in header:
        return ""
    value = split_label(rows[1][header.index(column)])[0]
    return value.split(":", 1)[0] if ":" in value else ""


def split_label(text: str) -> Tuple[str, str]:
    """'A: Annual' -> ('A', 'Annual'); a code may not contain ': ', a label may."""
    code, separator, label = str(text).partition(": ")
    return (code.strip(), label.strip()) if separator else (code.strip(), "")


def numbers(text: pd.Series) -> pd.Series:
    """':' and empty cells are missing."""
    return pd.to_numeric(text.where(text.fillna("").str.strip() != MISSING), errors="coerce")


def read(text: str) -> Parsed:
    rows = list(csv.reader(io.StringIO(text)))
    header = [split_label(h) for h in rows[0]]
    ids = [h[0].upper() if h[0].upper() in STRUCTURE_COLUMNS or h[0].upper().startswith(("OBS_", "TIME_", "CONF_")) else h[0]
           for h in header]
    body = pd.DataFrame([r + [""] * (len(header) - len(r)) for r in rows[1:] if any(r)], columns=range(len(header)), dtype=str)
    with_names = "STRUCTURE_NAME" in ids  # labels=name: a label column after every code column
    version = "2.0" if "STRUCTURE" in ids else "1.0"
    time_at = ids.index(TIME_COLUMN)
    first_dimension = max(i for i, c in enumerate(ids[:time_at]) if c.upper() in STRUCTURE_COLUMNS) + 1

    def column(position: int) -> pd.Series:
        return body[position].fillna("")

    dimensions: Dict[str, str] = {}
    codes: Dict[str, Dict[str, str]] = {}
    long = pd.DataFrame(index=body.index)
    position = first_dimension
    while position < time_at:
        dimension, title = header[position][0].lower(), header[position][1]
        if with_names:
            title = rows[0][position + 1]
        split = column(position).map(split_label)
        long[dimension] = split.map(lambda s: s[0])
        labels = column(position + 1) if with_names else split.map(lambda s: s[1])
        codes[dimension] = {c: (l or c) for c, l in zip(long[dimension], labels)}
        dimensions[dimension] = title or dimension
        position += 2 if with_names else 1
    long["period"] = column(time_at).map(lambda v: split_label(v)[0])
    long["value"] = numbers(column(ids.index("OBS_VALUE")))
    flag_column: Optional[str] = next((c for c in FLAG_COLUMNS if c in ids), None)
    long["flag"] = column(ids.index(flag_column)).map(lambda v: split_label(v)[0]) if flag_column else ""
    if "CONF_STATUS" in ids:
        # confidential values come without a value; their status is a flag of its own
        confidential = column(ids.index("CONF_STATUS")).map(lambda v: split_label(v)[0]).isin(["C", "c"])
        long.loc[confidential, "flag"] = long.loc[confidential, "flag"] + "c"

    structure = split_label(column(ids.index("DATAFLOW" if version == "1.0" else "STRUCTURE_ID")).iloc[0])[0] if len(body) else ""
    agency = structure.split(":", 1)[0] if ":" in structure else ""
    flow = re.sub(r"^.*:|\(.*\)$", "", structure)
    title = column(ids.index("STRUCTURE_NAME")).iloc[0] if with_names and len(body) else ""
    updated = column(ids.index("LAST UPDATE")).iloc[0] if "LAST UPDATE" in ids and len(body) else ""
    return Parsed(f"SDMX-CSV {version}", agency, flow, title, updated, dimensions, codes, long)
