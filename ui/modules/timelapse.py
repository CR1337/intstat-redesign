"""Zeitraffer: an animated bubble chart of all countries through the years (drawn by www/bubbles.js)."""
import json
from typing import Dict, List

import pandas as pd
from shiny import module, reactive, render, req, ui
from shiny.module import resolve_id

import breakdowns
import bubbles
import queries
from help import help_button
from i18n import t
from schema import Labels
from state import State, keep


@module.ui
def timelapse_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("controls"), width=320),
        ui.output_ui("header"),
        ui.div(id=resolve_id("chart"), class_="timelapse"),
        ui.output_ui("drawing"),
    )


@module.server
def timelapse_server(input, output, session, state: State):

    @reactive.calc
    def indicators() -> pd.DataFrame:
        state.version()
        req(state.db())
        return queries.indicators(state.db())

    @reactive.calc
    def countries() -> pd.DataFrame:
        state.version()
        req(state.db())
        return queries.countries(state.db())

    @reactive.calc
    def labels() -> Labels:
        state.version()
        req(state.db())
        return Labels(state.db(), state.lang())

    def indicator_choices(lang: str) -> Dict[str, Dict[str, str]]:
        grouped: Dict[str, Dict[str, str]] = {}
        for row in indicators().to_dict("records"):
            grouped.setdefault(row[f"thema_{lang}"] or "—", {})[str(row["indikatoren_id"])] = row[f"name_{lang}"]
        return {k: dict(sorted(v.items(), key=lambda i: i[1])) for k, v in sorted(grouped.items())}

    @render.ui
    def controls():
        lang = state.lang()
        df = indicators()
        choices = indicator_choices(lang)
        defaults = {
            "x": bubbles.default_indicator(df, bubbles.DEFAULT_X, 0),
            "y": bubbles.default_indicator(df, bubbles.DEFAULT_Y, 1),
            "size": bubbles.default_indicator(df, bubbles.DEFAULT_SIZE, 2),
        }
        return ui.TagList(
            ui.p(t("tl_hint", lang), help_button("timelapse", lang), class_="small text-muted"),
            ui.input_selectize("x", t("tl_x", lang), choices, selected=keep(input, "x", str(defaults["x"])), width="100%"),
            ui.output_ui("x_breakdown_box"),
            ui.input_checkbox("log_x", t("tl_log", lang), value=keep(input, "log_x", True)),
            ui.input_selectize("y", t("tl_y", lang), choices, selected=keep(input, "y", str(defaults["y"])), width="100%"),
            ui.output_ui("y_breakdown_box"),
            ui.input_checkbox("log_y", t("tl_log", lang), value=keep(input, "log_y", False)),
            ui.input_selectize(
                "size", t("tl_size", lang), {"": t("tl_same_size", lang), **choices},
                selected=keep(input, "size", str(defaults["size"])), width="100%",
            ),
            ui.output_ui("size_breakdown_box"),
            ui.input_selectize(
                "group", t("tl_group", lang), {"": t("all_countries", lang), **labels().choices("laendergruppen")},
                selected=keep(input, "group", ""), width="100%",
            ),
            ui.input_action_button("to_explorer", t("tl_to_explorer", lang), class_="btn-sm btn-outline-primary w-100 mt-2"),
        )

    def axes() -> Dict[str, int]:
        req(input.x(), input.y())
        return {"x": int(input.x()), "y": int(input.y()), "size": int(input.size()) if input.size() else None}

    def axis_row(axis: str):
        id_ = axes()[axis]
        if id_ is None:
            return None
        match = indicators()[indicators()["indikatoren_id"] == id_]
        return None if match.empty else match.iloc[0]

    # an indicator with a breakdown (e.g. exports by partner country) needs one breakdown value per axis
    def _breakdown_box(axis: str):
        @output(id=f"{axis}_breakdown_box")
        @render.ui
        def _box():
            name = f"{axis}_breakdown"
            return breakdowns.selector(name, state.db(), labels(), axis_row(axis), state.lang(), keep(input, name, None))

    for axis in ("x", "y", "size"):
        _breakdown_box(axis)

    @reactive.calc
    def data() -> dict:
        state.version()
        chosen = axes()
        values, names = {}, {}
        for axis, indicator_id in chosen.items():
            if indicator_id is None:
                continue
            row = axis_row(axis)
            breakdown = breakdowns.current(input, f"{axis}_breakdown", row)
            df = queries.values(state.db(), indicator_ids=[indicator_id], breakdown=breakdown)
            values[axis] = df[df["datum"].map(lambda d: (d.month, d.day) == (12, 31))]  # annual values only
            names[axis] = breakdowns.series_name(row[f"name_{state.lang()}"], breakdown, labels())
        return bubbles.chart_data(values, countries(), indicators().set_index("indikatoren_id"), chosen, state.lang(), names)

    @render.ui
    def header():
        lang = state.lang()
        d = data()
        if not d["bubbles"]:
            return ui.p(t("tl_empty", lang), class_="text-muted")
        x, y = d["axes"]["x"]["name"], d["axes"]["y"]["name"]
        return ui.div(
            ui.h4(f"{y} {t('tl_versus', lang)} {x}", class_="mb-1"),
            ui.p(t("tl_subtitle", lang, len(d["bubbles"]), d["years"][0], d["years"][-1]), class_="small text-muted"),
        )

    @render.ui
    def drawing():
        lang = state.lang()
        d = data()
        focus: List[int] = queries.group_members(state.db(), int(input.group())) if input.group() else []
        size_axis = d["axes"].get("size")
        options = {
            "input": session.ns("selected"),
            "lang": lang,
            "logX": bool(input.log_x()),
            "logY": bool(input.log_y()),
            "focus": focus or None,
            "sizeName": f"{size_axis['name']} ({size_axis['unit']})" if size_axis else None,
            "texts": {k: t(f"tl_{k}", lang) for k in ("play", "pause", "clear", "search", "log", "size", "between")},
        }
        # "</" would end the script tag
        payload = json.dumps(d).replace("</", "<\\/")
        settings = json.dumps(options).replace("</", "<\\/")
        return ui.tags.script(ui.HTML(f"IntstatBubbles.draw('{session.ns('chart')}', {payload}, {settings});"))

    @reactive.effect
    @reactive.event(input.to_explorer)
    def _to_explorer():
        lang = state.lang()
        try:
            selected = [int(i) for i in input.selected() or []]
        except Exception:
            selected = []
        if not selected and input.group():
            selected = queries.group_members(state.db(), int(input.group()))
        if not selected:
            ui.notification_show(t("tl_choose_first", lang), type="warning")
            return
        config = {"indicator": input.y(), "countries": [str(c) for c in selected], "tab": "time"}
        if breakdowns.of_indicator(axis_row("y")) is not None:
            config["breakdown"] = keep(input, "y_breakdown", "")
        state.navigate("explorer", config=config)
