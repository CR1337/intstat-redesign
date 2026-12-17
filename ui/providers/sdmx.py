"""SDMX-CSV 1.0 and 2.0, the CSV of the SDMX standard that Eurostat and the OECD both deliver. No Shiny.

- 1.0: columns DATAFLOW, (LAST UPDATE,) the dimensions, TIME_PERIOD, OBS_VALUE, then attributes such as OBS_FLAG.
- 2.0: starts with STRUCTURE, STRUCTURE_ID (agency:flow(version)), with labels=name also STRUCTURE_NAME and a label
  column after every code column; with labels=both 'code: label' in header and cells.

The observation flag is OBS_FLAG (Eurostat: letters like 'ep') or OBS_STATUS (OECD: one SDMX code such as 'E').
`read` gives the parts a provider module turns into its Dataset. The XML and JSON forms of SDMX give the same parts
(`providers.sdmx_ml`, `providers.sdmx_json`); `message_kind` tells the three apart, `identify` finds the agency and
dataflow of an XML or JSON message without reading it whole.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from typing import Dict, Optional, Sequence, Tuple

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
    # what `flow` names: the dataflow, or only the data structure (some XML and JSON messages name no dataflow)
    flow_kind: str = "dataflow"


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


# XML and JSON messages: which kind, and whose

XML_ROOTS = ("GenericData", "StructureSpecificData", "CompactData", "GenericTimeSeriesData",
             "StructureSpecificTimeSeriesData", "Error", "Fault")
_XML_ROOT = re.compile(r"<(?:[\w.-]+:)?(\w+)[\s>/]")
_DATAFLOW_URN = re.compile(r"Dataflow=([\w.@-]+):([\w.@-]+)\(")
_STRUCTURE_URN = re.compile(r"DataStructure=([\w.@-]+):([\w.@-]+)\(")
_USAGE_REF = re.compile(r"<(?:[\w-]+:)?StructureUsage>\s*<(?:[\w-]+:)?Ref\b([^>]*)>")
_STRUCTURE_REF = re.compile(r"<(?:[\w-]+:)?Structure>\s*<(?:[\w-]+:)?Ref\b([^>]*)>")
_KEY_FAMILY = re.compile(r"<(?:[\w-]+:)?KeyFamilyRef>\s*([^<\s]+)\s*<")
_KEY_FAMILY_AGENCY = re.compile(r"<(?:[\w-]+:)?KeyFamilyAgency>\s*([^<\s]+)\s*<")
_XML_SENDER = re.compile(r"<(?:[\w-]+:)?Sender\s[^>]*?\bid=\"([^\"]+)\"")
_JSON_SENDER = re.compile(r'"sender"\s*:\s*\{\s*"id"\s*:\s*"([^"]+)"')
_ATTRIBUTE = re.compile(r'(\w+)="([^"]*)"')
HEAD = 200_000


def _head(content: bytes, size: int = 4000) -> str:
    return content[:size].decode("utf-8-sig", errors="replace").lstrip()


def message_kind(content: bytes) -> Optional[str]:
    """'csv' for SDMX-CSV, 'xml' for an SDMX-ML message (also an error message), 'json' for SDMX-JSON, else None."""
    head = _head(content)
    if head.startswith("<"):
        # skip the declaration and comments: <?xml …?><!--NSI Web Service …--><message:GenericData …>
        body = re.sub(r"^(\s*<\?.*?\?>|\s*<!--.*?-->)*", "", head, flags=re.S).lstrip()
        match = _XML_ROOT.match(body)
        return "xml" if match and match.group(1) in XML_ROOTS else None
    if head.startswith("{"):
        if re.search(r'"dataSets"\s*:', _head(content, HEAD)):
            return "json"
        # an SDMX-JSON error message: {"meta": {…sdmx-json…}, "errors": [{"code": …, "title": …}]}
        return "json" if re.search(r'"errors"\s*:\s*\[\s*\{', head) and "sdmx" in head.lower() else None
    return "csv" if is_sdmx_csv(content) else None


@dataclass
class Identity:
    """Who sent an XML or JSON message and which data it holds, as far as its header says."""
    sender: str = ""
    agency: str = ""
    flow: str = ""
    flow_kind: str = "dataflow"  # or 'datastructure' when the message names only its data structure

    @property
    def owner(self) -> str:
        """The agency, else the sender: what decides the provider."""
        return self.agency or self.sender


def identify(content: bytes) -> Identity:
    """Sender, agency and dataflow of an SDMX-ML or SDMX-JSON message, read from its first part.

    The dataflow comes from a dataflow URN (namespace, StructureUsage, links) or a StructureUsage reference; failing
    that the data structure is taken (Structure reference, data structure URN, the KeyFamilyRef of SDMX-ML 2.0 headers).
    """
    text = _head(content, HEAD)
    sender = _XML_SENDER.search(text) or _JSON_SENDER.search(text)
    identity = Identity(sender=sender.group(1) if sender else "")
    usage = _USAGE_REF.search(text)
    if usage:
        attributes = dict(_ATTRIBUTE.findall(usage.group(1)))
        if attributes.get("id"):
            identity.agency, identity.flow = attributes.get("agencyID", ""), attributes["id"]
            return identity
    match = _DATAFLOW_URN.search(text)
    if match:
        identity.agency, identity.flow = match.group(1), match.group(2)
        return identity
    identity.flow_kind = "datastructure"
    reference = _STRUCTURE_REF.search(text)
    if reference:
        attributes = dict(_ATTRIBUTE.findall(reference.group(1)))
        if attributes.get("id"):
            identity.agency, identity.flow = attributes.get("agencyID", ""), attributes["id"]
            return identity
    match = _STRUCTURE_URN.search(text)
    if match:
        identity.agency, identity.flow = match.group(1), match.group(2)
        return identity
    family = _KEY_FAMILY.search(text)
    if family:
        agency = _KEY_FAMILY_AGENCY.search(text)
        identity.agency, identity.flow = (agency.group(1) if agency else ""), family.group(1)
    return identity


def owner(content: bytes) -> str:
    """The agency of an SDMX message in any form (CSV: of its first row; XML and JSON: of its header, else the sender);
    '' if it doesn't say."""
    kind = message_kind(content)
    if kind == "csv":
        return agency_of(content)
    if kind in ("xml", "json"):
        return identify(content).owner
    return ""


def read_message(content: bytes, flags: Sequence[str] = FLAG_COLUMNS) -> Parsed:
    """An SDMX-ML or SDMX-JSON message as the parts `read` gives for SDMX-CSV.

    flags: the attributes that carry the observation flag, the first one the message has is taken.
    """
    from providers import sdmx_json, sdmx_ml
    kind = message_kind(content)
    if kind == "xml":
        return sdmx_ml.read(content, flags)
    if kind == "json":
        return sdmx_json.read(content, flags)
    raise ValueError("no SDMX-ML or SDMX-JSON message")
