from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set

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
        return self.of(table).get(int(id_), f"#{int(id_)}")

    def _resolve(self, table: str) -> Dict[int, str]:
        definition = DEFINITIONS[table]
        df = self.db.current(table)
        ids = [int(i) for i in df[id_column(table)]]
        columns = [c["name"] for c in definition["columns"]]

        # 1. a name-like column
        for candidate in LABEL_COLUMNS:
            candidate = candidate.format(lang=self.lang)
            if candidate in columns:
                return dict(zip(ids, df[candidate].astype(str)))

        # 2. a foreign key in the current language, e.g. laender -> laendernamen_de
        for fk in definition["foreign_keys"]:
            if fk["name"].endswith(f"_{self.lang}") and fk["references"] not in self._visiting:
                return {
                    i: self.label(fk["references"], v)
                    for i, v in zip(ids, df[fk_column(fk)])
                }

        for candidate in FALLBACK_LABEL_COLUMNS:
            if candidate in columns:
                return dict(zip(ids, df[candidate].astype(str)))

        # 3. the required foreign keys, plus the date if there is one
        parts = [
            fk for fk in definition["foreign_keys"]
            if fk["not_null"] and fk["references"] not in self._visiting
        ]
        if parts:
            result = {}
            for row_index, i in enumerate(ids):
                row = df.iloc[row_index]
                text = [self.label(fk["references"], row[fk_column(fk)]) for fk in parts]
                if "datum" in columns:
                    text.append(str(row["datum"]))
                result[i] = LABEL_SEPARATOR.join(text)
            return result

        # 4. just the id
        return {i: f"#{i}" for i in ids}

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
