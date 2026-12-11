from datetime import date
from typing import Dict, List, Optional, Set

import pandas as pd
from shiny import module, reactive, render, req, ui

import colours
from messages import friendly
from display import table_frame
from forms import form_fields, read_form, row_values
from help import labelled
from i18n import t, table_title
from modules.history import history_server, history_ui
from schema import (
    DEFINITIONS,
    READ_ONLY_TABLES,
    Labels,
    attribute_lists,
    blocking_references,
    id_column,
    restore_deleted,
    linked_ids,
    table_groups,
    zo_args,
)
from state import State, keep

DEFAULT_TABLE: str = "daten"
FOCUS_STYLE = {**colours.cell_background(colours.BLUE_PALE), "font-weight": "600"}


@module.ui
def table_page_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("controls"), width=300),
        ui.output_ui("header"),
        ui.output_data_frame("grid"),
        history_ui("history"),
    )


@module.server
def table_page_server(input, output, session, state: State):
    # id of the row being edited, None while adding a new row
    editing: reactive.Value[Optional[int]] = reactive.value(None)
    # table asked for by another page; used when the controls render for the first time
    requested_table: reactive.Value[Optional[str]] = reactive.value(None)

    # controls

    @render.ui
    def controls():
        lang = state.lang()
        choices = {
            t(group, lang): {name: table_title(name, lang) for name in tables}
            for group, tables in table_groups().items()
        }
        modes = {
            "current": t("mode_current", lang),
            "as_of": t("mode_as_of", lang),
            "deleted": t("mode_deleted", lang),
        }
        return ui.TagList(
            ui.input_select(
                "table", t("table", lang), choices,
                selected=keep(input, "table", None) or requested_table.get() or DEFAULT_TABLE,
            ),
            ui.input_radio_buttons("mode", labelled(t("mode", lang), "table_mode", lang), modes, selected=keep(input, "mode", "current")),
            ui.input_date("as_of_date", t("as_of_date", lang), value=keep(input, "as_of_date", date.today())),
        )

    def table() -> str:
        return input.table()

    def editable() -> bool:
        db = state.db()
        return (
            db is not None
            and db.can_write
            and input.mode() == "current"
            and table() not in READ_ONLY_TABLES
        )

    # data

    @reactive.calc
    def labels() -> Labels:
        state.version()
        db = state.db()
        req(db)
        return Labels(db, state.lang())

    @reactive.calc
    def rows() -> pd.DataFrame:
        state.version()
        db = state.db()
        req(db, input.table(), input.mode())
        if input.mode() == "as_of":
            req(input.as_of_date())
            return db.as_of(table(), input.as_of_date())
        if input.mode() == "deleted":
            return db.deleted(table())
        return db.current(table())

    @render.ui
    def header():
        req(state.db(), input.table())
        lang = state.lang()
        buttons = []
        if editable():
            buttons = [
                ui.input_action_button("add", t("add", lang), class_="btn-primary btn-sm"),
                ui.input_action_button("edit", t("edit", lang), class_="btn-outline-primary btn-sm"),
                ui.input_action_button("delete", t("delete", lang), class_="btn-outline-danger btn-sm"),
            ]
        elif table() in READ_ONLY_TABLES:
            buttons = [ui.span(t("read_only_table", lang), class_="text-muted small")]
        elif input.mode() == "deleted" and state.db().can_write:
            buttons = [ui.input_action_button("restore", t("restore", lang), class_="btn-outline-primary btn-sm")]
        return ui.div(
            ui.div(
                ui.h4(table_title(table(), lang), class_="mb-0"),
                ui.div(DEFINITIONS[table()]["description"], class_="text-muted small"),
            ),
            ui.div(*buttons, class_="d-flex gap-2 align-items-center"),
            class_="d-flex justify-content-between align-items-end mb-2 gap-3",
        )

    # a row asked for by another page (e.g. the search): shown first, highlighted and used
    # like a selected row until the user selects another one; (table, id)
    focused: reactive.Value[Optional[tuple]] = reactive.value(None)

    def focused_id() -> Optional[int]:
        current = focused()
        return current[1] if current and current[0] == input.table() and input.mode() == "current" else None

    def ordered_rows() -> pd.DataFrame:
        df = rows()
        id_ = focused_id()
        if id_ is None:
            return df
        is_focused = df[id_column(table())] == id_
        return pd.concat([df[is_focused], df[~is_focused]])

    @render.data_frame
    def grid():
        db = state.db()
        req(db)
        frame = table_frame(
            db, table(), ordered_rows(), labels(), state.lang(), with_links=input.mode() == "current"
        )
        styles = [{"rows": [0], "style": FOCUS_STYLE}] if focused_id() is not None else None
        return render.DataGrid(
            frame, selection_mode="row", filters=True, width="100%", height="55vh", styles=styles, summary=t("grid_summary", state.lang())
        )

    @reactive.calc
    def selected_id() -> Optional[int]:
        try:
            selected = grid.data_view(selected=True)
        except Exception:
            selected = None
        if selected is None or len(selected) == 0:
            return focused_id()
        return int(selected.iloc[0, 0])

    def selected_row() -> Optional[pd.Series]:
        id_ = selected_id()
        if id_ is None:
            return None
        df = rows()
        match = df[df[id_column(table())] == id_]
        return None if match.empty else match.iloc[0]

    def keep_focus(id_: Optional[int]) -> None:
        """Keep showing a row (and its history) after it was saved or restored."""
        focused.set((table(), int(id_)) if id_ is not None else None)

    history_server("history", state, table, selected_id, labels, keep_focus)

    @reactive.effect
    def _open_request():
        """Requests from other pages, e.g. {"table": "quellen", "row": 3}."""
        request = state.request_for("tables")
        if not request:
            return
        requested_table.set(request["table"])
        ui.update_select("table", selected=request["table"])
        ui.update_radio_buttons("mode", selected="current")
        focused.set((request["table"], request.get("row")) if request.get("row") is not None else None)

    # add / edit

    def show_form(row: Optional[pd.Series]) -> None:
        lang = state.lang()
        db = state.db()
        linked: Dict[str, Set[int]] = {}
        if row is not None:
            for alist in attribute_lists(table()):
                linked[alist.name] = set(linked_ids(db, alist, int(row[id_column(table())])))
        name = table_title(table(), lang)
        title = t("dialog_add", lang, name) if row is None else t("dialog_edit", lang, editing(), name)
        ui.modal_show(
            ui.modal(
                *form_fields(table(), row, labels(), lang, linked),
                title=title,
                footer=ui.TagList(
                    ui.modal_button(t("cancel", lang)),
                    ui.input_action_button("save", t("save", lang), class_="btn-primary"),
                ),
                size="l",
                easy_close=False,
            )
        )

    @reactive.effect
    @reactive.event(input.add)
    def _add():
        editing.set(None)
        show_form(None)

    @reactive.effect
    @reactive.event(input.edit)
    def _edit():
        row = selected_row()
        if row is None:
            ui.notification_show(t("select_row_first", state.lang()), type="warning")
            return
        editing.set(int(row[id_column(table())]))
        show_form(row)

    @reactive.effect
    @reactive.event(input.save)
    def _save():
        lang = state.lang()
        db = state.db()
        result = read_form(input, table(), lang)
        if result.errors:
            ui.notification_show(ui.TagList(*[ui.div(e) for e in result.errors]), type="error")
            return

        try:
            id_ = editing()
            changed = False
            if id_ is None:
                id_ = db.call_proc(f"insert_into_{table()}", result.values + [0])[-1]
                changed = True
            else:
                current = rows()
                old = current[current[id_column(table())] == id_].iloc[0]
                if row_values(table(), old) != result.values:
                    db.call_proc(f"update_{table()}", [id_] + result.values)
                    changed = True
            changed = save_links(id_, result.linked) or changed
        except Exception as e:
            ui.notification_show(friendly(e, lang), type="error", duration=10)
            state.changed()
            return

        ui.modal_remove()
        ui.notification_show(t("saved", lang) if changed else t("no_changes", lang), type="message")
        keep_focus(id_)
        state.changed()

    def save_links(main_id: int, wanted: Dict[str, Set[int]]) -> bool:
        """Insert and delete only the links that changed. Returns whether anything changed."""
        db = state.db()
        changed = False
        for alist in attribute_lists(table()):
            existing = linked_ids(db, alist, main_id)
            target = wanted.get(alist.name, set())
            for other_id in target - set(existing):
                args = zo_args(alist.zo_table, {alist.main_fk: main_id, alist.other_fk: other_id})
                db.call_proc(f"insert_into_{alist.zo_table}", args + [0])
                changed = True
            for other_id in set(existing) - target:
                db.call_proc(f"delete_from_{alist.zo_table}", [existing[other_id]])
                changed = True
        return changed

    # delete

    @reactive.effect
    @reactive.event(input.delete)
    def _delete():
        lang = state.lang()
        id_ = selected_id()
        if id_ is None:
            ui.notification_show(t("select_row_first", lang), type="warning")
            return
        ui.modal_show(
            ui.modal(
                t("confirm_delete", lang, labels().label(table(), id_)),
                title=t("dialog_delete", lang),
                footer=ui.TagList(
                    ui.modal_button(t("cancel", lang)),
                    ui.input_action_button("confirm_delete", t("delete", lang), class_="btn-danger"),
                ),
            )
        )

    @reactive.effect
    @reactive.event(input.confirm_delete)
    def _confirm_delete():
        lang = state.lang()
        db = state.db()
        id_ = selected_id()
        ui.modal_remove()
        if id_ is None:
            return

        used_by: List[str] = blocking_references(db, table(), id_)
        if used_by:
            ui.notification_show(t("still_used", lang, ", ".join(used_by)), type="error", duration=10)
            return

        try:
            # the row's own m:n links go with it
            for alist in attribute_lists(table()):
                for zo_id in linked_ids(db, alist, id_).values():
                    db.call_proc(f"delete_from_{alist.zo_table}", [zo_id])
            db.call_proc(f"delete_from_{table()}", [id_])
        except Exception as e:
            ui.notification_show(friendly(e, lang), type="error", duration=10)
        else:
            ui.notification_show(t("deleted", lang), type="message")
        state.changed()

    # restore (#15)

    @reactive.effect
    @reactive.event(input.restore)
    def _restore():
        lang = state.lang()
        id_ = selected_id()
        if id_ is None:
            ui.notification_show(t("select_row_first", lang), type="warning")
            return
        try:
            new_id, links = restore_deleted(state.db(), table(), id_)
        except Exception as e:
            ui.notification_show(friendly(e, lang), type="error", duration=10)
            return
        ui.notification_show(t("restored_as_new", lang, new_id, links), type="message")
        ui.update_radio_buttons("mode", selected="current")
        keep_focus(new_id)
        state.changed()
