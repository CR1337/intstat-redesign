"""Fetching data directly from the OECD's SDMX API (https://sdmx.oecd.org/public/rest). No database, no Shiny.

- the catalogue (`dataflow/all`): every dataflow with its agency and name (English, mostly also French); it gives
  neither years nor sizes. Its topics come from the OECD's category scheme OECDCS1 (`categoryscheme/OECD/OECDCS1/
  latest?references=categorisation`, 16 topics such as Economy or Health with subtopics); a dataflow may be filed
  under several,
- the structure of one dataflow (`dataflow/<agency>/<flow>/latest?references=all&detail=referencepartial`): its
  dimensions in key order and the codes it really uses,
- the data (`data/<agency>,<flow>,/<key>?format=csvfilewithlabels`): SDMX-CSV 2.0 with labels, the same as the Data
  Explorer's CSV download. The key lists the chosen codes per dimension in order ('DEU+FRA..PS'); an empty place
  means all codes. Without a version the newest is delivered.

A dataflow is named 'agency,flow', e.g. 'OECD.ELS.SAE,DSD_POPULATION@DF_POP_HIST'. The OECD streams even very large
answers, so downloads stop at api.MAX_DOWNLOAD_BYTES (TooLarge). The address can be changed with INTSTAT_OECD_API.
"""
from __future__ import annotations

import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import quote, urlencode

import pandas as pd

from providers import api, oecd
from providers.api import LARGE_SELECTION, ApiError, NoData, Structure, TooLarge, search  # noqa: F401 (part of the interface)
from providers.base import Dataset

KEY: str = "oecd"
NAME: str = oecd.NAME
NAMES = getattr(oecd, "NAMES", {})
DEFAULT_URL: str = "https://sdmx.oecd.org/public/rest"
LANGUAGES: Tuple[str, ...] = ("en", "fr")
CATALOGUE_HAS_SIZES: bool = False
# structures are asked for again when fetching (for the order of the key), so they are kept a while
STRUCTURE_MAX_AGE_S: int = 3600
_structures: Dict[Tuple[str, str], Tuple[float, Structure]] = {}


def owns(reference_code: str) -> bool:
    """Whether a dataset code from a source identifier is one of the OECD's ('agency,flow')."""
    return "," in reference_code


def base_url() -> str:
    return os.environ.get("INTSTAT_OECD_API", DEFAULT_URL).rstrip("/")


def _split(code: str) -> Tuple[str, str]:
    """'OECD.ELS.SAE,DSD_POPULATION@DF_POP_HIST' -> agency and flow; refuses anything else."""
    agency, _, flow = code.strip().partition(",")
    flow = flow.split(",", 1)[0]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", agency) or not re.fullmatch(r"[A-Za-z0-9_@.-]+", flow):
        raise ApiError(f"„{code}“")
    return agency, flow


def _check(response, missing_is_empty: bool = False) -> None:
    text = api.plain_error(response) if response.status_code != 200 else ""
    if response.status_code == 200:
        return
    if response.status_code == 404 and "NoRecordsFound" in text and missing_is_empty:
        raise NoData(text)
    if response.status_code == 413 or "too large" in text.lower():
        raise TooLarge(text)
    if response.status_code == 429:
        raise ApiError(f"HTTP 429: {text}")
    raise ApiError(text)


# the catalogue

CATEGORY_SCHEME: str = "OECDCS1"


def parse_topics(content: bytes, lang: str) -> Dict[str, List[api.Topic]]:
    """'agency,flow' -> (topic, subtopic) from the category scheme and its categorisations."""
    root = ET.fromstring(content)
    names: Dict[str, str] = {}
    for scheme in root.iter(f"{{{api.NS['s']}}}CategoryScheme"):
        if scheme.get("id") != CATEGORY_SCHEME:
            continue

        def walk(element: ET.Element, prefix: str) -> None:
            for category in element.findall("s:Category", api.NS):
                path = f"{prefix}.{category.get('id')}" if prefix else category.get("id", "")
                names[path] = api._name(category, lang)
                walk(category, path)
        walk(scheme, "")
    topics: Dict[str, List[api.Topic]] = {}
    for link in root.iter(f"{{{api.NS['s']}}}Categorisation"):
        source, target = link.find("s:Source/Ref", api.NS), link.find("s:Target/Ref", api.NS)
        if source is None or target is None or target.get("maintainableParentID") != CATEGORY_SCHEME:
            continue
        parts = target.get("id", "").split(".")
        topic = (names.get(parts[0], parts[0]), names.get(".".join(parts[:2]), "") if len(parts) > 1 else "")
        found = topics.setdefault(oecd.dataset_code(source.get("agencyID", ""), source.get("id", "")), [])
        if topic not in found:
            found.append(topic)
    return topics


def parse_catalogue(content: bytes, lang: str, topics: Optional[Dict[str, List[api.Topic]]] = None) -> pd.DataFrame:
    root = ET.fromstring(content)
    records = []
    for flow in root.iter(f"{{{api.NS['s']}}}Dataflow"):
        records.append({
            "code": oecd.dataset_code(flow.get("agencyID", ""), flow.get("id", "")),
            "title": api._name(flow, lang), "kind": "dataset", "updated": "", "start": "", "end": "", "values": None,
        })
    records.sort(key=lambda r: r["code"])
    return api.catalogue_table(records, topics)


def catalogue(lang: str) -> pd.DataFrame:
    lang = api.language(lang, LANGUAGES)

    def load() -> pd.DataFrame:
        response = api.get(f"{base_url()}/dataflow/all")
        _check(response)
        topics: Dict[str, List[api.Topic]] = {}
        try:
            # the topics are a help, not a must: without them the catalogue is just not grouped
            grouping = api.get(f"{base_url()}/categoryscheme/OECD/{CATEGORY_SCHEME}/latest?references=categorisation")
            if grouping.status_code == 200:
                topics = parse_topics(grouping.content, lang)
        except (ApiError, ET.ParseError):
            pass
        try:
            return api.checked_catalogue(parse_catalogue(response.content, lang, topics))
        except ET.ParseError as e:
            raise api.FormatChanged(str(e)) from e

    return api.cached_catalogue(KEY, lang, load)


# the structure of a dataflow

def structure(code: str, lang: str) -> Structure:
    lang = api.language(lang, LANGUAGES)
    agency, flow = _split(code)
    cached = _structures.get((code, lang))
    if cached and time.time() - cached[0] < STRUCTURE_MAX_AGE_S:
        return cached[1]
    response = api.get(f"{base_url()}/dataflow/{quote(agency)}/{quote(flow)}/latest?references=all&detail=referencepartial")
    _check(response)
    try:
        struct = api.parse_structure(response.content, oecd.dataset_code(agency, flow), lang, oecd.GEO_DIMENSIONS,
                                     oecd.PREFERRED_CODES)
    except ET.ParseError as e:
        raise api.FormatChanged(str(e)) from e
    if not struct.dimensions:
        raise api.FormatChanged("no dimensions")
    _structures[(code, lang)] = (time.time(), struct)
    return struct


# the data

def data_url(struct: Structure, choices: Dict[str, Sequence[str]], since: Optional[int]) -> str:
    agency, flow = _split(struct.code)
    parts = ["+".join(choices.get(d) or []) for d in struct.dimensions]
    key = ".".join(parts) if any(parts) else "all"
    params: List[Tuple[str, str]] = [("dimensionAtObservation", "AllDimensions"), ("format", "csvfilewithlabels")]
    if since:
        params.append(("startPeriod", str(int(since))))
    return f"{base_url()}/data/{quote(agency)},{quote(flow)},/{quote(key, safe='.+')}?{urlencode(params)}"


def estimate(struct: Structure, choices: Dict[str, Sequence[str]], start: str, end: str, since: Optional[int]) -> Optional[int]:
    """The catalogue has no years: with a first year up to this year, else None."""
    if since:
        return api.estimate(struct, choices, str(since), str(date.today().year), since)
    return None


def fetch(code: str, choices: Dict[str, Sequence[str]], since: Optional[int], lang: str) -> Dataset:
    """The selection as a Dataset, exactly as if the Data Explorer's CSV had been uploaded."""
    import providers

    lang = api.language(lang, LANGUAGES)
    struct = structure(code, lang)
    url = data_url(struct, choices, since)
    response = api.get(url, headers={"Accept-Language": lang})
    _check(response, missing_is_empty=True)
    dataset = api.read_answer(lambda: providers.read_as(KEY, response.content, f"{struct.code}.csv"),
                              expected=list(choices), known=list(struct.dimensions))
    dataset.origin = url
    dataset.language = lang
    dataset.filters = {d: list(c) for d, c in choices.items() if c}
    if not dataset.title:
        dataset.title = struct.title
    return dataset
