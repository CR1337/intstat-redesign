"""The data navigator's model: the ER diagram of the tables, filled with their current rows.

Filters on some tables spread along the relations to all others, so every box shows the rows that
belong to the selection. Everything here works on frames already loaded (`Snapshot`), without Shiny.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

import pandas as pd

from make import ORDERED_TABLE_NAMES
from schema import DEFINITIONS, attribute_lists, fk_column, id_column

# nutzer is linked to every table ("erstellt von") and would only clutter the diagram
SKIPPED_TABLES: Set[str] = {"nutzer"}
TABLES: List[str] = [
    t for t in ORDERED_TABLE_NAMES if not DEFINITIONS[t]["is_zo"] and t not in SKIPPED_TABLES
]


@dataclass(frozen=True)
class Edge:
    """A foreign key (a = child, b = parent) or an m:n attribute list (a = main table, b = referenced table)."""

    a: str
    b: str
    name: str      # foreign key or attribute list name
    kind: str      # "fk" or "mn"
    source: str    # table holding the pairs: the child for "fk", the *_zo table for "mn"
    a_column: str
    b_column: str
    required: bool = False  # a foreign key that must be set

    def other(self, table: str) -> str:
        return self.b if table == self.a else self.a


def _edges() -> List[Edge]:
    result = []
    for table in TABLES:
        for fk in DEFINITIONS[table]["foreign_keys"]:
            # self references (einheiten -> basis_einheiten) stay inside one box
            if fk["references"] != table and fk["references"] in TABLES:
                result.append(Edge(
                    table, fk["references"], fk["name"], "fk", table, id_column(table), fk_column(fk), fk["not_null"]
                ))
        for alist in attribute_lists(table):
            result.append(Edge(table, alist.references, alist.name, "mn", alist.zo_table, alist.main_fk, alist.other_fk))
    return result


EDGES: List[Edge] = _edges()


def edges_of(table: str) -> List[Edge]:
    return [e for e in EDGES if table in (e.a, e.b)]


# layout

BOX_WIDTH: int = 210
COLUMN_GAP: int = 250
LAYER_GAP: int = 170
HEADER_HEIGHT: int = 26
LINE_HEIGHT: int = 18
PADDING: int = 8


def box_height(lines: int) -> int:
    return HEADER_HEIGHT + PADDING + LINE_HEIGHT * max(lines, 1)


def _depths() -> Dict[str, int]:
    """Layer per table: parents above children, m:n partners below their main table."""
    order = {t: i for i, t in enumerate(TABLES)}
    below: List[Tuple[str, str]] = []  # (upper, lower)
    for e in EDGES:
        if e.kind == "fk":
            # a reference to a later table closes a cycle (laendernamen -> laender) and doesn't decide the layer
            if order[e.b] < order[e.a]:
                below.append((e.b, e.a))
        else:
            below.append((e.a, e.b))

    depth = {t: 0 for t in TABLES}
    for _ in TABLES:
        changed = False
        for upper, lower in below:
            if depth[lower] < depth[upper] + 1:
                depth[lower] = depth[upper] + 1
                changed = True
        if not changed:
            break
    # tables nothing has to be above (e.g. ugl) sit right above their highest child, not on top
    has_upper = {lower for _, lower in below}
    for table in sorted(TABLES, key=lambda t: -depth[t]):
        children = [depth[lower] for upper, lower in below if upper == table]
        if table not in has_upper and children:
            depth[table] = min(children) - 1
    lowest = min(depth.values())
    return {t: d - lowest for t, d in depth.items()}


def layout() -> Dict[str, Tuple[int, int]]:
    """Top-left corner of every table's box. A few barycentre sweeps keep crossing lines down."""
    depth = _depths()
    layers: List[List[str]] = [[] for _ in range(max(depth.values()) + 1)]
    for table in TABLES:
        layers[depth[table]].append(table)
    neighbours = {t: {e.other(t) for e in edges_of(t)} for t in TABLES}

    def sweep(indices: range, step: int) -> None:
        for i in indices:
            reference = {t: p for p, t in enumerate(layers[i - step])}
            current = {t: p for p, t in enumerate(layers[i])}

            def centre(table: str) -> float:
                linked = [reference[n] for n in neighbours[table] if n in reference]
                return sum(linked) / len(linked) if linked else current[table]

            layers[i].sort(key=centre)

    for _ in range(3):
        sweep(range(1, len(layers)), 1)
        sweep(range(len(layers) - 2, -1, -1), -1)

    positions = {}
    for i, layer in enumerate(layers):
        for p, table in enumerate(layer):
            positions[table] = (round((p - (len(layer) - 1) / 2) * COLUMN_GAP - BOX_WIDTH / 2), i * LAYER_GAP)
    return positions


# data

@dataclass
class Snapshot:
    """The current rows of every table of the diagram and of the *_zo tables."""

    frames: Dict[str, pd.DataFrame]
    _pairs: Dict[Edge, pd.DataFrame] = field(default_factory=dict)

    @classmethod
    def load(cls, db) -> "Snapshot":
        tables = TABLES + sorted({e.source for e in EDGES if e.kind == "mn"})
        return cls({t: db.current(t) for t in tables})

    def ids(self, table: str) -> Set[int]:
        df = self.frames.get(table)
        return set() if df is None else {int(i) for i in df[id_column(table)]}

    def pairs(self, edge: Edge) -> pd.DataFrame:
        """Columns a and b: the linked ids of both tables, one row per link."""
        if edge not in self._pairs:
            df = self.frames.get(edge.source)
            if df is None or df.empty or not {edge.a_column, edge.b_column} <= set(df.columns):
                pairs = pd.DataFrame({"a": pd.Series(dtype="int64"), "b": pd.Series(dtype="int64")})
            else:
                pairs = df[[edge.a_column, edge.b_column]].dropna()
                pairs = pd.DataFrame({"a": pairs[edge.a_column].astype("int64"), "b": pairs[edge.b_column].astype("int64")})
            self._pairs[edge] = pairs
        return self._pairs[edge]

    def related(self, edge: Edge, table: str, ids: Set[int]) -> Set[int]:
        """Ids of the other table of `edge` that are linked to `ids` of `table`."""
        pairs = self.pairs(edge)
        here, there = ("a", "b") if table == edge.a else ("b", "a")
        return {int(i) for i in pairs.loc[pairs[here].isin(ids), there].unique()}

    def row(self, table: str, id_: int) -> Optional[pd.Series]:
        df = self.frames.get(table)
        if df is None:
            return None
        match = df[df[id_column(table)] == id_]
        return None if match.empty else match.iloc[0]


def _path(start: str, goal: str) -> List[str]:
    """The tables on a shortest way through the diagram from `start` to `goal`."""
    previous: Dict[str, Optional[str]] = {start: None}
    queue = [start]
    while queue:
        table = queue.pop(0)
        if table == goal:
            break
        for edge in edges_of(table):
            other = edge.other(table)
            if other not in previous:
                previous[other] = table
                queue.append(other)
    path = [goal]
    while previous.get(path[-1]) is not None:
        path.append(previous[path[-1]])
    return path[::-1]


def _linked(snapshot: Snapshot, table: str, ids: Set[int], other: str) -> Set[int]:
    """Rows of `other` linked to `ids`; parallel relations (Quellen and Downloadquellen) count together."""
    result: Set[int] = set()
    for edge in edges_of(table):
        if edge.other(table) == other:
            result |= snapshot.related(edge, table, ids)
    return result


def propagate(snapshot: Snapshot, filters: Dict[str, Set[int]]) -> Dict[str, Set[int]]:
    """The matching ids per table; tables missing from the result are not narrowed.

    1. Several filters are joined along the shortest ways between them: those tables keep only the rows
       that take part in a match of all filters, e.g. Europa and Weltbank leave the values of European
       countries that come from the Weltbank, and only the countries that have such values.
    2. From there the selection spreads to all other tables, nearest first: a table reached from several
       tables at the same distance keeps only the rows linked to all of them.
    """
    result = {t: set(ids) & snapshot.ids(t) for t, ids in filters.items() if t in TABLES}
    filtered = list(result)
    if len(filtered) > 1:
        steps: Set[Tuple[str, str]] = set()
        for goal in filtered[1:]:
            path = _path(filtered[0], goal)
            steps.update(zip(path, path[1:]))
        for a, b in steps:
            for table in (a, b):
                result.setdefault(table, snapshot.ids(table))
        changed = True
        while changed:
            changed = False
            for a, b in steps:
                for here, there in ((a, b), (b, a)):
                    narrowed = result[there] & _linked(snapshot, here, result[here], there)
                    if narrowed != result[there]:
                        result[there] = narrowed
                        changed = True

    frontier = list(result)
    while frontier:
        reached: Dict[str, List[Set[int]]] = {}
        for table in frontier:
            for other in {e.other(table) for e in edges_of(table)} - set(result):
                reached.setdefault(other, []).append(_linked(snapshot, table, result[table], other))
        for other, sets in reached.items():
            result[other] = set.intersection(*sets)
        frontier = list(reached)
    return result


def link_count(snapshot: Snapshot, edge: Edge, matching: Dict[str, Set[int]]) -> int:
    """Links of `edge` between matching rows of both tables."""
    pairs = snapshot.pairs(edge)
    if edge.a in matching:
        pairs = pairs[pairs["a"].isin(matching[edge.a])]
    if edge.b in matching:
        pairs = pairs[pairs["b"].isin(matching[edge.b])]
    return len(pairs)


@dataclass
class Group:
    """Records linked to one record through one relation."""

    edge: Edge
    table: str       # table of the linked records
    direction: str   # "parent", "child" or "mn"
    ids: List[int]


def neighbourhood(snapshot: Snapshot, table: str, id_: int) -> List[Group]:
    """Parents first, then children, then m:n partners."""
    groups = []
    for edge in edges_of(table):
        pairs = snapshot.pairs(edge)
        if table == edge.a:
            ids = pairs.loc[pairs["a"] == id_, "b"]
            direction = "parent" if edge.kind == "fk" else "mn"
        else:
            ids = pairs.loc[pairs["b"] == id_, "a"]
            direction = "child" if edge.kind == "fk" else "mn"
        groups.append(Group(edge, edge.other(table), direction, sorted({int(i) for i in ids})))
    order = {"parent": 0, "child": 1, "mn": 2}
    return sorted(groups, key=lambda g: order[g.direction])
