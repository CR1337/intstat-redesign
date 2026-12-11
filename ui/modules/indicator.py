from typing import Dict, Optional

import pandas as pd
from shiny import module, reactive, render, req, ui

import breakdowns
import charts
import queries
from formatting import with_unit
from help import labelled
from i18n import t
from quality import COMPLETE_SHARE
from schema import Labels
from state import State, keep


@module.ui
def indicator_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("controls"), width=300),
        ui.output_ui("header"),
        ui.output_plot("map", height="440px"),
        ui.layout_columns(
            ui.card(ui.card_header(ui.output_text("ranking_title")), ui.output_data_frame("ranking")),
            ui.card(ui.card_header(ui.output_text("groups_title")), ui.output_data_frame("group_averages")),
            col_widths=[7, 5],
        ),
    )


@module.server
def indicator_server(input, output, session, state: State):
    requested: reactive.Value[Optional[int]] = reactive.value(None)

    @reactive.effect
    def _open_request():
        request = state.request_for("indicator")
        if request and request.get("indicator"):
            requested.set(int(request["indicator"]))
            ui.update_selectize("indicator", selected=str(request["indicator"]))

    @reactive.calc
    def indicators() -> pd.DataFrame:
        state.version()
        req(state.db())
        return queries.indicators(state.db())

    @reactive.calc
    def labels() -> Labels:
        state.version()
        req(state.db())
        return Labels(state.db(), state.lang())

    @reactive.calc
    def countries() -> pd.DataFrame:
        state.version()
        req(state.db())
        return queries.countries(state.db())

    @render.ui
    def controls():
        lang = state.lang()
        grouped: Dict[str, Dict[str, str]] = {}
        for row in indicators().to_dict("records"):
            grouped.setdefault(row[f"thema_{lang}"] or "—", {})[str(row["indikatoren_id"])] = row[f"name_{lang}"]
        grouped = {k: dict(sorted(v.items(), key=lambda i: i[1])) for k, v in sorted(grouped.items())}
        default = requested.get() or (int(indicators()["indikatoren_id"].iloc[0]) if not indicators().empty else None)
        return ui.TagList(
            ui.input_selectize("indicator", t("indicator", state.lang()), grouped, selected=str(keep(input, "indicator", default))),
            ui.output_ui("breakdown_box"),
            ui.output_ui("year_select"),
        )

    def indicator() -> pd.Series:
        req(input.indicator())
        df = indicators()
        match = df[df["indikatoren_id"] == int(input.indicator())]
        req(not match.empty)
        return match.iloc[0]

    @render.ui
    def breakdown_box():
        return breakdowns.selector("breakdown", state.db(), labels(), indicator(), state.lang(), keep(input, "breakdown", None))

    def breakdown() -> queries.Breakdown:
        return breakdowns.current(input, "breakdown", indicator())

    def name() -> str:
        return breakdowns.series_name(indicator()[f"name_{state.lang()}"], breakdown(), labels())

    @reactive.calc
    def all_values() -> pd.DataFrame:
        state.version()
        df = queries.values(state.db(), indicator_ids=[int(indicator()["indikatoren_id"])], breakdown=breakdown())
        names = countries().set_index("laender_id")
        lang = state.lang()
        df["land"] = df["laender_id"].map(names[f"name_{lang}"])
        df["iso3"] = df["laender_id"].map(names["iso3"])
        return df

    def best_year() -> Optional[int]:
        """The latest year that most countries have already reported."""
        per_year = all_values().groupby("jahr")["laender_id"].nunique()
        if per_year.empty:
            return None
        good = per_year[per_year >= COMPLETE_SHARE * per_year.max()]
        return int(good.index.max())

    @render.ui
    def year_select():
        years = sorted(all_values()["jahr"].unique(), reverse=True)
        req(years)
        choices = {str(y): str(y) for y in years}
        selected = keep(input, "year", None)
        if selected not in choices:
            selected = str(best_year())
        return ui.input_select("year", labelled(t("year", state.lang()), "indicator_year", state.lang()), choices, selected=selected)

    @reactive.calc
    def year_values() -> pd.DataFrame:
        req(input.year())
        df = all_values()
        return df[df["jahr"] == int(input.year())].sort_values("wert", ascending=False)

    def unit() -> str:
        return indicator()[f"einheit_{state.lang()}"] or ""

    def possible_countries() -> int:
        """Countries that can report the series: a partner country doesn't trade with itself."""
        n = len(countries())
        if isinstance(breakdown(), int) and queries.breakdown_country(state.db(), breakdown()) in set(countries()["laender_id"]):
            n -= 1
        return n

    @render.ui
    def header():
        lang = state.lang()
        row = indicator()
        df = year_values()
        decimals = int(row["dezimalstellen"])
        boxes = []
        if not df.empty:
            top, bottom = df.iloc[0], df.iloc[-1]
            boxes = [
                ui.value_box(t("highest", lang), with_unit(top["wert"], decimals, unit(), lang), top["land"]),
                ui.value_box(t("lowest", lang), with_unit(bottom["wert"], decimals, unit(), lang), bottom["land"]),
                ui.value_box(t("median", lang), with_unit(df["wert"].median(), decimals, unit(), lang)),
                ui.value_box(t("reported", lang), f"{len(df)} / {possible_countries()}", t("countries", lang)),
            ]
        return ui.TagList(
            ui.h3(name(), class_="mb-1"),
            ui.p(
                f"{row[f'beschreibung_{lang}'] or ''} {t('unit', lang)}: {unit()}"
                + (f" · {t('source_code', lang)}: {row['quellen_indikatoren_id']}" if row["quellen_indikatoren_id"] else ""),
                class_="text-muted",
            ),
            ui.layout_columns(*boxes, fill=False) if boxes else None,
        )

    @render.plot
    def map():
        lang = state.lang()
        df = year_values()
        req(not df.empty)
        values = dict(zip(df["iso3"], df["wert"]))
        title = f"{name()} {input.year()}"
        source = queries.citation(state.db(), list(df["daten_id"]), lang)
        return charts.world_map(values, title, unit(), lang, source)

    @render.text
    def ranking_title():
        return t("ranking", state.lang(), input.year())

    @render.data_frame
    def ranking():
        lang = state.lang()
        df = year_values()
        decimals = int(indicator()["dezimalstellen"])
        frame = pd.DataFrame(
            {
                t("rank", lang): range(1, len(df) + 1),
                t("country", lang): df["land"].values,
                f"{t('value', lang)} ({unit()})": df["wert"].round(decimals).values,
            }
        )
        return render.DataGrid(frame, width="100%", height="420px", filters=True, summary=t("grid_summary", state.lang()))

    @render.text
    def groups_title():
        return t("group_averages", state.lang())

    @render.data_frame
    def group_averages():
        lang = state.lang()
        df = year_values().set_index("laender_id")["wert"]
        groups = queries.groups(state.db())
        memberships = queries.memberships(state.db())
        decimals = int(indicator()["dezimalstellen"])
        rows = []
        for group in groups.to_dict("records"):
            members = memberships[memberships["laendergruppen_id"] == group["laendergruppen_id"]]["laender_id"]
            reported = df[df.index.isin(members)]
            if members.empty:
                continue
            rows.append(
                {
                    t("country_group_title", lang): group[f"name_{lang}"],
                    t("average", lang): round(reported.mean(), decimals) if not reported.empty else None,
                    t("reported", lang): f"{len(reported)} / {len(members)}",
                }
            )
        return render.DataGrid(pd.DataFrame(rows), width="100%", summary=t("grid_summary", state.lang()))
