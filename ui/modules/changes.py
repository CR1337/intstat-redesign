"""Änderungen: activity feed (#13) and comparing two dates (#14)."""
import io
from datetime import date, timedelta
from typing import Optional

import pandas as pd
from shiny import module, reactive, render, req, ui

import activity
import queries
from formatting import day, number
from help import labelled
from i18n import field_title, t, table_title
from make import ORDERED_TABLE_NAMES
from schema import Labels
from state import State, keep

FEED_DAYS: int = 7


@module.ui
def feed_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("controls"), width=300),
        ui.output_ui("header"),
        ui.output_data_frame("grid"),
    )


@module.server
def feed_server(input, output, session, state: State):
    mine_requested = reactive.value(False)

    @reactive.effect
    def _open_request():
        request = state.request_for("feed")
        if request and request.get("mine"):
            mine_requested.set(True)
            me = my_id()
            if me is not None:
                ui.update_selectize("person", selected=str(me))

    @reactive.calc
    def labels() -> Labels:
        state.version()
        req(state.db())
        return Labels(state.db(), state.lang())

    def my_id() -> Optional[int]:
        db = state.db()
        df = db.fetch_df("SELECT nutzer_id FROM view_nutzer_aktuell WHERE name = %s;", [db.user])
        return None if df.empty else int(df["nutzer_id"][0])

    @render.ui
    def controls():
        lang = state.lang()
        people = state.db().fetch_df("SELECT nutzer_id, name FROM view_nutzer_aktuell ORDER BY name;")
        person_default = str(my_id()) if mine_requested.get() and my_id() is not None else ""
        levels = {level: t(f"level_{level}", lang) for level in activity.LEVELS}
        return ui.TagList(
            ui.input_radio_buttons("level", labelled(t("feed_level", lang), "feed_level", lang), levels, selected=keep(input, "level", "all")),
            ui.input_date("since", t("from_date", lang), value=keep(input, "since", date.today() - timedelta(days=FEED_DAYS)), width="100%"),
            ui.input_date("until", t("to_date", lang), value=keep(input, "until", date.today()), width="100%"),
            ui.input_selectize(
                "person", t("person", lang), {"": t("everyone", lang), **{str(i): n for i, n in zip(people["nutzer_id"], people["name"])}},
                selected=keep(input, "person", person_default), width="100%",
            ),
            ui.output_ui("areas_box"),
            ui.input_selectize(
                "indicator", t("indicator", lang), {"": t("all", lang), **labels().choices("indikatoren")},
                selected=keep(input, "indicator", ""), width="100%",
            ),
        )

    def level() -> str:
        return input.level() if "level" in input and input.level() else "all"

    @render.ui
    def areas_box():
        """The areas to choose from depend on the level; single values and indicators need no choice."""
        lang = state.lang()
        allowed = activity.level_tables(level())
        if level() in ("values", "indicators"):
            return ui.p(t(f"level_{level()}_hint", lang), class_="small text-muted")
        tables = {name: table_title(name, lang) for name in ORDERED_TABLE_NAMES if name in allowed}
        selected = [name for name in keep(input, "tables", []) if name in allowed]
        return ui.input_selectize(
            "tables", t("areas", lang), tables, selected=selected, multiple=True, width="100%",
            options={"placeholder": t("all", lang)},
        )

    @reactive.calc
    def events():
        state.version()
        req(input.since(), input.until())
        return activity.events(
            state.db(), labels(), state.lang(), input.since(), input.until(),
            user_id=int(input.person()) if input.person() else None,
            tables=(list(input.tables()) or None) if level() in ("all", "master") and "tables" in input else None,
            indicator_id=int(input.indicator()) if input.indicator() else None,
            level=level(),
        )

    @render.ui
    def header():
        lang = state.lang()
        return ui.div(
            ui.h4(t("nav_feed", lang)),
            ui.p(t("feed_count", lang, len(events()), day(input.since(), lang), day(input.until(), lang)), class_="text-muted"),
        )

    @render.data_frame
    def grid():
        return render.DataGrid(activity.frame(events(), state.lang(), labels()), width="100%", height="65vh", filters=True, summary=t("grid_summary", state.lang()))


@module.ui
def compare_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("controls"), width=300),
        ui.output_ui("summary"),
        ui.output_data_frame("grid"),
        ui.output_ui("download_bar"),
    )


@module.server
def compare_server(input, output, session, state: State):

    @reactive.calc
    def labels() -> Labels:
        state.version()
        req(state.db())
        return Labels(state.db(), state.lang())

    @render.ui
    def controls():
        lang = state.lang()
        lbl = labels()
        return ui.TagList(
            ui.input_date("first", t("state_1", lang), value=keep(input, "first", date.today() - timedelta(days=30)), width="100%"),
            ui.input_date("second", t("state_2", lang), value=keep(input, "second", date.today()), width="100%"),
            ui.p(t("compare_hint", lang), class_="small text-muted"),
            ui.input_selectize("indicators", t("nav_indicator", lang), lbl.choices("indikatoren"), selected=keep(input, "indicators", []), multiple=True, width="100%", options={"placeholder": t("all", lang)}),
            ui.input_selectize("group", t("only_group", lang), {"": t("all_countries", lang), **lbl.choices("laendergruppen")}, selected=keep(input, "group", ""), width="100%"),
        )

    @reactive.calc
    def differences() -> pd.DataFrame:
        state.version()
        req(input.first(), input.second())
        db = state.db()
        first = db.as_of("daten", input.first()).set_index("daten_id")
        second = db.as_of("daten", input.second()).set_index("daten_id")
        ids = first.index.union(second.index)
        df = pd.DataFrame(index=ids)
        for column in ("laender_id", "indikatoren_id", "ugl_werte_id", "datum"):
            df[column] = second[column].reindex(ids).fillna(first[column].reindex(ids))
        df["old"] = first["wert"].reindex(ids)
        df["new"] = second["wert"].reindex(ids)
        df["status"] = "changed"
        df.loc[df["old"].isna(), "status"] = "new"
        df.loc[df["new"].isna(), "status"] = "removed"
        df = df[(df["status"] != "changed") | ((df["old"] - df["new"]).abs() > 1e-12)]
        if input.indicators():
            df = df[df["indikatoren_id"].isin([int(i) for i in input.indicators()])]
        if input.group():
            df = df[df["laender_id"].isin(queries.group_members(db, int(input.group())))]
        return df.reset_index().rename(columns={"index": "daten_id"})

    def frame() -> pd.DataFrame:
        lang = state.lang()
        df = differences()
        lbl = labels()
        return pd.DataFrame(
            {
                t("col_status", lang): [t(f"diff_{s}", lang) for s in df["status"]],
                t("country", lang): [lbl.label("laender", i) for i in df["laender_id"]],
                t("indicator", lang): [lbl.label("indikatoren", i) for i in df["indikatoren_id"]],
                **(
                    {field_title("ugl_werte", lang): [lbl.label("ugl_werte", i) if pd.notna(i) else "" for i in df["ugl_werte_id"]]}
                    if df["ugl_werte_id"].notna().any() else {}
                ),
                t("year", lang): [pd.Timestamp(d).year for d in df["datum"]],
                day(input.first(), lang): df["old"].values,
                day(input.second(), lang): df["new"].values,
                t("difference", lang): (df["new"] - df["old"]).values,
            }
        )

    @render.ui
    def summary():
        lang = state.lang()
        counts = differences()["status"].value_counts()
        return ui.div(
            ui.h4(labelled(t("nav_compare", lang), "compare", lang)),
            ui.p(
                t("compare_summary", lang, day(input.first(), lang), day(input.second(), lang),
                  number(counts.get("new", 0), 0, lang), number(counts.get("changed", 0), 0, lang), number(counts.get("removed", 0), 0, lang)),
                class_="text-muted",
            ),
        )

    @render.data_frame
    def grid():
        return render.DataGrid(frame(), width="100%", height="60vh", filters=True, summary=t("grid_summary", state.lang()))

    @render.ui
    def download_bar():
        req(not differences().empty)
        return ui.download_button("excel", t("download_excel", state.lang()), class_="btn-sm mt-2")

    @render.download(filename=lambda: f"vergleich_{input.first()}_{input.second()}.xlsx")
    def excel():
        buffer = io.BytesIO()
        frame().to_excel(buffer, index=False, sheet_name=t("nav_compare", state.lang())[:31])
        yield buffer.getvalue()
