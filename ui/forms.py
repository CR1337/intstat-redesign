from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional, Set

import pandas as pd
from shiny import Inputs, ui

from i18n import field_title, t, table_title
from schema import DEFINITIONS, Labels, attribute_lists, fk_column


def column_input_id(name: str) -> str:
    return f"f_{name}"


def fk_input_id(name: str) -> str:
    return f"fk_{name}"


def alist_input_id(name: str) -> str:
    return f"al_{name}"


def varchar_length(sql_type: str) -> Optional[int]:
    if sql_type.startswith("VARCHAR(") and sql_type.endswith(")"):
        return int(sql_type[8:-1])
    return None


def _title(name: str, description: str, lang: str) -> ui.Tag:
    # the description from the table definition shows as a tooltip
    return ui.span(field_title(name, lang), title=description)


def _missing(value: Any) -> bool:
    return value is None or (not isinstance(value, str) and pd.isna(value))


def _column_input(column: Dict[str, Any], value: Any, lang: str) -> ui.Tag:
    input_id = column_input_id(column["name"])
    label = _title(column["name"], column["description"], lang)
    sql_type = column["type"]
    value = None if _missing(value) else value

    if sql_type == "DOUBLE":
        return ui.input_numeric(input_id, label, value=value, width="100%")
    if sql_type == "TINYINT UNSIGNED":
        return ui.input_numeric(input_id, label, value=value, min=0, max=255, step=1, width="100%")
    if sql_type in ("BOOLEAN", "BOOL"):
        return ui.input_checkbox(input_id, label, value=bool(value))
    if sql_type == "DATE":
        return ui.input_date(input_id, label, value=value, width="100%")

    length = varchar_length(sql_type) or 0
    text = "" if value is None else str(value)
    if length > 256:
        return ui.input_text_area(input_id, label, value=text, rows=4, width="100%")
    return ui.input_text(input_id, label, value=text, width="100%")


def form_fields(
    table: str,
    row: Optional[pd.Series],
    labels: Labels,
    lang: str,
    linked: Dict[str, Set[int]],
) -> List[ui.Tag]:
    """Inputs for every column, foreign key and attribute list of a table."""
    definition = DEFINITIONS[table]
    fields: List[ui.Tag] = []

    for column in definition["columns"]:
        value = None if row is None else row[column["name"]]
        fields.append(_column_input(column, value, lang))

    for fk in definition["foreign_keys"]:
        choices = labels.choices(fk["references"])
        if not fk["not_null"]:
            choices = {"": t("empty_option", lang), **choices}
        value = None if row is None else row[fk_column(fk)]
        selected = "" if _missing(value) else str(int(value))
        fields.append(
            ui.input_selectize(
                fk_input_id(fk["name"]),
                _title(fk["name"], fk["description"], lang),
                choices=choices,
                selected=selected or None,
                width="100%",
            )
        )

    for alist in attribute_lists(table):
        fields.append(
            ui.input_selectize(
                alist_input_id(alist.name),
                table_title(alist.name, lang),
                choices=labels.choices(alist.references),
                selected=[str(i) for i in linked.get(alist.name, set())],
                multiple=True,
                width="100%",
            )
        )

    return fields


@dataclass
class FormResult:
    values: List[Any] = field(default_factory=list)  # columns, then foreign keys
    linked: Dict[str, Set[int]] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)


def read_form(input: Inputs, table: str, lang: str) -> FormResult:
    """Parse and validate the form inputs into procedure arguments."""
    definition = DEFINITIONS[table]
    result = FormResult()

    for column in definition["columns"]:
        name, sql_type = column["name"], column["type"]
        raw = input[column_input_id(name)]()
        value: Any

        if sql_type in ("BOOLEAN", "BOOL"):
            value = int(bool(raw))
        elif sql_type == "DOUBLE":
            value = None if raw is None else float(raw)
        elif sql_type == "TINYINT UNSIGNED":
            value = None if raw is None else int(raw)
            if value is not None and not 0 <= value <= 255:
                result.errors.append(t("out_of_range", lang, field_title(name, lang), 0, 255))
        elif sql_type == "DATE":
            value = raw if isinstance(raw, date) else None
        else:
            value = raw if raw != "" else None
            length = varchar_length(sql_type)
            if value is not None and length is not None and len(value) > length:
                result.errors.append(t("too_long", lang, field_title(name, lang), length))

        if value is None and column["not_null"]:
            result.errors.append(t("required", lang, field_title(name, lang)))
        result.values.append(value)

    for fk in definition["foreign_keys"]:
        raw = input[fk_input_id(fk["name"])]()
        value = int(raw) if raw else None
        if value is None and fk["not_null"]:
            result.errors.append(t("required", lang, field_title(fk["name"], lang)))
        result.values.append(value)

    for alist in attribute_lists(table):
        raw = input[alist_input_id(alist.name)]() or ()
        result.linked[alist.name] = {int(v) for v in raw}

    return result


def row_values(table: str, row: pd.Series) -> List[Any]:
    """The values of an existing row in the same order and types as `read_form` produces."""
    definition = DEFINITIONS[table]
    values: List[Any] = []
    for column in definition["columns"]:
        value = row[column["name"]]
        if _missing(value):
            values.append(None)
        elif column["type"] in ("BOOLEAN", "BOOL"):
            values.append(int(bool(value)))
        elif column["type"] == "DOUBLE":
            values.append(float(value))
        elif column["type"] == "TINYINT UNSIGNED":
            values.append(int(value))
        else:
            values.append(value)
    for fk in definition["foreign_keys"]:
        value = row[fk_column(fk)]
        values.append(None if _missing(value) else int(value))
    return values
