"""Bulk archives too large to read whole: the World Bank's WDI download (WDI_CSV.zip, 270 MB) and FAOSTAT's trade
matrices (TCL, TM: up to 400 MB, the CSV inside 8 GB). No database, no Shiny.

A provider module that knows such an archive offers `open_bulk(path, filename) -> Optional[Bulk]`. Opening reads only
the small code lists in the archive (the dimensions and their codes with labels), never the data; `Bulk.read` then
streams the data file once and keeps only the rows of the chosen codes, giving the same Dataset a downloaded file
gives. `providers.open_bulk` tries the modules for files over `threshold()` bytes; smaller files are read whole as
before.

The data are filtered with pyarrow's streaming CSV reader, block by block, as text: the codes are compared as they are
written in the file, so nothing is converted that is not kept. More than MAX_VALUES rows are refused (TooLarge).
"""
from __future__ import annotations

import io
import os
from dataclasses import dataclass, field
from typing import BinaryIO, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pcsv

from providers import api
from providers.base import Dataset

# files above this are opened lazily if a provider knows them as a bulk archive; INTSTAT_BULK_BYTES changes it
DEFAULT_THRESHOLD: int = 100 * 1024 * 1024
# more rows than this are not handed to the import (the same guard as the FAO API)
MAX_VALUES: int = 2_000_000
# pyarrow parses the CSV in blocks of this size; small blocks keep the memory low (measured: 4 MB ≈ as fast as 32 MB)
BLOCK_BYTES: int = 4 * 1024 * 1024
# how fast the data file is read through, for the time the page announces (measured: the 8 GB CSV of TM in 20–30 s)
BYTES_PER_SECOND: int = 300 * 1024 * 1024

Choices = Dict[str, Sequence[str]]


def threshold() -> int:
    """The size from which a file is opened as a bulk archive (bytes)."""
    try:
        return int(os.environ.get("INTSTAT_BULK_BYTES", DEFAULT_THRESHOLD))
    except ValueError:
        return DEFAULT_THRESHOLD


@dataclass
class Bulk:
    """An opened bulk archive: what can be chosen, and reading the chosen rows.

    structure: the dimensions with their codes and labels, from the code lists in the archive (the geo dimension
    included). single: dimensions of which exactly one code must be chosen (the WDI's indicator: one indicator is one
    World Bank dataset). groups: an optional group label per code (the WDI's topics), for long lists.
    """
    provider: str
    path: str
    filename: str
    file_format: str
    structure: api.Structure
    reader: Callable[[Choices, Optional[int]], Dataset]
    estimator: Callable[[Choices, Optional[int]], Optional[int]]
    single: Tuple[str, ...] = ()
    groups: Dict[str, Dict[str, str]] = field(default_factory=dict)
    data_bytes: int = 0  # the uncompressed size of the data file

    def missing(self, choices: Choices) -> List[str]:
        """Dimensions that need exactly one code and have none (or several)."""
        return [d for d in self.single if len(choices.get(d) or ()) != 1]

    def estimate(self, choices: Choices, since: Optional[int]) -> Optional[int]:
        """An upper bound (or a fair guess) of the values the choice reads."""
        return self.estimator(choices, since)

    def read(self, choices: Choices, since: Optional[int]) -> Dataset:
        """The chosen rows as a Dataset; NoData without any, TooLarge above MAX_VALUES."""
        if self.missing(choices):
            raise ValueError("choose one code of " + ", ".join(self.missing(choices)))
        dataset = self.reader(choices, since)
        dataset.origin = self.filename
        return dataset


class Counting(io.RawIOBase):
    """A stream that reports how much of it was read (to the hook of api.reporting), for the progress bar."""

    def __init__(self, stream: BinaryIO, total: int, stage: str = "read"):
        super().__init__()
        self.stream = stream
        self.total = max(1, total)
        self.done = 0
        self.stage = stage
        self._reported = -1.0
        # pyarrow reads from threads of its own, which don't see the caller's context: the hook is taken now
        self._hook = api.progress_hook()

    def readable(self) -> bool:
        return True

    def read(self, n: int = -1) -> bytes:
        data = self.stream.read(n)
        self.done += len(data)
        share = min(1.0, self.done / self.total)
        if share - self._reported >= 0.005 or share >= 1.0:
            self._reported = share
            if self._hook is not None:
                self._hook(self.stage, share, self.done)
        return data

    def readinto(self, buffer) -> int:
        data = self.read(len(buffer))
        buffer[:len(data)] = data
        return len(data)

    def close(self) -> None:
        self.stream.close()
        super().close()


def filter_csv(
    open_stream: Callable[[], BinaryIO], header: List[str], wanted: Dict[str, Iterable[str]], *,
    columns: Optional[List[str]] = None, since_column: Optional[str] = None, since: Optional[int] = None,
    max_rows: int = MAX_VALUES,
) -> pd.DataFrame:
    """The rows of a CSV whose columns have one of the wanted texts (all of them must agree), as text.

    open_stream: opens the CSV from the start (the header line included; header gives its column names). columns:
    the columns to keep (default all). since_column: a year column, compared by its first four characters, so
    '20002002' (a three-year average) counts as 2000. The file is tried as UTF-8, then as Windows-1252.
    """
    for encoding in ("utf8", "cp1252"):
        try:
            return _filter(open_stream, header, wanted, columns, since_column, since, max_rows, encoding)
        except pa.ArrowInvalid as e:
            if "utf8" not in str(e).lower() and "utf-8" not in str(e).lower():
                raise
    raise api.FormatChanged("unknown encoding")


def _filter(open_stream, header, wanted, columns, since_column, since, max_rows, encoding) -> pd.DataFrame:
    keep = list(columns or header)
    needed = list(dict.fromkeys(keep + [c for c in wanted if wanted[c] is not None] + ([since_column] if since_column else [])))
    sets = {c: pa.array(sorted({str(v) for v in values}), pa.string()) for c, values in wanted.items() if values is not None}
    parts: List[pa.Table] = []
    rows = 0
    with open_stream() as stream:
        reader = pcsv.open_csv(
            stream,
            read_options=pcsv.ReadOptions(column_names=header, skip_rows=1, block_size=BLOCK_BYTES, encoding=encoding,
                                          use_threads=False),
            convert_options=pcsv.ConvertOptions(column_types={c: pa.string() for c in needed}, include_columns=needed,
                                                strings_can_be_null=False, quoted_strings_can_be_null=False),
        )
        for batch in reader:
            mask = None
            for column, values in sets.items():
                hit = pc.is_in(batch.column(column), value_set=values)
                mask = hit if mask is None else pc.and_(mask, hit)
            if since_column and since:
                recent = pc.greater_equal(pc.utf8_slice_codeunits(batch.column(since_column), 0, 4), f"{int(since):04d}")
                mask = recent if mask is None else pc.and_(mask, recent)
            kept = batch if mask is None else batch.filter(mask)
            if kept.num_rows:
                rows += kept.num_rows
                if rows > max_rows:
                    raise api.TooLarge(f"> {max_rows:,} values")
                parts.append(pa.Table.from_batches([kept]).select(keep))
    if not parts:
        return pd.DataFrame(columns=keep, dtype=str)
    return pa.concat_tables(parts).to_pandas()
