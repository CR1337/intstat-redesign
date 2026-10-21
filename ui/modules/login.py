from shiny import module, reactive, render, ui

from db import Database, error_message
from i18n import t
from state import State


# MySQL error numbers
ACCESS_DENIED: int = 1045
ACCOUNT_LOCKED: int = 3118


def _login_error(error: Exception, lang: str) -> str:
    number = getattr(error, "errno", None)
    if number == ACCESS_DENIED:
        return t("login_wrong", lang)
    if number == ACCOUNT_LOCKED:
        return t("login_locked", lang)
    return t("login_failed", lang, error_message(error))


@module.server
def login_server(input, output, session, state: State):
    failure = reactive.value("")

    @reactive.effect
    def _show_when_logged_out():
        if state.db() is not None:
            return
        lang = state.lang()
        ui.modal_show(
            ui.modal(
                ui.input_text("user", t("login_user", lang), width="100%"),
                ui.input_password("password", t("login_password", lang), width="100%"),
                ui.output_ui("failure_text"),
                title=t("login_title", lang),
                footer=ui.input_action_button("login", t("login_button", lang), class_="btn-primary"),
                easy_close=False,
            )
        )

    @render.ui
    def failure_text():
        if failure():
            return ui.div(failure(), class_="text-danger")
        return None

    @reactive.effect
    @reactive.event(input.login)
    def _login():
        try:
            db = Database(input.user(), input.password())
        except Exception as e:
            failure.set(_login_error(e, state.lang()))
            return
        failure.set("")
        ui.modal_remove()
        state.db.set(db)
        session.on_ended(db.close)
