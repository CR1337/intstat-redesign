"""Fetching FAOSTAT data from FAO's public bulk downloads (https://bulks-faostat.fao.org/production). No database, no
Shiny.

FAOSTAT's REST API (https://faostatservices.fao.org/api/v1/…) answers every request without a bearer token with
'401 Missing Authorization Header'; a token is only given to a registered FAO account. The bulk downloads need no
account, so this module uses them:
- the catalogue (`datasets_E.json`): every domain with code, name ('Production: Crops and livestock products'; the
  part before the first colon is the topic, a middle part of three the subtopic), date of update, number of rows
  (the values) and the address and size of its ZIP,
- the structure of a domain: from the ZIP '<Name>_E_All_Data_(Normalized).zip' only its end is read, with HTTP range
  requests (the central directory and the small code lists AreaCodes, Elements, ItemCodes … stored after the data),
  plus the first line of the data file for the dimensions in their order,
- the data: the whole ZIP (QCL about 33 MB, the trade matrices TCL and TM 270 and 400 MB), streamed to a temporary
  file, its normalized CSV (TM: 8 GB) streamed through a filter by the chosen codes and the first year
  (bulk.filter_csv), and read by the provider module like a downloaded bulk file.

The bulk files have no German; datasets_F.json and datasets_S.json list French and Spanish files, whose column names
are translated too, so only English is offered. A dataset is named 'FAO:<domain>', e.g. 'FAO:QCL'. The address can be
changed with INTSTAT_FAO_API.
"""
from __future__ import annotations

import io
import json
import os
import re
import time
import zipfile
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import quote

import pandas as pd

from providers import api, fao
from providers.api import LARGE_SELECTION, ApiError, NoData, Structure, TooLarge, search  # noqa: F401 (part of the interface)
from providers.base import Dataset

KEY: str = "fao"
NAME: str = fao.NAME
NAMES = getattr(fao, "NAMES", {})
DEFAULT_URL: str = "https://bulks-faostat.fao.org/production"
LANGUAGES: Tuple[str, ...] = ("en",)
# the catalogue gives the rows of every domain: its values
CATALOGUE_HAS_SIZES: bool = True
CATALOGUE_FILE: str = "datasets_E.json"
# the end of a ZIP read at once: the central directory and the code lists after the data, usually all of them
TAIL_BYTES: int = 256 * 1024
BLOCK_BYTES: int = 64 * 1024
# the start of a data file read to see its columns and the length of its lines
SAMPLE_BYTES: int = 256 * 1024
# more values than this are not handed to the import at all
MAX_VALUES: int = 2_000_000
STRUCTURE_MAX_AGE_S: int = 3600
# months: the monthly domains have no code list of them
MONTHS: Dict[str, str] = {
    **{str(7000 + m): name for m, name in enumerate(
        ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
         "November", "December"), 1)},
    "7016": "Dec–Jan–Feb", "7017": "Mar–Apr–May", "7018": "Jun–Jul–Aug", "7019": "Sep–Oct–Nov",
    "7020": "Meteorological year", "7021": "Annual value",
}

# domain code -> (file name of its ZIP, size in bytes or None, rows or None), filled with the catalogue
_files: Dict[str, Tuple[str, Optional[int], Optional[int]]] = {}
_structures: Dict[str, Tuple[float, Structure]] = {}


def owns(reference_code: str) -> bool:
    """Whether a dataset code from a source identifier is a FAOSTAT domain ('FAO:QCL', any case)."""
    return reference_code.strip().upper().startswith(fao.PREFIX)


def base_url() -> str:
    return os.environ.get("INTSTAT_FAO_API", DEFAULT_URL).rstrip("/")


def _domain(code: str) -> str:
    """'FAO:QCL' -> 'QCL'; refuses anything else."""
    text = code.strip()
    domain = text[len(fao.PREFIX):] if text.upper().startswith(fao.PREFIX) else ""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", domain):
        raise ApiError(f"„{code}“")
    return domain.upper()


def _check(response) -> None:
    if response.status_code not in (200, 206):
        raise ApiError(api.plain_error(response))


# the catalogue

def _size(text: object) -> Optional[int]:
    """'33127KB' -> bytes."""
    match = re.fullmatch(r"\s*([\d.]+)\s*([KMG]?B)\s*", str(text or ""), re.I)
    if not match:
        return None
    return int(float(match.group(1)) * {"B": 1, "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3}[match.group(2).upper()])


def parse_catalogue(content: bytes) -> pd.DataFrame:
    data = json.loads(content.decode("utf-8-sig"))
    entries = data["Datasets"]["Dataset"]
    if isinstance(entries, dict):
        entries = [entries]
    records = []
    for entry in entries:
        domain = str(entry.get("DatasetCode") or "").strip()
        location = str(entry.get("FileLocation") or "").strip()
        if not domain or not location:
            continue
        parts = [p.strip() for p in str(entry.get("DatasetName") or "").split(":")]
        category = parts[0] if len(parts) > 1 else ""
        subcategory = parts[1] if len(parts) > 2 else ""
        title = ": ".join(parts[1:]) if len(parts) > 1 else parts[0]
        rows = entry.get("FileRows")
        _files[domain.upper()] = (location.rsplit("/", 1)[-1], _size(entry.get("FileSize")),
                                  int(rows) if str(rows or "").isdigit() else None)
        records.append({
            "code": fao.PREFIX + domain, "title": title, "kind": "dataset",
            "updated": str(entry.get("DateUpdate") or "")[:10], "start": "", "end": "",
            "values": int(rows) if str(rows or "").isdigit() else None,
            "topics": [(category, subcategory)] if category else [],
        })
    records.sort(key=lambda r: r["code"])
    return api.catalogue_table(records)


def catalogue(lang: str) -> pd.DataFrame:
    def load() -> pd.DataFrame:
        response = api.get(f"{base_url()}/{CATALOGUE_FILE}")
        _check(response)
        try:
            return api.checked_catalogue(parse_catalogue(response.content))
        except ApiError:
            raise
        except Exception as e:
            raise api.FormatChanged(f"{type(e).__name__}: {e}"[:300]) from e

    return api.cached_catalogue(KEY, "en", load)


def _file(code: str) -> Tuple[str, Optional[int], Optional[int]]:
    """The ZIP of a domain (name, bytes, rows); unknown domains are refused."""
    domain = _domain(code)
    if domain not in _files:
        catalogue("en")
    if domain not in _files:
        raise ApiError(f"„{code}“")
    return _files[domain]


def _url(name: str) -> str:
    return f"{base_url()}/{quote(name)}"


# reading parts of a ZIP on the server

class RemoteFile(io.RawIOBase):
    """A file on the server, read with range requests in blocks, so zipfile can read the parts it needs.

    A server that ignores ranges sends the whole file at the first request; it is then kept (up to the download cap).
    """

    def __init__(self, url: str):
        super().__init__()
        self.url = url
        self.position = 0
        self.blocks: Dict[int, bytes] = {}  # start -> bytes
        self.size = 0
        self._get(f"bytes=-{TAIL_BYTES}")

    def _get(self, wanted: str) -> None:
        response = api.get(self.url, headers={"Range": wanted})
        _check(response)
        if response.status_code == 200:
            self.blocks = {0: response.content}
            self.size = len(response.content)
            return
        match = re.match(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
        if not match:
            raise api.FormatChanged("range answer without Content-Range")
        self.size = int(match.group(3))
        self.blocks[int(match.group(1))] = response.content

    def _have(self, start: int, end: int) -> Optional[bytes]:
        for first, data in self.blocks.items():
            if first <= start and end <= first + len(data):
                return data[start - first:end - first]
        return None

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.position

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        self.position = offset if whence == io.SEEK_SET else self.position + offset if whence == io.SEEK_CUR else self.size + offset
        return self.position

    def read(self, n: int = -1) -> bytes:
        end = self.size if n is None or n < 0 else min(self.size, self.position + n)
        if end <= self.position:
            return b""
        data = self._have(self.position, end)
        if data is None:
            self._get(f"bytes={self.position}-{max(end, self.position + BLOCK_BYTES) - 1}")
            data = self._have(self.position, min(end, self.size)) or b""
        self.position += len(data)
        return data

    def readinto(self, buffer) -> int:
        data = self.read(len(buffer))
        buffer[:len(data)] = data
        return len(data)


def _data_member(archive: zipfile.ZipFile) -> zipfile.ZipInfo:
    """The normalized data file of a bulk ZIP."""
    members = [i for i in archive.infolist() if not i.filename.endswith("/")]
    data = [i for i in members if "all_data" in i.filename.lower() and "noflag" not in i.filename.lower()]
    if not data:
        raise api.FormatChanged("no data file in " + ", ".join(i.filename for i in members)[:200])
    return data[0]


def _csv_lines(raw: bytes) -> List[List[str]]:
    text = fao._text(raw)
    return [[c.strip().lstrip("'") for c in row] for row in pd.read_csv(io.StringIO(text), dtype=str, header=None,
                                                                         keep_default_na=False).values.tolist()]


def _code_lists(archive: zipfile.ZipFile, data: zipfile.ZipInfo) -> Dict[str, Tuple[List[str], List[List[str]]]]:
    """Dimension id -> (header, rows) of each small code list in the ZIP (AreaCodes, ItemCodes, Elements …)."""
    lists = {}
    for info in archive.infolist():
        if info is data or info.filename.endswith("/") or "flags" in info.filename.lower() \
                or "all_data" in info.filename.lower():
            continue
        rows = _csv_lines(archive.read(info))
        if not rows:
            continue
        match = fao.CODE_COLUMN.match(rows[0][0])
        if match:
            lists[fao.slug(match.group("base"))] = (rows[0], rows[1:])
    return lists


def parse_structure(code: str, title: str, header: List[str],
                    lists: Dict[str, Tuple[List[str], List[List[str]]]]) -> Structure:
    """The dimensions of the data file's header, with the codes of its code lists, in the form the reader gives."""
    found = fao.layout(header)
    if found.geo is None or (found.period_code is None and not found.wide):
        raise api.FormatChanged("no areas or years in " + ",".join(header)[:200])
    dimensions: Dict[str, str] = {}
    codes: Dict[str, Dict[str, str]] = {}
    for group in found.groups:
        dimensions[group.id] = group.title
        known: Dict[str, str] = {}
        if group.id in lists:
            names, rows = lists[group.id]
            column = names.index(f"{group.scheme} Code") if group.scheme and f"{group.scheme} Code" in names else 0
            for row in rows:
                if len(row) > column and row[column]:
                    known[fao.normal_code(group.id, group.scheme, row[column])] = row[-1]
        elif group.id == "months":
            known = dict(MONTHS)
        codes[group.id] = known
    return Structure(code=code, title=title, dimensions=dimensions, codes=codes, geo=found.geo,
                     preferred=fao.PREFERRED_CODES)


def structure(code: str, lang: str) -> Structure:
    name, _, _ = _file(code)
    code = fao.PREFIX + _domain(code)
    cached = _structures.get(code)
    if cached and time.time() - cached[0] < STRUCTURE_MAX_AGE_S:
        return cached[1]
    try:
        archive = zipfile.ZipFile(RemoteFile(_url(name)))
        data = _data_member(archive)
        with archive.open(data) as stream:
            first = stream.read(BLOCK_BYTES // 4).split(b"\n", 1)[0]
        header = fao._header(first)
        lists = _code_lists(archive, data)
    except (zipfile.BadZipFile, EOFError, ValueError, KeyError) as e:
        raise api.FormatChanged(f"{type(e).__name__}: {e}"[:300]) from e
    table = catalogue("en")
    titles = table.loc[table["code"] == code, "title"]
    struct = parse_structure(code, titles.iloc[0] if len(titles) else "", header, lists)
    _structures[code] = (time.time(), struct)
    return struct


# the data

def estimate(struct: Structure, choices: Dict[str, Sequence[str]], start: str, end: str, since: Optional[int]) -> Optional[int]:
    """The domain's rows, cut down by the share of codes chosen per dimension; None without the catalogue's rows."""
    try:
        rows = _file(struct.code)[2]
    except ApiError:
        return None
    if rows is None:
        return None
    return int(round(rows * _share(struct, choices)))


def _share(struct: Structure, choices: Dict[str, Sequence[str]]) -> float:
    """The share of the rows a choice keeps, if the codes are evenly spread."""
    share = 1.0
    for dimension, chosen in choices.items():
        known = struct.codes.get(dimension) or {}
        if chosen and known:
            share *= min(1.0, len(chosen) / len(known))
    return share


def raw_codes(group: fao.Group, codes: Sequence[str]) -> set:
    """The ways a code can be written in a bulk file: with the apostrophe of the second scheme, M49 without zeros,
    FAO's own area code for an M49 code."""
    result = set()
    for code in codes:
        forms = {code}
        if group.id in fao.GEO_BASES and code.isdigit():
            forms.add(code.lstrip("0") or "0")
        if group.id in fao.GEO_BASES and group.scheme not in fao.COUNTRY_SCHEMES:
            forms |= {f for f, m49 in fao.FAO_TO_M49.items() if m49 == code}
            if code.startswith("FAO"):
                forms.add(code[3:])
        result |= forms | {"'" + f for f in forms}
    return result


def _filter(archive: zipfile.ZipFile, choices: Dict[str, Sequence[str]], since: Optional[int]) -> bytes:
    """The rows of the ZIP's data file with the chosen codes from `since` on, as CSV with the same header.

    The data file is streamed (bulk.filter_csv), so even the 8 GB CSV of the trade matrix TM never is in memory; a
    wide file keeps only the year columns from `since` on.
    """
    from providers import bulk

    try:
        data = _data_member(archive)
        with archive.open(data) as stream:
            header = fao._header(stream.read(BLOCK_BYTES // 4))
    except (zipfile.BadZipFile, EOFError, ValueError, KeyError) as e:
        raise api.FormatChanged(f"{type(e).__name__}: {e}"[:300]) from e
    found = fao.layout(header)
    if found.geo is None or (found.period_code is None and not found.wide):
        raise api.FormatChanged("no areas or years in " + ",".join(header)[:200])
    # compared as written in the file: with the apostrophe of the second scheme, M49 codes also without zeros
    wanted = {group.code_column: raw_codes(group, codes) for group in found.groups if (codes := choices.get(group.id))}
    columns = header
    if found.wide and since:
        columns = [c for c in header if not (m := re.match(r"^Y(\d{4})", c)) or int(m.group(1)) >= int(since)]
    frame = bulk.filter_csv(
        lambda: bulk.Counting(archive.open(data), data.file_size), header, wanted, columns=columns,
        since_column=None if found.wide else found.period_code, since=since, max_rows=MAX_VALUES,
    )
    return frame.to_csv(index=False).encode("utf-8") if len(frame) else b""


def fetch(code: str, choices: Dict[str, Sequence[str]], since: Optional[int], lang: str) -> Dataset:
    """The chosen series as a Dataset, read like a downloaded bulk CSV.

    The domain's ZIP is streamed to a temporary file (also the trade matrices of 400 MB, up to api.MAX_DISK_BYTES),
    filtered from there and removed again.
    """
    import providers

    name, size, _ = _file(code)
    code = fao.PREFIX + _domain(code)
    if size and size > api.MAX_DISK_BYTES:
        raise TooLarge(f"{size // (1024 * 1024)} MB > {api.MAX_DISK_BYTES // (1024 * 1024)} MB")
    struct = structure(code, lang)
    url = _url(name)
    path = api.download(url)
    try:
        try:
            archive = zipfile.ZipFile(path)
        except zipfile.BadZipFile as e:
            raise api.FormatChanged(f"BadZipFile: {e}") from e
        with archive:
            content = _filter(archive, choices, since)
    finally:
        os.unlink(path)
    if not content:
        raise NoData(code)
    dataset = api.read_answer(lambda: providers.read_as(KEY, content, f"{code}.csv"),
                              expected=[d for d, c in choices.items() if c], known=list(struct.dimensions))
    dataset.origin = url
    dataset.language = "en"
    dataset.filters = {d: list(c) for d, c in choices.items() if c}
    if not dataset.title:
        dataset.title = struct.title
    return dataset


# a bulk ZIP uploaded as a file, too large to read whole (fao.open_bulk)

def open_bulk_file(path: str, filename: str):
    """A FAOSTAT bulk ZIP on disk as a bulk.Bulk: dimensions and codes from its code lists, data read on demand.

    None if the file is no FAOSTAT bulk ZIP (then it is read as usual).
    """
    from providers import bulk

    try:
        archive = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        return None
    with archive:
        try:
            data = _data_member(archive)
        except api.FormatChanged:
            return None
        with archive.open(data) as stream:
            sample = stream.read(SAMPLE_BYTES)
        header = fao._header(sample)
        found = fao.layout(header)
        if found.geo is None or (found.period_code is None and not found.wide):
            return None
        lists = _code_lists(archive, data)
        data_bytes = data.file_size
    code = fao.PREFIX + fao.domain_of(filename)
    struct = parse_structure(code, "", header, lists)
    # the rows, from the length of the first lines: the estimate scales them by the share of codes chosen
    lines = max(1, sample.count(b"\n") - 1)
    rows = int(data_bytes * lines / max(1, len(sample))) if len(sample) < data_bytes else lines

    def estimate(choices, since) -> Optional[int]:
        return int(round(rows * _share(struct, choices)))

    def read(choices, since) -> Dataset:
        import providers

        with zipfile.ZipFile(path) as opened:
            content = _filter(opened, choices, since)
        if not content:
            raise NoData(code)
        dataset = providers.read_as(KEY, content, f"{code}.csv")
        dataset.filters = {d: list(c) for d, c in choices.items() if c}
        dataset.file_format = ("bulk ZIP (wide)" if found.wide else "bulk ZIP")
        return dataset

    return bulk.Bulk(provider=KEY, path=path, filename=filename, file_format="bulk ZIP", structure=struct,
                     reader=read, estimator=estimate, data_bytes=data_bytes)
