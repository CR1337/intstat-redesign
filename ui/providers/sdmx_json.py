"""SDMX-JSON data messages, as the OECD, the IMF and the ILO deliver them. No Shiny.

Versions read:
- 1.0 (and the older draft the IMF portal's *SDMX 2.1 → SDMX-JSON* still writes): {"data": {"dataSets": […],
  "structure": {…}}}, the draft without "data". One structure.
- 2.0 (also 2.1 of the ILOSTAT API's SDMX facade): {"data": {"dataSets": […], "structures": […]}}; a data set
  points to its structure; observations start with one value per measure (OBS_VALUE).

The structure lists the dimensions and attributes per level (data set, series, observation) with their values
(codes with names, or bare values such as periods); series are keyed 'position:position:…' over the series
dimensions, observations by the positions of the observation dimensions (TIME_PERIOD, or all with
dimensionAtObservation=AllDimensions). Attribute values are positions in the attribute's values, or the value itself
where the attribute has no list (2.0).

`read` gives the same `sdmx.Parsed` as the SDMX-CSV reader, with the names of the message as labels. An error message
({"errors": [{"code", "title"/"detail"}]}) raises ProviderMessage.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

from providers import sdmx
from providers.base import ProviderMessage

TIME = "TIME_PERIOD"
LEVELS = ("dataSet", "dataset", "series", "observation")


def _name(item: Dict[str, Any]) -> str:
    """The name of a component or value: 'name', else the first of 'names'."""
    name = item.get("name")
    if isinstance(name, str) and name:
        return name
    names = item.get("names") or {}
    if isinstance(names, dict) and names:
        return str(names.get("en") or next(iter(names.values())))
    return ""


def _code(value: Dict[str, Any]) -> str:
    """A value's code: 'id', else its bare 'value' (periods and free values in 2.0)."""
    code = value.get("id")
    if code is None:
        code = value.get("value", "")
    return str(code)


def _components(structure: Dict[str, Any], kind: str) -> Dict[str, List[Dict[str, Any]]]:
    """The dimensions or attributes per level ('dataSet', 'series', 'observation')."""
    levels = structure.get(kind) or {}
    result = {"dataSet": [], "series": [], "observation": []}
    for level in LEVELS:
        target = "dataSet" if level in ("dataSet", "dataset") else level
        result[target] = result[target] + list(levels.get(level) or [])
    return result


def _attribute_value(attribute: Dict[str, Any], item: Any) -> str:
    """An attribute's value in a series or observation: a position in its values, or the value itself."""
    if item is None:
        return ""
    values = attribute.get("values") or []
    if isinstance(item, int) and not isinstance(item, bool) and 0 <= item < len(values) and values[item] is not None:
        return _code(values[item])
    if isinstance(item, (list, dict)):
        return ""
    return str(item)


def _errors(data: Dict[str, Any]) -> str:
    texts = []
    for error in data.get("errors") or []:
        if isinstance(error, dict):
            text = error.get("detail") or error.get("title") or error.get("message") or ""
            if isinstance(text, dict):
                text = next(iter(text.values()), "")
            texts.append(f"{error.get('code', '')} {text}".strip())
    return "; ".join(t for t in texts if t)


def _merged(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    """A JSON object whose repeated keys are merged: the OECD's service writes a series once per chunk of its
    observations ("0:0:0": {…"observations": {"0": …}}, later "0:0:0" again with other observations)."""
    result: Dict[str, Any] = {}
    for key, value in pairs:
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            _merge(result[key], value)
        else:
            result[key] = value
    return result


def _merge(target: Dict[str, Any], other: Dict[str, Any]) -> None:
    for key, value in other.items():
        if key in target and isinstance(target[key], dict) and isinstance(value, dict):
            _merge(target[key], value)
        else:
            target[key] = value


def read(content: bytes, flags: Sequence[str] = sdmx.FLAG_COLUMNS) -> sdmx.Parsed:
    """An SDMX-JSON data message as `sdmx.Parsed` (see the module text)."""
    data = json.loads(content.decode("utf-8-sig", errors="replace"), object_pairs_hook=_merged)
    root = data.get("data") if isinstance(data.get("data"), dict) else data
    data_sets = root.get("dataSets") or []
    if not data_sets:
        raise ProviderMessage(_errors(data) or "SDMX-JSON message without data")
    structures = root.get("structures")
    schema = re.search(r"(\d)\.(\d)(?:\.\d+)?/sdmx-json", str((data.get("meta") or {}).get("schema") or data.get("$schema") or ""))
    version = f"{schema.group(1)}.{schema.group(2)}" if schema else "2.0" if structures is not None else "1.0"
    data_set = data_sets[0]
    structure = structures[data_set.get("structure", 0) or 0] if structures else root.get("structure") or {}
    dimensions = _components(structure, "dimensions")
    attributes = _components(structure, "attributes")
    measures = len((structure.get("measures") or {}).get("observation") or []) or 1
    series_dimensions = dimensions["series"]
    observation_dimensions = dimensions["observation"]
    # all dimensions in key order (keyPosition where given), without the period
    every = dimensions["dataSet"] + series_dimensions + observation_dimensions
    ordered = sorted(every, key=lambda d: (d.get("keyPosition") is None, d.get("keyPosition") or 0))
    ids = [d["id"] for d in ordered if d["id"] != TIME]
    fixed = {d["id"]: _code((d.get("values") or [{}])[0]) for d in dimensions["dataSet"]}
    observation_attributes = attributes["observation"]
    attribute_ids = [a["id"] for a in observation_attributes]
    flag = next((f for f in flags if f in attribute_ids), None)
    flag_at = attribute_ids.index(flag) if flag else None
    conf_at = attribute_ids.index("CONF_STATUS") if "CONF_STATUS" in attribute_ids else None

    rows: List[Tuple] = []

    def add(keys: Dict[str, str], observation: List[Any]) -> None:
        value = observation[0] if observation else None
        own = observation[measures:] if observation else []

        def attribute(position: Optional[int]) -> str:
            if position is None or position >= len(own):
                return ""
            return _attribute_value(observation_attributes[position], own[position])

        flag_text = attribute(flag_at).strip()
        if conf_at is not None and attribute(conf_at) in ("C", "c"):
            flag_text += "c"
        rows.append((*[keys.get(i, "") for i in ids], keys.get(TIME, ""), value, flag_text))

    def positions(key: str, components: List[Dict[str, Any]]) -> Dict[str, str]:
        parts = key.split(":") if key != "" else []
        result = {}
        for part, component in zip(parts, components):
            values = component.get("values") or []
            index = int(part)
            result[component["id"]] = _code(values[index]) if index < len(values) else part
        return result

    if "series" in data_set:
        for key, series in (data_set.get("series") or {}).items():
            keys = {**fixed, **positions(key, series_dimensions)}
            for observation_key, observation in (series.get("observations") or {}).items():
                add({**keys, **positions(observation_key, observation_dimensions)}, observation)
    for observation_key, observation in (data_set.get("observations") or {}).items():
        add({**fixed, **positions(observation_key, observation_dimensions)}, observation)

    long = pd.DataFrame(rows, columns=[i.lower() for i in ids] + ["period", "value", "flag"], dtype=object)
    long["value"] = pd.to_numeric(long["value"], errors="coerce")
    long["flag"] = long["flag"].fillna("").astype(str)
    codes = {
        d["id"].lower(): {_code(v): (_name(v) or _code(v)) for v in d.get("values") or [] if v is not None}
        for d in every if d["id"] != TIME
    }
    titles = {d["id"].lower(): (_name(d) or d["id"].lower()) for d in ordered if d["id"] != TIME}
    identity = sdmx.identify(content)
    return sdmx.Parsed(
        file_format=f"SDMX-JSON {version}", agency=identity.agency, flow=identity.flow, title=_name(structure),
        updated="", dimensions=titles, codes=codes, long=long, flow_kind=identity.flow_kind,
    )
