import os
import sys
from dataclasses import dataclass
from typing import Callable, List, Optional
from urllib.parse import parse_qs

UI_DIRECTORY: str = os.path.dirname(os.path.abspath(__file__))
ROOT_DIRECTORY: str = os.path.dirname(UI_DIRECTORY)

# make.py reads the table definitions relative to the repo root
os.chdir(ROOT_DIRECTORY)
sys.path.insert(0, ROOT_DIRECTORY)
sys.path.insert(0, UI_DIRECTORY)

from shiny import App, reactive, render, ui  # noqa: E402

import queries  # noqa: E402
from quality import Thresholds  # noqa: E402
from i18n import LANGUAGES, t, table_title  # noqa: E402
from modules.bulk import bulk_server, bulk_ui  # noqa: E402
from modules.changes import compare_server, compare_ui, feed_server, feed_ui  # noqa: E402
from modules.entry import entry_server, entry_ui  # noqa: E402
from modules.explorer import explorer_server, explorer_ui  # noqa: E402
from modules.importer import importer_server, importer_ui  # noqa: E402
from modules.indicator import indicator_server, indicator_ui  # noqa: E402
from modules.login import login_server  # noqa: E402
from modules.navigator import navigator_server, navigator_ui  # noqa: E402
from modules.profile import profile_server, profile_ui  # noqa: E402
from modules.quality_pages import (  # noqa: E402
    checks_server, checks_ui, coverage_server, coverage_ui, status_server, status_ui,
)
from modules.start import start_server, start_ui  # noqa: E402
from modules.export import export_server, export_ui  # noqa: E402
from modules.timelapse import timelapse_server, timelapse_ui  # noqa: E402
from modules.table_page import table_page_server, table_page_ui  # noqa: E402
from modules.users import users_server, users_ui  # noqa: E402
from state import State, decode_view  # noqa: E402


def _asset(name: str) -> str:
    """URL of a file in www/ that changes with the file, so browsers don't keep using an old copy."""
    return f"{name}?v={int(os.path.getmtime(os.path.join(UI_DIRECTORY, 'www', name)))}"


@dataclass
class Page:
    value: str                 # nav value and module id
    title: str                 # i18n key
    menu: Optional[str]        # i18n key of the menu, None for a top-level entry
    ui_fn: Callable
    server_fn: Callable


PAGES: List[Page] = [
    Page("start", "nav_start", None, start_ui, start_server),
    Page("profile", "nav_profile", "nav_analyse", profile_ui, profile_server),
    Page("indicator", "nav_indicator", "nav_analyse", indicator_ui, indicator_server),
    Page("explorer", "nav_explorer", "nav_analyse", explorer_ui, explorer_server),
    Page("timelapse", "nav_timelapse", "nav_analyse", timelapse_ui, timelapse_server),
    Page("navigator", "nav_navigator", "nav_analyse", navigator_ui, navigator_server),
    Page("entry", "nav_entry", "nav_capture", entry_ui, entry_server),
    Page("import", "nav_import", "nav_capture", importer_ui, importer_server),
    Page("bulk", "nav_bulk", "nav_capture", bulk_ui, bulk_server),
    Page("checks", "nav_checks", "nav_check", checks_ui, checks_server),
    Page("coverage", "nav_coverage", "nav_check", coverage_ui, coverage_server),
    Page("status", "nav_status", "nav_check", status_ui, status_server),
    Page("feed", "nav_feed", "nav_changes", feed_ui, feed_server),
    Page("compare", "nav_compare", "nav_changes", compare_ui, compare_server),
    Page("export", "nav_export", None, export_ui, export_server),
    Page("tables", "nav_tables", "nav_admin", table_page_ui, table_page_server),
    Page("users", "nav_users", "nav_admin", users_ui, users_server),
]

# menus only for users who may write, and pages only for administrators
WRITE_MENUS: List[str] = ["nav_capture"]
ADMIN_PAGES: List[str] = ["users"]


def _nav_items() -> list:
    items: list = []
    menus: dict = {}
    for page in PAGES:
        panel = ui.nav_panel(ui.output_text(f"title_{page.value}", inline=True), page.ui_fn(page.value), value=page.value)
        if page.menu is None:
            items.append(panel)
        else:
            if page.menu not in menus:
                menus[page.menu] = []
                items.append(page.menu)  # placeholder, keeps the menu where its first page is
            menus[page.menu].append(panel)
    return [
        ui.nav_menu(ui.output_text(f"title_{item}", inline=True), *menus[item], value=item) if isinstance(item, str) else item
        for item in items
    ]


app_ui = ui.page_navbar(
    *_nav_items(),
    ui.nav_spacer(),
    ui.nav_control(
        ui.input_selectize("search", None, choices=[], options={"placeholder": "…"}, width="260px")
    ),
    ui.nav_control(ui.input_radio_buttons("lang", None, LANGUAGES, selected="de", inline=True)),
    ui.nav_control(ui.output_ui("user_box")),
    title="Intstat2",
    id="nav",
    fillable=False,
    header=ui.TagList(
        ui.tags.link(rel="stylesheet", href=_asset("style.css")),
        ui.tags.script(src=_asset("app.js")),
        ui.tags.script(src=_asset("navigator.js")),
        ui.tags.script(src=_asset("bubbles.js")),
    ),
)


def server(input, output, session):
    state = State(db=reactive.value(None), lang=lambda: input.lang(), version=reactive.value(0))
    settings_applied = reactive.value(False)
    # language the browser is switching to while stored settings are applied
    restoring_lang: reactive.Value[Optional[str]] = reactive.value(None)

    login_server("login", state)
    for page in PAGES:
        page.server_fn(page.value, state)

    # titles of pages and menus follow the language

    def _title_output(key: str):
        @output(id=f"title_{key}")
        @render.text
        def _title():
            return t(key if key.startswith("nav_") else next(p.title for p in PAGES if p.value == key), input.lang())

    for page in PAGES:
        _title_output(page.value)
    for menu in {p.menu for p in PAGES if p.menu}:
        _title_output(menu)

    # user box, roles and logout

    @render.ui
    def user_box():
        db = state.db()
        if db is None:
            return None
        lang = input.lang()
        role = t(f"role_{db.role}", lang)
        return ui.div(
            ui.span(f"{db.user} ({role})", class_="small"),
            ui.input_action_button("logout", t("logout", lang), class_="btn-sm btn-outline-secondary"),
            class_="d-flex align-items-center gap-2",
        )

    @reactive.effect
    async def _menus_for_role():
        db = state.db()
        hidden: List[str] = []
        if db is not None:
            if not db.can_write:
                hidden += WRITE_MENUS
            if not db.is_admin:
                hidden += ADMIN_PAGES
        await session.send_custom_message("set-nav-hidden", {"hidden": hidden})

    @reactive.effect
    @reactive.event(input.logout)
    def _logout():
        db = state.db()
        if db is not None:
            db.close()
        settings_applied.set(False)
        restoring_lang.set(None)
        state.db.set(None)

    # navigation requests from any page

    @reactive.effect
    def _navigate():
        request = state.goto()
        if request and not request.get("stay"):
            ui.update_navset("nav", selected=request["page"])

    # global search

    @reactive.effect
    def _search_choices():
        db = state.db()
        if db is None:
            return
        state.version()
        lang = input.lang()
        countries = queries.countries(db)
        indicators = queries.indicators(db)
        groups = queries.groups(db)
        sources = db.fetch_df("SELECT quellen_id, name_de, name_en, name_kurz_de FROM view_quellen_aktuell;")
        name = f"name_{lang}"
        choices = {
            table_title("laender", lang): {
                f"country:{r['laender_id']}": f"{r[name]} ({r['iso3']})" for r in countries.to_dict("records")
            },
            table_title("indikatoren", lang): {
                f"indicator:{r['indikatoren_id']}": r[name] for r in indicators.to_dict("records")
            },
            table_title("laendergruppen", lang): {
                f"group:{r['laendergruppen_id']}": r[name] for r in groups.to_dict("records")
            },
            table_title("quellen", lang): {
                f"source:{r['quellen_id']}": f"{r[name]} ({r['name_kurz_de']})" for r in sources.to_dict("records")
            },
        }
        ui.update_selectize("search", choices=choices, selected="", options={"placeholder": t("search", lang)})

    @reactive.effect
    @reactive.event(input.search)
    def _search():
        value = input.search()
        if not value or ":" not in value:
            return
        kind, id_ = value.split(":", 1)
        id_ = int(id_)
        if kind == "country":
            state.navigate("profile", country=id_)
        elif kind == "indicator":
            state.navigate("indicator", indicator=id_)
        elif kind == "group":
            state.navigate("explorer", countries=queries.group_members(state.db(), id_))
        elif kind == "source":
            state.navigate("tables", table="quellen", row=id_)
        ui.update_selectize("search", selected="")

    # remembered settings and links to saved views

    @reactive.effect
    def _apply_settings():
        db = state.db()
        if db is None or settings_applied() or restoring_lang() is not None:
            return
        with reactive.isolate():
            stored = (input.stored_settings() if "stored_settings" in input else None) or {}
            mine = stored.get(db.user, {})
            if mine.get("lang") in LANGUAGES:
                ui.update_radio_buttons("lang", selected=mine["lang"])
            if isinstance(mine.get("views"), dict):
                state.saved_views.set(mine["views"])
            # also resets the thresholds of a previous login in the same tab; an equal copy would only make every
            # page that uses them compute again (Shiny compares by identity)
            thresholds = Thresholds.from_settings(mine.get("thresholds"))
            if thresholds != state.thresholds():
                state.thresholds.set(thresholds)
            if mine.get("explorer"):
                state.navigate("explorer", config=mine["explorer"], stay=True)

            view = _view_from_url()
            if view is not None:
                state.navigate("explorer", config=view)
            else:
                # every login starts on the start page, also after a logout in the same browser tab
                ui.update_navset("nav", selected="start")
            restoring_lang.set(mine["lang"] if mine.get("lang") in LANGUAGES else input.lang())

    @reactive.effect
    def _settings_restored():
        # only save settings once the browser shows the restored ones, or they would be overwritten
        if restoring_lang() is not None and input.lang() == restoring_lang():
            settings_applied.set(True)

    def _view_from_url() -> Optional[dict]:
        query = parse_qs(session.clientdata.url_search().lstrip("?"))
        return decode_view(query["ansicht"][0]) if "ansicht" in query else None

    @reactive.effect
    async def _store_settings():
        db = state.db()
        settings = {
            "lang": input.lang(), "explorer": state.explorer_config(), "views": state.saved_views(),
            "thresholds": state.thresholds().to_settings(),
        }
        if db is None or not settings_applied():
            return
        await session.send_custom_message("store-settings", {"user": db.user, "settings": settings})


app = App(app_ui, server, static_assets=os.path.join(UI_DIRECTORY, "www"))
