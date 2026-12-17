"""Excel workbooks of data providers, read as that provider's data. No Shiny.

Providers offer Excel next to CSV; mostly the same table in another wrapper, sometimes a layout of their own:
- the same table as the provider's CSV: ILOSTAT's bulk download as .xlsx (`format=.xlsx`), the World Bank's
  indicator download *Excel* (.xls, sheet 'Data' like the bulk CSV), DataBank's *Download options → Excel* (.xlsx,
  sheet 'Data' like its CSV), FAOSTAT's *Download data → XLS* (.xls, like the website CSV). Each sheet becomes CSV
  text (`as_csv`), which the provider modules recognise and read as usual.
- Eurostat's Data Browser, *Download → Spreadsheet (.xlsx)*: read here (`_eurostat_read`).
- the .Stat Suite's *Download → Table in Excel* (OECD Data Explorer, ILOSTAT's data.ilo.org): the table is turned into
  SDMX-CSV 2.0 (`_stat_suite_csv`), which the module of the agency named in the table's link reads.
`read` returns None for a workbook no provider recognises: it stays an ordinary import file. The IMF (data.imf.org:
CSV and SDMX only, besides an Excel add-in) and the WHO (CSV; the Excel files on data.who.int are annex tables of
publications) offer no Excel download of their data.

.xlsx is read with the standard library (the OECD's files carry a stylesheet openpyxl rejects); cells keep the text
they are stored with, so numbers come out as written ('3.95', not 3.9499999). .xls (the World Bank's indicator
download, FAOSTAT's XLS) needs the package xlrd; without it an .xls is left to the ordinary import.
"""
from __future__ import annotations

import csv
import datetime
import io
import re
import urllib.parse
import zipfile
import xml.etree.ElementTree as ElementTree
from typing import Dict, List, Optional, Tuple

import pandas as pd

from providers import eurostat, sdmx
from providers.base import Dataset, ProviderMessage, make_dataset

XLSX_MAGIC = b"PK\x03\x04"
XLS_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # OLE2 compound file (BIFF8 .xls)
MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RELATIONSHIPS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PACKAGE_RELATIONSHIPS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
CELL_REFERENCE = re.compile(r"^([A-Z]+)(\d+)$")
HEAD_ROWS = 50  # rows of a sheet the providers' `detect` sees

Rows = List[List[str]]


class Workbook:
    """The sheets of a workbook in their order; each sheet is read on first use."""

    def __init__(self, names: List[str], loader, links=None) -> None:
        self.names = names
        self._loader = loader
        self._links = links or (lambda name: [])
        self._sheets: Dict[str, Rows] = {}

    def links(self, name: str) -> List[str]:
        """The addresses the sheet's hyperlinks point to (.xlsx only)."""
        return self._links(name)

    def rows(self, name: str) -> Rows:
        """The sheet as rows of cell texts ('' for an empty cell), padded to the same length."""
        if name not in self._sheets:
            rows = self._loader(name)
            width = max((len(r) for r in rows), default=0)
            self._sheets[name] = [r + [""] * (width - len(r)) for r in rows]
        return self._sheets[name]


def is_workbook(content: bytes) -> bool:
    if content[:8] == XLS_MAGIC:
        return True
    if content[:4] != XLSX_MAGIC:
        return False
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            return "xl/workbook.xml" in archive.namelist()
    except zipfile.BadZipFile:
        return False


def load(content: bytes) -> Optional[Workbook]:
    """The workbook, or None if it can't be read here (damaged, or an .xls without xlrd)."""
    try:
        return _load_xls(content) if content[:8] == XLS_MAGIC else _load_xlsx(content)
    except Exception:
        return None


def read(content: bytes, filename: str) -> Optional[Dataset]:
    """The workbook as a provider's Dataset, or None if no provider recognises it (or it can't be read here)."""
    import providers

    book = load(content)
    if book is None:
        return None
    if _eurostat_detect(book):
        return _eurostat_read(book, filename)
    table = _stat_suite_csv(book, filename)
    # the Data Explorer's table, else every sheet; recognised by its first rows, read whole
    candidates = [(table, lambda: table)] if table else []
    candidates += [(as_csv(book.rows(name)[:HEAD_ROWS]), lambda name=name: as_csv(book.rows(name))) for name in book.names]
    for head, whole in candidates:
        for module in providers.PROVIDERS.values():
            if module.detect(head, filename):
                dataset = module.read(whole(), filename)
                dataset.file_format = _excel_format(dataset.file_format, content)
                return dataset
    return None


def _excel_format(file_format: str, content: bytes) -> str:
    """'CSV' -> 'Excel (.xlsx)', 'DataBank CSV' -> 'DataBank Excel (.xlsx)', 'SDMX-CSV 2.0' -> 'Excel (.xlsx)'."""
    kind = "Excel (.xls)" if content[:8] == XLS_MAGIC else "Excel (.xlsx)"
    prefix = re.sub(r"\b(SDMX-)?CSV\b.*$", "", file_format).strip()
    return f"{prefix} {kind}".strip()


def as_csv(rows: Rows) -> bytes:
    """A sheet as CSV (every cell quoted, as in the World Bank's files), trailing empty rows and columns dropped."""
    end = len(rows)
    while end and not any(c.strip() for c in rows[end - 1]):
        end -= 1
    rows = rows[:end]
    width = max((max((i + 1 for i, c in enumerate(r) if c.strip()), default=0) for r in rows), default=0)
    out = io.StringIO()
    writer = csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\n")
    for row in rows:
        writer.writerow(row[:width])
    return out.getvalue().encode("utf-8")


# .xlsx (Office Open XML)

def _load_xlsx(content: bytes) -> Workbook:
    archive = zipfile.ZipFile(io.BytesIO(content))
    names = archive.namelist()
    shared: List[str] = []
    if "xl/sharedStrings.xml" in names:
        root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
        # a shared string is one <t> or several runs <r><t>; phonetic hints <rPh> are no text
        shared = ["".join(t.text or "" for t in si.iter(f"{MAIN}t") if t not in _phonetic(si)) for si in root.iter(f"{MAIN}si")]
    targets = {}
    if "xl/_rels/workbook.xml.rels" in names:
        rels = ElementTree.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        for rel in rels.iter(f"{PACKAGE_RELATIONSHIPS}Relationship"):
            target = rel.get("Target", "").lstrip("/")
            targets[rel.get("Id")] = target if target.startswith("xl/") else "xl/" + target
    workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
    paths: Dict[str, str] = {}
    for position, sheet in enumerate(workbook.iter(f"{MAIN}sheet"), 1):
        path = targets.get(sheet.get(f"{RELATIONSHIPS}id"), f"xl/worksheets/sheet{position}.xml")
        if path in names:
            paths[sheet.get("name", f"Sheet{position}")] = path

    def loader(name: str) -> Rows:
        return _xlsx_rows(archive.read(paths[name]), shared)

    def links(name: str) -> List[str]:
        folder, _, file = paths[name].rpartition("/")
        rels_path = f"{folder}/_rels/{file}.rels"
        if rels_path not in names:
            return []
        rels = ElementTree.fromstring(archive.read(rels_path))
        return [r.get("Target", "") for r in rels.iter(f"{PACKAGE_RELATIONSHIPS}Relationship")
                if r.get("Type", "").endswith("/hyperlink")]

    return Workbook(list(paths), loader, links)


def _phonetic(si) -> set:
    return {t for ph in si.iter(f"{MAIN}rPh") for t in ph.iter(f"{MAIN}t")}


def _column(letters: str) -> int:
    number = 0
    for letter in letters:
        number = number * 26 + ord(letter) - 64
    return number - 1


def _xlsx_rows(xml: bytes, shared: List[str]) -> Rows:
    rows: Dict[int, Dict[int, str]] = {}
    next_row = 0
    for _, element in ElementTree.iterparse(io.BytesIO(xml)):
        if element.tag != f"{MAIN}row":
            continue
        index = int(element.get("r", next_row + 1)) - 1
        next_row = index + 1
        cells: Dict[int, str] = {}
        next_column = 0
        for cell in element.iter(f"{MAIN}c"):
            match = CELL_REFERENCE.match(cell.get("r", ""))
            column = _column(match.group(1)) if match else next_column
            next_column = column + 1
            kind = cell.get("t", "n")
            value = cell.find(f"{MAIN}v")
            text = value.text if value is not None and value.text is not None else ""
            if kind == "s" and text:
                text = shared[int(text)]
            elif kind == "inlineStr":
                text = "".join(t.text or "" for t in cell.iter(f"{MAIN}t"))
            elif kind == "b":
                text = "TRUE" if text == "1" else "FALSE" if text else ""
            if text != "":
                cells[column] = text
        rows[index] = cells
        element.clear()
    if not rows:
        return []
    result: Rows = []
    for index in range(max(rows) + 1):
        cells = rows.get(index, {})
        result.append([cells.get(c, "") for c in range(max(cells) + 1)] if cells else [])
    return result


# .xls (BIFF, needs xlrd)

def _load_xls(content: bytes) -> Workbook:
    import xlrd  # optional: only the World Bank's indicator download is an .xls

    book = xlrd.open_workbook(file_contents=content, on_demand=True)

    def loader(name: str) -> Rows:
        sheet = book.sheet_by_name(name)
        return [[_xls_text(sheet.cell(r, c), book.datemode) for c in range(sheet.ncols)] for r in range(sheet.nrows)]

    return Workbook(book.sheet_names(), loader)


def _xls_text(cell, datemode: int) -> str:
    import xlrd

    if cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK, xlrd.XL_CELL_ERROR):
        return ""
    if cell.ctype == xlrd.XL_CELL_DATE:
        moment = xlrd.xldate_as_datetime(cell.value, datemode)
        return moment.date().isoformat() if moment.time() == datetime.time(0) else moment.isoformat(sep=" ")
    if cell.ctype == xlrd.XL_CELL_NUMBER:
        value = float(cell.value)
        return str(int(value)) if value.is_integer() and abs(value) < 1e15 else repr(value)
    if cell.ctype == xlrd.XL_CELL_BOOLEAN:
        return "TRUE" if cell.value else "FALSE"
    return str(cell.value)


# Eurostat: Data Browser → Download → Spreadsheet (.xlsx)
#
# Sheets 'Summary' (contents) and 'Sheet 1', 'Sheet 2' … (one per combination of the dimensions not shown in the
# table), with 'Add flags as a separate sheet' also 'Flags 1' …; the sheet names follow the page's language. A data
# sheet starts 'Data extracted on … from [ESTAT]', 'Dataset: <title> [<code>]', 'Last updated: …', then one line per
# fixed dimension ('Time frequency [FREQ]' | 'Annual [A]'), the column dimension's line ('TIME' | '2015' …) and the
# row dimensions' headers ('GEO (Codes)', 'GEO (Labels)'); each value is followed by a column with its flags unless
# the flags have their own sheet. Below the data come 'Special value' and the flags' meanings.
# The Display settings decide what the cells show: labels (the default), codes, or both ('Annual [A]' and a code
# and a label column). Without codes the countries can't be matched, so such a file is refused with a hint.

ESTAT_SOURCE = re.compile(r"\[ESTAT\]\s*$")
WITH_CODE = re.compile(r"^(.*?)\s*\[([^\[\]]+)\]\s*$")  # 'Annual [A]' -> 'Annual', 'A'
ROW_HEADER = re.compile(r"^(.+?) \(([^()]+)\)$")  # 'GEO (Codes)' -> 'GEO', 'Codes'
CODE_TEXT = re.compile(r"^[A-Z0-9_.\-]+$")
SHEET_NUMBER = re.compile(r"(\d+)$")
LABELS_ONLY = (
    "Die Excel-Datei von Eurostat enthält nur Bezeichnungen, keine Codes, daher lassen sich die Länder nicht "
    "zuordnen. Bitte im Data Browser unter „Anzeigeeinstellungen“ die Codes einschalten und erneut herunterladen. / "
    "The Eurostat Excel file has labels only, no codes, so the countries can't be matched. Please turn on the codes "
    "in the Data Browser's 'Display settings' and download it again."
)


def _eurostat_detect(book: Workbook) -> bool:
    return any(_estat_sheet(book.rows(name)) for name in book.names[:3])


def _estat_sheet(rows: Rows) -> bool:
    return bool(rows and rows[0] and ESTAT_SOURCE.search(rows[0][0]))


def _split_code(text: str) -> Tuple[str, str]:
    """'Annual [A]' -> ('A', 'Annual'); a text without [code] is taken as the code itself."""
    match = WITH_CODE.match(text.strip())
    return (match.group(2).strip(), match.group(1).strip()) if match else (text.strip(), text.strip())


def _eurostat_read(book: Workbook, filename: str) -> Dataset:
    sheets = [name for name in book.names if _estat_sheet(book.rows(name))]
    # 'Sheet 1' and 'Flags 1' (in any language) share their number; the one holding numbers has the values
    groups: Dict[str, List[str]] = {}
    for name in sheets:
        number = SHEET_NUMBER.search(name.strip())
        groups.setdefault(number.group(1) if number else name, []).append(name)
    frames, dimensions, codes, title, code, updated = [], {}, {}, "", "", ""
    for names in groups.values():
        parsed = [_estat_table(book.rows(name)) for name in names]
        parsed.sort(key=lambda p: -p[0]["value"].notna().sum())
        long, sheet_dimensions, sheet_codes, (title, code, updated) = parsed[0]
        if len(parsed) > 1:
            flags = parsed[1][0].rename(columns={"cell": "separate_flag"})
            keys = list(sheet_dimensions) + ["period"]
            long = long.merge(flags[keys + ["separate_flag"]], on=keys, how="left")
            long["flag"] = long["separate_flag"].fillna("")
        frames.append(long)
        dimensions.update(sheet_dimensions)
        for dimension, known in sheet_codes.items():
            codes.setdefault(dimension, {}).update(known)
    long = pd.concat(frames, ignore_index=True)
    long["flag"] = long["flag"].fillna("").astype(str).str.strip().str.lower()
    return make_dataset("eurostat", eurostat.GEO_DIMENSIONS, "Excel (.xlsx)", code.lower(), title, updated,
                        dimensions, long[list(dimensions) + ["period", "value", "flag"]].copy(), codes)


def _estat_table(rows: Rows):
    """One data (or flags) sheet: (long table with `value`, `flag` and the raw `cell`, dimensions, codes, header)."""
    title, code = _split_code(rows[1][1])[::-1] if len(rows) > 1 and len(rows[1]) > 1 else ("", "")
    updated = rows[2][1] if len(rows) > 2 and len(rows[2]) > 1 else ""
    # the row dimensions' headers ('GEO (Codes)') follow the column dimension's line
    start = next(i for i in range(4, len(rows) - 1) if rows[i][0] and ROW_HEADER.match(rows[i + 1][0]))
    dimensions: Dict[str, str] = {}
    codes: Dict[str, Dict[str, str]] = {}
    fixed: Dict[str, str] = {}
    for row in rows[3:start]:
        cells = [c for c in row if c.strip()]
        if len(cells) >= 2:
            dimension, dimension_title = _split_code(cells[0])
            value, label = _split_code(cells[1])
            dimension = dimension.lower()
            dimensions[dimension] = dimension_title if dimension_title != dimension.upper() else dimension
            codes[dimension] = {value: label}
            fixed[dimension] = value
    # row dimensions: a code and a label column each, or only one of them
    header = rows[start + 1]
    columns: Dict[str, List[Tuple[int, str]]] = {}
    position = 0
    while position < len(header) and ROW_HEADER.match(header[position]):
        name, kind = ROW_HEADER.match(header[position]).groups()
        columns.setdefault(name.strip().lower(), []).append((position, kind.strip().lower()))
        position += 1
    body = []
    for row in rows[start + 2:]:
        if not row[0].strip():
            break
        body.append(row)
    for places in columns.values():
        first, kind = places[0]
        if len(places) == 1 and not kind.startswith("code") and not all(CODE_TEXT.match(r[first].strip()) for r in body if r[first].strip()):
            raise ProviderMessage(LABELS_ONLY)
    # the column dimension (TIME): a period in every column with a header, its flags in the empty column after it
    column_dimension = rows[start][0].strip().lower()
    head = rows[start]
    records = []
    for index, row in enumerate(body):
        keys = {d: row[places[0][0]].strip() for d, places in columns.items()}
        for d, places in columns.items():
            label = row[places[1][0]].strip() if len(places) > 1 else ""
            codes.setdefault(d, {})[keys[d]] = label or keys[d]
        for column in range(position, len(head)):
            if not head[column].strip():
                continue
            flag_column = column + 1 if column + 1 < len(head) and not head[column + 1].strip() else None
            record = dict(fixed)
            record.update(keys)
            record[column_dimension] = _split_code(head[column])[0]
            record["cell"] = row[column].strip()
            record["flag"] = row[flag_column].strip() if flag_column is not None else ""
            records.append(record)
    for dimension in columns:
        dimensions.setdefault(dimension, dimension)
    if column_dimension not in ("time", "time_period"):
        dimensions.setdefault(column_dimension, column_dimension)
    long = pd.DataFrame(records)
    time = next((c for c in ("time", "time_period") if c in long), None)
    if time is None:
        raise ValueError("no time dimension")
    long = long.rename(columns={time: "period"})
    dimensions = {d: t for d, t in dimensions.items() if d not in ("time", "time_period")}
    long["value"] = sdmx.numbers(long["cell"])
    return long, dimensions, codes, (title, code, updated)




# .Stat Suite: Data Explorer → Download → Table in Excel (OECD: data-explorer.oecd.org, ILOSTAT: data.ilo.org)
#
# Sheet 'Table': the dataflow's name, one line per dimension with a single value ('Measure: Population'), the column
# dimension's line ('Time period' | '2018' …), the row dimension's header ('Reference area'), then the rows, grouped
# by section lines of further dimensions ('Sex: Female'); below the data a line '© Terms & conditions'. The cells
# show names, identifiers or both, as chosen under *Labels*: 'Population', 'POP' or '(POP) Population'. A hyperlink
# of the sheet leads back to the view (df[ag]=agency, df[id]=dataflow, df[vs]=version). Dimensions with one value
# that the Data Explorer hides (e.g. AGE '_T') are not in the table; the unit is shown as COMBINED_UNIT_MEASURE,
# whose code is that of UNIT_MEASURE. Without identifiers the countries can't be matched: refused with a hint.

BOTH_CODE = re.compile(r"^\(([^()]+)\) (.*)$")  # '(FRA) France'
BOTH_PAIR = re.compile(r"^\(([^()]+)\) (.*?): \(([^()]+)\) (.*)$")  # '(SEX) Sex: (F) Female'
IDENTIFIER = re.compile(r"^[A-Z][A-Z0-9_@]*$")
IDENTIFIER_PAIR = re.compile(r"^([A-Z][A-Z0-9_@]*): (\S+)$")  # 'SEX: F'
RENAMED_DIMENSIONS = {"COMBINED_UNIT_MEASURE": ("UNIT_MEASURE", "Unit of measure")}
NAMES_ONLY = (
    "Die Excel-Tabelle des Data Explorers enthält nur Namen, keine Codes, daher lassen sich die Länder nicht "
    "zuordnen. Bitte unter „Labels“ „Both“ oder „Identifier“ wählen und die Tabelle erneut herunterladen. / "
    "The Data Explorer's Excel table has names only, no identifiers, so the countries can't be matched. Please "
    "choose 'Both' or 'Identifier' under 'Labels' and download the table again."
)


def _stat_suite_csv(book: Workbook, filename: str) -> bytes:
    """The Data Explorer's table as SDMX-CSV 2.0 with labels=both, b'' if the workbook is none."""
    for name in book.names:
        link = next((l for l in book.links(name) if "df[id]=" in urllib.parse.unquote(l)), None)
        if link:
            break
    else:
        return b""
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(link).query)
    flow = query.get("df[id]", [""])[0]
    agency = query.get("df[ag]", [filename.rsplit("/", 1)[-1].split(",", 1)[0] if "," in filename else ""])[0]
    version = query.get("df[vs]", ["1.0"])[0]
    rows = book.rows(name)
    if not flow or not rows:
        return b""
    first = next((c for c, text in enumerate(rows[0]) if text.strip()), 0)
    title = _stat_label(rows[0][first].strip())
    title = "" if title == flow else title
    fixed: Dict[str, Tuple[str, str, str]] = {}  # dimension -> (title, code, label)
    index = 1
    while index < len(rows) and rows[index][first].strip():
        fixed.update(_stat_pair(rows[index][first]))
        index += 1
    while index < len(rows) and not any(c.strip() for c in rows[index]):
        index += 1
    if index + 1 >= len(rows):
        return b""
    head = rows[index]
    column_dimension = _stat_dimension(head[first])
    data_columns = [c for c in range(first + 1, len(head)) if head[c].strip() and head[c].strip() != head[first].strip()]
    if not data_columns:
        return b""
    header = rows[index + 1]
    row_columns = [c for c in range(first, data_columns[0]) if header[c].strip()]
    row_dimensions = [_stat_dimension(header[c]) for c in row_columns]
    section: Dict[str, Tuple[str, str, str]] = {}
    records = []
    previous = [("", "")] * len(row_columns)
    for row in rows[index + 2:]:
        if not any(row[c].strip() for c in row_columns) and not any(row[c].strip() for c in data_columns):
            break
        if not any(row[c].strip() for c in data_columns) and _stat_pair(row[first]):
            section.update(_stat_pair(row[first]))
            continue
        # merged cells of an outer row dimension are only filled in their first row
        keys = [_stat_code(row[c]) if row[c].strip() else previous[i] for i, c in enumerate(row_columns)]
        previous = keys
        for column in data_columns:
            records.append(({**fixed, **section}, keys, _stat_code(head[column]), row[column].strip()))
    if not records:
        return b""
    dimensions = records[0][0]
    ids = list(dimensions) + [d for d, _ in row_dimensions] + [column_dimension[0]]
    titles = {**{d: t for d, (t, _, _) in dimensions.items()}, **dict(row_dimensions), column_dimension[0]: column_dimension[1]}
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["STRUCTURE", "STRUCTURE_ID", "ACTION"] + [_both(d, titles[d]) for d in ids] + ["OBS_VALUE", "OBS_STATUS"])
    structure = _both(f"{agency}:{flow}({version})", title)
    for outer, keys, column_key, value in records:
        sections = [_both(outer[d][1], outer[d][2]) for d in dimensions]
        rows_out = [_both(c, l) for c, l in keys]
        writer.writerow(["dataflow", structure, "I"] + sections + rows_out + [_both(*column_key), value, ""])
    return out.getvalue().encode("utf-8")


def _both(code: str, label: str) -> str:
    return f"{code}: {label}" if label and label != code else code


def _stat_label(text: str) -> str:
    match = BOTH_CODE.match(text)
    return match.group(2) if match else text


def _stat_dimension(text: str) -> Tuple[str, str]:
    """'(REF_AREA) Reference area' or 'REF_AREA' -> ('REF_AREA', title); a name alone can't be matched."""
    text = text.strip()
    match = BOTH_CODE.match(text)
    dimension, title = (match.group(1), match.group(2)) if match else (text, text)
    if not IDENTIFIER.match(dimension):
        raise ProviderMessage(NAMES_ONLY)
    return RENAMED_DIMENSIONS.get(dimension, (dimension, title))


def _stat_code(text: str) -> Tuple[str, str]:
    match = BOTH_CODE.match(text.strip())
    return (match.group(1), match.group(2)) if match else (text.strip(), "")


def _stat_pair(text: str) -> Dict[str, Tuple[str, str, str]]:
    """'(SEX) Sex: (F) Female' or 'SEX: F' -> {'SEX': ('Sex', 'F', 'Female')}; {} for other text."""
    text = text.strip()
    match = BOTH_PAIR.match(text)
    if match:
        dimension, title, code, label = match.groups()
    else:
        match = IDENTIFIER_PAIR.match(text)
        if not match:
            return {}
        dimension, code = match.groups()
        title, label = dimension, ""
    dimension, title = RENAMED_DIMENSIONS.get(dimension, (dimension, title))
    return {dimension: (title, code, label)}
