"""Breakdowns (Untergliederungen): indicators with several values per country and date, e.g. one per partner country.

A series is an indicator plus, for an indicator with a breakdown, one breakdown value. Every page that shows an
indicator puts `selector` next to it; it renders nothing for indicators without a breakdown. `current` turns the
choice into the `breakdown` argument of `queries.values`.
"""
from typing import Any, Dict, Optional

import pandas as pd
from shiny import Inputs, req, ui

import queries
from db import Database
from help import labelled
from i18n import t
from schema import Labels

# choice for "every breakdown value together", only where a page can combine them (e.g. coverage)
ANY_CHOICE: str = "any"


def of_indicator(row: Optional[pd.Series]) -> Optional[int]:
    """The breakdown (ugl id) of an indicator row from queries.indicators, None if it has none."""
    if row is None or pd.isna(row.get("untergliederungen_id")):
        return None
    return int(row["untergliederungen_id"])


def value_choices(db: Database, labels: Labels, ugl_id: int) -> Dict[str, str]:
    """All values of a breakdown, id (as string) -> label, sorted by label."""
    ids = db.fetch_df(
        "SELECT ugl_werte_id FROM view_ugl_werte_aktuell WHERE untergliederungen_id = %s;", [int(ugl_id)]
    )["ugl_werte_id"]
    return dict(sorted(((str(int(i)), labels.label("ugl_werte", i)) for i in ids), key=lambda item: item[1].lower()))


def title(labels: Labels, ugl_id: int, lang: str) -> str:
    return f"{t('breakdown', lang)}: {labels.label('ugl', ugl_id)}"


def selector(
    input_id: str,
    db: Database,
    labels: Labels,
    row: Optional[pd.Series],
    lang: str,
    selected: Any = None,
    any_choice: bool = False,
    multiple: bool = False,
) -> Optional[ui.Tag]:
    """The breakdown values of the indicator in `row`, or nothing if it has no breakdown."""
    ugl_id = of_indicator(row)
    if ugl_id is None:
        return None
    choices = value_choices(db, labels, ugl_id)
    if multiple:
        selected = [s for s in (selected or []) if s in choices]
        return ui.input_selectize(
            input_id, labelled(title(labels, ugl_id, lang), "breakdown", lang), choices, selected=selected, multiple=True,
            width="100%",
            options={"placeholder": t("all", lang), "plugins": ["remove_button"]},
        )
    if any_choice:
        choices = {ANY_CHOICE: t("breakdown_any", lang), **choices}
    if selected is not None and str(selected) in choices:
        selected = str(selected)
    else:
        selected = next(iter(choices), None)
    return ui.input_selectize(
        input_id, labelled(title(labels, ugl_id, lang), "breakdown", lang), choices, selected=selected, width="100%",
    )


def current(input: Inputs, input_id: str, row: Optional[pd.Series]) -> queries.Breakdown:
    """The `breakdown` argument for queries.values. Waits (req) until the selector of a broken-down indicator exists."""
    if of_indicator(row) is None:
        return queries.WITHOUT_BREAKDOWN
    value = input[input_id]()
    req(value)
    return queries.ANY_BREAKDOWN if value == ANY_CHOICE else int(value)


def chosen_values(input: Inputs, input_id: str, row: Optional[pd.Series]) -> Optional[list]:
    """For a multiple selector: the chosen breakdown value ids, None for all of them."""
    if of_indicator(row) is None:
        return None
    try:
        values = input[input_id]()
    except Exception:
        return None
    return [int(v) for v in values] if values else None


def series_name(name: str, breakdown: queries.Breakdown, labels: Labels) -> str:
    """'Warenexporte (Frankreich)' for one breakdown value, just the indicator name otherwise."""
    if isinstance(breakdown, int):
        return f"{name} ({labels.label('ugl_werte', breakdown)})"
    return name
