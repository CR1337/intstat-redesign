"""Prüfen: check list (#10), coverage (#11) and up-to-dateness (#12)."""
from dataclasses import replace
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
from help import help_button, labelled
from i18n import field_title, t
from schema import Labels
from state import State, keep

# a dot in the corporate colours; emoji would come in the colours of the viewer's system font
LIGHT_SYMBOL = "●"


def traffic_light(light: str) -> ui.Tag:
    return ui.span(LIGHT_SYMBOL, style=f"color: {colours.TRAFFIC_LIGHTS[light]}; font-size: 1.25em; line-height: 1")


def _plain(value):
    """A threshold for a number input: 25 instead of 25.0."""
    return int(value) if isinstance(value, float) and value.is_integer() else value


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
        with reactive.isolate():
            current = state.thresholds()
        return ui.TagList(
            ui.input_selectize(
                "indicators", t("nav_indicator", lang), _indicator_choices(indicators(), lang),
                selected=keep(input, "indicators", []), multiple=True, width="100%",
                options={"placeholder": t("all", lang)},
            ),
            ui.input_checkbox_group("kinds", labelled(t("check_kinds", lang), "check_kinds", lang), kinds, selected=keep(input, "kinds", list(kinds))),
            ui.hr(),
            ui.h6(t("thresholds", lang)),
            ui.input_numeric("jump_percent", labelled(t("th_jump_percent", lang), "jump", lang), value=keep(input, "jump_percent", _plain(current.jump_percent)), min=1, step=5, width="100%"),
            ui.input_numeric("jump_points", t("th_jump_points", lang), value=keep(input, "jump_points", _plain(current.jump_points)), min=0.5, step=1, width="100%"),
            ui.output_ui("own_thresholds"),
            ui.input_numeric("outlier_z", labelled(t("th_outlier_z", lang), "outlier_z", lang), value=keep(input, "outlier_z", _plain(current.outlier_z)), min=1, step=0.5, width="100%"),
            ui.input_numeric("provisional_months", labelled(t("th_provisional", lang), "provisional", lang), value=keep(input, "provisional_months", _plain(current.provisional_months)), min=1, step=1, width="100%"),
        )

    @reactive.effect
    def _keep_thresholds():
        """The thresholds typed here apply everywhere (start page, entry, import) and are remembered."""
        names = ("jump_percent", "jump_points", "outlier_z", "provisional_months")
        if not all(name in input for name in names):
            return
        values = {name: input[name]() for name in names}
        # an empty or nonsensical field keeps the last valid threshold
        values = {name: v for name, v in values.items() if v is not None and v > 0}
        if "provisional_months" in values:
            values["provisional_months"] = int(values["provisional_months"])
        with reactive.isolate():
            current = state.thresholds()
        new = replace(current, **values)
        if new != current:
            state.thresholds.set(new)

    # an indicator's own jump threshold

    def rate_ids() -> set:
        return set(quality.rate_indicators(state.db()))

    def limit_text(value: float, rate: bool, lang: str) -> str:
        return f"{number(value, 1, lang)} {t('points', lang)}" if rate else f"{number(value, 1, lang)} %"

    @render.ui
    def own_thresholds():
        lang = state.lang()
        own = state.thresholds().per_indicator
        names = indicators().set_index("indikatoren_id")[f"name_{lang}"]
        rates = rate_ids()
        listed = sorted((names.get(i, str(i)), limit_text(v, i in rates, lang)) for i, v in own.items() if i in names.index)
        overview = (
            ui.tags.ul(*[ui.tags.li(f"{name}: {limit}") for name, limit in listed], class_="small mb-2 ps-3")
            if listed else ui.p(t("th_own_none", lang), class_="small text-muted mb-2")
        )
        return ui.div(
            overview,
            ui.div(
                ui.input_action_button("edit_own", t("th_own_edit", lang), class_="btn-sm btn-outline-primary flex-grow-1"),
                help_button("own_thresholds", lang),
                class_="d-flex align-items-center",
            ),
            class_="mb-3",
        )

    @reactive.effect
    @reactive.event(input.edit_own)
    def _edit_own():
        lang = state.lang()
        current = state.thresholds()
        rates = rate_ids()
        rows = []
        for row in indicators().sort_values(f"name_{lang}").to_dict("records"):
            id_ = int(row["indikatoren_id"])
            rate = id_ in rates
            rows.append(
                ui.tags.tr(
                    ui.tags.td(row[f"name_{lang}"], class_="align-middle"),
                    ui.tags.td(t("th_unit_points" if rate else "th_unit_percent", lang), class_="align-middle text-muted"),
                    ui.tags.td(limit_text(current.jump_points if rate else current.jump_percent, rate, lang),
                               class_="align-middle text-muted"),
                    ui.tags.td(ui.input_numeric(f"own_{id_}", None, value=_plain(current.per_indicator.get(id_)), min=0, step=1, width="110px")),
                )
            )
        ui.modal_show(
            ui.modal(
                ui.p(t("th_own_hint", lang), class_="small text-muted"),
                ui.tags.table(
                    ui.tags.thead(ui.tags.tr(*[ui.tags.th(t(k, lang)) for k in ("indicator", "th_measured", "th_general", "th_own")])),
                    ui.tags.tbody(*rows),
                    class_="table table-sm own-thresholds",
                ),
                title=t("th_own_title", lang),
                footer=ui.TagList(
                    ui.input_action_button("reset_own", t("th_own_reset", lang), class_="btn-outline-secondary me-auto"),
                    ui.modal_button(t("cancel", lang)),
                    ui.input_action_button("save_own", t("save", lang), class_="btn-primary"),
                ),
                size="l",
                easy_close=False,
            )
        )

    @reactive.effect
    @reactive.event(input.save_own)
    def _save_own():
        own = {}
        for id_ in indicators()["indikatoren_id"].astype(int):
            name = f"own_{id_}"
            value = input[name]() if name in input else None
            if value is not None and value > 0:
                own[id_] = float(value)
        state.thresholds.set(replace(state.thresholds(), per_indicator=own))
        ui.modal_remove()
        ui.notification_show(t("saved", state.lang()), type="message")

    @reactive.effect
    @reactive.event(input.reset_own)
    def _reset_own():
        state.thresholds.set(replace(state.thresholds(), per_indicator={}))
        ui.modal_remove()

    @reactive.calc
    def found() -> pd.DataFrame:
        state.version()
        ids = [int(i) for i in input.indicators()] if input.indicators() else None
        df = quality.findings(state.db(), state.thresholds(), ids)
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
            ui.h4(labelled(t("nav_checks", lang), "checks", lang)),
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
        return render.DataGrid(frame, selection_mode="row", filters=True, width="100%", height="60vh", summary=t("grid_summary", state.lang()))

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
        return ui.p(
            t("coverage_summary", lang, percent(missing_share, lang, 1, signed=False), complete, len(m)),
            help_button("coverage", lang), class_="mt-2",
        )

    @render.ui
    def heatmap_box():
        # one line per country, so the height grows with the number of countries
        return ui.output_plot("heatmap", height=f"{max(300, 14 * len(matrix()) + 170)}px")

    @render.plot
    def heatmap():
        lang = state.lang()
        m = matrix()
        req(not m.empty)
        name = indicators().set_index("indikatoren_id").loc[int(input.indicator()), f"name_{lang}"]
        name = breakdowns.series_name(name, breakdowns.current(input, "breakdown", indicator()), labels())
        return charts.coverage_map(m, list(m.index), name, (t("available", lang), t("missing", lang), t("reported_share", lang)), lang)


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
            ui.h4(labelled(t("nav_status", lang), "status", lang)),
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
        return render.DataGrid(frame, selection_mode="row", width="100%", summary=t("grid_summary", state.lang()))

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
