from typing import Callable, Optional

from shiny import module, render, ui

from display import history_frame
from i18n import t
from schema import Labels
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
):
    @render.ui
    def box():
        lang = state.lang()
        if selected_id() is None:
            body = ui.p(t("history_hint", lang), class_="text-muted mb-0")
        else:
            body = ui.output_data_frame("versions")
        return ui.card(ui.card_header(t("history", lang)), body)

    @render.data_frame
    def versions():
        id_ = selected_id()
        if id_ is None:
            return None
        state.version()
        df = state.db().history(table(), id_)
        frame, styles = history_frame(table(), df, labels(), state.lang())
        return render.DataGrid(frame, width="100%", styles=styles)
