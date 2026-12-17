"""The common form of a provider file, independent of its format."""
from __future__ import annotations

from dataclasses import dataclass, field
from types import ModuleType
from typing import Dict, List, Optional, Sequence

import pandas as pd


class ProviderMessage(ValueError):
    """An error answer of the provider saved as a file (e.g. Eurostat's {"error": …}); its text is meant for people."""


@dataclass
class Dataset:
    """A provider file: one row per observation in `observations`.

    observations: one column per dimension (codes), plus `period` (text as in the file), `value` (float, NaN when
    missing) and `flag` (the observation flags, '' for none).
    """
    provider: str
    file_format: str
    code: str
    title: str
    updated: str
    dimensions: Dict[str, str]  # id -> title, in file order, without the time dimension
    codes: Dict[str, Dict[str, str]]  # dimension id -> code -> label (the code itself when the file has no labels)
    observations: pd.DataFrame
    geo: Optional[str] = None  # the dimension with the reporting countries
    notes: List[str] = field(default_factory=list)
    origin: str = ""  # the file name, or the address the data were fetched from
    filters: Dict[str, List[str]] = field(default_factory=dict)  # codes the data were fetched with (API only)
    language: str = ""  # the language of the labels, if known (API only)

    @property
    def module(self) -> ModuleType:
        import providers
        return providers.PROVIDERS[self.provider]

    def choice_dimensions(self) -> List[str]:
        """Dimensions to choose one code of: all but the countries."""
        return [d for d in self.dimensions if d != self.geo]

    def default_code(self, dimension: str) -> str:
        """The provider's usual choice (e.g. annual data, totals), else the code with the most values."""
        codes = self.codes[dimension]
        for code in self.module.PREFERRED_CODES.get(dimension, ()):
            if code in codes:
                return code
        filled = self.observations.loc[self.observations["value"].notna(), dimension].value_counts()
        return str(filled.index[0]) if len(filled) else next(iter(codes))

    def breakdown_candidates(self) -> List[str]:
        return [d for d in self.choice_dimensions() if d in self.module.BREAKDOWN_DIMENSIONS]


def make_dataset(
    provider: str, geo_dimensions: Sequence[str], file_format: str, code: str, title: str, updated: str,
    dimensions: Dict[str, str], long: pd.DataFrame, codes: Dict[str, Dict[str, str]],
) -> Dataset:
    """A Dataset from the long table of a reader: drops cells without value and flag, completes the code lists.

    long: one column per dimension, `period`, `value` (float) and `flag`. A `freq` dimension with codes other than A
    (annual) adds the note 'not_annual'.
    """
    # cells without value and flag (':' in TSV, absent in SDMX-CSV) carry nothing; dropping them halves big TSV files
    long["flag"] = long["flag"].fillna("").astype(str)
    long = long[long["value"].notna() | (long["flag"] != "")].reset_index(drop=True)
    for dimension in dimensions:
        long[dimension] = long[dimension].astype(str).str.strip()
        known = codes.setdefault(dimension, {})
        for value in long[dimension].unique():
            known.setdefault(value, value)
        # the codes in file order, labels kept
        codes[dimension] = {c: known[c] for c in dict.fromkeys(long[dimension])}
    long["period"] = long["period"].astype(str).str.strip()
    geo = next((d for d in geo_dimensions if d in dimensions), None)
    notes = []
    frequency = next((d for d in ("freq", "frequency") if d in dimensions), None)
    if frequency and set(codes[frequency]) - {"A"}:
        notes.append("not_annual")
    return Dataset(
        provider=provider, file_format=file_format, code=code, title=title, updated=updated,
        dimensions=dimensions, codes=codes, observations=long[list(dimensions) + ["period", "value", "flag"]], geo=geo,
        notes=notes,
    )
