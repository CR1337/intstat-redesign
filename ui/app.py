import os
import sys

UI_DIRECTORY: str = os.path.dirname(os.path.abspath(__file__))
ROOT_DIRECTORY: str = os.path.dirname(UI_DIRECTORY)

# make.py reads the table definitions relative to the repo root
os.chdir(ROOT_DIRECTORY)
sys.path.insert(0, ROOT_DIRECTORY)
sys.path.insert(0, UI_DIRECTORY)

from shiny import App, reactive, render, ui  # noqa: E402

from i18n import LANGUAGES, t  # noqa: E402
from modules.explorer import explorer_server, explorer_ui  # noqa: E402
from modules.login import login_server  # noqa: E402
from modules.table_page import table_page_server, table_page_ui  # noqa: E402
from state import State  # noqa: E402

app_ui = ui.page_navbar(
    ui.nav_panel(ui.output_text("nav_tables", inline=True), table_page_ui("tables"), value="tables"),
    ui.nav_panel(ui.output_text("nav_explorer", inline=True), explorer_ui("explorer"), value="explorer"),
    ui.nav_spacer(),
    ui.nav_control(ui.input_radio_buttons("lang", None, LANGUAGES, selected="de", inline=True)),
    ui.nav_control(ui.output_ui("user_box")),
    title="Intstat2",
    id="nav",
    fillable=False,
)


def server(input, output, session):
    state = State(db=reactive.value(None), lang=lambda: input.lang(), version=reactive.value(0))

    login_server("login", state)
    table_page_server("tables", state)
    explorer_server("explorer", state)

    @render.text
    def nav_tables():
        return t("nav_tables", input.lang())

    @render.text
    def nav_explorer():
        return t("nav_explorer", input.lang())

    @render.ui
    def user_box():
        db = state.db()
        if db is None:
            return None
        lang = input.lang()
        role = t("role_write", lang) if db.can_write else t("role_read", lang)
        return ui.div(
            ui.span(f"{db.user} ({role})", class_="small"),
            ui.input_action_button("logout", t("logout", lang), class_="btn-sm btn-outline-secondary"),
            class_="d-flex align-items-center gap-2",
        )

    @reactive.effect
    @reactive.event(input.logout)
    def _logout():
        db = state.db()
        if db is not None:
            db.close()
        state.db.set(None)


app = App(app_ui, server)
