from datetime import date, timedelta

from shiny import module, reactive, render, req, ui

import activity
import quality
import queries
from formatting import number, percent, timestamp
from i18n import t
from make import ORDERED_TABLE_NAMES
from modules.quality_pages import traffic_light
from schema import Labels
from state import State

MY_CHANGES_DAYS: int = 30
MY_CHANGES_COUNT: int = 8


@module.ui
def start_ui():
    return ui.output_ui("content")


@module.server
def start_server(input, output, session, state: State):

    @reactive.calc
    def labels() -> Labels:
        state.version()
        req(state.db())
        return Labels(state.db(), state.lang())

    def last_change():
        union = " UNION ALL ".join(f"SELECT MAX(gueltig_seit) AS m FROM tab_{t_}" for t_ in ORDERED_TABLE_NAMES)
        return state.db().fetch_df(f"SELECT MAX(m) AS m FROM ({union}) x;")["m"][0]

    def counts():
        df = state.db().fetch_df(
            """
            SELECT (SELECT COUNT(*) FROM view_daten_aktuell) AS werte,
                   (SELECT COUNT(*) FROM view_laender_aktuell) AS laender,
                   (SELECT COUNT(*) FROM view_indikatoren_aktuell) AS indikatoren;
            """
        )
        return df.iloc[0]

    def my_events():
        db = state.db()
        me = db.fetch_df("SELECT nutzer_id FROM view_nutzer_aktuell WHERE name = %s;", [db.user])
        if me.empty:
            return []
        return activity.events(
            db, labels(), state.lang(), date.today() - timedelta(days=MY_CHANGES_DAYS),
            user_id=int(me["nutzer_id"][0]), limit=MY_CHANGES_COUNT,
        )

    @render.ui
    def content():
        db = state.db()
        req(db)
        state.version()
        lang = state.lang()
        c = counts()

        boxes = ui.layout_columns(
            ui.value_box(t("start_values", lang), number(c["werte"], 0, lang)),
            ui.value_box(t("start_countries", lang), number(c["laender"], 0, lang)),
            ui.value_box(t("start_indicators", lang), number(c["indikatoren"], 0, lang)),
            ui.value_box(t("start_last_change", lang), timestamp(last_change(), lang)),
            fill=False,
        )

        events = my_events()
        changes = (
            ui.tags.ul(*[ui.tags.li(activity.sentence(e, lang, labels()), class_="small mb-1") for e in events])
            if events else ui.p(t("start_no_changes", lang), class_="text-muted")
        )

        # all values once, for the checks and the up-to-dateness
        values = queries.values(db, breakdown=queries.ANY_BREAKDOWN)
        found = quality.summary(db, state.thresholds(), values=values)
        checks = ui.tags.ul(
            *[
                ui.tags.li(f"{t('check_' + kind, lang)}: {number(n, 0, lang)}", class_="mb-1")
                for kind, n in found.items() if n
            ]
        ) if any(found.values()) else ui.p("✓", class_="text-success")

        status = quality.status(db, values=values)
        due = status[status["light"] != "green"]
        names = queries.indicators(db).set_index("indikatoren_id")[f"name_{lang}"]
        due_list = ui.tags.ul(
            *[
                ui.tags.li(
                    traffic_light(row["light"]),
                    " ",
                    t(
                        "start_due_line", lang, names.get(row["indikatoren_id"], ""),
                        percent(row["share_expected"] * 100, lang, 0, signed=False), row["expected_year"],
                    ),
                    class_="mb-1",
                )
                for row in due.to_dict("records")
            ],
            class_="list-unstyled",
        ) if not due.empty else ui.p(t("start_all_current", lang), class_="text-success")

        def card(title, body, target):
            return ui.card(
                ui.card_header(title),
                body,
                ui.card_footer(ui.input_action_link(f"go_{target}", t("show_all", lang))),
            )

        return ui.TagList(
            ui.h3(t("start_welcome", lang, db.user), class_="mb-3"),
            boxes,
            ui.layout_columns(
                card(t("start_my_changes", lang), changes, "feed"),
                card(t("start_checks", lang), checks, "checks"),
                card(t("start_due", lang), due_list, "status"),
                col_widths=[5, 3, 4],
            ),
        )

    @reactive.effect
    @reactive.event(input.go_feed)
    def _go_feed():
        state.navigate("feed", mine=True)

    @reactive.effect
    @reactive.event(input.go_checks)
    def _go_checks():
        state.navigate("checks")

    @reactive.effect
    @reactive.event(input.go_status)
    def _go_status():
        state.navigate("status")
