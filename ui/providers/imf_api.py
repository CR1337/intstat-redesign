"""Fetching data directly from the IMF's SDMX API (https://api.imf.org/external/sdmx). No database, no Shiny.

The API is public: no subscription key and no special headers (the key-based gateway portal.api.imf.org is optional).

- the catalogue (`2.1/dataflow`): every dataflow with its agency and English name. Vintages (frozen copies such as
  CPI_2026_APR_VINTAGE, about half of all dataflows) are left out; they can still be fetched by their code. Its
  topics come from the category scheme IMF:DATASETS_BY_DOMAIN (`2.1/categoryscheme/IMF/DATASETS_BY_DOMAIN/latest?
  references=categorisation`, e.g. Economy and prices, External sector). The successors of International Financial
  Statistics (IFS), which the IMF retired as one dataset in 2025, are also filed under the topic IFS_TOPIC,
- the structure of one dataflow (`2.1/dataflow/<agency>/<flow>/latest?references=all&detail=referencepartial`): its
  dimensions in key order. IMF dimensions take their code list from their concept (CoreRepresentation), so the
  shared api.parse_structure doesn't fit. The codes really used, the number of series and the years come from
  `2.1/availableconstraint/<agency>,<flow>,/all`,
- the data (`3.0/data/dataflow/<agency>/<flow>/+/<key>?attributes=STATUS&c[TIME_PERIOD]=ge:<year>-01-01`, Accept
  SDMX-CSV 2.0 with labels=name): the same as the portal's SDMX-CSV download, read by providers.imf. The key lists
  the chosen codes per dimension in order ('DEU+FRA.CPI.*.A'), '*' for all.

A dataflow is named 'IMF:<agency>/<flow>', e.g. IMF:IMF.STA/CPI. Errors: an unknown dataflow gives 204 on the
structure, a bad data request 403 without a body. The address can be changed with INTSTAT_IMF_API.
"""
from __future__ import annotations

import os
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import quote, urlencode

import pandas as pd

from providers import api, imf
from providers.api import LARGE_SELECTION, ApiError, NoData, Structure, TooLarge, search  # noqa: F401 (part of the interface)
from providers.base import Dataset

KEY: str = "imf"
NAME: str = imf.NAME
NAMES = getattr(imf, "NAMES", {})
DEFAULT_URL: str = "https://api.imf.org/external/sdmx"
LANGUAGES: Tuple[str, ...] = ("en",)
CATALOGUE_HAS_SIZES: bool = False
CATEGORY_SCHEME: str = "DATASETS_BY_DOMAIN"
DATA_ACCEPT: str = "application/vnd.sdmx.data+csv;version=2.0.0;labels=name"
VINTAGE = re.compile(r"_\d{4}_[A-Z]+_VINTAGE$")
# dataflows whose structure carries the attribute IFS_FLAG, i.e. that took over the series of IFS (checked 2026-12)
IFS_TOPIC: api.Topic = ("International Financial Statistics (IFS)", "")
IFS_SUCCESSORS: Tuple[str, ...] = (
    "ANEA", "BOP", "BOP_AGG", "CPI", "EER", "ER", "FA", "IIP", "IL", "ITG", "LS", "MFS_CBS", "MFS_DC", "MFS_FC",
    "MFS_FMP", "MFS_IR", "MFS_MA", "MFS_NSRF", "MFS_ODC", "MFS_OFC", "PI", "PPI", "QGDP_WCA", "QGFS", "QNEA",
)
# values per year by frequency, for the estimate
PER_YEAR: Dict[str, int] = {"A": 1, "S": 2, "Q": 4, "M": 12, "W": 52, "D": 365, "B": 260}
STRUCTURE_MAX_AGE_S: int = 3600
_structures: Dict[Tuple[str, str], Tuple[float, "ImfStructure"]] = {}


@dataclass
class ImfStructure(Structure):
    """A Structure plus what the availability constraint tells and the dataflow's attributes."""
    series: Optional[int] = None
    start: str = ""
    end: str = ""
    attributes: List[str] = field(default_factory=list)


def owns(reference_code: str) -> bool:
    """Whether a dataset code from a source identifier is one of the IMF's ('IMF:IMF.STA/CPI'; any case)."""
    return reference_code.strip().lower().startswith(imf.PREFIX.lower())


def base_url() -> str:
    return os.environ.get("INTSTAT_IMF_API", DEFAULT_URL).rstrip("/")


def _split(code: str) -> Tuple[str, str]:
    """'IMF:IMF.STA/CPI' (or lower case, as source identifiers are kept) -> 'IMF.STA', 'CPI'; refuses anything else."""
    text = code.strip()
    if not owns(text):
        raise ApiError(f"„{code}“")
    agency, _, flow = text[len(imf.PREFIX):].partition("/")
    agency, flow = agency.upper(), flow.upper()
    if not re.fullmatch(r"[A-Z0-9_.]+", agency) or not re.fullmatch(r"[A-Z0-9_@.-]+", flow):
        raise ApiError(f"„{code}“")
    return agency, flow


def _check(response) -> None:
    if response.status_code == 200:
        return
    if response.status_code == 204:
        raise ApiError("HTTP 204: not found")
    text = response.text.strip()
    match = re.search(r'"message"\s*:\s*"([^"]*)"', text)
    message = match.group(1) if match else api.plain_error(response) if text else f"HTTP {response.status_code}"
    if response.status_code == 413 or "too large" in message.lower():
        raise TooLarge(message)
    raise ApiError(f"HTTP {response.status_code}: {message}" if not message.startswith("HTTP") else message)


def _parse(content: bytes) -> ET.Element:
    try:
        return ET.fromstring(content)
    except ET.ParseError as e:
        raise api.FormatChanged(str(e)) from e


# the catalogue

def parse_topics(content: bytes, lang: str) -> Dict[str, List[api.Topic]]:
    """'IMF:agency/flow' -> (domain, subdomain) from the category scheme and its categorisations."""
    root = _parse(content)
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
        topic = (names.get(parts[0], parts[0]), names.get(".".join(parts[:2]), parts[1]) if len(parts) > 1 else "")
        found = topics.setdefault(imf.dataset_code(source.get("agencyID", ""), source.get("id", "")), [])
        if topic not in found:
            found.append(topic)
    return topics


def parse_catalogue(content: bytes, lang: str, topics: Optional[Dict[str, List[api.Topic]]] = None) -> pd.DataFrame:
    root = _parse(content)
    records = []
    for flow in root.iter(f"{{{api.NS['s']}}}Dataflow"):
        flow_id = flow.get("id", "")
        if VINTAGE.search(flow_id):
            continue
        code = imf.dataset_code(flow.get("agencyID", ""), flow_id)
        records.append({
            "code": code, "title": re.sub(r"\s+", " ", api._name(flow, lang)).strip(), "kind": "dataset",
            "updated": "", "start": "", "end": "", "values": None,
            "topics": [IFS_TOPIC] if flow.get("agencyID") == "IMF.STA" and flow_id in IFS_SUCCESSORS else [],
        })
    records.sort(key=lambda r: r["code"])
    return api.catalogue_table(records, topics)


def catalogue(lang: str) -> pd.DataFrame:
    lang = api.language(lang, LANGUAGES)

    def load() -> pd.DataFrame:
        response = api.get(f"{base_url()}/2.1/dataflow")
        _check(response)
        topics: Dict[str, List[api.Topic]] = {}
        try:
            # the topics are a help, not a must: without them the catalogue is just not grouped
            grouping = api.get(f"{base_url()}/2.1/categoryscheme/IMF/{CATEGORY_SCHEME}/latest?references=categorisation")
            if grouping.status_code == 200:
                topics = parse_topics(grouping.content, lang)
        except ApiError:
            pass
        return api.checked_catalogue(parse_catalogue(response.content, lang, topics))

    return api.cached_catalogue(KEY, lang, load)


# the structure of a dataflow

def _ref(element: Optional[ET.Element]) -> Optional[Tuple[str, str]]:
    return (element.get("agencyID", ""), element.get("id", "")) if element is not None else None


def parse_structure(content: bytes, code: str, lang: str) -> ImfStructure:
    """An SDMX-ML 2.1 structure message: dataflow, data structure, concept schemes and code lists."""
    root = _parse(content)
    agency, flow_id = _split(code)
    s = api.NS["s"]
    codelists: Dict[Tuple[str, str], Dict[str, str]] = {}
    for cl in root.iter(f"{{{s}}}Codelist"):
        codelists[(cl.get("agencyID", ""), cl.get("id", ""))] = {
            c.get("id"): api._name(c, lang) or c.get("id") for c in cl.findall("s:Code", api.NS)}
    # concepts by (scheme, id): COUNTRY of CS_IL has another code list than COUNTRY of CS_MASTER_DATA
    concepts: Dict[Tuple[str, str], Tuple[str, Optional[Tuple[str, str]]]] = {}
    for scheme in root.iter(f"{{{s}}}ConceptScheme"):
        for concept in scheme.findall("s:Concept", api.NS):
            entry = (api._name(concept, lang), _ref(concept.find("s:CoreRepresentation/s:Enumeration/Ref", api.NS)))
            concepts[(scheme.get("id", ""), concept.get("id", ""))] = entry
            concepts.setdefault(("", concept.get("id", "")), entry)

    def codes_of(ref: Optional[Tuple[str, str]]) -> Dict[str, str]:
        if ref is None:
            return {}
        return dict(codelists.get(ref) or next((v for k, v in codelists.items() if k[1] == ref[1]), {}))

    flow = next((f for f in root.iter(f"{{{s}}}Dataflow") if f.get("id") == flow_id), None)
    dsd_ref = _ref(flow.find("s:Structure/Ref", api.NS)) if flow is not None else None
    dsds = list(root.iter(f"{{{s}}}DataStructure"))
    dsd = next((d for d in dsds if dsd_ref and (d.get("agencyID"), d.get("id")) == dsd_ref), dsds[0] if dsds else None)
    dimensions: Dict[str, str] = {}
    codes: Dict[str, Dict[str, str]] = {}
    attributes: List[str] = []
    if dsd is not None:
        found = dsd.findall(".//s:DimensionList/s:Dimension", api.NS)
        for dimension in sorted(found, key=lambda d: int(d.get("position") or 0)):
            concept = dimension.find("s:ConceptIdentity/Ref", api.NS)
            key = (concept.get("maintainableParentID", ""), concept.get("id", "")) if concept is not None else ("", "")
            title, core = concepts.get(key) or concepts.get(("", key[1]), ("", None))
            local = _ref(dimension.find("s:LocalRepresentation/s:Enumeration/Ref", api.NS))
            dimension_id = dimension.get("id", "").lower()
            dimensions[dimension_id] = title or dimension_id
            codes[dimension_id] = codes_of(local or core)
        attributes = [a.get("id", "") for a in dsd.findall(".//s:AttributeList/s:Attribute", api.NS)]
    title = re.sub(r"\s+", " ", api._name(flow, lang)).strip() if flow is not None else ""
    geo = next((d for d in imf.GEO_DIMENSIONS if d in dimensions), None)
    return ImfStructure(code=imf.dataset_code(agency, flow_id), title=title, dimensions=dimensions, codes=codes,
                        geo=geo, preferred=imf.PREFERRED_CODES, attributes=attributes)


def apply_constraint(struct: ImfStructure, content: bytes) -> ImfStructure:
    """Only the codes the dataflow really uses, its number of series and its first and last period."""
    root = _parse(content)
    c = api.NS["c"]
    for region in root.iter(f"{{{api.NS['s']}}}CubeRegion"):
        if region.get("include", "true") != "true":
            continue
        for key_value in region.findall("c:KeyValue", api.NS):
            dimension = key_value.get("id", "").lower()
            if dimension not in struct.codes:
                continue
            used = [v.text or "" for v in key_value.findall("c:Value", api.NS)]
            known = struct.codes[dimension]
            ordered = [code for code in known if code in set(used)] + [code for code in used if code not in known]
            struct.codes[dimension] = {code: known.get(code, code) for code in ordered}
    for annotation in root.iter(f"{{{c}}}Annotation"):
        text = (annotation.findtext("c:AnnotationTitle", "", api.NS) or "").strip()
        if annotation.get("id") == "series_count" and text.isdigit():
            struct.series = int(text)
        elif annotation.get("id") == "time_period_start":
            struct.start = text
        elif annotation.get("id") == "time_period_end":
            struct.end = text
    return struct


def structure(code: str, lang: str) -> ImfStructure:
    lang = api.language(lang, LANGUAGES)
    agency, flow = _split(code)
    cached = _structures.get((f"{agency}/{flow}", lang))
    if cached and time.time() - cached[0] < STRUCTURE_MAX_AGE_S:
        return cached[1]
    response = api.get(f"{base_url()}/2.1/dataflow/{quote(agency)}/{quote(flow)}/latest?references=all&detail=referencepartial")
    _check(response)
    struct = parse_structure(response.content, imf.dataset_code(agency, flow), lang)
    if not struct.dimensions:
        raise api.FormatChanged("no dimensions")
    try:
        # the constraint narrows the code lists down; without it all codes of the lists are offered
        available = api.get(f"{base_url()}/2.1/availableconstraint/{quote(agency)},{quote(flow)},/all")
        if available.status_code == 200:
            apply_constraint(struct, available.content)
    except (ApiError, ET.ParseError):
        pass
    _structures[(f"{agency}/{flow}", lang)] = (time.time(), struct)
    return struct


# the data

def data_url(struct: ImfStructure, choices: Dict[str, Sequence[str]], since: Optional[int]) -> str:
    agency, flow = _split(struct.code)
    key = ".".join("+".join(choices.get(d) or []) or "*" for d in struct.dimensions)
    # only the flag: the other attributes repeat long texts in every row; an attribute the dataflow lacks gives 403
    flag = next((a for a in ("STATUS", "OBS_STATUS") if a in struct.attributes), None)
    params: List[Tuple[str, str]] = [("attributes", flag or "none")]
    if since:
        params.append(("c[TIME_PERIOD]", f"ge:{int(since)}-01-01"))
    return f"{base_url()}/3.0/data/dataflow/{quote(agency)}/{quote(flow)}/+/{quote(key, safe='.+*')}?{urlencode(params)}"


def estimate(struct: Structure, choices: Dict[str, Sequence[str]], start: str, end: str, since: Optional[int]) -> Optional[int]:
    """Series × years × values per year, from the availability constraint (years and the number of series)."""
    first, last = api.year(start or getattr(struct, "start", "")), api.year(end or getattr(struct, "end", ""))
    if first is None or last is None:
        return None
    if since:
        first = max(first, int(since))
    series = api.series_count(struct, choices)
    if getattr(struct, "series", None):
        series = min(series, struct.series)
    frequency = next((d for d in ("frequency", "freq") if d in struct.dimensions), None)
    chosen = (choices.get(frequency) or list(struct.codes.get(frequency, {}))) if frequency else []
    per_year = max([PER_YEAR.get(f, 1) for f in chosen] or [1])
    return series * per_year * max(0, last - first + 1)


def fetch(code: str, choices: Dict[str, Sequence[str]], since: Optional[int], lang: str) -> Dataset:
    """The selection as a Dataset, exactly as if the portal's SDMX-CSV had been uploaded."""
    import providers

    lang = api.language(lang, LANGUAGES)
    struct = structure(code, lang)
    url = data_url(struct, choices, since)
    response = api.get(url, headers={"Accept": DATA_ACCEPT, "Accept-Language": lang})
    _check(response)
    dataset = api.read_answer(lambda: providers.read_as(KEY, response.content, f"{struct.code}.csv"),
                              expected=list(choices), known=list(struct.dimensions))
    if dataset.observations.empty:
        # no values: the IMF answers with a single row of dataset attributes
        raise NoData(struct.code)
    dataset.origin = url
    dataset.language = lang
    dataset.filters = {d: list(c) for d, c in choices.items() if c}
    if not dataset.title:
        dataset.title = struct.title
    return dataset
