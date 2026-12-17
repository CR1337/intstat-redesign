"""Import files of data providers: Eurostat, OECD, World Bank (WDI), IMF, ILOSTAT, FAO (FAOSTAT), WHO (GHO). No database,
no Shiny.

A provider module offers:
- `detect(content, filename) -> bool`: whether the file is one of its downloads,
- `read(content, filename) -> Dataset`: the file as observations with their dimensions,
- `country_code(code) -> Optional[str]`: the ISO 3166 alpha-2 code of a geo code, None for aggregates and regions,
- `FLAGS`, `DEFAULT_FOOTNOTES`: the meaning of the observation flags and the footnote (metadaten.kuerzel) each one
  becomes by default,
- `NAME`, `SOURCE_NAMES` (short names of its source in quellen), `LICENCE` (the name of its licence in lizenzen),
  `GEO_DIMENSIONS`, `BREAKDOWN_DIMENSIONS`, `PREFERRED_CODES`.

The import page turns a Dataset into the same rows as an ordinary file (`to_long`), so preview, checks and saving are
shared with it.
"""
from __future__ import annotations

import gzip
import io
import math
import re
import zipfile
from dataclasses import dataclass
from types import ModuleType
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from providers import eurostat, excel, fao, ilo, imf, oecd, who, worldbank
from providers.base import Dataset

PROVIDERS: Dict[str, ModuleType] = {
    "eurostat": eurostat, "oecd": oecd, "worldbank": worldbank, "imf": imf, "ilo": ilo, "fao": fao, "who": who,
}
ANNUAL = re.compile(r"^\d{4}$")


def unpack(content: bytes) -> bytes:
    """Compressed downloads: gzip (Eurostat's …tsv.gz) or a ZIP (the World Bank's data file with two metadata files).

    From a ZIP the data file is taken: not a metadata file (the World Bank's Metadata_…csv, DataBank's
    '…_Series - Metadata.csv'), preferably one named API_…, else the largest.
    """
    if content[:2] == b"\x1f\x8b":
        return gzip.decompress(content)
    if content[:4] == b"PK\x03\x04":
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if "[Content_Types].xml" in archive.namelist():
                return content  # an Excel workbook (.xlsx) is a ZIP too, but no archive of files
            names = [n for n in archive.namelist() if not n.endswith("/") and "metadata" not in n.split("/")[-1].lower()]
            if not names:
                return content
            names.sort(key=lambda n: (not n.split("/")[-1].startswith("API_"), -archive.getinfo(n).file_size))
            return archive.read(names[0])
    return content


def read(content: bytes, filename: str) -> Optional[Dataset]:
    """The file as a Dataset, or None if no provider recognises it (then it is an ordinary import file)."""
    content = unpack(content)
    if excel.is_workbook(content):
        # a provider's Excel download (Eurostat, OECD, World Bank …); see providers.excel
        dataset = excel.read(content, filename)
        if dataset is not None:
            dataset.origin = filename
        return dataset
    for module in PROVIDERS.values():
        if module.detect(content, filename):
            dataset = module.read(content, filename)
            dataset.origin = filename
            return dataset
    return None


def open_bulk(path: str, filename: str, min_bytes: Optional[int] = None):
    """A file too large to read whole that a provider knows as a bulk archive (the World Bank's WDI_CSV.zip, FAOSTAT's
    trade matrices) as a providers.bulk.Bulk, opened lazily: only its code lists are read. None for every other file,
    and for files under `min_bytes` (default bulk.threshold()), which `read` reads whole as before.
    """
    import os

    from providers import bulk

    if os.path.getsize(path) < (bulk.threshold() if min_bytes is None else min_bytes):
        return None
    for module in PROVIDERS.values():
        opener = getattr(module, "open_bulk", None)
        opened = opener(path, filename) if opener else None
        if opened is not None:
            return opened
    return None


def display_name(module: ModuleType, lang: str) -> str:
    """The provider's name in the UI language (Weltbank, World Bank)."""
    return getattr(module, "NAMES", {}).get(lang, module.NAME)


def read_as(provider: str, content: bytes, filename: str) -> Dataset:
    """Data known to come from `provider` (fetched from its API), read by its module without recognising them first.

    The OECD's API also carries dataflows of other agencies (e.g. ESTAT), which a file would be taken for.
    """
    dataset = PROVIDERS[provider].read(unpack(content), filename)
    dataset.origin = filename
    return dataset


def reference(dataset: Dataset, choices: Dict[str, str]) -> str:
    """Text for indikatoren.quellen_indikatoren_id that preselects this indicator and these codes next time.

    E.g. 'nama_10_gdp?na_item=B1GQ&unit=CP_MEUR'. Dimensions with only one code are left out, unless the data were
    fetched filtered by it: then the one code was a choice.
    """
    parts = [
        f"{d}={c}" for d, c in sorted(choices.items())
        if len(dataset.codes.get(d, {})) > 1 or d in dataset.filters
    ]
    return dataset.code + ("?" + "&".join(parts) if parts else "")


def parse_reference(text: Optional[str]) -> Tuple[str, Dict[str, str]]:
    """'nama_10_gdp?unit=CP_MEUR&na_item=B1GQ' -> ('nama_10_gdp', {'unit': 'CP_MEUR', 'na_item': 'B1GQ'})."""
    text = (text or "").strip()
    code, _, query = text.partition("?")
    choices = {}
    for part in query.split("&"):
        name, _, value = part.partition("=")
        if name.strip() and value.strip():
            choices[name.strip().lower()] = value.strip()
    return code.strip().lower(), choices


# changes at the provider a source identifier may no longer fit; see `resolve`
RENAMED_DIMENSION = "renamed_dimension"  # the code now lives in another dimension: followed
RENAMED_CODE = "renamed_code"  # the code differs only in upper/lower case: followed
GONE_DIMENSION = "gone_dimension"  # neither the dimension nor its code exist any more: left out
GONE_CODE = "gone_code"  # the dimension exists, the code not: the series can't be found
ADJUSTED = (RENAMED_DIMENSION, RENAMED_CODE)


@dataclass
class Change:
    kind: str
    dimension: str
    code: str
    now: str = ""  # the new dimension or code, for the adjusted kinds


def resolve(codes: Dict[str, Dict[str, str]], choices: Dict[str, str]) -> Tuple[Dict[str, str], List[Change]]:
    """The codes of a source identifier fitted to the dimensions and codes the provider has now.

    codes: dimension -> code -> label, of the dataset's structure or a file. A dimension that no longer exists is
    followed to the one dimension that has its code now (renamed, e.g. unit → unit_measure); a code that differs
    only in case is followed too. What can't be followed is left out and reported, GONE_CODE means the series the
    identifier names isn't there any more.
    """
    resolved: Dict[str, str] = {}
    changes: List[Change] = []
    taken = {d for d in choices if d in codes}
    for dimension, code in choices.items():
        if dimension in codes:
            if code in codes[dimension]:
                resolved[dimension] = code
                continue
            same = [c for c in codes[dimension] if c.casefold() == code.casefold()]
            if len(same) == 1:
                resolved[dimension] = same[0]
                changes.append(Change(RENAMED_CODE, dimension, code, same[0]))
            else:
                changes.append(Change(GONE_CODE, dimension, code))
            continue
        holders = [d for d, known in codes.items() if d not in taken and code in known]
        if len(holders) == 1:
            resolved[holders[0]] = code
            taken.add(holders[0])
            changes.append(Change(RENAMED_DIMENSION, dimension, code, holders[0]))
        else:
            changes.append(Change(GONE_DIMENSION, dimension, code))
    return resolved, changes


def reference_drift(
    codes: Dict[str, Dict[str, str]], dataset_code: str, references: Dict[int, Optional[str]],
) -> Dict[int, List[Change]]:
    """Indicators naming this dataset whose source identifier no longer fits its dimensions and codes."""
    result = {}
    for indicator_id, text in references.items():
        code, choices = parse_reference(text)
        if code != dataset_code.lower():
            continue
        _, changes = resolve(codes, choices)
        if changes:
            result[indicator_id] = changes
    return result


def matching_indicators(dataset: Dataset, references: Dict[int, Optional[str]]) -> List[Tuple[int, Dict[str, str]]]:
    """Indicators whose source identifier names this dataset, with the codes it names, fitted to the file.

    Renamed dimensions and codes are followed (`resolve`), dimensions that are gone left out. The most specific match
    comes first; an indicator whose codes don't occur in the file doesn't match.
    """
    result = []
    for indicator_id, text in references.items():
        code, choices = parse_reference(text)
        if code != dataset.code.lower():
            continue
        resolved, changes = resolve(dataset.codes, choices)
        if not any(c.kind == GONE_CODE for c in changes):
            result.append((indicator_id, resolved))
    return sorted(result, key=lambda item: -len(item[1]))


def indicator_for(dataset: Dataset, references: Dict[int, Optional[str]], chosen: Dict[str, str]) -> Optional[int]:
    """The indicator whose source identifier names this dataset and agrees with the chosen series.

    chosen: the code per dimension the series is cut by (dimensions missing from it, e.g. the breakdown, are not
    compared). The most specific agreeing indicator wins; None if no indicator names the dataset this way.
    """
    for indicator_id, codes in matching_indicators(dataset, references):
        if all(chosen.get(d, c) == c for d, c in codes.items()):
            return indicator_id
    return None


def referenced_datasets(references: Dict[int, Optional[str]]) -> Dict[str, Dict[str, List[str]]]:
    """Dataset code -> dimension -> codes, from all indicators' source identifiers.

    Fetching a dataset with these codes brings the series of every indicator that names it in one request.
    """
    result: Dict[str, Dict[str, List[str]]] = {}
    for text in references.values():
        code, choices = parse_reference(text)
        if not code:
            continue
        dimensions = result.setdefault(code, {})
        for dimension, value in choices.items():
            if value not in dimensions.setdefault(dimension, []):
                dimensions[dimension].append(value)
    return result


def to_long(dataset: Dataset, choices: Dict[str, str], breakdown: Optional[str] = None, factor: float = 1.0) -> pd.DataFrame:
    """The observations of one series per country as import rows.

    choices: one code for every dimension except the countries and `breakdown` (whose codes become the breakdown
    values, e.g. partner countries). The columns are those of importing.to_long plus
    `match_key` (the code to look up the country by, None for aggregates), `flag` and `problem`
    ('aggregate', 'not_annual' or '').
    """
    df = dataset.observations
    mask = pd.Series(True, index=df.index)
    for dimension, code in choices.items():
        if dimension != breakdown and dimension in df:
            mask &= df[dimension] == code
    df = df[mask]
    to_iso = dataset.module.country_code
    geo = df[dataset.geo].astype(str) if dataset.geo else pd.Series("", index=df.index)
    keys = geo.map(lambda code: to_iso(code))
    partners = df[breakdown].astype(str).map(lambda code: to_iso(code)) if breakdown else None
    # aggregates as reporter or as partner (EU27_2020, rest of the world) are no countries
    aggregate = keys.isna() | (partners.isna() if partners is not None else False)
    annual = df["period"].str.match(ANNUAL)
    problem = np.where(aggregate, "aggregate", np.where(annual, "", "not_annual"))
    long = pd.DataFrame(
        {
            "row": range(1, len(df) + 1),
            "country_raw": [_with_label(dataset, dataset.geo, c) for c in geo],
            "match_key": keys.values,
            "breakdown_raw": (
                [p or c for p, c in zip(partners, df[breakdown].astype(str))] if breakdown else [None] * len(df)
            ),
            "year_raw": df["period"].values,
            "value_raw": [_text(v * factor) for v in df["value"]],
            "flag": df["flag"].values,
            "problem": problem,
        }
    )
    return long.reset_index(drop=True)


def countries_in(dataset: Dataset) -> List[Tuple[str, Optional[str]]]:
    """Every reporting country with a value, whatever series is chosen: (its text in the import rows, the code to look
    it up by). Aggregates have None as code."""
    df = dataset.observations
    if not dataset.geo:
        return []
    codes = sorted(df.loc[df["value"].notna(), dataset.geo].astype(str).unique())
    return [(_with_label(dataset, dataset.geo, c), dataset.module.country_code(c)) for c in codes]


def breakdown_values_in(dataset: Dataset, dimension: str) -> List[str]:
    """The breakdown values of a dimension as the import rows carry them (a partner's ISO code, else the code);
    aggregates (rest of the world) are left out, they are skipped anyway."""
    df = dataset.observations
    codes = sorted(df.loc[df["value"].notna(), dimension].astype(str).unique())
    return sorted({key for key in (dataset.module.country_code(c) for c in codes) if key})


def _with_label(dataset: Dataset, dimension: Optional[str], code: str) -> str:
    label = dataset.codes.get(dimension or "", {}).get(code, code)
    return code if label == code else f"{code} – {label}"


def _text(value: float) -> str:
    """A number as text with a decimal point (as importing.parse_value expects), '' when missing.

    Rounded to 12 significant digits, so a unit factor doesn't add binary noise such as 8.914300000000001.
    """
    if value is None or not math.isfinite(value):
        return ""
    return f"{float(f'{value:.12g}'):.12g}" if abs(value) < 1e15 else repr(value)


def flags_in(rows: pd.DataFrame) -> List[str]:
    """The single flag letters that occur, e.g. 'ep' counts as 'e' and 'p'."""
    letters = set("".join(str(f) for f in rows["flag"].dropna()))
    return sorted(letter for letter in letters if letter.strip())


def suggest_factor(new: Sequence[float], old: Sequence[float]) -> Optional[float]:
    """A power of ten that brings the file's values to the unit in the database, from pairs of the same value.

    None when there are no pairs or the values already fit (or differ by much less than a power of ten).
    """
    ratios = [o / n for n, o in zip(new, old) if n and o and math.isfinite(n) and math.isfinite(o) and o / n > 0]
    if len(ratios) < 3:
        return None
    exponent = round(math.log10(float(np.median(ratios))))
    return None if exponent == 0 else 10.0 ** exponent
