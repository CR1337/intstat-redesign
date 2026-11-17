"""Login, roles, navigation bar, language switch and global search."""
from playwright.sync_api import expect

from conftest import USERS


def test_login_errors_and_enter_key(ui):
    ui.open()
    ui.step("Anmeldefenster")
    expect(ui.page.locator("#login-user")).to_be_visible()

    ui.page.fill("#login-user", "write-1")
    ui.page.fill("#login-password", "falsch")
    ui.page.press("#login-password", "Enter")
    expect(ui.page.locator("#login-failure_text")).to_contain_text("Benutzername oder Passwort ist falsch")
    ui.step("Falsches Passwort wird gemeldet")

    # Enter in the user name field logs in as well
    ui.page.fill("#login-password", USERS["write-1"])
    ui.page.press("#login-user", "Enter")
    expect(ui.page.locator("#login-login")).to_have_count(0)
    ui.idle()
    assert "write-1 (schreiben)" in ui.text("#user_box")
    assert ui.active_page() == "start"
    ui.step("Angemeldet, Startseite")


def test_menus_follow_the_role(ui, root_db):
    expected = {
        "read-1": ({"start", "nav_analyse", "nav_check", "nav_changes", "export", "nav_admin"}, {"nav_capture", "users"}),
        "write-1": ({"nav_capture", "entry", "import", "bulk"}, {"users"}),
        "super": ({"nav_capture"}, {"users"}),
    }
    for user, (visible, hidden) in expected.items():
        ui.login(user)
        shown = set(ui.nav_values())
        ui.step(f"Menüs für {user}")
        assert visible <= shown, f"{user}: missing {visible - shown}"
        assert not hidden & shown, f"{user}: should not see {hidden & shown}"
        ui.logout()

    from conftest import root_password
    ui.login("root", root_password())
    assert "users" in ui.nav_values()
    assert "Benutzerverwaltung" in ui.text("#user_box")
    ui.step("root sieht die Benutzerverwaltung")


def test_every_page_opens(ui):
    ui.login("super")
    pages = ["start", "profile", "indicator", "explorer", "timelapse", "navigator", "entry", "import", "bulk",
             "checks", "coverage", "status", "feed", "compare", "export", "tables"]
    for value in pages:
        ui.go(value)
        assert ui.active_page() == value, f"{value} did not open"
        assert not ui.shiny_errors(), f"{value}: {ui.shiny_errors()}"
    ui.step("Alle Seiten geöffnet (zuletzt Tabellen)")


def test_language_switch(ui):
    ui.login("read-1")
    nav = ui.page.locator(".navbar")
    expect(nav).to_contain_text("Auswerten")
    ui.set_lang("en")
    expect(nav).to_contain_text("Analyse")
    expect(nav).to_contain_text("Log out")
    expect(ui.page.locator("#start-content")).to_contain_text("Welcome")
    ui.step("Englische Oberfläche")
    ui.set_lang("de")
    expect(nav).to_contain_text("Abmelden")
    ui.step("Zurück auf Deutsch")


def test_global_search(ui):
    ui.login("read-1")
    cases = [
        ("Deutschland (DEU)", "profile", "#profile-content", "Deutschland"),
        ("Bevölkerung", "indicator", "#indicator-header", "Bevölkerung"),
        ("Gruppe der Sieben (G7)", "explorer", "#explorer-controls", "Japan"),
        ("Weltbank (WB)", "tables", "#tables-header", "Quellen"),
    ]
    for label, page_value, selector, expected in cases:
        ui.pick("search", [label])
        ui.idle(1500)
        assert ui.active_page() == page_value, f"search {label} opened {ui.active_page()}"
        expect(ui.page.locator(selector)).to_contain_text(expected)
        ui.step(f"Suche: {label}")
        assert ui.selected("search") in ("", None), "search is emptied after use"


def test_logout_and_start_page_after_login(ui):
    ui.login("write-1")
    ui.go("explorer")
    ui.logout()
    expect(ui.page.locator("#login-user")).to_be_visible()
    ui.step("Abgemeldet")
    ui.page.fill("#login-user", "write-1")
    ui.page.fill("#login-password", USERS["write-1"])
    ui.page.press("#login-password", "Enter")
    expect(ui.page.locator("#login-login")).to_have_count(0)
    ui.idle()
    assert ui.active_page() == "start"
    ui.step("Nach erneuter Anmeldung wieder auf der Startseite")
