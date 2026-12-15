from datetime import date
from typing import List, Optional

import pandas as pd
from shiny import module, reactive, render, req, ui

import breakdowns
import queries
from help import labelled
from i18n import field_title, t, table_title
from messages import friendly
from schema import Labels, attribute_lists
from state import State, keep

MAX_ROWS: int = 5000


@module.ui
def bulk_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("controls"), width=320),
        ui.output_ui("actions"),
        ui.output_data_frame("grid"),
    )


@module.server
def bulk_server(input, output, session, state: State):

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
            ui.input_selectize("indicators", t("nav_indicator", lang), lbl.choices("indikatoren"), selected=keep(input, "indicators", []), multiple=True, width="100%"),
            ui.output_ui("breakdown_box"),
            ui.input_selectize("countries", t("countries", lang), lbl.choices("laender"), selected=keep(input, "countries", []), multiple=True, width="100%"),
            ui.input_selectize("group", t("only_group", lang), {"": t("all_countries", lang), **lbl.choices("laendergruppen")}, selected=keep(input, "group", ""), width="100%"),
            ui.input_numeric("first_year", t("from_year", lang), value=keep(input, "first_year", date.today().year - 5), step=1, width="100%"),
            ui.input_numeric("last_year", t("to_year", lang), value=keep(input, "last_year", date.today().year), step=1, width="100%"),
            ui.input_checkbox("without_source", t("only_without_source", lang), value=keep(input, "without_source", False)),
        )

    @reactive.calc
    def indicators() -> pd.DataFrame:
        state.version()
        req(state.db())
        return queries.indicators(state.db()).set_index("indikatoren_id")

    def breakdown_ids() -> List[int]:
        """The breakdowns (ugl) of the chosen indicators, e.g. Partnerland for the trade indicators."""
        chosen = [int(i) for i in input.indicators() or []]
        return sorted({u for u in (breakdowns.of_indicator(indicators().loc[i]) for i in chosen if i in indicators().index) if u})

    @render.ui
    def breakdown_box():
        """For indicators with a breakdown: only some breakdown values (none chosen: all)."""
        lang = state.lang()
        lbl = labels()
        return ui.TagList(*[
            ui.input_selectize(
                f"breakdown_{u}", breakdowns.title(lbl, u, lang), breakdowns.value_choices(state.db(), lbl, u),
                selected=keep(input, f"breakdown_{u}", []), multiple=True, width="100%",
                options={"placeholder": t("all", lang), "plugins": ["remove_button"]},
            )
            for u in breakdown_ids()
        ])

    def wanted_breakdown_values() -> Optional[List[int]]:
        """Chosen breakdown values of all breakdowns, None if nothing is chosen."""
        wanted: List[int] = []
        for u in breakdown_ids():
            try:
                wanted += [int(v) for v in input[f"breakdown_{u}"]() or []]
            except Exception:
                pass
        return wanted or None

    @reactive.calc
    def rows() -> pd.DataFrame:
        state.version()
        db = state.db()
        req(db, input.indicators() or input.countries() or input.group())
        countries = [int(c) for c in input.countries() or []]
        if input.group():
            members = queries.group_members(db, int(input.group()))
            countries = [c for c in countries if c in members] if countries else members
        df = queries.values(
            db,
            indicator_ids=[int(i) for i in input.indicators()] if input.indicators() else None,
            country_ids=countries or None,
            first_year=input.first_year(),
            last_year=input.last_year(),
            breakdown=queries.ANY_BREAKDOWN,
        )
        wanted = wanted_breakdown_values()
        if wanted is not None:
            # values of indicators without a breakdown stay, of the others only the chosen breakdown values
            df = df[df["ugl_werte_id"].isna() | df["ugl_werte_id"].isin(wanted)]
        df = df.head(MAX_ROWS)
        links = queries.links_for(db, list(df["daten_id"]))
        if input.without_source():
            df = df[~df["daten_id"].astype(int).isin(links["quellen"].keys())]
        df = df.copy()
        for alist in attribute_lists("daten"):
            df[alist.name] = [
                ", ".join(sorted(labels().label(alist.references, i) for i in links[alist.name].get(int(d), [])))
                for d in df["daten_id"]
            ]
        return df.reset_index(drop=True)

    @render.data_frame
    def grid():
        lang = state.lang()
        df = rows()
        lbl = labels()
        frame = pd.DataFrame(
            {
                "ID": df["daten_id"].astype(int),
                t("country", lang): [lbl.label("laender", i) for i in df["laender_id"]],
                t("indicator", lang): [lbl.label("indikatoren", i) for i in df["indikatoren_id"]],
                **(
                    {field_title("ugl_werte", lang): [lbl.label("ugl_werte", i) if pd.notna(i) else "" for i in df["ugl_werte_id"]]}
                    if df["ugl_werte_id"].notna().any() else {}
                ),
                t("year", lang): df["jahr"].astype(int),
                t("value", lang): df["wert"],
                **{table_title(a.name, lang): df[a.name] for a in attribute_lists("daten")},
            }
        )
        return render.DataGrid(frame, selection_mode="rows", width="100%", height="60vh", filters=True, summary=t("grid_summary", state.lang()))

    def selected_ids() -> List[int]:
        try:
            selected = grid.data_view(selected=True)
        except Exception:
            return []
        return [] if selected is None else [int(i) for i in selected.iloc[:, 0]]

    @render.ui
    def actions():
        lang = state.lang()
        lists = {a.name: table_title(a.name, lang) for a in attribute_lists("daten")}
        return ui.card(
            ui.layout_columns(
                ui.input_radio_buttons("action", labelled(t("action", lang), "bulk_action", lang), {"add": t("add_to_selected", lang), "remove": t("remove_from_selected", lang)}, selected=keep(input, "action", "add"), width="100%"),
                ui.input_select("list", t("what", lang), lists, selected=keep(input, "list", "metadaten"), width="100%"),
                ui.output_ui("target_select"),
                ui.input_action_button("apply", t("apply", lang), class_="btn-primary w-100"),
                col_widths=[4, 2, 4, 2],
                class_="filter-row",
            ),
            ui.div(
                ui.input_action_button("select_all", t("select_all", lang), class_="btn-sm btn-outline-secondary"),
                ui.output_text("selection_count", inline=True),
                class_="d-flex align-items-center gap-3 mt-3",
            ),
        )

    @render.ui
    def target_select():
        req(input.list())
        alist = next(a for a in attribute_lists("daten") if a.name == input.list())
        choices = labels().choices(alist.references)
        # keeps the entry when the list is redrawn after a change; a new list starts with its first entry
        selected = keep(input, "target", None)
        return ui.input_selectize(
            "target", t("entry", state.lang()), choices, selected=selected if selected in choices else None, width="100%",
        )

    @render.text
    def selection_count():
        return t("selected_count", state.lang(), len(selected_ids()), len(rows()))

    @reactive.effect
    @reactive.event(input.select_all)
    async def _select_all():
        await grid.update_cell_selection({"type": "row", "rows": list(range(len(grid.data_view())))})

    @reactive.effect
    @reactive.event(input.apply)
    def _confirm():
        lang = state.lang()
        ids = selected_ids()
        if not ids or not input.target():
            ui.notification_show(t("select_rows_and_entry", lang), type="warning")
            return
        alist = next(a for a in attribute_lists("daten") if a.name == input.list())
        entry = labels().label(alist.references, int(input.target()))
        key = "confirm_bulk_add" if input.action() == "add" else "confirm_bulk_remove"
        ui.modal_show(
            ui.modal(
                t(key, lang, entry, table_title(alist.name, lang), len(ids)),
                title=t("nav_bulk", lang),
                footer=ui.TagList(
                    ui.modal_button(t("cancel", lang)),
                    ui.input_action_button("confirmed", t("apply", lang), class_="btn-primary"),
                ),
            )
        )

    @reactive.effect
    @reactive.event(input.confirmed)
    def _apply():
        lang = state.lang()
        ui.modal_remove()
        ids = selected_ids()
        try:
            if input.action() == "add":
                n = queries.add_link_to_many(state.db(), input.list(), ids, int(input.target()))
                ui.notification_show(t("bulk_added", lang, n, len(ids) - n), type="message")
            else:
                n = queries.remove_links(state.db(), input.list(), ids, int(input.target()))
                ui.notification_show(t("bulk_removed", lang, n), type="message")
        except Exception as e:
            ui.notification_show(friendly(e, lang), type="error", duration=10)
        state.changed()
