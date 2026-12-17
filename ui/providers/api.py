"""What the data provider APIs have in common: errors, downloads, the catalogue cache, search and SDMX structures.

An API module (eurostat_api, oecd_api, worldbank_api) offers:
- `KEY` (the provider in providers.PROVIDERS), `NAME`, `LANGUAGES` (labels it delivers; the first is the fallback),
- `catalogue(lang) -> DataFrame` with columns code, title, kind, updated, start, end, values (None where unknown)
  and the provider's grouping: `topics` (all (category, subcategory) pairs an entry is filed under, subcategory ''
  if there is none), `category` and `subcategory` (the first of them; '' for an entry without any),
- `structure(code, lang) -> Structure`: the dimensions and codes to choose from before fetching,
- `estimate(struct, choices, start, end, since) -> Optional[int]`: an upper bound of the values,
- `fetch(code, choices, since, lang) -> Dataset`: the data, read by the provider module like a downloaded file,
- `owns(reference_code) -> bool`: whether a dataset code in a source identifier has this provider's form,
- `base_url()`, from an environment variable, so tests can use a local stand-in.

Answers that can't be read any more (the provider changed its API) raise FormatChanged, never anything else.

`API_PROVIDERS` lists them in the order the import page offers them.
"""
from __future__ import annotations

import contextlib
import contextvars
import math
import os
import re
import tempfile
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import pandas as pd
import requests

TIMEOUT_S: int = 120
CATALOGUE_MAX_AGE_S: int = 24 * 3600
SEARCH_LIMIT: int = 100
# above this, providers often answer slowly or not at all; the page warns before fetching
LARGE_SELECTION: int = 200_000
# a download that grows beyond this is stopped: the OECD streams even a gigabyte without complaint
MAX_DOWNLOAD_BYTES: int = 200 * 1024 * 1024
# bulk files over MAX_DOWNLOAD_BYTES (FAOSTAT's trade matrices, 400 MB) are written to a temporary file instead of
# memory, up to this size
MAX_DISK_BYTES: int = 2 * 1024 * 1024 * 1024
USER_AGENT: str = "intstat2-import"

NS = {
    "m": "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message",
    "s": "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure",
    "c": "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/common",
}
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
CATALOGUE_COLUMNS = ["code", "title", "kind", "updated", "start", "end", "values", "category", "subcategory", "topics"]
Topic = Tuple[str, str]  # category, subcategory


class ApiError(Exception):
    """The provider could not be reached or refused the request; the message is the provider's own."""


class TooLarge(ApiError):
    """The selection is too large for a direct answer."""


class NoData(ApiError):
    """The provider has no values for this selection."""


class FormatChanged(ApiError):
    """The answer can't be read: the provider has probably changed its API (format, structure, codes)."""


def read_answer(read: Callable[[], object], expected: Sequence[str] = (), known: Sequence[str] = ()):
    """A fetched Dataset, read by `read`; everything that goes wrong while reading becomes FormatChanged.

    expected: dimensions the request named (chosen codes); known: all dimensions of the structure, if known. Data
    that lack an expected dimension or bring one the structure doesn't know get the note 'structure_changed'.
    """
    try:
        dataset = read()
    except ApiError:
        raise
    except Exception as e:
        raise FormatChanged(f"{type(e).__name__}: {e}"[:300]) from e
    if dataset is None:
        raise FormatChanged("unknown format")
    if dataset.geo is None and not dataset.observations.empty:
        raise FormatChanged("no country dimension")
    have = set(dataset.dimensions)
    if set(expected) - have or (known and have - set(known) - {"indicator"}):
        dataset.notes.append("structure_changed")
    return dataset


def checked_catalogue(table: pd.DataFrame) -> pd.DataFrame:
    """An answer without a single entry is no catalogue: the provider has changed its format."""
    if table.empty:
        raise FormatChanged("empty catalogue")
    return table


def get(url: str, headers: Optional[Dict[str, str]] = None, max_bytes: int = MAX_DOWNLOAD_BYTES) -> requests.Response:
    """GET with a time limit and a size limit (TooLarge); connection problems become ApiError."""
    try:
        response = requests.get(url, timeout=TIMEOUT_S, headers={"User-Agent": USER_AGENT, **(headers or {})}, stream=True)
        chunks, size = [], 0
        for chunk in response.iter_content(chunk_size=1 << 20):
            chunks.append(chunk)
            size += len(chunk)
            if size > max_bytes:
                response.close()
                raise TooLarge(f"> {max_bytes // (1024 * 1024)} MB")
        response._content = b"".join(chunks)
        return response
    except requests.RequestException as e:
        raise ApiError(str(e)) from e


def download(url: str, max_bytes: int = MAX_DISK_BYTES) -> str:
    """A large file streamed to a temporary file (its path; the caller removes it), reporting the progress.

    Too large (TooLarge) or interrupted downloads leave no file behind; connection problems become ApiError.
    """
    handle, path = tempfile.mkstemp(prefix="intstat-download-", suffix=".zip")
    try:
        with os.fdopen(handle, "wb") as out:
            response = requests.get(url, timeout=TIMEOUT_S, headers={"User-Agent": USER_AGENT}, stream=True)
            if response.status_code != 200:
                raise ApiError(plain_error(response))
            total = int(response.headers.get("Content-Length") or 0)
            size = 0
            for chunk in response.iter_content(chunk_size=1 << 20):
                out.write(chunk)
                size += len(chunk)
                if size > max_bytes:
                    response.close()
                    raise TooLarge(f"> {max_bytes // (1024 * 1024)} MB")
                report("download", size / total if total else None, size)
        return path
    except requests.RequestException as e:
        os.unlink(path)
        raise ApiError(str(e)) from e
    except BaseException:
        os.unlink(path)
        raise


# progress of long downloads and reads, for the page that waits for them: the page sets a hook with `reporting`
# around the call (also in a thread started inside it: asyncio.to_thread copies the context)

ProgressHook = Callable[[str, Optional[float], int], None]
_progress: contextvars.ContextVar[Optional[ProgressHook]] = contextvars.ContextVar("intstat_progress", default=None)


def report(stage: str, share: Optional[float], done: int = 0) -> None:
    """stage: 'download' or 'read'; share: 0…1 or None when the total is unknown; done: bytes so far."""
    hook = _progress.get()
    if hook is not None:
        hook(stage, share, done)


def progress_hook() -> Optional[ProgressHook]:
    """The hook set now; for code that reads in threads of its own (pyarrow), which don't see the context."""
    return _progress.get()


@contextlib.contextmanager
def reporting(hook: ProgressHook):
    token = _progress.set(hook)
    try:
        yield
    finally:
        _progress.reset(token)


def plain_error(response: requests.Response) -> str:
    """The text of an error answer: a SOAP fault string, or the start of the body."""
    match = re.search(r"<faultstring>(.*?)</faultstring>", response.text, re.S)
    text = match.group(1) if match else response.text
    return re.sub(r"\s+", " ", text).strip()[:300] or f"HTTP {response.status_code}"


# the catalogue, kept per provider and language

@dataclass
class _Cached:
    loaded: float
    table: pd.DataFrame


_catalogues: Dict[Tuple[str, str], _Cached] = {}


def cached_catalogue(key: str, lang: str, load: Callable[[], pd.DataFrame]) -> pd.DataFrame:
    """The provider's catalogue in a language, loaded at most once a day."""
    cached = _catalogues.get((key, lang))
    if cached and time.time() - cached.loaded < CATALOGUE_MAX_AGE_S:
        return cached.table
    table = load()
    _catalogues[(key, lang)] = _Cached(time.time(), table)
    return table


def catalogue_table(records: List[dict], topics: Optional[Dict[str, List[Topic]]] = None) -> pd.DataFrame:
    """The catalogue from one dict per entry (code, title, …); `topics` per code, else the records' own `topics`.

    Entries listed more than once keep their first row, with the topics of all.
    """
    collected: Dict[str, List[Topic]] = {}
    for record in records:
        for topic in record.get("topics") or []:
            found = collected.setdefault(record["code"], [])
            if topic not in found:
                found.append(topic)
    for code, more in (topics or {}).items():
        found = collected.setdefault(code, [])
        found += [t for t in more if t not in found]
    table = pd.DataFrame(records, columns=CATALOGUE_COLUMNS).drop_duplicates("code").reset_index(drop=True)
    table["topics"] = [collected.get(code, []) for code in table["code"]]
    table["category"] = [t[0][0] if t else "" for t in table["topics"]]
    table["subcategory"] = [t[0][1] if t else "" for t in table["topics"]]
    return table


def in_topic(table: pd.DataFrame, category: str, subcategory: str = "") -> pd.Series:
    """Rows filed under a category (and subcategory, if given); category '' = rows without any."""
    if not category:
        return table["topics"].map(len) == 0
    if subcategory:
        return table["topics"].map(lambda topics: (category, subcategory) in topics)
    return table["topics"].map(lambda topics: any(t[0] == category for t in topics))


def topic_tree(table: pd.DataFrame) -> Dict[str, Dict[str, int]]:
    """category -> subcategory -> number of entries ('' = directly in the category), categories by name."""
    tree: Dict[str, Dict[str, int]] = {}
    for topics in table["topics"]:
        for category, subcategory in topics or [("", "")]:
            counts = tree.setdefault(category, {})
            counts[subcategory] = counts.get(subcategory, 0) + 1
    return {c: dict(sorted(tree[c].items())) for c in sorted(tree, key=lambda c: (c == "", c.casefold()))}


def search(table: pd.DataFrame, text: str, limit: Optional[int] = SEARCH_LIMIT) -> pd.DataFrame:
    """Rows whose code or title contains every word of `text`; an exact code comes first, then codes starting with it.

    Without words: nothing, or with limit None every row (to browse the whole catalogue).
    """
    words = [w for w in text.casefold().split() if w]
    if not words:
        return table.iloc[0:0] if limit is not None else table
    haystack = (table["code"] + " " + table["title"]).str.casefold()
    mask = pd.Series(True, index=table.index)
    for word in words:
        mask &= haystack.str.contains(word, regex=False)
    hits = table[mask]
    first = words[0]
    rank = hits["code"].str.casefold().map(lambda c: 0 if c == first else 1 if c.startswith(first) else 2)
    ranked = hits.assign(_rank=rank).sort_values(["_rank", "code"], kind="stable").drop(columns="_rank")
    return ranked if limit is None else ranked.head(limit)


# the structure of a dataset

@dataclass
class Structure:
    """Dimensions and used codes of a dataset, before any data are fetched."""
    code: str
    title: str
    dimensions: Dict[str, str]  # id (lower case) -> title, in the dataset's order, without the time
    codes: Dict[str, Dict[str, str]]  # id -> code -> label
    geo: Optional[str]
    preferred: Dict[str, Tuple[str, ...]] = None  # type: ignore[assignment]

    def choice_dimensions(self) -> List[str]:
        return [d for d in self.dimensions if d != self.geo]

    def default_codes(self, dimension: str) -> List[str]:
        """A preferred code (annual data, totals), else all codes (empty list = no filter)."""
        codes = self.codes[dimension]
        if len(codes) == 1:
            return []
        for code in (self.preferred or {}).get(dimension, ()):
            if code in codes:
                return [code]
        return []


def _name(element: ET.Element, lang: str) -> str:
    names = {n.get(XML_LANG): (n.text or "").strip() for n in element.findall("c:Name", NS)}
    return names.get(lang) or names.get("en") or next(iter(names.values()), "")


def parse_structure(
    content: bytes, code: str, lang: str, geo_dimensions: Sequence[str], preferred: Dict[str, Tuple[str, ...]],
) -> Structure:
    """An SDMX-ML 2.1 structure message (dataflow with its data structure, concepts and code lists)."""
    root = ET.fromstring(content)
    flow = root.find(".//s:Dataflow", NS)
    concepts = {c.get("id"): _name(c, lang) for c in root.iter(f"{{{NS['s']}}}Concept")}
    codelists = {
        cl.get("id"): {c.get("id"): _name(c, lang) or c.get("id") for c in cl.findall("s:Code", NS)}
        for cl in root.iter(f"{{{NS['s']}}}Codelist")
    }
    dimensions: Dict[str, str] = {}
    codes: Dict[str, Dict[str, str]] = {}
    found = root.findall(".//s:DataStructure//s:DimensionList/s:Dimension", NS)
    for dimension in sorted(found, key=lambda d: int(d.get("position") or 0)):
        concept = dimension.find("s:ConceptIdentity/Ref", NS)
        codelist = dimension.find("s:LocalRepresentation/s:Enumeration/Ref", NS)
        dimension_id = dimension.get("id").lower()
        dimensions[dimension_id] = concepts.get(concept.get("id") if concept is not None else "", "") or dimension_id
        codes[dimension_id] = dict(codelists.get(codelist.get("id") if codelist is not None else "", {}))
    title = _name(flow, lang) if flow is not None else ""
    geo = next((d for d in geo_dimensions if d in dimensions), None)
    return Structure(code=code, title=title, dimensions=dimensions, codes=codes, geo=geo, preferred=preferred)


# estimating the size of a selection

def year(text: object) -> Optional[int]:
    match = re.match(r"\s*(\d{4})", str(text or ""))
    return int(match.group(1)) if match else None


def series_count(struct: Structure, choices: Dict[str, Sequence[str]]) -> int:
    """Number of series a selection asks for: codes per dimension multiplied."""
    return int(math.prod(len(choices.get(d) or struct.codes[d]) or 1 for d in struct.dimensions))


def estimate(struct: Structure, choices: Dict[str, Sequence[str]], start: object, end: object, since: Optional[int]) -> Optional[int]:
    """Upper bound of the values a selection asks for: series × years (from the catalogue); None without years."""
    first, last = year(start), year(end)
    if first is None or last is None:
        return None
    if since:
        first = max(first, int(since))
    return series_count(struct, choices) * max(0, last - first + 1)


def language(lang: str, languages: Sequence[str]) -> str:
    return lang if lang in languages else languages[0]


def empty_catalogue() -> pd.DataFrame:
    return pd.DataFrame(columns=CATALOGUE_COLUMNS)
