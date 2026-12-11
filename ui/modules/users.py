"""Benutzer: user management (#26), for accounts with CREATE USER such as root.

The generated roles can't manage users, and the database grants are left as they are.
"""
import re
from typing import Dict, List, Optional

import pandas as pd
from shiny import module, reactive, render, req, ui

from formatting import timestamp
from help import labelled
from i18n import t
from make import ORDERED_TABLE_NAMES
from messages import friendly
from state import State, keep

# keep in sync with templates/sql/users/per_db/users.sql.jinja2
ROLE_GRANTS: Dict[str, List[str]] = {
    "read": ["GRANT SELECT, SHOW VIEW ON intstat2.* TO %s@'%'"],
    "write": ["GRANT SELECT, EXECUTE, LOCK TABLES, SHOW VIEW ON intstat2.* TO %s@'%'"],
    "super": [
        "GRANT ALL PRIVILEGES ON intstat2.* TO %s@'%'",
        "GRANT SUPER ON *.* TO %s@'%'",
    ],
}
USER_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,32}$")
MIN_PASSWORD_LENGTH: int = 8
# accounts MySQL itself needs
SYSTEM_USERS = {"root", "mysql.sys", "mysql.session", "mysql.infoschema"}


def role_of(grants: List[str]) -> str:
    text = " ".join(grants)
    if "ALL PRIVILEGES" in text:
        return "super"
    if "EXECUTE" in text:
        return "write"
    return "read"


@module.ui
def users_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("create_form"), width=320),
        ui.output_ui("header"),
        ui.output_data_frame("grid"),
        ui.output_ui("row_actions"),
    )


@module.server
def users_server(input, output, session, state: State):

    def roles(lang: str) -> Dict[str, str]:
        return {"read": t("role_read", lang), "write": t("role_write", lang), "super": t("role_super", lang)}

    @reactive.calc
    def accounts() -> pd.DataFrame:
        state.version()
        db = state.db()
        req(db and db.is_admin)
        df = db.fetch_df("SELECT user, account_locked FROM mysql.user WHERE host = '%' ORDER BY user;")
        df = df[~df["user"].isin(SYSTEM_USERS)].reset_index(drop=True)
        df["role"] = [role_of([g[0] for g in db.rows("SHOW GRANTS FOR %s@'%';", [u])]) for u in df["user"]]
        union = " UNION ALL ".join(
            f"SELECT ersteller_nutzer_id AS n, MAX(gueltig_seit) AS m FROM tab_{t_} GROUP BY ersteller_nutzer_id"
            for t_ in ORDERED_TABLE_NAMES
        )
        last = db.fetch_df(
            f"SELECT u.name, MAX(x.m) AS last_change FROM ({union}) x "
            "JOIN view_nutzer_aktuell u ON u.nutzer_id = x.n GROUP BY u.name;"
        )
        df["last_change"] = df["user"].map(dict(zip(last["name"], last["last_change"])))
        return df

    @render.ui
    def header():
        lang = state.lang()
        return ui.div(ui.h4(t("nav_users", lang)), ui.p(t("users_hint", lang), class_="text-muted"))

    @render.data_frame
    def grid():
        lang = state.lang()
        df = accounts()
        frame = pd.DataFrame(
            {
                t("login_user", lang): df["user"],
                t("role", lang): [roles(lang)[r] for r in df["role"]],
                t("locked", lang): ["🔒" if v == "Y" else "" for v in df["account_locked"]],
                t("start_last_change", lang): [timestamp(v, lang) for v in df["last_change"]],
            }
        )
        return render.DataGrid(frame, selection_mode="row", width="100%", summary=t("grid_summary", state.lang()))

    def selected() -> Optional[pd.Series]:
        try:
            rows = grid.cell_selection()["rows"]
        except Exception:
            return None
        return accounts().iloc[rows[0]] if rows else None

    @render.ui
    def row_actions():
        lang = state.lang()
        account = selected()
        if account is None:
            return ui.p(t("users_select", lang), class_="small text-muted mt-2")
        if account["user"] == state.db().user:
            return ui.p(t("users_self", lang), class_="small text-muted mt-2")
        locked = account["account_locked"] == "Y"
        return ui.card(
            ui.card_header(account["user"]),
            ui.layout_columns(
                ui.input_select("new_role", labelled(t("role", lang), "user_role", lang), roles(lang), selected=account["role"], width="100%"),
                ui.input_action_button("change_role", t("change_role", lang), class_="btn-outline-primary w-100"),
                ui.input_password("new_password", t("new_password", lang), width="100%"),
                ui.input_action_button("reset_password", t("reset_password", lang), class_="btn-outline-primary w-100"),
                ui.input_action_button(
                    "toggle_lock", t("unlock" if locked else "lock", lang),
                    class_=f"w-100 {'btn-outline-success' if locked else 'btn-outline-danger'}",
                ),
                col_widths=[3, 2, 3, 2, 2],
                class_="filter-row",
            ),
        )

    @render.ui
    def create_form():
        lang = state.lang()
        return ui.TagList(
            ui.h6(t("new_user", lang)),
            ui.input_text("name", t("login_user", lang), value=keep(input, "name", ""), width="100%"),
            ui.input_password("password", t("login_password", lang), width="100%"),
            ui.input_select("role", labelled(t("role", lang), "user_role", lang), roles(lang), selected=keep(input, "role", "read"), width="100%"),
            ui.input_action_button("create", t("create_user", lang), class_="btn-primary w-100"),
        )

    def run(statements: List[str], user: str, *extra: str) -> bool:
        lang = state.lang()
        try:
            for statement in statements:
                state.db().execute(statement, [user, *extra])
        except Exception as e:
            ui.notification_show(friendly(e, lang), type="error", duration=10)
            return False
        return True

    def valid_password(password: str) -> bool:
        if len(password or "") < MIN_PASSWORD_LENGTH:
            ui.notification_show(t("password_too_short", state.lang(), MIN_PASSWORD_LENGTH), type="warning")
            return False
        return True

    @reactive.effect
    @reactive.event(input.create)
    def _create():
        lang = state.lang()
        name = (input.name() or "").strip()
        if not USER_NAME.match(name):
            ui.notification_show(t("invalid_user_name", lang), type="warning")
            return
        if name in set(accounts()["user"]):
            ui.notification_show(t("user_exists", lang, name), type="warning")
            return
        if not valid_password(input.password()):
            return
        statements = ["CREATE USER %s@'%' IDENTIFIED BY %s"]
        if run(statements, name, input.password()) and run(ROLE_GRANTS[input.role()], name):
            ui.notification_show(t("user_created", lang, name), type="message")
            ui.update_text("name", value="")
            state.changed()

    @reactive.effect
    @reactive.event(input.change_role)
    def _change_role():
        account = selected()
        if account is None or account["user"] == state.db().user:
            return
        statements = ["REVOKE ALL PRIVILEGES, GRANT OPTION FROM %s@'%'"] + ROLE_GRANTS[input.new_role()]
        if run(statements, account["user"]):
            ui.notification_show(t("role_changed", state.lang(), account["user"]), type="message")
            state.changed()

    @reactive.effect
    @reactive.event(input.reset_password)
    def _reset_password():
        account = selected()
        if account is None or not valid_password(input.new_password()):
            return
        if run(["ALTER USER %s@'%' IDENTIFIED BY %s"], account["user"], input.new_password()):
            ui.notification_show(t("password_reset", state.lang(), account["user"]), type="message")

    @reactive.effect
    @reactive.event(input.toggle_lock)
    def _toggle_lock():
        account = selected()
        if account is None or account["user"] == state.db().user:
            return
        action = "UNLOCK" if account["account_locked"] == "Y" else "LOCK"
        if run([f"ALTER USER %s@'%' ACCOUNT {action}"], account["user"]):
            ui.notification_show(t("unlocked" if action == "UNLOCK" else "locked_now", state.lang(), account["user"]), type="message")
            state.changed()
