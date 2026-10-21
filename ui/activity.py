"""Change history across all tables, as plain-language events (Verlauf, start page)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

from db import Database
from formatting import missing, number, timestamp
from i18n import field_title, t, table_title
from make import ORDERED_TABLE_NAMES
from schema import DEFINITIONS, Labels, fk_column, id_column

# runs of more creations than this (same person, table, day, indicator) become one summary line
SUMMARY_THRESHOLD: int = 20


@dataclass
class Event:
    when: pd.Timestamp
    user: str
    table: str
    kind: str                     # created, changed, deleted, restored, summary
    entry: str                    # label of the affected row
    entry_id: int
    changes: List[Tuple[str, str, str]] = field(default_factory=list)  # field title, old, new
    count: int = 1
    indicator_id: Optional[int] = None


def _fields(table: str) -> List[Tuple[str, str, Optional[str], Optional[str]]]:
    """(column, title key, references, sql type) for every column and foreign key."""
    definition = DEFINITIONS[table]
    result = [(c["name"], c["name"], None, c["type"]) for c in definition["columns"]]
    result += [(fk_column(fk), fk["name"], fk["references"], None) for fk in definition["foreign_keys"]]
    return result


def _format(
    value: Any, references: Optional[str], sql_type: Optional[str], labels: Labels, lang: str,
    decimals: Optional[int] = None,
) -> str:
    if missing(value):
        return "—"
    if references:
        return labels.label(references, value)
    if sql_type == "DOUBLE":
        if decimals is None:
            decimals = 2 if abs(float(value)) < 1000 else 1
        return number(value, decimals, lang)
    if sql_type in ("BOOLEAN", "BOOL"):
        return t("yes", lang) if value else t("no", lang)
    return str(value)


def _versions(
    db: Database, table: str, since: datetime, until: Optional[datetime],
    user_id: Optional[int], indicator_id: Optional[int], limit: int,
) -> pd.DataFrame:
    fields = _fields(table)
    lags = ", ".join(
        [f"LAG(t.{column}) OVER w AS prev_{column}" for column, _, _, _ in fields]
        + ["LAG(t.ist_aktiv) OVER w AS prev_ist_aktiv", "ROW_NUMBER() OVER w AS version_nr"]
    )
    sql = f"""
        SELECT x.*, n.name AS nutzer_name FROM (
            SELECT t.*, {lags}
            FROM tab_{table} t
            WINDOW w AS (PARTITION BY t.{id_column(table)} ORDER BY t.gueltig_seit)
        ) x
        LEFT JOIN view_nutzer_aktuell n ON n.nutzer_id = x.ersteller_nutzer_id
        WHERE x.gueltig_seit >= %s
    """
    params: List[Any] = [since]
    if until is not None:
        sql += " AND x.gueltig_seit < %s"
        params.append(until)
    if user_id is not None:
        sql += " AND x.ersteller_nutzer_id = %s"
        params.append(int(user_id))
    if indicator_id is not None:
        if table != "daten":
            return pd.DataFrame()
        sql += " AND x.indikatoren_id = %s"
        params.append(int(indicator_id))
    sql += f" ORDER BY x.gueltig_seit DESC LIMIT {int(limit)};"
    return db.fetch_df(sql, params)


def events(
    db: Database,
    labels: Labels,
    lang: str,
    since: date,
    until: Optional[date] = None,
    user_id: Optional[int] = None,
    tables: Optional[Sequence[str]] = None,
    indicator_id: Optional[int] = None,
    limit: int = 300,
) -> List[Event]:
    """Newest first. Large runs of creations are summarised."""
    start = datetime.combine(since, datetime.min.time())
    end = datetime.combine(until + timedelta(days=1), datetime.min.time()) if until else None
    result: List[Event] = []
    # values are shown with their indicator's decimal places
    decimals = dict(
        db.fetch_df("SELECT indikatoren_id, dezimalstellen FROM view_indikatoren_aktuell;").itertuples(index=False)
    )

    for table in tables or ORDERED_TABLE_NAMES:
        # per table at most `limit` raw versions, but enough to summarise big imports
        df = _versions(db, table, start, end, user_id, indicator_id, limit * 50)
        if df.empty:
            continue
        fields = _fields(table)
        raw: List[Event] = []
        for row in df.to_dict("records"):
            if row["version_nr"] == 1:
                kind, changes = "created", []
            elif not row["ist_aktiv"]:
                kind, changes = "deleted", []
            elif not row["prev_ist_aktiv"]:
                kind, changes = "restored", []
            else:
                kind = "changed"
                places = decimals.get(row["indikatoren_id"]) if table == "daten" else None
                changes = [
                    (
                        field_title(title, lang),
                        _format(row[f"prev_{column}"], references, sql_type, labels, lang, places),
                        _format(row[column], references, sql_type, labels, lang, places),
                    )
                    for column, title, references, sql_type in fields
                    if not _same(row[f"prev_{column}"], row[column])
                ]
            raw.append(
                Event(
                    when=pd.Timestamp(row["gueltig_seit"]),
                    user=row["nutzer_name"] or "?",
                    table=table,
                    kind=kind,
                    entry=labels.row_label(table, row),
                    entry_id=int(row[id_column(table)]),
                    changes=changes,
                    indicator_id=int(row["indikatoren_id"]) if table == "daten" else None,
                )
            )
        result += _summarise(raw)

    result.sort(key=lambda e: e.when, reverse=True)
    return result[:limit]


def _same(a: Any, b: Any) -> bool:
    if missing(a) or missing(b):
        return missing(a) and missing(b)
    return a == b


def _summarise(raw: List[Event]) -> List[Event]:
    groups: Dict[Tuple[str, str, str, Any], List[Event]] = {}
    for event in raw:
        if event.kind == "created":
            key = (event.user, event.table, event.when.strftime("%Y-%m-%d"), event.indicator_id)
            groups.setdefault(key, []).append(event)

    result = [e for e in raw if e.kind != "created"]
    for (user, table, _, indicator_id), group in groups.items():
        if len(group) > SUMMARY_THRESHOLD:
            result.append(
                Event(
                    when=max(e.when for e in group), user=user, table=table, kind="summary",
                    entry="", entry_id=0, count=len(group), indicator_id=indicator_id,
                )
            )
        else:
            result += group
    return result


def sentence(event: Event, lang: str, labels: Labels) -> str:
    """One plain-language line, e.g. 'write-1 hat Wert „Deutschland · BIP · 2023“ geändert: Wert 4.100 → 4.120'."""
    what = field_title(event.table, lang)  # singular, e.g. "Land"
    if event.kind == "summary":
        extra = f" ({labels.label('indikatoren', event.indicator_id)})" if event.indicator_id else ""
        return t("ev_summary", lang, event.user, number(event.count, 0, lang), table_title(event.table, lang), extra)
    if event.kind == "changed":
        details = "; ".join(f"{title}: {old} → {new}" for title, old, new in event.changes)
        return t("ev_changed", lang, event.user, what, event.entry, details)
    return t(f"ev_{event.kind}", lang, event.user, what, event.entry)


def frame(events_: List[Event], lang: str, labels: Labels) -> pd.DataFrame:
    return pd.DataFrame(
        {
            t("col_changed_at", lang): [timestamp(e.when, lang) for e in events_],
            t("col_changed_by", lang): [e.user for e in events_],
            t("col_change", lang): [sentence(e, lang, labels) for e in events_],
        }
    )
