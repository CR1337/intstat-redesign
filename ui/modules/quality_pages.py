"""Prüfen: check list (#10), coverage (#11) and up-to-dateness (#12)."""
from datetime import date
from typing import Dict, Optional

import pandas as pd
from shiny import module, reactive, render, req, ui

import breakdowns
import charts
import colours
import quality
import queries
from formatting import number, percent
from i18n import field_title, t
from schema import Labels
from state import State, keep

# a dot in the corporate colours; emoji would come in the colours of the viewer's system font
LIGHT_SYMBOL = "●"


def traffic_light(light: str) -> ui.Tag:
    return ui.span(LIGHT_SYMBOL, style=f"color: {colours.TRAFFIC_LIGHTS[light]}; font-size: 1.25em; line-height: 1")


def _indicator_choices(indicators: pd.DataFrame, lang: str) -> Dict[str, Dict[str, str]]:
    grouped: Dict[str, Dict[str, str]] = {}
    for row in indicators.to_dict("records"):
        grouped.setdefault(row[f"thema_{lang}"] or "—", {})[str(row["indikatoren_id"])] = row[f"name_{lang}"]
    return {k: dict(sorted(v.items(), key=lambda i: i[1])) for k, v in sorted(grouped.items())}


# check list


@module.ui
def checks_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("controls"), width=300),
        ui.output_ui("summary"),
        ui.output_data_frame("grid"),
        ui.output_ui("row_actions"),
    )


@module.server
def checks_server(input, output, session, state: State):

    @reactive.calc
    def labels() -> Labels:
        state.version()
        req(state.db())
        return Labels(state.db(), state.lang())

    @reactive.calc
    def indicators() -> pd.DataFrame:
        state.version()
        req(state.db())
        return queries.indicators(state.db())

    @render.ui
    def controls():
        lang = state.lang()
        kinds = {k: t(f"check_{k}", lang) for k in quality.CHECK_KINDS}
        return ui.TagList(
            ui.input_selectize(
                "indicators", t("nav_indicator", lang), _indicator_choices(indicators(), lang),
                selected=keep(input, "indicators", []), multiple=True, width="100%",
                options={"placeholder": t("all", lang)},
            ),
            ui.input_checkbox_group("kinds", t("check_kinds", lang), kinds, selected=keep(input, "kinds", list(kinds))),
            ui.hr(),
            ui.h6(t("thresholds", lang)),
            ui.input_numeric("jump_percent", t("th_jump_percent", lang), value=keep(input, "jump_percent", quality.DEFAULT_JUMP_PERCENT), min=1, step=5, width="100%"),
            ui.input_numeric("jump_points", t("th_jump_points", lang), value=keep(input, "jump_points", quality.DEFAULT_JUMP_POINTS), min=0.5, step=1, width="100%"),
            ui.input_numeric("outlier_z", t("th_outlier_z", lang), value=keep(input, "outlier_z", quality.DEFAULT_OUTLIER_Z), min=1, step=0.5, width="100%"),
            ui.input_numeric("provisional_months", t("th_provisional", lang), value=keep(input, "provisional_months", quality.DEFAULT_PROVISIONAL_MONTHS), min=1, step=1, width="100%"),
        )

    @reactive.calc
    def found() -> pd.DataFrame:
        state.version()
        thresholds = quality.Thresholds(
            jump_percent=float(input.jump_percent() or quality.DEFAULT_JUMP_PERCENT),
            jump_points=float(input.jump_points() or quality.DEFAULT_JUMP_POINTS),
            outlier_z=float(input.outlier_z() or quality.DEFAULT_OUTLIER_Z),
            provisional_months=int(input.provisional_months() or quality.DEFAULT_PROVISIONAL_MONTHS),
        )
        ids = [int(i) for i in input.indicators()] if input.indicators() else None
        df = quality.findings(state.db(), thresholds, ids)
        return df[df["kind"].isin(input.kinds() or [])].reset_index(drop=True)

    def detail(kind: str, value: float, lang: str) -> str:
        if kind == "jump":
            return percent(value, lang, 0)
        if kind == "jump_points":
            return f"{'+' if value > 0 else ''}{number(value, 1, lang)} {t('points', lang)}"
        if kind == "outlier":
            return f"z = {number(value, 1, lang)}"
        if kind == "provisional":
            return t("days_provisional", lang, number(value, 0, lang))
        if kind == "decimals":
            return t("allowed_decimals", lang, int(value))
        return ""

    @render.ui
    def summary():
        lang = state.lang()
        counts = found()["kind"].value_counts()
        return ui.div(
            ui.h4(t("nav_checks", lang)),
            ui.div(
                *[ui.span(f"{t('check_' + k, lang)}: {int(counts.get(k, 0))}", class_="badge text-bg-light border me-2")
                  for k in quality.CHECK_KINDS],
                class_="mb-2",
            ),
        )

    @render.data_frame
    def grid():
        lang = state.lang()
        df = found()
        lbl = labels()
        decimals = indicators().set_index("indikatoren_id")["dezimalstellen"]
        frame = pd.DataFrame(
            {
                t("check", lang): [t(f"check_{k}", lang) for k in df["kind"]],
                t("country", lang): [lbl.label("laender", i) for i in df["laender_id"]],
                t("indicator", lang): [lbl.label("indikatoren", i) for i in df["indikatoren_id"]],
                **(
                    {field_title("ugl_werte", lang): [lbl.label("ugl_werte", i) if pd.notna(i) else "" for i in df["ugl_werte_id"]]}
                    if df["ugl_werte_id"].notna().any() else {}
                ),
                t("year", lang): df["jahr"].astype(int),
                t("value", lang): [number(v, int(decimals.get(i, 2)), lang) for v, i in zip(df["wert"], df["indikatoren_id"])],
                t("detail", lang): [detail(k, v, lang) for k, v in zip(df["kind"], df["detail"])],
            }
        )
        return render.DataGrid(frame, selection_mode="row", filters=True, width="100%", height="60vh")

    def selected() -> Optional[pd.Series]:
        try:
            rows = grid.cell_selection()["rows"]
        except Exception:
            return None
        if not rows:
            return None
        view_rows = grid.data_view_rows()
        df = found()
        index = rows[0]
        return df.iloc[index] if index < len(df) and index in view_rows else None

    @render.ui
    def row_actions():
        lang = state.lang()
        if selected() is None:
            return ui.p(t("checks_hint", lang), class_="small text-muted mt-2")
        buttons = [ui.input_action_button("to_explorer", t("show_in_explorer", lang), class_="btn-sm btn-outline-primary")]
        if state.db().can_write:
            buttons.append(ui.input_action_button("to_entry", t("correct_value", lang), class_="btn-sm btn-primary"))
        return ui.div(*buttons, class_="d-flex gap-2 mt-2")

    @reactive.effect
    @reactive.event(input.to_explorer)
    def _to_explorer():
        row = selected()
        if row is not None:
            config = {"indicator": str(int(row["indikatoren_id"])), "countries": [str(int(row["laender_id"]))], "tab": "time"}
            if pd.notna(row["ugl_werte_id"]):
                config["breakdown"] = str(int(row["ugl_werte_id"]))
            state.navigate("explorer", config=config)

    @reactive.effect
    @reactive.event(input.to_entry)
    def _to_entry():
        row = selected()
        if row is not None:
            breakdown = int(row["ugl_werte_id"]) if pd.notna(row["ugl_werte_id"]) else None
            state.navigate("entry", indicator=int(row["indikatoren_id"]), year=int(row["jahr"]), breakdown=breakdown)


# coverage


@module.ui
def coverage_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("controls"), width=300),
        ui.output_ui("summary"),
        ui.output_ui("heatmap_box"),
    )


@module.server
def coverage_server(input, output, session, state: State):

    @reactive.calc
    def indicators() -> pd.DataFrame:
        state.version()
        req(state.db())
        return queries.indicators(state.db())

    @render.ui
    def controls():
        lang = state.lang()
        default = str(indicators()["indikatoren_id"].iloc[0]) if not indicators().empty else None
        sorts = {"name": t("sort_name", lang), "gaps": t("sort_gaps", lang)}
        return ui.TagList(
            ui.input_selectize("indicator", t("indicator", lang), _indicator_choices(indicators(), lang), selected=keep(input, "indicator", default), width="100%"),
            ui.output_ui("breakdown_box"),
            ui.input_numeric("first_year", t("from_year", lang), value=keep(input, "first_year", 2000), step=1, width="100%"),
            ui.input_numeric("last_year", t("to_year", lang), value=keep(input, "last_year", date.today().year - 1), step=1, width="100%"),
            ui.input_radio_buttons("sort", t("sort", lang), sorts, selected=keep(input, "sort", "gaps")),
            ui.input_selectize("continent", t("continent", lang), {"": t("all", lang), **continents(lang)}, selected=keep(input, "continent", ""), width="100%"),
        )

    @reactive.calc
    def labels() -> Labels:
        state.version()
        req(state.db())
        return Labels(state.db(), state.lang())

    def indicator() -> Optional[pd.Series]:
        if not input.indicator():
            return None
        match = indicators()[indicators()["indikatoren_id"] == int(input.indicator())]
        return None if match.empty else match.iloc[0]

    @render.ui
    def breakdown_box():
        """For an indicator with a breakdown: one breakdown value, or any of them (the default)."""
        wanted = keep(input, "breakdown", breakdowns.ANY_CHOICE)
        return breakdowns.selector("breakdown", state.db(), labels(), indicator(), state.lang(), wanted, any_choice=True)

    def continents(lang: str) -> Dict[str, str]:
        df = queries.countries(state.db())
        return {str(int(i)): n for i, n in sorted(set(zip(df["kontinente_id"], df[f"kontinent_{lang}"])), key=lambda x: x[1])}

    @reactive.calc
    def matrix() -> pd.DataFrame:
        state.version()
        req(input.indicator(), input.first_year(), input.last_year())
        breakdown = breakdowns.current(input, "breakdown", indicator())
        m = quality.coverage(state.db(), int(input.indicator()), int(input.first_year()), int(input.last_year()), breakdown)
        if isinstance(breakdown, int):
            # a partner country can't report trade with itself; it would always show up as a gap
            m = m.drop(index=queries.breakdown_country(state.db(), breakdown), errors="ignore")
        countries = queries.countries(state.db()).set_index("laender_id")
        if input.continent():
            m = m[m.index.map(countries["kontinente_id"]) == int(input.continent())]
        names = m.index.map(countries[f"name_{state.lang()}"])
        m.index = names
        if input.sort() == "gaps":
            m = m.loc[(~m).sum(axis=1).sort_values(ascending=False, kind="stable").index]
        else:
            m = m.sort_index()
        return m

    @render.ui
    def summary():
        lang = state.lang()
        m = matrix()
        missing_share = (~m).values.mean() * 100 if m.size else 0
        complete = int(m.all(axis=1).sum())
        return ui.p(t("coverage_summary", lang, percent(missing_share, lang, 1, signed=False), complete, len(m)), class_="mt-2")

    @render.ui
    def heatmap_box():
        # one line per country, so the height grows with the number of countries
        return ui.output_plot("heatmap", height=f"{max(300, 14 * len(matrix()) + 120)}px")

    @render.plot
    def heatmap():
        lang = state.lang()
        m = matrix()
        req(not m.empty)
        name = indicators().set_index("indikatoren_id").loc[int(input.indicator()), f"name_{lang}"]
        name = breakdowns.series_name(name, breakdowns.current(input, "breakdown", indicator()), labels())
        return charts.coverage_map(m, list(m.index), name, (t("available", lang), t("missing", lang)))


# up-to-dateness


@module.ui
def status_ui():
    return ui.div(
        ui.output_ui("header"),
        ui.output_data_frame("grid"),
        ui.output_ui("row_actions"),
        class_="p-2",
    )


@module.server
def status_server(input, output, session, state: State):

    @reactive.calc
    def table() -> pd.DataFrame:
        state.version()
        req(state.db())
        status = quality.status(state.db())
        indicators = queries.indicators(state.db()).set_index("indikatoren_id")
        status["name"] = status["indikatoren_id"].map(indicators[f"name_{state.lang()}"])
        status["topic"] = status["indikatoren_id"].map(indicators[f"thema_{state.lang()}"])
        order = {"red": 0, "yellow": 1, "green": 2}
        return status.sort_values(by=["light", "name"], key=lambda c: c.map(order) if c.name == "light" else c).reset_index(drop=True)

    @render.ui
    def header():
        lang = state.lang()
        return ui.div(
            ui.h4(t("nav_status", lang)),
            ui.p(t("status_hint", lang, int(quality.COMPLETE_SHARE * 100), date.today().year - quality.REPORTING_LAG_YEARS), class_="text-muted"),
        )

    @render.data_frame
    def grid():
        lang = state.lang()
        df = table()
        frame = pd.DataFrame(
            {
                t("light", lang): [
                    ui.span(traffic_light(light), " ", t(f"light_{light}", lang))
                    for light in df["light"]
                ],
                t("indicator", lang): df["name"],
                t("topic", lang): df["topic"],
                t("latest_year", lang): df["latest_year"],
                t("reported_latest", lang): [percent(v * 100, lang, 0, signed=False) for v in df["share_latest"]],
                t("expected_year", lang): df["expected_year"],
                t("reported_expected", lang): [percent(v * 100, lang, 0, signed=False) for v in df["share_expected"]],
            }
        )
        return render.DataGrid(frame, selection_mode="row", width="100%")

    def selected() -> Optional[pd.Series]:
        try:
            rows = grid.cell_selection()["rows"]
        except Exception:
            return None
        return table().iloc[rows[0]] if rows else None

    @render.ui
    def row_actions():
        lang = state.lang()
        row = selected()
        if row is None or not state.db().can_write:
            return None
        return ui.input_action_button(
            "to_entry", t("enter_year", lang, int(row["expected_year"])), class_="btn-sm btn-primary mt-2"
        )

    @reactive.effect
    @reactive.event(input.to_entry)
    def _to_entry():
        row = selected()
        if row is not None:
            state.navigate("entry", indicator=int(row["indikatoren_id"]), year=int(row["expected_year"]))
