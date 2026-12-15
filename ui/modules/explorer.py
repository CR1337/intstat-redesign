import itertools
import json
from datetime import date
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from shiny import module, reactive, render, req, ui

import breakdowns
import charts
import queries
from help import labelled
from i18n import t, table_title
from schema import Labels, attribute_lists
from state import State, encode_view, keep

DEFAULT_START: date = date(2000, 1, 1)
DEFAULT_BASE_YEAR: int = 2015
MODES = ("absolute", "index", "change")
_loads = itertools.count(1)


@module.ui
def explorer_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("controls"), ui.output_ui("views"), width=340),
        ui.navset_card_underline(
            ui.nav_panel(ui.output_text("tab_time", inline=True), ui.output_ui("hint"), ui.output_plot("chart", height="400px"), value="time"),
            ui.nav_panel(ui.output_text("tab_scatter", inline=True), ui.output_ui("scatter_controls"), ui.output_plot("scatter", height="420px"), value="scatter"),
            id="tab",
            footer=ui.output_ui("chart_tools"),
        ),
        ui.layout_columns(
            ui.card(ui.output_data_frame("values_grid"), ui.output_ui("download_button")),
            ui.output_ui("details"),
            col_widths=[7, 5],
        ),
    )


@module.server
def explorer_server(input, output, session, state: State):
    # a selection to apply, from another page, a saved view or remembered settings: (number, config)
    applied: reactive.Value[Optional[tuple]] = reactive.value(None)
    used_request = {"number": None}
    # values of the last render, for inputs the browser has not reported back yet
    rendered: Dict[str, Any] = {}
    # a breakdown value from a restored selection, for breakdown_box
    pending: Dict[str, Any] = {"breakdown": ""}

    @reactive.effect
    def _open_request():
        request = state.request_for("explorer")
        if not request:
            return
        config = dict(request.get("config") or {})
        if "countries" in request:
            config["countries"] = [str(c) for c in request["countries"]]
        applied.set((next(_loads), config))
        if config.get("tab") in ("time", "scatter"):
            ui.update_navset("tab", selected=config["tab"])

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

    def indicator_choices(lang: str) -> Dict[str, Dict[str, str]]:
        grouped: Dict[str, Dict[str, str]] = {}
        for row in indicators().to_dict("records"):
            grouped.setdefault(row[f"thema_{lang}"] or "—", {})[str(row["indikatoren_id"])] = row[f"name_{lang}"]
        return {k: dict(sorted(v.items(), key=lambda i: i[1])) for k, v in sorted(grouped.items())}

    @render.ui
    def controls():
        lang = state.lang()
        lbl = labels()
        request = applied()
        use_config = request is not None and request[0] != used_request["number"]
        config = request[1] if use_config else {}
        if use_config:
            used_request["number"] = request[0]

        def value(name: str, default: Any = None) -> Any:
            if name in config:
                result = config[name]
            elif name in input:
                result = keep(input, name, default)
            else:
                result = rendered.get(name, default)
            if isinstance(result, tuple):
                # stored settings come back as tuples; selectize only takes a list as several values
                result = list(result)
            rendered[name] = result
            return result

        period = value("period", (DEFAULT_START, date.today()))
        # the breakdown input is rendered with the indicator (breakdown_box), but restored from here
        pending["breakdown"] = value("breakdown", "")
        modes = {m: t(f"mode_{m}", lang) for m in MODES}
        return ui.TagList(
            ui.input_selectize("indicator", t("indicator", lang), indicator_choices(lang), selected=value("indicator"), width="100%"),
            ui.input_selectize("countries", t("countries", lang), lbl.choices("laender"), selected=value("countries", []), multiple=True, width="100%"),
            ui.div(
                ui.input_selectize("group", t("country_group", lang), lbl.choices("laendergruppen"), width="100%"),
                ui.input_action_button("add_group", t("add_group", lang), class_="btn-sm btn-outline-secondary"),
                class_="stacked",
            ),
            ui.input_date_range("period", t("date_range", lang), start=period[0], end=period[1], separator=t("date_separator", lang), width="100%"),
            ui.output_ui("breakdown_box"),
            ui.input_radio_buttons("mode", labelled(t("display", lang), "explorer_display", lang), modes, selected=value("mode", "absolute")),
            ui.input_numeric("base_year", t("base_year", lang), value=value("base_year", DEFAULT_BASE_YEAR), min=1900, max=2100, step=1, width="100%"),
            ui.input_selectize(
                "averages", t("group_lines", lang), lbl.choices("laendergruppen"),
                selected=value("averages", []), multiple=True, width="100%",
            ),
        )

    def config_now() -> Dict[str, Any]:
        start, end = input.period()
        return {
            "indicator": input.indicator(),
            "countries": list(input.countries() or []),
            "period": [str(start), str(end)],
            "breakdown": keep(input, "breakdown", "") if breakdowns.of_indicator(indicator()) is not None else "",
            "x_breakdown": keep(input, "x_breakdown", ""),
            "mode": input.mode(),
            "base_year": input.base_year(),
            "averages": list(input.averages() or []),
            "tab": input.tab(),
            "x_indicator": keep(input, "x_indicator", None),
            "scatter_year": keep(input, "scatter_year", None),
        }

    @reactive.effect
    def _remember_config():
        try:
            state.explorer_config.set(config_now())
        except Exception:
            pass  # controls not rendered yet

    @reactive.effect
    @reactive.event(input.add_group)
    def _add_group():
        req(input.group())
        members = queries.group_members(state.db(), int(input.group()))
        selected = list(input.countries() or []) + [str(m) for m in members]
        ui.update_selectize("countries", selected=list(dict.fromkeys(selected)))

    # data

    def indicator_row(id_) -> Optional[pd.Series]:
        if not id_:
            return None
        df = indicators()
        match = df[df["indikatoren_id"] == int(id_)]
        return None if match.empty else match.iloc[0]

    @reactive.calc
    def indicator() -> Optional[pd.Series]:
        return indicator_row(input.indicator())

    def unit() -> str:
        row = indicator()
        return "" if row is None else (row[f"einheit_{state.lang()}"] or "")

    @render.ui
    def breakdown_box():
        """Only for indicators with a breakdown: all its values, e.g. every partner country."""
        with reactive.isolate():
            wanted = keep(input, "breakdown", "") or pending["breakdown"]
        pending["breakdown"] = ""
        return breakdowns.selector("breakdown", state.db(), labels(), indicator(), state.lang(), wanted)

    @reactive.calc
    def breakdown() -> queries.Breakdown:
        """Which values of the indicator to show: those without a breakdown value, or those of the chosen one."""
        return breakdowns.current(input, "breakdown", indicator())

    @reactive.calc
    def values() -> pd.DataFrame:
        state.version()
        countries = [int(c) for c in input.countries() or []]
        req(indicator() is not None, countries)
        start, end = input.period()
        df = queries.values(state.db(), [int(input.indicator())], countries, start.year, end.year, breakdown())
        df["land"] = [labels().label("laender", i) for i in df["laender_id"]]
        df["wert"] = df["wert"].round(int(indicator()["dezimalstellen"]))
        return df

    @reactive.calc
    def averages() -> pd.DataFrame:
        """Unweighted mean over the members of each chosen group that reported, per year."""
        groups = [int(g) for g in input.averages() or []]
        empty = pd.DataFrame(columns=["land", "jahr", "datum", "wert"])
        if not groups or indicator() is None:
            return empty
        start, end = input.period()
        memberships = queries.memberships(state.db())
        df = queries.values(state.db(), [int(input.indicator())], first_year=start.year, last_year=end.year, breakdown=breakdown())
        parts = []
        for group in groups:
            members = memberships[memberships["laendergruppen_id"] == group]["laender_id"]
            own = df[df["laender_id"].isin(members)]
            mean = own.groupby(["jahr", "datum"], as_index=False)["wert"].mean()
            mean["land"] = f"Ø {labels().label('laendergruppen', group)}"
            parts.append(mean)
        return pd.concat(parts, ignore_index=True) if parts else empty

    def transform(df: pd.DataFrame) -> pd.DataFrame:
        """Adds the column `shown` for the chosen display mode."""
        df = df.sort_values(["land", "jahr"]).copy()
        mode = input.mode()
        if mode == "index":
            base_year = int(input.base_year() or DEFAULT_BASE_YEAR)
            base = df[df["jahr"] == base_year].set_index("land")["wert"]
            df["shown"] = df["wert"] / df["land"].map(base) * 100
        elif mode == "change":
            previous = df.groupby("land")["wert"].shift(1)
            consecutive = df.groupby("land")["jahr"].shift(1) == df["jahr"] - 1
            df["shown"] = np.where(consecutive, (df["wert"] - previous) / previous.abs() * 100, np.nan)
        else:
            df["shown"] = df["wert"]
        return df

    def y_label() -> str:
        lang = state.lang()
        if input.mode() == "index":
            return t("index_label", lang, int(input.base_year() or DEFAULT_BASE_YEAR))
        if input.mode() == "change":
            return t("change_label", lang)
        return unit()

    def citation() -> str:
        df = values()
        return queries.citation(state.db(), list(df["daten_id"]), state.lang()) if not df.empty else ""

    # time series

    @render.text
    def tab_time():
        return t("tab_time", state.lang())

    @render.text
    def tab_scatter():
        return t("tab_scatter", state.lang())

    @render.ui
    def hint():
        lang = state.lang()
        if indicator() is None or not input.countries():
            return ui.p(t("choose_indicator", lang), class_="text-muted")
        if values().empty:
            return ui.p(t("no_data", lang), class_="text-muted")
        return None

    def time_figure(with_source: bool):
        df = values()
        req(not df.empty)
        lines = transform(pd.concat([df, averages()], ignore_index=True))
        series = {
            name: (group["datum"], group["shown"])
            for name, group in lines.groupby("land", sort=False)
            if group["shown"].notna().any()
        }
        dashed = set(averages()["land"])
        title = breakdowns.series_name(indicator()[f"name_{state.lang()}"], breakdown(), labels())
        return charts.line_chart(series, title, y_label(), state.lang(), citation() if with_source else None, dashed)

    @render.plot
    def chart():
        return time_figure(with_source=False)

    # relationship of two indicators

    @render.ui
    def scatter_controls():
        lang = state.lang()
        request = applied()
        config = request[1] if request else {}
        x_default = keep(input, "x_indicator", None) or config.get("x_indicator")
        year_default = keep(input, "scatter_year", None) or config.get("scatter_year")
        years = [str(y) for y in range(date.today().year - 1, 1999, -1)]
        return ui.layout_columns(
            ui.input_selectize("x_indicator", labelled(t("x_indicator", lang), "explorer_scatter", lang), indicator_choices(lang), selected=x_default, width="100%"),
            ui.output_ui("x_breakdown_box"),
            ui.input_select("scatter_year", t("year", lang), years, selected=year_default or str(date.today().year - 3), width="100%"),
        )

    @render.ui
    def x_breakdown_box():
        request = applied()
        wanted = keep(input, "x_breakdown", "") or (request[1] if request else {}).get("x_breakdown")
        return breakdowns.selector("x_breakdown", state.db(), labels(), indicator_row(input.x_indicator()), state.lang(), wanted)

    @reactive.calc
    def scatter_data() -> pd.DataFrame:
        state.version()
        x_row, y_row = indicator_row(input.x_indicator()), indicator()
        req(x_row is not None, y_row is not None, input.scatter_year())
        year = int(input.scatter_year())
        countries = [int(c) for c in input.countries() or []] or None
        # read separately: both axes can be the same indicator with different breakdown values
        x = queries.values(state.db(), [int(x_row["indikatoren_id"])], countries, year, year, breakdowns.current(input, "x_breakdown", x_row))
        y = queries.values(state.db(), [int(y_row["indikatoren_id"])], countries, year, year, breakdown())
        table = pd.merge(
            x.groupby("laender_id")["wert"].first().rename("x"), y.groupby("laender_id")["wert"].first().rename("y"),
            left_index=True, right_index=True,
        ).dropna()
        req(not table.empty)
        return pd.DataFrame(
            {"land": [labels().label("laender", i) for i in table.index], "x": table["x"].values, "y": table["y"].values}
        )

    def scatter_figure(with_source: bool):
        lang = state.lang()
        df = scatter_data()
        x_row, y_row = indicator_row(input.x_indicator()), indicator()
        x_name = breakdowns.series_name(x_row[f"name_{lang}"], breakdowns.current(input, "x_breakdown", x_row), labels())
        y_name = breakdowns.series_name(y_row[f"name_{lang}"], breakdown(), labels())
        x_label = f"{x_name} ({x_row[f'einheit_{lang}']})"
        y_label_ = f"{y_name} ({y_row[f'einheit_{lang}']})"
        title = f"{y_name} / {x_name} {input.scatter_year()}"
        return charts.scatter_chart(df["x"], df["y"], df["land"], x_label, y_label_, title, lang, citation() if with_source else None)

    @render.plot
    def scatter():
        return scatter_figure(with_source=False)

    # downloads and citation (#18, #19)

    @render.ui
    def chart_tools():
        lang = state.lang()
        req(indicator() is not None and input.countries())
        return ui.div(
            ui.div(
                ui.download_button("png", "PNG", class_="btn-sm btn-outline-secondary"),
                ui.download_button("svg", "SVG", class_="btn-sm btn-outline-secondary"),
                ui.input_action_button("copy_citation", t("copy_citation", lang), class_="btn-sm btn-outline-secondary"),
                class_="d-flex gap-2 mb-2",
            ),
            ui.div(citation(), class_="small text-muted"),
        )

    def figure_for_tab(with_source: bool):
        return scatter_figure(with_source) if input.tab() == "scatter" else time_figure(with_source)

    @render.download(filename=lambda: f"intstat2_{date.today().isoformat()}.png")
    def png():
        yield charts.figure_bytes(figure_for_tab(True), "png")

    @render.download(filename=lambda: f"intstat2_{date.today().isoformat()}.svg")
    def svg():
        yield charts.figure_bytes(figure_for_tab(True), "svg")

    @reactive.effect
    @reactive.event(input.copy_citation)
    async def _copy_citation():
        await session.send_custom_message("copy-text", citation())
        ui.notification_show(t("copied", state.lang()), type="message", duration=3)

    # table, details, CSV

    def table_frame() -> pd.DataFrame:
        lang = state.lang()
        df = transform(values())
        value_title = f"{t('value', lang)} ({unit()})" if unit() else t("value", lang)
        frame = pd.DataFrame(
            {
                "ID": df["daten_id"].astype(int),
                t("country", lang): df["land"],
                t("year", lang): df["jahr"].astype(int),
                value_title: df["wert"],
                t("calculated", lang): ["✓" if b else "" for b in df["berechnet"]],
            }
        )
        if input.mode() != "absolute":
            frame[y_label()] = df["shown"].round(1).values
        return frame

    @render.data_frame
    def values_grid():
        return render.DataGrid(table_frame(), selection_mode="row", width="100%", height="300px", filters=True, summary=t("grid_summary", state.lang()))

    @render.ui
    def download_button():
        req(not values().empty)
        return ui.download_button("download", t("download_csv", state.lang()), class_="btn-sm mt-2")

    @render.download(filename=lambda: f"daten_{date.today().isoformat()}.csv")
    def download():
        yield table_frame().to_csv(index=False, sep=";")

    @render.ui
    def details():
        lang = state.lang()
        try:
            selected = values_grid.data_view(selected=True)
        except Exception:
            selected = None
        if selected is None or len(selected) == 0:
            body = [ui.p(t("details_hint", lang), class_="text-muted mb-0")]
        else:
            daten_id = int(selected.iloc[0, 0])
            links = queries.links_for(state.db(), [daten_id])
            body = []
            for alist in attribute_lists("daten"):
                names = sorted(labels().label(alist.references, i) for i in links[alist.name].get(daten_id, []))
                body.append(ui.div(ui.strong(table_title(alist.name, lang)), ": ", ", ".join(names) or "—", class_="mb-1"))
        return ui.card(ui.card_header(t("details", lang)), *body)

    # saved views (#9): kept in the browser with the other settings, shared as links that carry the view

    @render.ui
    def views():
        lang = state.lang()
        choices = {"": "—", **{name: name for name in sorted(state.saved_views(), key=str.lower)}}
        return ui.TagList(
            ui.hr(),
            ui.h6(labelled(t("saved_views", lang), "explorer_views", lang)),
            ui.input_selectize("view", None, choices, width="100%"),
            ui.div(
                ui.input_action_button("copy_link", t("copy_link", lang), class_="btn-sm btn-outline-secondary"),
                ui.input_action_button("delete_view", t("delete", lang), class_="btn-sm btn-outline-danger"),
                class_="d-flex gap-2",
            ),
            ui.input_text("view_name", t("view_name", lang), width="100%"),
            ui.input_action_button("save_view", t("save_view", lang), class_="btn-sm btn-primary"),
            ui.p(t("views_local_hint", lang), class_="small text-muted"),
        )

    def selected_view() -> Optional[Dict[str, Any]]:
        return state.saved_views().get(input.view()) if input.view() else None

    @reactive.effect
    @reactive.event(input.view)
    def _load_view():
        config = selected_view()
        if config is None:
            return
        applied.set((next(_loads), config))
        if config.get("tab") in ("time", "scatter"):
            ui.update_navset("tab", selected=config["tab"])

    @reactive.effect
    @reactive.event(input.save_view)
    def _save_view():
        lang = state.lang()
        name = (input.view_name() or "").strip()
        if not name:
            ui.notification_show(t("required", lang, t("view_name", lang)), type="warning")
            return
        # through JSON, so dates and tuples are stored the way they come back from the browser
        config = json.loads(json.dumps(config_now(), default=str))
        state.saved_views.set({**state.saved_views(), name: config})
        ui.notification_show(t("view_saved", lang, name), type="message")

    @reactive.effect
    @reactive.event(input.delete_view)
    def _delete_view():
        if selected_view() is None:
            ui.notification_show(t("choose_view_first", state.lang()), type="warning")
            return
        views = dict(state.saved_views())
        views.pop(input.view(), None)
        state.saved_views.set(views)

    @reactive.effect
    @reactive.event(input.copy_link)
    async def _copy_link():
        config = selected_view()
        if config is None:
            ui.notification_show(t("choose_view_first", state.lang()), type="warning")
            return
        c = session.clientdata
        port = f":{c.url_port()}" if c.url_port() else ""
        link = f"{c.url_protocol()}//{c.url_hostname()}{port}{c.url_pathname()}?ansicht={encode_view(config)}"
        await session.send_custom_message("copy-text", link)
        ui.notification_show(t("link_copied", state.lang(), link), type="message", duration=8)
