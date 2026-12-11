from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Set

import pandas as pd

from make import ORDERED_TABLE_NAMES, get_all_table_definitions
from db import Database

DEFINITIONS: Dict[str, Dict[str, Any]] = get_all_table_definitions()

MAIN_TABLES: List[str] = ["daten", "indikatoren", "laender"]
# filled automatically by insert_current_nutzer(), never edited by hand
READ_ONLY_TABLES: Set[str] = {"nutzer"}

LABEL_COLUMNS: List[str] = ["name_{lang}", "name", "symbol_{lang}", "kuerzel"]
# only used when there is no name to follow, e.g. a country without names
FALLBACK_LABEL_COLUMNS: List[str] = ["iso3"]
LABEL_SEPARATOR: str = " · "
# tables too large to label completely for a few ids (the values): up to LAZY_LIMIT ids are looked up one by one,
# by primary key, before all rows are resolved at once
LAZY_TABLES: Set[str] = {"daten"}
LAZY_LIMIT: int = 200


def _period(value: Any) -> str:
    """Annual values are stored on 31 December and shown as the year."""
    value = pd.Timestamp(value)
    return str(value.year) if (value.month, value.day) == (12, 31) else value.strftime("%Y-%m-%d")


def table_groups() -> Dict[str, List[str]]:
    groups: Dict[str, List[str]] = {"group_main": [], "group_reference": [], "group_links": []}
    for table in ORDERED_TABLE_NAMES:
        if table in MAIN_TABLES:
            groups["group_main"].append(table)
        elif DEFINITIONS[table]["is_zo"]:
            groups["group_links"].append(table)
        else:
            groups["group_reference"].append(table)
    groups["group_main"].sort(key=MAIN_TABLES.index)
    return groups


def id_column(table: str) -> str:
    return f"{table}_id"


def fk_column(fk: Dict[str, Any]) -> str:
    return f"{fk['name']}_id"


def other_language(lang: str) -> str:
    return "en" if lang == "de" else "de"


def is_hidden_for_language(name: str, lang: str) -> bool:
    return name.endswith(f"_{other_language(lang)}")


@dataclass
class AttributeList:
    """An m:n relation of a table, stored in a *_zo link table."""

    name: str
    zo_table: str
    references: str
    main_fk: str   # column in the zo table pointing to the main table
    other_fk: str  # column in the zo table pointing to the referenced table


def attribute_lists(table: str) -> List[AttributeList]:
    result = []
    for alist in DEFINITIONS[table]["attribute_lists"]:
        zo_fks = DEFINITIONS[alist["zo_table"]]["foreign_keys"]
        main_fk = next(fk for fk in zo_fks if fk["references"] == table)
        other_fk = next(fk for fk in zo_fks if fk["references"] == alist["references"])
        result.append(
            AttributeList(
                name=alist["name"],
                zo_table=alist["zo_table"],
                references=alist["references"],
                main_fk=fk_column(main_fk),
                other_fk=fk_column(other_fk),
            )
        )
    return result


def zo_args(zo_table: str, values: Dict[str, int]) -> List[int]:
    """Arguments for insert_into_<zo>, in the order of the zo table's foreign keys."""
    return [values[fk_column(fk)] for fk in DEFINITIONS[zo_table]["foreign_keys"]]


class Labels:
    """Readable names for the ids of every table, resolved once per request."""

    def __init__(self, db: Database, lang: str):
        self.db = db
        self.lang = lang
        self._cache: Dict[str, Dict[int, str]] = {}
        self._single: Dict[str, Dict[int, Optional[str]]] = {}
        self._visiting: Set[str] = set()

    def of(self, table: str) -> Dict[int, str]:
        if table not in self._cache:
            self._visiting.add(table)
            self._cache[table] = self._resolve(table)
            self._visiting.discard(table)
        return self._cache[table]

    def label(self, table: str, id_: Optional[int]) -> str:
        if id_ is None or pd.isna(id_):
            return ""
        id_ = int(id_)
        if table in LAZY_TABLES and table not in self._cache:
            single = self._single.setdefault(table, {})
            if id_ not in single and len(single) < LAZY_LIMIT:
                single[id_] = self._label_of_one(table, id_)
            if id_ in single:
                return single[id_] or f"#{id_}"
        return self.of(table).get(id_, f"#{id_}")

    def _label_of_one(self, table: str, id_: int) -> Optional[str]:
        """The label of one current row, None if it doesn't exist or is deleted (like a missing id in `of`)."""
        df = self.db.fetch_df(
            f"SELECT * FROM tab_{table} WHERE {id_column(table)} = %s ORDER BY gueltig_seit DESC LIMIT 1;", [id_]
        )
        if df.empty or not df["ist_aktiv"][0]:
            return None
        self._visiting.add(table)
        try:
            return self.row_label(table, df.to_dict("records")[0])
        finally:
            self._visiting.discard(table)

    def _resolve(self, table: str) -> Dict[int, str]:
        df = self.db.current(table)
        return {int(row[id_column(table)]): self.row_label(table, row) for row in df.to_dict("records")}

    def row_label(self, table: str, row: Mapping[str, Any]) -> str:
        """Label of one row, also for rows that are no longer current (e.g. in the change history)."""
        definition = DEFINITIONS[table]
        columns = [c["name"] for c in definition["columns"]]

        # 1. a name-like column; a code with its description, e.g. "v – Vorläufiger Wert"
        if "kuerzel" in columns and "bezeichnung" in columns:
            return f"{row['kuerzel']} – {row['bezeichnung']}"
        for candidate in LABEL_COLUMNS:
            candidate = candidate.format(lang=self.lang)
            if candidate in columns:
                return str(row[candidate])

        # 2. a foreign key in the current language, e.g. laender -> laendernamen_de
        for fk in definition["foreign_keys"]:
            if fk["name"].endswith(f"_{self.lang}") and fk["references"] not in self._visiting:
                return self.label(fk["references"], row[fk_column(fk)])

        for candidate in FALLBACK_LABEL_COLUMNS:
            if candidate in columns:
                return str(row[candidate])

        # 3. the required foreign keys and the optional ones that are set (a value's breakdown value),
        #    plus the year or date if there is one
        parts = [
            fk for fk in definition["foreign_keys"]
            if (fk["not_null"] or not pd.isna(row[fk_column(fk)])) and fk["references"] not in self._visiting
        ]
        if parts:
            text = [self.label(fk["references"], row[fk_column(fk)]) for fk in parts]
            if "datum" in columns and row["datum"] is not None:
                text.append(_period(row["datum"]))
            return LABEL_SEPARATOR.join(text)

        # 4. just the id
        return f"#{int(row[id_column(table)])}"

    def choices(self, table: str) -> Dict[str, str]:
        """Options for a selectize input: id (as string) -> label, sorted by label."""
        items = sorted(self.of(table).items(), key=lambda item: item[1].lower())
        return {str(i): label for i, label in items}


def linked_ids(db: Database, alist: AttributeList, main_id: int) -> Dict[int, int]:
    """referenced id -> zo row id, for one row of the main table."""
    df = db.current(alist.zo_table)
    df = df[df[alist.main_fk] == main_id]
    return {int(o): int(z) for o, z in zip(df[alist.other_fk], df[id_column(alist.zo_table)])}


def blocking_references(db: Database, table: str, id_: int) -> List[str]:
    """Tables with current rows that still point to this row.

    The table's own attribute-list links don't count, they are deleted together with the row.
    """
    own_zo = {a.zo_table for a in attribute_lists(table)}
    result = []
    for other in ORDERED_TABLE_NAMES:
        if other in own_zo:
            continue
        for fk in DEFINITIONS[other]["foreign_keys"]:
            if fk["references"] != table:
                continue
            count = db.fetch_df(
                f"SELECT COUNT(*) AS n FROM view_{other}_aktuell WHERE {fk_column(fk)} = %s;",
                [id_],
            )["n"][0]
            if count:
                result.append(f"{other} ({count})")
    return result


# links deleted at most this long before or after their main row count as deleted together with it
LINKED_DELETE_WINDOW_SECONDS: int = 10


def restore_version(db: Database, table: str, id_: int, version: pd.Series) -> None:
    """Write an older version of a current row again as its newest version (through update_<t>)."""
    from forms import row_values

    db.call_proc(f"update_{table}", [id_] + row_values(table, version))


def restore_deleted(db: Database, table: str, id_: int) -> tuple[int, int]:
    """Recreate a deleted row from its last active version, with the m:n links deleted together with it.

    The procedures can't revive a deleted id, so the row comes back under a new id.
    Returns the new id and the number of restored links.
    """
    from forms import row_values

    history = db.history(table, id_)
    if history.empty or bool(history.iloc[-1]["ist_aktiv"]):
        raise ValueError(f"{table} {id_} is not deleted")
    deleted_at = pd.Timestamp(history.iloc[-1]["gueltig_seit"])
    last_active = history[history["ist_aktiv"].astype(bool)].iloc[-1]
    new_id = int(db.call_proc(f"insert_into_{table}", row_values(table, last_active) + [0])[-1])

    restored = 0
    window = pd.Timedelta(seconds=LINKED_DELETE_WINDOW_SECONDS)
    for alist in attribute_lists(table):
        deleted_links = db.deleted(alist.zo_table)
        deleted_links = deleted_links[deleted_links[alist.main_fk] == id_]
        for row in deleted_links.to_dict("records"):
            if abs(pd.Timestamp(row["gueltig_seit"]) - deleted_at) > window:
                continue
            links_history = db.history(alist.zo_table, int(row[id_column(alist.zo_table)]))
            active = links_history[links_history["ist_aktiv"].astype(bool)]
            if active.empty:
                continue
            link = active.iloc[-1].copy()
            link[alist.main_fk] = new_id
            db.call_proc(f"insert_into_{alist.zo_table}", row_values(alist.zo_table, link) + [0])
            restored += 1
    return new_id, restored
