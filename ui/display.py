from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

import colours
from db import Database
from i18n import field_title, t, table_title
from schema import DEFINITIONS, Labels, attribute_lists, fk_column, id_column, is_hidden_for_language

HIGHLIGHT_STYLE: Dict[str, str] = colours.cell_background(colours.BLUE_LIGHT)


@dataclass
class Field:
    column: str                       # column name in the database frame
    title: str
    references: Optional[str] = None  # set for foreign keys
    sql_type: Optional[str] = None    # set for plain columns


def visible_fields(table: str, lang: str) -> List[Field]:
    """Columns and foreign keys shown for the current language."""
    definition = DEFINITIONS[table]
    fields = [
        Field(c["name"], field_title(c["name"], lang), sql_type=c["type"])
        for c in definition["columns"]
        if not is_hidden_for_language(c["name"], lang)
    ]
    fields += [
        Field(fk_column(fk), field_title(fk["name"], lang), references=fk["references"])
        for fk in definition["foreign_keys"]
        if not is_hidden_for_language(fk["name"], lang)
    ]
    return fields


def format_value(field: Field, value: Any, labels: Labels) -> str:
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return ""
    if field.references:
        return labels.label(field.references, value)
    if field.sql_type in ("BOOLEAN", "BOOL"):
        return "✓" if value else ""
    return str(value)


def _timestamp(value: Any) -> str:
    return pd.Timestamp(value).strftime("%Y-%m-%d %H:%M:%S")


def table_frame(
    db: Database, table: str, df: pd.DataFrame, labels: Labels, lang: str, with_links: bool
) -> pd.DataFrame:
    """The rows of a table, ready to show: labels instead of ids, one language only."""
    fields = visible_fields(table, lang)
    out: Dict[str, List[Any]] = {t("col_id", lang): [int(i) for i in df[id_column(table)]]}

    for f in fields:
        out[f.title] = [format_value(f, v, labels) for v in df[f.column]]

    if with_links:
        for alist in attribute_lists(table):
            zo = db.current(alist.zo_table)
            names: Dict[int, List[str]] = {}
            for main_id, other_id in zip(zo[alist.main_fk], zo[alist.other_fk]):
                names.setdefault(int(main_id), []).append(labels.label(alist.references, other_id))
            out[table_title(alist.name, lang)] = [
                ", ".join(sorted(names.get(int(i), []))) for i in df[id_column(table)]
            ]

    out[t("col_changed_at", lang)] = [_timestamp(v) for v in df["gueltig_seit"]]
    out[t("col_changed_by", lang)] = [labels.label("nutzer", v) for v in df["ersteller_nutzer_id"]]
    return pd.DataFrame(out)


def history_frame(
    table: str, df: pd.DataFrame, labels: Labels, lang: str
) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
    """All versions of one row, oldest first, and styles highlighting the changed cells."""
    fields = visible_fields(table, lang)
    meta = [t("col_changed_at", lang), t("col_changed_by", lang), t("col_status", lang), t("col_changes", lang)]
    rows: List[List[Any]] = []
    styles: List[Dict[str, Any]] = []
    previous: Optional[pd.Series] = None

    for index, (_, version) in enumerate(df.iterrows()):
        changed = [
            position for position, f in enumerate(fields)
            if previous is not None and _differs(previous[f.column], version[f.column])
        ]
        if not version["ist_aktiv"]:
            status = t("status_deleted", lang)
        elif previous is None:
            status = t("status_created", lang)
        else:
            status = t("status_changed", lang)

        rows.append(
            [
                _timestamp(version["gueltig_seit"]),
                version["nutzer_name"] or "",
                status,
                ", ".join(fields[p].title for p in changed),
            ]
            + [format_value(f, version[f.column], labels) for f in fields]
        )
        if changed:
            styles.append(
                {"rows": [index], "cols": [len(meta) + p for p in changed], "style": HIGHLIGHT_STYLE}
            )
        previous = version

    frame = pd.DataFrame(rows, columns=meta + [f.title for f in fields])
    return frame, styles


def _differs(a: Any, b: Any) -> bool:
    a_missing = a is None or (not isinstance(a, str) and pd.isna(a))
    b_missing = b is None or (not isinstance(b, str) and pd.isna(b))
    if a_missing or b_missing:
        return a_missing != b_missing
    return a != b
