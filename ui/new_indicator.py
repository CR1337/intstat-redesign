"""A new indicator for a provider's series (e.g. from Eurostat): suggestions, checks and saving. No Shiny.

The import page's wizard collects a `Draft` step by step. `suggest` fills it from the data (names and descriptions
in both languages, unit, decimal places, the source identifier), `problems` checks one step before the next, and
`save` writes the new topic and unit if wanted and then the indicator, all through the insert procedures.
"""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

import providers
from db import Database
from providers.base import Dataset
from schema import DEFINITIONS, fk_column

NEW: str = "new"
MAX_DECIMALS: int = 3
# the grey of topics without their own colour (as "Allgemeine Informationen")
DEFAULT_COLOUR: str = "#666666"
# dimensions that say how a value is measured or counted, not what it is about: they go into the unit, not the name
UNIT_DIMENSIONS: Tuple[str, ...] = ("unit", "unit_measure")  # Eurostat, OECD
# dimensions that never tell indicators apart
QUIET_DIMENSIONS: Tuple[str, ...] = ("freq", "indicator")  # the World Bank's indicator is the title already

# the steps of the wizard and the fields each one asks for
STEPS: List[Tuple[str, List[str]]] = [
    ("names", ["name_de", "name_en", "beschreibung_de", "beschreibung_en"]),
    ("placement", ["theme", "theme_de", "theme_en", "theme_colour", "breakdown"]),
    ("unit", ["unit", "unit_de", "unit_en", "unit_factor", "unit_base", "decimals", "factor"]),
    ("reference", ["reference"]),
]


@dataclass
class Draft:
    name_de: str = ""
    name_en: str = ""
    beschreibung_de: str = ""
    beschreibung_en: str = ""
    theme: str = ""            # themen_id, or NEW
    theme_de: str = ""
    theme_en: str = ""
    theme_colour: str = ""     # "#rrggbb", empty = grey
    breakdown: str = ""        # ugl_id, empty = none
    unit: str = ""             # einheiten_id, or NEW
    unit_de: str = ""
    unit_en: str = ""
    unit_factor: str = "1"
    unit_base: str = ""        # einheiten_id of the base unit, empty = none
    decimals: str = "0"
    factor: str = "1"
    reference: str = ""
    # the dimension whose codes become the breakdown values, if the indicator gets a breakdown
    breakdown_dimension: Optional[str] = None

    def update(self, values: Dict[str, Any]) -> None:
        for name, value in values.items():
            if hasattr(self, name):
                setattr(self, name, "" if value is None else str(value))

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Labels:
    """Title and code labels of a dataset in one language."""
    title: str
    dimensions: Dict[str, str] = field(default_factory=dict)  # id -> title
    codes: Dict[str, Dict[str, str]] = field(default_factory=dict)  # id -> code -> label


def labels_of(dataset: Dataset) -> Labels:
    return Labels(dataset.title, dict(dataset.dimensions), {d: dict(c) for d, c in dataset.codes.items()})


def suggest(
    dataset: Dataset, codes: Dict[str, str], by_language: Dict[str, Labels], values: Sequence[float],
    units: pd.DataFrame, breakdowns: pd.DataFrame,
) -> Draft:
    """A first draft from the series: codes are the chosen code per dimension (as on the import page).

    by_language: the dataset's labels per language ('de', 'en'); a missing language stays empty to fill in.
    units: view_einheiten_aktuell, to choose an existing unit with the same symbol. breakdowns: view_ugl_aktuell.
    """
    draft = Draft()
    for lang in ("de", "en"):
        labels = by_language.get(lang)
        if labels is None:
            continue
        name, description = _texts(dataset, codes, labels, lang)
        setattr(draft, f"name_{lang}", name[:256])
        setattr(draft, f"beschreibung_{lang}", description[:4096])
        unit = _unit_label(codes, labels)
        setattr(draft, f"unit_{lang}", unit[:64])
    draft.unit = _existing_unit(units, draft.unit_de, draft.unit_en) or (NEW if (draft.unit_de or draft.unit_en) else "")
    draft.decimals = str(suggest_decimals(values))
    # a dimension like partner countries with several codes: the indicator is probably broken down by it
    candidates = [d for d in dataset.breakdown_candidates() if len(dataset.codes.get(d, {})) > 1]
    if candidates and not breakdowns.empty:
        draft.breakdown = str(int(breakdowns.iloc[0]["ugl_id"]))
        draft.breakdown_dimension = candidates[0]
    draft.reference = reference(dataset, codes, draft)
    return draft


def reference(dataset: Dataset, codes: Dict[str, str], draft: Draft) -> str:
    """The source identifier that finds this series again; without the breakdown dimension, whose codes vary."""
    chosen = dict(codes)
    if draft.breakdown and draft.breakdown_dimension:
        chosen.pop(draft.breakdown_dimension, None)
    elif draft.breakdown:
        for dimension in dataset.breakdown_candidates():
            chosen.pop(dimension, None)
    return providers.reference(dataset, chosen)


def _distinguishing(dataset: Dataset, codes: Dict[str, str]) -> List[str]:
    """Dimensions whose chosen code tells this series apart from others of the dataset (not unit and frequency).

    A dimension the data were fetched filtered by counts too: at the provider it has more codes.
    """
    return [
        d for d in dataset.choice_dimensions()
        if d in codes and d not in UNIT_DIMENSIONS + QUIET_DIMENSIONS
        and (len(dataset.codes.get(d, {})) > 1 or d in dataset.filters)
    ]


def _texts(dataset: Dataset, codes: Dict[str, str], labels: Labels, lang: str) -> Tuple[str, str]:
    details = [(d, labels.codes.get(d, {}).get(codes[d], codes[d])) for d in _distinguishing(dataset, codes)]
    name = labels.title + (f" ({', '.join(label for _, label in details)})" if details else "")
    everything = [
        f"{labels.dimensions.get(d, d)}: {labels.codes.get(d, {}).get(c, c)}"
        for d, c in codes.items() if d not in QUIET_DIMENSIONS
    ]
    source = (f"Quelle: {providers.display_name(dataset.module, 'de')}, Datensatz {dataset.code}" if lang == "de"
              else f"Source: {providers.display_name(dataset.module, 'en')}, dataset {dataset.code}")
    description = ". ".join(part for part in [labels.title, "; ".join(everything), source] if part) + "."
    return name, description


def _unit_label(codes: Dict[str, str], labels: Labels) -> str:
    for dimension in UNIT_DIMENSIONS:
        if dimension in codes:
            return labels.codes.get(dimension, {}).get(codes[dimension], codes[dimension])
    return ""


def _existing_unit(units: pd.DataFrame, symbol_de: str, symbol_en: str) -> Optional[str]:
    for column, symbol in (("symbol_de", symbol_de), ("symbol_en", symbol_en)):
        if not symbol or units.empty:
            continue
        hits = units[units[column].astype(str).str.casefold() == symbol.casefold()]
        if not hits.empty:
            return str(int(hits.iloc[0]["einheiten_id"]))
    return None


def suggest_decimals(values: Sequence[float]) -> int:
    """The decimal places the values have, at most MAX_DECIMALS (0 for whole numbers)."""
    places = 0
    for value in values:
        if value is None or not math.isfinite(value):
            continue
        for k in range(MAX_DECIMALS + 1):
            if abs(round(value, k) - value) < 1e-9 * max(1.0, abs(value)):
                places = max(places, k)
                break
        else:
            return MAX_DECIMALS
    return places


# checks

def problems(
    step: str, draft: Draft, indicators: pd.DataFrame, themes: pd.DataFrame, units: pd.DataFrame,
) -> List[Tuple[str, str]]:
    """(field, message key) for everything that keeps a step from being finished; message keys are in i18n."""
    found: List[Tuple[str, str]] = []

    def required(name: str) -> None:
        if not str(getattr(draft, name)).strip():
            found.append((name, "wizard_required"))

    def unique(name: str, table: pd.DataFrame, column: str) -> None:
        value = str(getattr(draft, name)).strip().casefold()
        if value and not table.empty and (table[column].astype(str).str.strip().str.casefold() == value).any():
            found.append((name, "wizard_taken"))

    if step == "names":
        for name in ("name_de", "name_en"):
            required(name)
            unique(name, indicators, name)
    elif step == "placement":
        required("theme")
        if draft.theme == NEW:
            for name in ("theme_de", "theme_en"):
                required(name)
                unique(name, themes, name.replace("theme_", "name_"))
            if draft.theme_colour.strip() and _colour(draft.theme_colour) is None:
                found.append(("theme_colour", "wizard_bad_colour"))
    elif step == "unit":
        required("unit")
        if draft.unit == NEW:
            for name in ("unit_de", "unit_en"):
                required(name)
                unique(name, units, name.replace("unit_", "symbol_"))
            if draft.unit_factor.strip() and _number(draft.unit_factor) is None:
                found.append(("unit_factor", "wizard_bad_number"))
        decimals = _number(draft.decimals)
        if decimals is None or decimals != int(decimals) or not 0 <= decimals <= 255:
            found.append(("decimals", "wizard_bad_decimals"))
        if _number(draft.factor) is None:
            found.append(("factor", "wizard_bad_number"))
    elif step == "reference":
        if len(draft.reference) > 128:
            found.append(("reference", "wizard_too_long"))
    return found


def _number(text: str) -> Optional[float]:
    try:
        value = float(str(text).strip().replace(",", "."))
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _colour(text: str) -> Optional[Tuple[int, int, int]]:
    match = re.fullmatch(r"#?([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})", text.strip())
    return tuple(int(part, 16) for part in match.groups()) if match else None  # type: ignore[return-value]


# saving

def insert(db: Database, table: str, values: Dict[str, Any]) -> int:
    """insert_into_<table> with its arguments in the procedure's order (columns, then foreign keys); the new id.

    Columns missing from `values` get their default, foreign keys stay empty.
    """
    definition = DEFINITIONS[table]
    args: List[Any] = []
    for column in definition["columns"]:
        default = column.get("default")
        if isinstance(default, str):
            default = default.strip("'")
        args.append(values.get(column["name"], default))
    for fk in definition["foreign_keys"]:
        args.append(values.get(fk_column(fk)))
    return int(db.call_proc(f"insert_into_{table}", args + [0])[-1])


def save(db: Database, draft: Draft) -> int:
    """Creates the new topic and unit if asked for, then the indicator; the indicator's id.

    Each insert is its own transaction (as every procedure): a failing indicator leaves a new topic or unit behind,
    which the steps' checks make unlikely.
    """
    theme = draft.theme
    if theme == NEW:
        r, g, b = _colour(draft.theme_colour) or _colour(DEFAULT_COLOUR)  # type: ignore[misc]
        theme = str(insert(db, "themen", {
            "name_de": draft.theme_de.strip(), "name_en": draft.theme_en.strip(), "farbe_r": r, "farbe_g": g, "farbe_b": b,
        }))
    unit = draft.unit
    if unit == NEW:
        unit = str(insert(db, "einheiten", {
            "symbol_de": draft.unit_de.strip(), "symbol_en": draft.unit_en.strip(),
            "faktor": _number(draft.unit_factor) if draft.unit_factor.strip() else 1.0,
            "basis_einheiten_id": int(draft.unit_base) if draft.unit_base else None,
        }))
    return insert(db, "indikatoren", {
        "name_de": draft.name_de.strip(), "name_en": draft.name_en.strip(),
        "beschreibung_de": draft.beschreibung_de.strip(), "beschreibung_en": draft.beschreibung_en.strip(),
        "dezimalstellen": int(_number(draft.decimals) or 0), "faktor": _number(draft.factor),
        "quellen_indikatoren_id": draft.reference.strip() or None,
        "themen_id": int(theme), "einheiten_id": int(unit),
        "untergliederungen_id": int(draft.breakdown) if draft.breakdown else None,
    })
