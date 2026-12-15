"""Plausibility checks, coverage and up-to-dateness of the statistical values (Prüfen, start page)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

import queries
from db import Database
from schema import attribute_lists

DEFAULT_JUMP_PERCENT: float = 25.0
# indicators that are themselves shares or rates (unit "%" …) are compared in percentage points
DEFAULT_JUMP_POINTS: float = 10.0
DEFAULT_OUTLIER_Z: float = 3.0
DEFAULT_PROVISIONAL_MONTHS: int = 12
# share of countries that must have reported a year for it to count as complete
COMPLETE_SHARE: float = 0.9
PARTLY_SHARE: float = 0.6
# international figures arrive with a delay: in 2026 the year 2024 is expected to be complete
REPORTING_LAG_YEARS: int = 2

CHECK_KINDS = ("jump", "jump_points", "outlier", "no_source", "no_licence", "provisional", "decimals")


@dataclass
class Thresholds:
    jump_percent: float = DEFAULT_JUMP_PERCENT
    jump_points: float = DEFAULT_JUMP_POINTS
    outlier_z: float = DEFAULT_OUTLIER_Z
    provisional_months: int = DEFAULT_PROVISIONAL_MONTHS
    # an indicator's own jump threshold, in % or, for rate indicators, in percentage points
    per_indicator: Dict[int, float] = field(default_factory=dict)

    def jump_limit(self, indicator_id: int, rate: bool) -> float:
        """From which change on the previous year a value of this indicator needs checking."""
        own = self.per_indicator.get(int(indicator_id))
        if own is not None:
            return own
        return self.jump_points if rate else self.jump_percent

    def to_settings(self) -> Dict[str, Any]:
        """As plain JSON, to be remembered in the browser with the other settings."""
        return {
            "jump_percent": self.jump_percent, "jump_points": self.jump_points, "outlier_z": self.outlier_z,
            "provisional_months": self.provisional_months,
            "indicators": {str(i): v for i, v in self.per_indicator.items()},
        }

    @classmethod
    def from_settings(cls, settings: Any) -> "Thresholds":
        """Remembered settings back; anything missing or broken falls back to the defaults."""
        settings = settings if isinstance(settings, dict) else {}
        result = cls()
        for name, convert in (("jump_percent", float), ("jump_points", float), ("outlier_z", float), ("provisional_months", int)):
            try:
                value = convert(settings[name])
            except (KeyError, TypeError, ValueError):
                continue
            if value > 0:
                setattr(result, name, value)
        own = settings.get("indicators")
        for key, value in (own.items() if isinstance(own, dict) else []):
            try:
                if float(value) > 0:
                    result.per_indicator[int(key)] = float(value)
            except (TypeError, ValueError):
                continue
        return result


def findings(
    db: Database, thresholds: Thresholds, indicator_ids: Optional[List[int]] = None, values: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """One row per finding: kind, daten_id, laender_id, indikatoren_id, ugl_werte_id, jahr, wert, detail (a number).

    values: all values (queries.values with ANY_BREAKDOWN) when the caller has read them already.
    """
    if values is None:
        df = queries.values(db, indicator_ids=indicator_ids, breakdown=queries.ANY_BREAKDOWN)
    else:
        df = values if indicator_ids is None else values[values["indikatoren_id"].isin(indicator_ids)]
        df = df.copy()
    if df.empty:
        return _empty()
    # a series is a country's values of one indicator and, for an indicator with a breakdown, one breakdown value
    df["series"] = df["ugl_werte_id"].fillna(-1).astype(int)
    parts = [
        jumps(df, thresholds.jump_percent, thresholds.jump_points, rate_indicators(db), thresholds.per_indicator),
        outliers(df, thresholds.outlier_z),
        missing_links(db, df),
        old_provisional(db, df, thresholds.provisional_months),
        too_many_decimals(db, df),
    ]
    parts = [p for p in parts if not p.empty]
    return pd.concat(parts, ignore_index=True) if parts else _empty()


def _empty() -> pd.DataFrame:
    return pd.DataFrame(columns=["kind", "daten_id", "laender_id", "indikatoren_id", "ugl_werte_id", "jahr", "wert", "detail"])


def _result(df: pd.DataFrame, kind: str, detail: pd.Series) -> pd.DataFrame:
    out = df[["daten_id", "laender_id", "indikatoren_id", "ugl_werte_id", "jahr", "wert"]].copy()
    out.insert(0, "kind", kind)
    out["detail"] = detail.values
    return out


def rate_indicators(db: Database) -> List[int]:
    """Indicators whose unit is a share or rate, e.g. "%" or "% des BIP"."""
    indicators = queries.indicators(db)
    return [int(i) for i, unit in zip(indicators["indikatoren_id"], indicators["einheit_de"]) if str(unit).startswith("%")]


def jumps(
    df: pd.DataFrame, threshold_percent: float, threshold_points: float, rates: List[int],
    per_indicator: Optional[Dict[int, float]] = None,
) -> pd.DataFrame:
    """Change on the previous year's value above the threshold (only for directly following years).

    The detail is the change in % or, for rate indicators, in percentage points (kind "jump_points").
    `per_indicator` overrides the threshold for single indicators, in their unit (% or percentage points).
    """
    if "series" not in df:
        df = df.assign(series=df.get("ugl_werte_id", pd.Series(index=df.index, dtype=float)).fillna(-1))
    df = df.sort_values(["indikatoren_id", "laender_id", "series", "jahr"])
    previous = df.groupby(["indikatoren_id", "laender_id", "series"])["wert"].shift(1)
    previous_year = df.groupby(["indikatoren_id", "laender_id", "series"])["jahr"].shift(1)
    consecutive = previous_year == df["jahr"] - 1
    is_rate = df["indikatoren_id"].isin(rates)

    with np.errstate(divide="ignore", invalid="ignore"):
        change = (df["wert"] - previous) / previous.abs() * 100
    points = df["wert"] - previous

    limit = df["indikatoren_id"].astype(int).map(per_indicator or {})
    limit = limit.fillna(is_rate.map({True: threshold_points, False: threshold_percent})).astype(float)

    relative = consecutive & ~is_rate & (previous != 0) & (change.abs() > limit)
    absolute = consecutive & is_rate & (points.abs() > limit)
    return pd.concat(
        [_result(df[relative], "jump", change[relative]), _result(df[absolute], "jump_points", points[absolute])],
        ignore_index=True,
    )


def outliers(df: pd.DataFrame, z_limit: float) -> pd.DataFrame:
    """Values far away from the other countries in the same indicator, breakdown value and year (z-score on a log
    scale): exports to France are compared with the other countries' exports to France."""
    positive = df[df["wert"] > 0].copy()
    if positive.empty:
        return _empty()
    if "series" not in positive:
        positive["series"] = positive.get("ugl_werte_id", pd.Series(index=positive.index, dtype=float)).fillna(-1)
    positive["log"] = np.log(positive["wert"])
    grouped = positive.groupby(["indikatoren_id", "series", "jahr"])["log"]
    mean, std, count = grouped.transform("mean"), grouped.transform("std"), grouped.transform("count")
    z = (positive["log"] - mean) / std
    mask = (count >= 8) & (std > 0) & (z.abs() > z_limit)
    return _result(positive[mask], "outlier", z[mask])


def missing_links(db: Database, df: pd.DataFrame) -> pd.DataFrame:
    lists = {alist.name: alist for alist in attribute_lists("daten")}
    parts = []
    for name, kind in (("quellen", "no_source"), ("lizenzen", "no_licence")):
        alist = lists[name]
        # only which values have such a link at all: one column of one link table, not every link of every value
        linked = db.fetch_df(f"SELECT DISTINCT {alist.main_fk} AS daten_id FROM view_{alist.zo_table}_aktuell;")
        mask = ~df["daten_id"].astype(int).isin(set(linked["daten_id"].astype(int)))
        parts.append(_result(df[mask], kind, pd.Series([np.nan] * int(mask.sum()))))
    return pd.concat(parts, ignore_index=True)


def old_provisional(db: Database, df: pd.DataFrame, months: int) -> pd.DataFrame:
    """Values marked "v" (provisional) for longer than `months`."""
    limit = datetime.now() - timedelta(days=int(months * 30.4))
    marked = db.fetch_df(
        """
        SELECT z.daten_id, z.gueltig_seit
        FROM view_metadaten_zo_aktuell z
        JOIN view_metadaten_aktuell m ON m.metadaten_id = z.metadaten_id
        WHERE m.kuerzel = 'v' AND z.gueltig_seit < %s;
        """,
        [limit],
    )
    if marked.empty:
        return _empty()
    since = dict(zip(marked["daten_id"].astype(int), marked["gueltig_seit"]))
    hits = df[df["daten_id"].astype(int).isin(since)]
    age = hits["daten_id"].astype(int).map(lambda i: (datetime.now() - pd.Timestamp(since[i])).days)
    return _result(hits, "provisional", age)


def too_many_decimals(db: Database, df: pd.DataFrame) -> pd.DataFrame:
    decimals = queries.indicators(db).set_index("indikatoren_id")["dezimalstellen"]
    allowed = df["indikatoren_id"].map(decimals).fillna(6).astype(int)
    rounded = [round(v, a) for v, a in zip(df["wert"], allowed)]
    mask = (df["wert"] - rounded).abs() > 1e-9
    return _result(df[mask], "decimals", allowed[mask])


# coverage and up-to-dateness


def coverage(
    db: Database, indicator_id: int, first_year: int, last_year: int, breakdown: queries.Breakdown = queries.WITHOUT_BREAKDOWN
) -> pd.DataFrame:
    """Countries × years, True where a value exists (with ANY_BREAKDOWN: a value for any breakdown value)."""
    countries = queries.countries(db)
    df = queries.values(db, indicator_ids=[indicator_id], first_year=first_year, last_year=last_year, breakdown=breakdown)
    years = list(range(first_year, last_year + 1))
    matrix = pd.DataFrame(False, index=countries["laender_id"].astype(int), columns=years)
    for country, year in zip(df["laender_id"].astype(int), df["jahr"].astype(int)):
        if country in matrix.index:
            matrix.loc[country, year] = True
    return matrix


def status(db: Database, today: Optional[date] = None, values: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """Per indicator: latest year, share of countries reporting it and a traffic light for the previous year.

    For an indicator with a breakdown, a country has reported a year once it has a value for any breakdown value.
    """
    today = today or date.today()
    indicators = queries.indicators(db)
    n_countries = max(len(queries.countries(db)), 1)
    df = queries.values(db, breakdown=queries.ANY_BREAKDOWN) if values is None else values
    expected_year = today.year - REPORTING_LAG_YEARS
    rows = []
    for indicator in indicators.to_dict("records"):
        own = df[df["indikatoren_id"] == indicator["indikatoren_id"]]
        latest = int(own["jahr"].max()) if not own.empty else None
        per_year = own.groupby("jahr")["laender_id"].nunique()
        share_latest = per_year.get(latest, 0) / n_countries if latest else 0.0
        share_expected = per_year.get(expected_year, 0) / n_countries
        if share_expected >= COMPLETE_SHARE:
            light = "green"
        elif share_expected >= PARTLY_SHARE or (latest is not None and latest >= expected_year - 1):
            light = "yellow"
        else:
            light = "red"
        rows.append(
            {
                "indikatoren_id": indicator["indikatoren_id"],
                "latest_year": latest,
                "share_latest": share_latest,
                "expected_year": expected_year,
                "share_expected": share_expected,
                "light": light,
            }
        )
    return pd.DataFrame(rows)


def summary(db: Database, thresholds: Optional[Thresholds] = None, values: Optional[pd.DataFrame] = None) -> Dict[str, int]:
    """Number of findings per kind (start page)."""
    found = findings(db, thresholds or Thresholds(), values=values)
    return {kind: int((found["kind"] == kind).sum()) for kind in CHECK_KINDS}
