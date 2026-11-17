"""Data-centric queries and writes shared by the task pages (profile, explorer, entry, import, checks, …)."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple, Union

import pandas as pd

from db import Database
from formatting import day, year_end
from i18n import t
from schema import attribute_lists, zo_args

# m:n lists of a value that are taken over from the previous year; footnotes are not
COPIED_LINKS: Tuple[str, ...] = ("quellen", "downloadquellen", "lizenzen")

# `breakdown` of `values`: only values without a breakdown value (one per country, indicator and date),
# values of any breakdown value, or the id of one breakdown value (ugl_werte)
WITHOUT_BREAKDOWN: str = "without"
ANY_BREAKDOWN: str = "any"
Breakdown = Union[str, int]


def _in(ids: Sequence[int]) -> str:
    return ", ".join(["%s"] * len(ids))


def indicators(db: Database) -> pd.DataFrame:
    """Current indicators with unit symbols, topic names in both languages and their breakdown, if any."""
    return db.fetch_df(
        """
        SELECT i.indikatoren_id, i.name_de, i.name_en, i.beschreibung_de, i.beschreibung_en,
               i.dezimalstellen, i.faktor, i.quellen_indikatoren_id,
               i.themen_id, t.name_de AS thema_de, t.name_en AS thema_en,
               i.einheiten_id, e.symbol_de AS einheit_de, e.symbol_en AS einheit_en,
               i.untergliederungen_id
        FROM view_indikatoren_aktuell i
        LEFT JOIN view_themen_aktuell t ON t.themen_id = i.themen_id
        LEFT JOIN view_einheiten_aktuell e ON e.einheiten_id = i.einheiten_id
        ORDER BY i.name_de;
        """
    )


def countries(db: Database) -> pd.DataFrame:
    """Current countries with names and continent in both languages."""
    return db.fetch_df(
        """
        SELECT l.laender_id, l.iso2, l.iso3,
               nde.name AS name_de, nen.name AS name_en,
               k.kontinente_id, k.name_de AS kontinent_de, k.name_en AS kontinent_en
        FROM view_laender_aktuell l
        LEFT JOIN view_laendernamen_aktuell nde ON nde.laendernamen_id = l.laendernamen_de_id
        LEFT JOIN view_laendernamen_aktuell nen ON nen.laendernamen_id = l.laendernamen_en_id
        LEFT JOIN view_kontinente_aktuell k ON k.kontinente_id = l.kontinente_id
        ORDER BY nde.name;
        """
    )


def groups(db: Database) -> pd.DataFrame:
    return db.fetch_df("SELECT laendergruppen_id, name_de, name_en FROM view_laendergruppen_aktuell ORDER BY name_de;")


def group_members(db: Database, group_id: int) -> List[int]:
    df = db.fetch_df(
        "SELECT laender_id FROM view_laendergruppen_zo_aktuell WHERE laendergruppen_id = %s;", [int(group_id)]
    )
    return [int(i) for i in df["laender_id"]]


def memberships(db: Database) -> pd.DataFrame:
    """All (laender_id, laendergruppen_id) pairs."""
    return db.fetch_df("SELECT laender_id, laendergruppen_id FROM view_laendergruppen_zo_aktuell;")


def values(
    db: Database,
    indicator_ids: Optional[Iterable[int]] = None,
    country_ids: Optional[Iterable[int]] = None,
    first_year: Optional[int] = None,
    last_year: Optional[int] = None,
    breakdown: Breakdown = WITHOUT_BREAKDOWN,
) -> pd.DataFrame:
    """Current values with a `jahr` column, filtered by indicator, country, years and breakdown value.

    By default only values without a breakdown value: pages that show one value per country and year
    would otherwise mix the values of all partner countries of a trade indicator.
    """
    sql = """
        SELECT d.daten_id, d.laender_id, d.indikatoren_id, d.datum, YEAR(d.datum) AS jahr,
               d.wert, d.berechnet, d.gueltig_seit, d.ersteller_nutzer_id, d.ugl_werte_id
        FROM view_daten_aktuell d
        WHERE TRUE
    """
    params: List[object] = []
    if breakdown == WITHOUT_BREAKDOWN:
        sql += " AND d.ugl_werte_id IS NULL"
    elif breakdown != ANY_BREAKDOWN:
        sql += " AND d.ugl_werte_id = %s"
        params.append(int(breakdown))
    for column, ids in (("indikatoren_id", indicator_ids), ("laender_id", country_ids)):
        if ids is not None:
            ids = [int(i) for i in ids]
            if not ids:
                sql += " AND FALSE"
                break
            sql += f" AND d.{column} IN ({_in(ids)})"
            params += ids
    if first_year is not None:
        sql += " AND d.datum >= %s"
        params.append(date(int(first_year), 1, 1))
    if last_year is not None:
        sql += " AND d.datum <= %s"
        params.append(year_end(last_year))
    df = db.fetch_df(sql + " ORDER BY d.indikatoren_id, d.laender_id, d.datum;", params)
    # without rows the driver gives untyped columns, and rounding or plotting them fails
    for column in ("wert", "jahr", "laender_id", "indikatoren_id", "daten_id"):
        df[column] = pd.to_numeric(df[column])
    return df


def latest_values(db: Database, country_id: int) -> pd.DataFrame:
    """The newest value of every indicator for one country."""
    df = values(db, country_ids=[country_id])
    if df.empty:
        return df
    return df.sort_values("datum").groupby("indikatoren_id", as_index=False).tail(1)


def breakdown_country(db: Database, breakdown_value: int) -> Optional[int]:
    """The country a breakdown value stands for (e.g. the partner country), if any."""
    df = db.fetch_df("SELECT laender_id FROM view_ugl_werte_aktuell WHERE ugl_werte_id = %s;", [int(breakdown_value)])
    return None if df.empty or pd.isna(df["laender_id"][0]) else int(df["laender_id"][0])


def links_for(db: Database, daten_ids: Sequence[int]) -> Dict[str, Dict[int, List[int]]]:
    """attribute list name -> daten_id -> referenced ids, with one query per link table."""
    daten_ids = [int(i) for i in daten_ids]
    result: Dict[str, Dict[int, List[int]]] = {}
    for alist in attribute_lists("daten"):
        result[alist.name] = {}
        if not daten_ids:
            continue
        # for large selections a full read is faster than a long IN list
        if len(daten_ids) > 2000:
            df = db.current(alist.zo_table)
            df = df[df[alist.main_fk].isin(daten_ids)]
        else:
            df = db.fetch_df(
                f"SELECT {alist.main_fk}, {alist.other_fk} FROM view_{alist.zo_table}_aktuell "
                f"WHERE {alist.main_fk} IN ({_in(daten_ids)});",
                daten_ids,
            )
        for main_id, other_id in zip(df[alist.main_fk], df[alist.other_fk]):
            result[alist.name].setdefault(int(main_id), []).append(int(other_id))
    return result


def default_links(
    db: Database, indicator_id: int, country_id: int, year_: int, breakdown_value: Optional[int] = None
) -> Dict[str, Set[int]]:
    """Links for a new value: those of the country's previous value (of the same breakdown value), else the
    indicator's most common ones."""
    previous = db.fetch_df(
        """
        SELECT daten_id FROM view_daten_aktuell
        WHERE indikatoren_id = %s AND laender_id = %s AND datum < %s AND ugl_werte_id <=> %s
        ORDER BY datum DESC LIMIT 1;
        """,
        [int(indicator_id), int(country_id), date(int(year_), 1, 1), None if breakdown_value is None else int(breakdown_value)],
    )
    if not previous.empty:
        daten_id = int(previous["daten_id"][0])
        links = links_for(db, [daten_id])
        return {name: set(links[name].get(daten_id, [])) for name in COPIED_LINKS}
    return common_links(db, indicator_id)


def common_links(db: Database, indicator_id: int) -> Dict[str, Set[int]]:
    """The most common source, download source and licence of an indicator."""
    ids = [int(i) for i in values(db, indicator_ids=[indicator_id], breakdown=ANY_BREAKDOWN)["daten_id"]]
    links = links_for(db, ids[-500:])
    result: Dict[str, Set[int]] = {}
    for name in ("quellen", "downloadquellen", "lizenzen"):
        counter = Counter(i for others in links[name].values() for i in others)
        result[name] = {counter.most_common(1)[0][0]} if counter else set()
    return result


# writing


@dataclass
class SaveResult:
    status: str      # "new", "changed" or "unchanged"
    daten_id: int


def existing_value(
    db: Database, indicator_id: int, country_id: int, year_: int, breakdown_value: Optional[int] = None
) -> Optional[pd.Series]:
    df = db.fetch_df(
        "SELECT * FROM view_daten_aktuell "
        "WHERE indikatoren_id = %s AND laender_id = %s AND datum = %s AND ugl_werte_id <=> %s;",
        [int(indicator_id), int(country_id), year_end(year_), None if breakdown_value is None else int(breakdown_value)],
    )
    return None if df.empty else df.iloc[0]


def save_value(
    db: Database,
    indicator_id: int,
    country_id: int,
    year_: int,
    value: float,
    links: Optional[Dict[str, Set[int]]] = None,
    footnotes: Iterable[int] = (),
    calculated: bool = False,
    existing: Optional[pd.Series] = None,
    breakdown_value: Optional[int] = None,
) -> SaveResult:
    """Insert or update one value. New values get `links`; footnotes are added in both cases."""
    if existing is None:
        existing = existing_value(db, indicator_id, country_id, year_, breakdown_value)

    if existing is None:
        daten_id = db.call_proc(
            "insert_into_daten",
            [year_end(year_), float(value), int(calculated), int(country_id), int(indicator_id), breakdown_value, 0],
        )[-1]
        status = "new"
        for name, ids in (links or {}).items():
            add_links(db, name, daten_id, ids)
    else:
        daten_id = int(existing["daten_id"])
        if float(existing["wert"]) == float(value):
            status = "unchanged"
        else:
            db.call_proc(
                "update_daten",
                [
                    daten_id, year_end(year_), float(value), int(existing["berechnet"]), int(country_id), int(indicator_id),
                    None if pd.isna(existing["ugl_werte_id"]) else int(existing["ugl_werte_id"]),
                ],
            )
            status = "changed"

    add_links(db, "metadaten", daten_id, footnotes)
    return SaveResult(status, daten_id)


def _alist(name: str):
    return next(a for a in attribute_lists("daten") if a.name == name)


def add_links(db: Database, alist_name: str, daten_id: int, other_ids: Iterable[int]) -> int:
    """Add links that don't exist yet. Returns how many were added."""
    alist = _alist(alist_name)
    other_ids = {int(i) for i in other_ids}
    if not other_ids:
        return 0
    existing = set(links_for(db, [daten_id])[alist_name].get(int(daten_id), []))
    added = 0
    for other_id in other_ids - existing:
        args = zo_args(alist.zo_table, {alist.main_fk: int(daten_id), alist.other_fk: other_id})
        db.call_proc(f"insert_into_{alist.zo_table}", args + [0])
        added += 1
    return added


def remove_links(db: Database, alist_name: str, daten_ids: Iterable[int], other_id: int) -> int:
    """Remove one referenced entry from many values. Returns how many links were removed."""
    alist = _alist(alist_name)
    daten_ids = [int(i) for i in daten_ids]
    if not daten_ids:
        return 0
    df = db.fetch_df(
        f"SELECT {alist.zo_table}_id AS zo_id FROM view_{alist.zo_table}_aktuell "
        f"WHERE {alist.other_fk} = %s AND {alist.main_fk} IN ({_in(daten_ids)});",
        [int(other_id)] + daten_ids,
    )
    for zo_id in df["zo_id"]:
        db.call_proc(f"delete_from_{alist.zo_table}", [int(zo_id)])
    return len(df)


def add_link_to_many(db: Database, alist_name: str, daten_ids: Iterable[int], other_id: int) -> int:
    """Add one referenced entry to many values, skipping values that already have it."""
    alist = _alist(alist_name)
    daten_ids = [int(i) for i in daten_ids]
    have = {d for d, others in links_for(db, daten_ids)[alist_name].items() if int(other_id) in others}
    added = 0
    for daten_id in daten_ids:
        if daten_id in have:
            continue
        args = zo_args(alist.zo_table, {alist.main_fk: daten_id, alist.other_fk: int(other_id)})
        db.call_proc(f"insert_into_{alist.zo_table}", args + [0])
        added += 1
    return added


def citation(db: Database, daten_ids: Sequence[int], lang: str) -> str:
    """Source citation for a set of values, e.g. 'Quelle: Weltbank (WB). Lizenz: CC BY 4.0. Stand: 21.10.2026'."""
    links = links_for(db, daten_ids)
    source_ids = sorted({i for ids in links["quellen"].values() for i in ids})
    licence_ids = sorted({i for ids in links["lizenzen"].values() for i in ids})
    sources = db.fetch_df("SELECT quellen_id, name_de, name_en, name_kurz_de, name_kurz_en FROM view_quellen_aktuell;")
    licences = db.fetch_df("SELECT lizenzen_id, name FROM view_lizenzen_aktuell;")
    source_names = [
        f"{r[f'name_{lang}']} ({r[f'name_kurz_{lang}']})"
        for r in sources[sources["quellen_id"].isin(source_ids)].to_dict("records")
    ]
    licence_names = list(licences[licences["lizenzen_id"].isin(licence_ids)]["name"])
    parts = []
    if source_names:
        parts.append(t("citation_sources", lang, "; ".join(source_names)))
    if licence_names:
        parts.append(t("citation_licences", lang, ", ".join(licence_names)))
    parts.append(t("citation_date", lang, day(date.today(), lang)))
    return ". ".join(parts)
