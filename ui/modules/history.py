from typing import Callable, Optional

import pandas as pd
from shiny import module, reactive, render, ui

from display import history_frame
from help import labelled
from i18n import t
from messages import friendly
from schema import READ_ONLY_TABLES, Labels, restore_version
from state import State


@module.ui
def history_ui():
    return ui.output_ui("box")


@module.server
def history_server(
    input,
    output,
    session,
    state: State,
    table: Callable[[], str],
    selected_id: Callable[[], Optional[int]],
    labels: Callable[[], Labels],
    keep_focus: Callable[[int], None],
):
    @reactive.calc
    def versions_df() -> pd.DataFrame:
        state.version()
        return state.db().history(table(), selected_id())

    @render.ui
    def box():
        lang = state.lang()
        if selected_id() is None:
            body = ui.p(t("history_hint", lang), class_="text-muted mb-0")
        else:
            body = ui.TagList(ui.output_data_frame("versions"), ui.output_ui("restore_bar"))
        return ui.card(ui.card_header(labelled(t("history", lang), "history", lang)), body)

    @render.data_frame
    def versions():
        if selected_id() is None:
            return None
        frame, styles = history_frame(table(), versions_df(), labels(), state.lang())
        return render.DataGrid(frame, width="100%", styles=styles, selection_mode="row", summary=t("grid_summary", state.lang()))

    def selected_version() -> Optional[pd.Series]:
        try:
            rows = versions.cell_selection()["rows"]
        except Exception:
            return None
        df = versions_df()
        return df.iloc[rows[0]] if rows and rows[0] < len(df) else None

    @render.ui
    def restore_bar():
        lang = state.lang()
        db = state.db()
        if not db.can_write or table() in READ_ONLY_TABLES:
            return None
        version = selected_version()
        latest = versions_df().iloc[-1] if not versions_df().empty else None
        if version is None:
            return ui.p(t("restore_hint", lang), class_="small text-muted mt-2 mb-0")
        is_current = latest is not None and version["gueltig_seit"] == latest["gueltig_seit"] and bool(latest["ist_aktiv"])
        if not bool(version["ist_aktiv"]) or is_current:
            return None
        return ui.input_action_button("restore", t("restore_version", lang), class_="btn-sm btn-outline-primary mt-2")

    @reactive.effect
    @reactive.event(input.restore)
    def _restore():
        lang = state.lang()
        version = selected_version()
        if version is None:
            return
        try:
            restore_version(state.db(), table(), selected_id(), version)
        except Exception as e:
            ui.notification_show(friendly(e, lang), type="error", duration=10)
            return
        ui.notification_show(t("restored", lang), type="message")
        keep_focus(selected_id())
        state.changed()
