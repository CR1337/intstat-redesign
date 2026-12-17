"""SDMX-ML data messages (XML), as Eurostat, the OECD, the IMF and the ILO deliver them. No Shiny.

Forms read (the provider modules recognise them through `sdmx.message_kind` and `sdmx.identify`):
- SDMX-ML 2.1 GenericData: <Series> with <SeriesKey> (the dimensions) and <Attributes>, <Obs> with <ObsDimension>,
  <ObsValue> and <Attributes>; with dimensionAtObservation=AllDimensions <Obs> with an <ObsKey> instead.
- SDMX-ML 2.1 and 3.0 StructureSpecificData (and the CompactData of SDMX-ML 2.0, alike): <Series DIM="code" …>
  and <Obs TIME_PERIOD="…" OBS_VALUE="…" OBS_FLAG="…"/>, or only <Obs …> with all dimensions (AllDimensions). In
  SDMX-ML 3.0 some attributes are child elements (<Metadata>/<Comp>), which carry no dimensions and are skipped.
- Error messages: SDMX's <Error><ErrorMessage><Text> and Eurostat's SOAP <Fault><faultstring> raise ProviderMessage.

A structure-specific message doesn't say which of a series' XML attributes are dimensions and which are attributes
(the data structure says it, which isn't in the file). The writers put the dimensions first, in key order (Eurostat
in reverse), then the attributes; so the dimensions are taken up to the first known attribute, the first one missing
in some series, or the first free text. If the observations aren't unique by these dimensions and the period, the
next columns are taken in as well. GenericData says it explicitly.

`read` gives the same `sdmx.Parsed` as the SDMX-CSV reader: dimension ids in lower case, codes without labels (data
messages carry none), the period as written, the value, and the flag of the first attribute of `flags` the message
has (CONF_STATUS 'C' adds 'c', as in SDMX-CSV). XML is read with `xml.etree.ElementTree.iterparse`, element by
element, so big files need no DOM.
"""
from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Sequence, Set

import pandas as pd

from providers import sdmx
from providers.base import ProviderMessage

TIME = "TIME_PERIOD"
VALUE = "OBS_VALUE"
# attributes of the SDMX cross-domain concepts and the providers' own frequent ones, never dimensions there; only
# needed to find where the dimensions of a series end (see the module text)
KNOWN_ATTRIBUTES: Set[str] = {
    "OBS_STATUS", "OBS_FLAG", "OBS_CONF", "CONF_STATUS", "OBS_COM", "OBS_PRE_BREAK", "PRE_BREAK_VALUE", "COMMENT",
    "COMMENT_OBS", "COMMENT_TS", "COMMENT_DSET", "DECIMALS", "UNIT_MULT", "TIME_FORMAT", "TITLE", "TITLE_COMPL",
    "COMPILING_ORG", "DATA_COMP", "DISS_ORG", "EMBARGO_TIME", "EMBARGO_DATE", "REF_PERIOD_DETAIL", "TIME_PER_COLLECT",
    "BASE_PER", "BASE_YEAR", "REF_YEAR_PRICE", "LAST_UPDATE",
    # IMF
    "SCALE", "IFS_FLAG", "DECIMALS_DISPLAYED", "METHODOLOGY", "METHODOLOGY_NOTES", "ACCESS_SHARING_LEVEL",
    "ACCESS_SHARING_NOTES", "SECURITY_CLASSIFICATION", "DERIVATION_TYPE", "PRECISION", "STATUS", "SERIES_NAME",
    "KEY_INDICATOR", "TOPIC", "KEYWORDS", "FULL_DESCRIPTION", "PUBLISHER", "DEPARTMENT", "LANGUAGE", "LICENSE",
    "SUGGESTED_CITATION", "UPDATE_DATE", "PUBLICATION_DATE", "CONTACT_POINT", "SOURCE_URL", "AUTHOR",
    # ILO
    "NOTE_SOURCE", "NOTE_INDICATOR", "NOTE_CLASSIF", "UNIT_MEASURE_TYPE", "UPPER_BOUND", "LOWER_BOUND",
}
# XML attributes of the elements that are no components (xsi:type, the action of a series …)
SKIPPED = {"type", "action", "structureRef", "dataScope", "validFromDate", "validToDate", "publicationYear",
           "publicationPeriod", "reportingBeginDate", "reportingEndDate"}
ERROR_TEXT_LIMIT = 500


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _components(element: ET.Element) -> Dict[str, str]:
    """The XML attributes of a <Series> or <Obs> that are components, by local name."""
    return {_local(k): v for k, v in element.attrib.items() if not k.startswith("{") and _local(k) not in SKIPPED}


def _version(namespace: str) -> str:
    match = re.search(r"/v(\d)_(\d)/", namespace)
    return f"{match.group(1)}.{match.group(2)}" if match else ""


class _Message:
    """What iterparse collects: one record per observation, the dimension ids where the message names them."""

    def __init__(self) -> None:
        self.root = ""
        self.version = ""
        self.at_observation = TIME
        self.records: List[Dict[str, str]] = []
        self.series_keys: List[Dict[str, str]] = []  # the components of every <Series> (structure-specific)
        self.dimensions: List[str] = []  # explicit dimensions (GenericData), in message order
        self.attributes: List[str] = []  # explicit attributes (GenericData)
        self.error = ""


def _error_text(root: ET.Element) -> str:
    """The texts of an <Error> (its <Text> elements) or a SOAP <Fault> (its <faultstring>)."""
    parts = [e for e in root.iter() if _local(e.tag) in ("Text", "faultstring")] or [root]
    texts = [t.strip() for part in parts for t in part.itertext() if t and t.strip()]
    return " ".join(texts)[:ERROR_TEXT_LIMIT]


def _parse(content: bytes) -> _Message:
    message = _Message()
    stack: List[str] = []
    series: Dict[str, str] = {}
    generic_series: Dict[str, str] = {}
    events = ET.iterparse(io.BytesIO(content), events=("start", "end"))
    root: Optional[ET.Element] = None
    for event, element in events:
        name = _local(element.tag)
        if event == "start":
            if root is None:
                root = element
                message.root = name
                message.version = _version(element.tag)
                if name not in sdmx.XML_ROOTS:
                    raise ValueError(f"no SDMX-ML data message: <{name}>")
            stack.append(name)
            if name == "Series" and message.root != "GenericData":
                series = _components(element)
                message.series_keys.append(series)
            elif name == "Series":
                generic_series = {}
            continue
        stack.pop()
        parent = stack[-1] if stack else ""
        if message.root in ("Error", "Fault"):
            continue
        if name == "Structure" and parent == "Header":
            message.at_observation = element.get("dimensionAtObservation") or message.at_observation
        elif message.root == "GenericData":
            _generic_end(message, name, parent, element, generic_series)
        elif name == "Obs":
            record = dict(series) if "Series" in stack else {}
            record.update(_components(element))
            message.records.append(record)
            element.clear()
        elif name == "Series":
            series = {}
            element.clear()
    if root is not None and message.root in ("Error", "Fault"):
        message.error = _error_text(root)
    return message


def _generic_end(message: _Message, name: str, parent: str, element: ET.Element, series: Dict[str, str]) -> None:
    """GenericData: <Value id= value=> in a SeriesKey/ObsKey are dimensions, in Attributes attributes."""
    if name == "SeriesKey" or name == "ObsKey":
        for value in element:
            dimension = value.get("id", "")
            series[dimension] = value.get("value", "")
            if dimension not in message.dimensions and dimension != TIME:
                message.dimensions.append(dimension)
    elif name == "Attributes" and parent == "Series":
        # series attributes: not needed (flags are attributes of the observation)
        pass
    elif name == "Obs":
        record = dict(series)
        for child in element:
            child_name = _local(child.tag)
            if child_name == "ObsDimension":
                dimension = child.get("id") or message.at_observation
                if dimension in ("AllDimensions", ""):
                    dimension = TIME
                record[dimension] = child.get("value", "")
                if dimension != TIME and dimension not in message.dimensions:
                    message.dimensions.append(dimension)
            elif child_name == "ObsValue":
                record[VALUE] = child.get("value", "")
            elif child_name == "Attributes":
                for value in child:
                    attribute = value.get("id", "")
                    record[attribute] = value.get("value", "")
                    if attribute not in message.attributes:
                        message.attributes.append(attribute)
            elif child_name == "ObsKey":
                for value in child:
                    record[value.get("id", "")] = value.get("value", "")
        message.records.append(record)
        if "ObsKey" in [_local(c.tag) for c in element]:
            # AllDimensions: the series dict belongs to this observation only
            series.clear()
        element.clear()
    elif name == "Series":
        series.clear()
        element.clear()


def _ordered(rows: Sequence[Dict[str, str]]) -> List[str]:
    return list(dict.fromkeys(k for row in rows for k in row))


def _is_attribute(column: str, rows: Sequence[Dict[str, str]]) -> bool:
    """Known as an attribute, missing in some rows (dimensions are mandatory) or free text (codes have no spaces)."""
    if column.upper() in KNOWN_ATTRIBUTES:
        return True
    values = [row.get(column) for row in rows]
    return any(v is None for v in values) or any(re.search(r"\s", v) for v in values if v)


def infer_dimensions(message: _Message) -> List[str]:
    """The dimensions of a structure-specific message (see the module text), in message order, without the period."""
    if message.series_keys:
        candidates = [c for c in _ordered(message.series_keys) if c != TIME]
        rows: Sequence[Dict[str, str]] = message.series_keys
        if message.at_observation not in (TIME, "AllDimensions"):
            # one other dimension at the observation level, e.g. REF_AREA (the period is then a series component)
            candidates.append(message.at_observation)
    else:
        rows = message.records
        ordered = _ordered(rows)
        positions = [ordered.index(c) for c in (TIME, VALUE) if c in ordered]
        # AllDimensions: the writers put the dimensions before TIME_PERIOD and OBS_VALUE, the attributes after them
        candidates = [c for c in ordered[: min(positions)] if c != TIME] if positions and min(positions) > 0 else \
            [c for c in ordered if c not in (TIME, VALUE)]
        candidates += [c for c in ordered if c not in candidates and c not in (TIME, VALUE)]
    cut = next((i for i, c in enumerate(candidates) if _is_attribute(c, rows)), len(candidates))
    dimensions = candidates[:cut]
    rest = candidates[cut:]
    if message.series_keys:
        rest += [c for c in _ordered(message.records) if c not in candidates and c not in (TIME, VALUE)]
    frame = pd.DataFrame(message.records, dtype=str)
    while rest and len(frame) and frame.duplicated([c for c in dimensions + [TIME] if c in frame]).any():
        # not unique: an attribute taken for one was a dimension after all
        dimensions.append(rest.pop(0))
    return dimensions


def read(content: bytes, flags: Sequence[str] = sdmx.FLAG_COLUMNS) -> sdmx.Parsed:
    """An SDMX-ML data message as `sdmx.Parsed` (see the module text). Error messages raise ProviderMessage."""
    try:
        message = _parse(content)
    except ET.ParseError as error:
        raise ValueError(f"SDMX-ML not readable: {error}") from error
    if message.error or message.root in ("Error", "Fault"):
        raise ProviderMessage(message.error or message.root)
    if message.root == "GenericData":
        dimensions = message.dimensions
        file_format = f"SDMX-ML {message.version or '2.1'} (Generic)"
    else:
        dimensions = infer_dimensions(message)
        kind = "Compact" if message.root == "CompactData" else "StructureSpecific"
        # SDMX-ML 3 has only the structure-specific form
        version = message.version or "2.1"
        file_format = f"SDMX-ML {version}" + ("" if version.startswith("3") else f" ({kind})")
    frame = pd.DataFrame(message.records, dtype=str)
    columns = _ordered(message.records)
    long = pd.DataFrame(index=frame.index)
    for dimension in dimensions:
        long[dimension.lower()] = frame[dimension].fillna("") if dimension in frame else ""
    long["period"] = frame[TIME].fillna("") if TIME in frame else ""
    long["value"] = sdmx.numbers(frame[VALUE]) if VALUE in frame else float("nan")
    flag = next((f for f in flags if f in columns), None)
    long["flag"] = frame[flag].fillna("").str.strip() if flag else ""
    if "CONF_STATUS" in frame:
        confidential = frame["CONF_STATUS"].fillna("").isin(["C", "c"])
        long.loc[confidential, "flag"] = long.loc[confidential, "flag"] + "c"
    identity = sdmx.identify(content)
    return sdmx.Parsed(
        file_format=file_format, agency=identity.agency, flow=identity.flow, title="", updated="",
        dimensions={d.lower(): d.lower() for d in dimensions}, codes={}, long=long, flow_kind=identity.flow_kind,
    )
