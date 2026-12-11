"""All figures of the UI (matplotlib, so they work offline and can be downloaded as PNG, SVG or PDF)."""
from __future__ import annotations

import io
import json
import os
from datetime import date
from functools import lru_cache
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.collections import PatchCollection  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, ListedColormap  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import Polygon  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

import colours  # noqa: E402
from formatting import day, number  # noqa: E402

COUNTRY_SHAPES: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "countries.geojson")
MISSING_COLOUR: str = colours.MISSING
COLOUR_MAP = LinearSegmentedColormap.from_list("corporate", colours.SCALE)
SCATTER_LABEL_LIMIT: int = 25

plt.rcParams.update(
    {
        "figure.facecolor": colours.WHITE,
        "axes.facecolor": colours.WHITE,
        "savefig.facecolor": colours.WHITE,
        "text.color": colours.BLACK,
        "axes.labelcolor": colours.BLACK,
        "axes.titlecolor": colours.BLACK,
        "axes.edgecolor": colours.GRAY,
        "xtick.color": colours.BLACK,
        "ytick.color": colours.BLACK,
        "grid.color": colours.GRAY,
        "axes.prop_cycle": matplotlib.cycler(color=colours.SERIES),
        "legend.frameon": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
    }
)


def _number_axis(axis, lang: str) -> None:
    axis.set_major_formatter(FuncFormatter(lambda v, _: number(v, 0 if abs(v) >= 100 else 1, lang)))


def _source_line(fig: Figure, text: Optional[str]) -> None:
    if text:
        fig.text(0.01, 0.01, text, fontsize=7, color=colours.TEXT_MUTED, ha="left", va="bottom", wrap=True)


def line_chart(
    series: Dict[str, Tuple[Sequence, Sequence]],
    title: str,
    y_label: str,
    lang: str,
    source: Optional[str] = None,
    dashed: Iterable[str] = (),
) -> Figure:
    """One line per series name; series in `dashed` (e.g. group averages) are dashed."""
    dashed = set(dashed)
    fig, ax = plt.subplots(figsize=(10, 4.6))
    for i, (name, (x, y)) in enumerate(series.items()):
        colour = colours.SERIES[i % len(colours.SERIES)]
        if name in dashed:
            ax.plot(x, y, linestyle="--", linewidth=2, color=colour, label=name)
        else:
            # once the colours repeat, marker and line style still tell the lines apart
            repeat = i // len(colours.SERIES)
            ax.plot(x, y, marker=colours.MARKERS[repeat % len(colours.MARKERS)], markersize=3.5,
                    linestyle=":" if repeat else "-", color=colour, label=name)
    ax.set_title(title)
    ax.set_ylabel(y_label)
    _number_axis(ax.yaxis, lang)
    ax.grid(alpha=0.3)
    if series:
        ax.legend(fontsize=8, ncol=2 if len(series) > 6 else 1)
    fig.autofmt_xdate()
    _source_line(fig, source)
    fig.tight_layout(rect=(0, 0.04 if source else 0, 1, 1))
    return fig


def scatter_chart(
    x: Sequence[float], y: Sequence[float], names: Sequence[str],
    x_label: str, y_label: str, title: str, lang: str, source: Optional[str] = None,
) -> Figure:
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.scatter(x, y, alpha=0.75, color=colours.BLUE, edgecolors=colours.WHITE, linewidths=0.5)
    x, y, names = list(x), list(y), list(names)
    labelled = range(len(names))
    if len(names) > SCATTER_LABEL_LIMIT:
        # with many points only the extremes get a name, otherwise the labels overlap
        order_x = sorted(range(len(x)), key=lambda i: x[i])
        order_y = sorted(range(len(y)), key=lambda i: y[i])
        labelled = set(order_x[:3] + order_x[-3:] + order_y[:3] + order_y[-3:])
    for i in labelled:
        ax.annotate(names[i], (x[i], y[i]), fontsize=7, xytext=(3, 3), textcoords="offset points")
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    ax.set_title(title)
    _number_axis(ax.xaxis, lang)
    _number_axis(ax.yaxis, lang)
    ax.grid(alpha=0.3)
    _source_line(fig, source)
    fig.tight_layout(rect=(0, 0.04 if source else 0, 1, 1))
    return fig


@lru_cache(maxsize=1)
def _shapes() -> List[Tuple[str, List[np.ndarray]]]:
    """(iso3, outer rings) per country; Antarctica is left out."""
    with open(COUNTRY_SHAPES, encoding="utf-8") as f:
        features = json.load(f)["features"]
    result = []
    for feature in features:
        iso3 = feature["properties"]["iso3"]
        if iso3 == "ATA":
            continue
        geometry = feature["geometry"]
        polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
        result.append((iso3, [np.array(polygon[0]) for polygon in polygons]))
    return result


def world_map(values: Dict[str, float], title: str, unit: str, lang: str, source: Optional[str] = None) -> Figure:
    """Countries coloured by value (keyed by ISO 3 code); countries without a value are grey."""
    fig, ax = plt.subplots(figsize=(11, 5.2))
    known = [v for v in values.values() if v is not None and np.isfinite(v)]
    low, high = (min(known), max(known)) if known else (0, 1)
    norm = plt.Normalize(vmin=low, vmax=high if high > low else low + 1)
    scale = COLOUR_MAP

    patches, faces = [], []
    for iso3, rings in _shapes():
        value = values.get(iso3)
        colour = scale(norm(value)) if value is not None and np.isfinite(value) else MISSING_COLOUR
        for ring in rings:
            patches.append(Polygon(ring, closed=True))
            faces.append(colour)
    ax.add_collection(PatchCollection(patches, facecolor=faces, edgecolor="white", linewidth=0.3))
    ax.set_xlim(-180, 180)
    ax.set_ylim(-58, 85)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(title)

    mappable = plt.cm.ScalarMappable(norm=norm, cmap=scale)
    bar = fig.colorbar(mappable, ax=ax, fraction=0.025, pad=0.01)
    bar.set_label(unit)
    _number_axis(bar.ax.yaxis, lang)
    _source_line(fig, source)
    fig.tight_layout()
    return fig


COVERAGE_YEAR_LABELS: int = 30
# height of the share bars above the tiles and the gap below them, in rows
COVERAGE_STRIP: float = 3.0
COVERAGE_STRIP_GAP: float = 0.4


def coverage_map(
    matrix: pd.DataFrame, row_names: Sequence[str], title: str, labels: Tuple[str, str, str], lang: str,
) -> Figure:
    """Countries × years as tiles, gaps in red; above it the share of countries per year, right the gaps per country.

    `labels` = (legend text available, missing, caption of the share per year).
    Everything is drawn into one Axes (rows downwards), so tight_layout, which Shiny applies, can make room for all labels.
    """
    values = matrix.values.astype(bool)
    rows, cols = values.shape
    height = max(3.0, 0.16 * rows + 1.6)
    fig, ax = plt.subplots(figsize=(11, height))
    ax.pcolormesh(np.arange(cols + 1) - 0.5, np.arange(rows + 1) - 0.5, values.astype(float),
                  cmap=ListedColormap([colours.RED, colours.BLUE_LIGHT]), vmin=0, vmax=1,
                  edgecolors=colours.WHITE, linewidth=1.0 if rows < 120 else 0.4)

    # share of countries with a value, per year: bars as high as COVERAGE_STRIP rows, above the tiles
    share = values.mean(axis=0) if rows else np.zeros(cols)
    base = -0.5 - COVERAGE_STRIP_GAP
    ax.bar(range(cols), -COVERAGE_STRIP, bottom=base, width=0.94, color=colours.GRAY_PALE)
    ax.bar(range(cols), -COVERAGE_STRIP * share, bottom=base, width=0.94, color=colours.BLUE)
    ax.annotate(labels[2], (-0.5, base - COVERAGE_STRIP / 2), xytext=(-6, 0), textcoords="offset points",
                fontsize=7.5, color=colours.TEXT_MUTED, ha="right", va="center")

    # number of missing years, per country; complete rows stay empty
    for i, gaps in enumerate((~values).sum(axis=1)):
        if gaps:
            ax.annotate(number(gaps, 0, lang), (cols - 0.5, i), xytext=(6, 0), textcoords="offset points",
                        fontsize=7.5, color=colours.RED_DARK, va="center")

    # room on the right for the counts: about 3 % of the width
    ax.set_xlim(-0.5, cols - 0.5 + max(0.3, 0.03 * cols))
    ax.set_ylim(rows - 0.5, base - COVERAGE_STRIP)
    ax.set_yticks(range(rows), labels=row_names, fontsize=7.5)
    years = [str(c) for c in matrix.columns]
    step = 1 if cols <= COVERAGE_YEAR_LABELS else 5
    ax.set_xticks(range(0, cols, step), labels=years[::step], fontsize=7.5)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(length=0)

    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color=colours.BLACK, pad=22)
    handles = [plt.Rectangle((0, 0), 1, 1, color=colours.BLUE_LIGHT), plt.Rectangle((0, 0), 1, 1, color=colours.RED)]
    ax.legend(handles, labels[:2], loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, fontsize=8,
              handlelength=1, handleheight=1, borderaxespad=0.2, columnspacing=1.5)
    fig.tight_layout()
    return fig


def figure_bytes(fig: Figure, fmt: str) -> bytes:
    buffer = io.BytesIO()
    fig.savefig(buffer, format=fmt, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return buffer.getvalue()


def sparkline(values: Sequence[float], width: int = 110, height: int = 26) -> str:
    """A small inline SVG line, e.g. for the country profile table."""
    values = [float(v) for v in values if v is not None and np.isfinite(v)]
    if len(values) < 2:
        return ""
    low, high = min(values), max(values)
    span = high - low or 1.0
    step = (width - 4) / (len(values) - 1)
    points = " ".join(
        f"{2 + i * step:.1f},{height - 3 - (v - low) / span * (height - 6):.1f}" for i, v in enumerate(values)
    )
    last_x, last_y = points.split(" ")[-1].split(",")
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">'
        f'<polyline points="{points}" fill="none" stroke="{colours.BLUE}" stroke-width="1.5"/>'
        f'<circle cx="{last_x}" cy="{last_y}" r="2" fill="{colours.RED}"/></svg>'
    )


def today_text(lang: str) -> str:
    return day(date.today(), lang)
