"""Zeitraffer: the data of the animated bubble chart (www/bubbles.js), without Shiny.

Every country is a bubble placed by two indicators, sized by a third and coloured by its continent;
the chart plays through the years.
"""
from typing import Any, Dict, List, Optional

import pandas as pd

import colours

# defaults by German name: the classic picture of wealth against health, sized by population
DEFAULT_X: str = "Bruttoinlandsprodukt je Einwohner"
DEFAULT_Y: str = "Lebenserwartung bei Geburt"
DEFAULT_SIZE: str = "Bevölkerung"
# black is kept for selected countries and their paths
CONTINENT_COLOURS = [c for c in colours.SERIES if c != colours.BLACK]


def default_indicator(indicators: pd.DataFrame, name: str, fallback: int = 0) -> Optional[int]:
    match = indicators[indicators["name_de"] == name]
    if not match.empty:
        return int(match["indikatoren_id"].iloc[0])
    if len(indicators) > fallback:
        return int(indicators["indikatoren_id"].iloc[fallback])
    return None


def _series(df: pd.DataFrame, years: List[int]) -> Dict[int, List[Optional[float]]]:
    """Country -> one value per year (None where there is none)."""
    result: Dict[int, List[Optional[float]]] = {}
    position = {y: i for i, y in enumerate(years)}
    for country, rows in df.groupby("laender_id"):
        values: List[Optional[float]] = [None] * len(years)
        for year, value in zip(rows["jahr"], rows["wert"]):
            if pd.notna(value) and int(year) in position:
                values[position[int(year)]] = float(value)
        result[int(country)] = values
    return result


def chart_data(
    values: Dict[str, pd.DataFrame],
    countries: pd.DataFrame,
    indicators: pd.DataFrame,
    axes: Dict[str, Optional[int]],
    lang: str,
    names: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Everything the chart needs, as JSON-ready data.

    values: per axis, queries.values of its indicator (and breakdown value); countries: queries.countries;
    indicators: queries.indicators indexed by id; axes: {"x": id, "y": id, "size": id or None};
    names: per axis a name to show instead of the indicator's, e.g. with the breakdown value.
    """
    reported = sorted({int(y) for df in values.values() for y in df["jahr"]})
    years = list(range(reported[0], reported[-1] + 1)) if reported else []
    series = {
        axis: _series(values[axis], years) if indicator_id is not None else {}
        for axis, indicator_id in axes.items()
    }

    continents = sorted(
        {(int(r["kontinente_id"]), r[f"kontinent_{lang}"]) for r in countries.to_dict("records") if pd.notna(r["kontinente_id"])},
        key=lambda c: c[1],
    )
    continent_index = {cid: i for i, (cid, _) in enumerate(continents)}

    bubbles = []
    for row in countries.to_dict("records"):
        id_ = int(row["laender_id"])
        if id_ not in series["x"] or id_ not in series["y"]:
            continue
        bubbles.append({
            "id": id_,
            "name": row[f"name_{lang}"] or row["iso3"],
            "iso3": row["iso3"],
            "continent": continent_index.get(int(row["kontinente_id"])) if pd.notna(row["kontinente_id"]) else None,
            "x": series["x"][id_],
            "y": series["y"][id_],
            "size": series["size"].get(id_) if series.get("size") else None,
        })

    def describe(axis: str, indicator_id: Optional[int]) -> Optional[Dict[str, Any]]:
        if indicator_id is None or indicator_id not in indicators.index:
            return None
        row = indicators.loc[indicator_id]
        return {
            "id": int(indicator_id),
            "name": (names or {}).get(axis) or row[f"name_{lang}"],
            "unit": row[f"einheit_{lang}"] or "",
            "decimals": int(row["dezimalstellen"]),
        }

    return {
        "years": years,
        "axes": {axis: describe(axis, indicator_id) for axis, indicator_id in axes.items()},
        "continents": [
            {"name": name, "colour": CONTINENT_COLOURS[i % len(CONTINENT_COLOURS)]} for i, (_, name) in enumerate(continents)
        ],
        "bubbles": bubbles,
    }
