"""Administration: the table page (new, edit, history, restore, delete, deleted entries) and user management."""
from datetime import date, timedelta

from playwright.sync_api import expect

from conftest import root_password

CODE = "ui-tst"      # test footnote; VARCHAR(8), with a hyphen so no random test value contains it
TEXT = "UI-Test Fußnote"
USER = "ui-test-user"


def footnote_ids(db):
    return [r[0] for r in db.rows("SELECT metadaten_id FROM view_metadaten_aktuell WHERE kuerzel = %s", [CODE])]


def open_form(ui, button):
    ui.click(f"tables-{button}")
    expect(ui.page.locator(".modal")).to_be_visible()


def fill_footnote(ui, code, text):
    ui.page.fill("#tables-f_kuerzel", code)
    ui.page.fill("#tables-f_bezeichnung", text)


def save_form(ui):
    ui.page.click(".modal #tables-save")
    ui.idle(1200)


def test_table_page_lifecycle(ui, db, cleanup):
    assert not footnote_ids(db), f"test footnote {CODE} must not exist yet"
    cleanup(lambda: [db.call("delete_from_metadaten", [i]) for i in footnote_ids(db)])
    started = db.value("SELECT NOW(6)")
    # anything else this test brings back to life (e.g. a restore of the wrong row) is removed as well
    cleanup(lambda: [
        db.call("delete_from_metadaten", [i]) for (i,) in db.rows(
            "SELECT metadaten_id FROM view_metadaten_aktuell WHERE gueltig_seit >= %s", [started],
        )
    ])

    ui.login("write-1")
    ui.go("tables")
    ui.page.select_option("#tables-table", "metadaten")
    ui.idle(1500)
    expect(ui.page.locator("#tables-header")).to_contain_text("Metadaten")
    assert ui.grid_total("tables-grid") == db.value("SELECT COUNT(*) FROM view_metadaten_aktuell")
    ui.step("Tabelle Metadaten")

    # validation of the form
    open_form(ui, "add")
    fill_footnote(ui, "", TEXT)
    save_form(ui)
    ui.wait_note("darf nicht leer sein")
    fill_footnote(ui, "zu-langes-kuerzel", TEXT)
    save_form(ui)
    ui.wait_note("ist länger als 8 Zeichen")
    ui.step("Prüfung der Eingaben im Formular")
    ui.clear_notes()

    # new entry
    fill_footnote(ui, CODE, TEXT)
    save_form(ui)
    ui.wait_note("Gespeichert.")
    expect(ui.page.locator(".modal")).to_have_count(0)
    assert len(footnote_ids(db)) == 1
    expect(ui.page.locator("#tables-grid")).to_contain_text(TEXT)
    ui.step("Neuer Eintrag gespeichert und oben angezeigt")
    ui.clear_notes()

    # a duplicate is refused in plain language
    open_form(ui, "add")
    fill_footnote(ui, CODE, "Doppelt")
    save_form(ui)
    ui.wait_note("gibt es bereits einen Eintrag")
    ui.step("Doppelter Eintrag abgelehnt")
    ui.page.locator(".modal button", has_text="Abbrechen").click()
    ui.clear_notes()

    # edit: a second version in the history
    ui.grid_click("tables-grid", 0, 1)
    expect(ui.page.locator("#tables-history-versions")).to_be_visible()
    open_form(ui, "edit")
    ui.page.fill("#tables-f_bezeichnung", TEXT + " geändert")
    save_form(ui)
    ui.wait_note("Gespeichert.")
    (footnote,) = footnote_ids(db)
    assert db.value("SELECT bezeichnung FROM view_metadaten_aktuell WHERE metadaten_id = %s", [footnote]) == TEXT + " geändert"
    assert ui.grid_total("tables-history-versions") == 2
    ui.step("Bearbeitet: zwei Versionen in der Historie")
    ui.clear_notes()

    # restore the first version (the history lists the oldest version first)
    ui.grid_click("tables-history-versions", 0, 0)
    expect(ui.page.locator("#tables-history-restore")).to_have_text("Diese Version wiederherstellen")
    ui.click("tables-history-restore")
    ui.wait_note("Wiederhergestellt.")
    assert db.value("SELECT bezeichnung FROM view_metadaten_aktuell WHERE metadaten_id = %s", [footnote]) == TEXT
    assert ui.grid_total("tables-history-versions") == 3
    ui.step("Ältere Version wiederhergestellt")
    ui.clear_notes()

    # an entry in use can't be deleted
    ui.page.locator("#tables-grid input").nth(2).fill("v")   # filter on the code column
    ui.idle(1200)
    ui.grid_click("tables-grid", 0, 1)
    ui.click("tables-delete")
    if ui.page.locator(".modal #tables-confirm_delete").count():
        ui.page.click(".modal #tables-confirm_delete")
        ui.idle(1200)
    ui.wait_note("Kann nicht gelöscht werden")
    ui.step("Verwendeter Eintrag lässt sich nicht löschen")
    ui.clear_notes()
    ui.page.locator("#tables-grid input").nth(2).fill(CODE)
    ui.idle(1200)

    # delete and restore as a new entry
    ui.grid_click("tables-grid", 0, 1)
    ui.click("tables-delete")
    expect(ui.page.locator(".modal")).to_contain_text("wirklich gelöscht werden")
    ui.page.click(".modal #tables-confirm_delete")
    ui.idle(1200)
    ui.wait_note("Gelöscht.")
    assert not footnote_ids(db)
    ui.step("Gelöscht")
    ui.clear_notes()

    ui.page.check("#tables-mode input[value=deleted]")
    ui.idle(1500)
    ui.page.locator("#tables-grid input").nth(2).fill(CODE)   # many deleted entries; filter on the code column
    ui.idle(1200)
    expect(ui.page.locator("#tables-grid")).to_contain_text(TEXT)
    ui.grid_click("tables-grid", 0, 1)
    ui.click("tables-restore")
    note = ui.wait_note("Als neuer Eintrag")
    assert len(footnote_ids(db)) == 1 and footnote_ids(db)[0] != footnote, "restored under a new id"
    ui.step("Gelöschten Eintrag wiederhergestellt", note=note)

    # the state of an earlier day doesn't know the test entry
    ui.page.check("#tables-mode input[value=as_of]")
    ui.set_date("tables-as_of_date", (date.today() - timedelta(days=1)).isoformat())
    ui.idle(1500)
    expect(ui.page.locator("#tables-grid")).not_to_contain_text(TEXT)
    ui.step("Stand von gestern ohne Testeintrag")


def test_table_page_rights(ui):
    ui.login("read-1")
    ui.go("tables")
    ui.page.select_option("#tables-table", "metadaten")
    ui.idle(1500)
    assert ui.page.locator("#tables-add").count() == 0, "read-only accounts can't add entries"
    ui.step("Nur lesen: keine Schaltflächen")
    ui.logout()

    ui.login("write-1")
    ui.go("tables")
    ui.page.select_option("#tables-table", "nutzer")
    ui.idle(1500)
    expect(ui.page.locator("#tables-header")).to_contain_text("Diese Tabelle wird automatisch gepflegt.")
    assert ui.page.locator("#tables-add").count() == 0
    ui.step("Nutzer werden automatisch gepflegt")


def user_row(ui, name) -> int:
    names = ui.column("users-grid", 0)
    assert name in names, f"{name} not listed"
    return names.index(name)


def test_user_management(ui, root_db, cleanup):
    root_db.execute(f"DROP USER IF EXISTS '{USER}'@'%'")
    cleanup(lambda: root_db.execute(f"DROP USER IF EXISTS '{USER}'@'%'"))
    ui.login("root", root_password())
    ui.go("users")
    ui.idle(1500)
    assert "read-1" in ui.column("users-grid", 0)
    ui.step("Benutzerliste")

    def create(name, password, role="write"):
        ui.page.fill("#users-name", name)
        ui.page.fill("#users-password", password)
        ui.page.select_option("#users-role", role)
        ui.click("users-create")

    create("kein gültiger name", "geheim123")
    ui.wait_note("Benutzernamen dürfen nur")
    create(USER, "kurz")
    ui.wait_note("mindestens 8 Zeichen")
    create("read-1", "geheim123")
    ui.wait_note("Den Benutzer „read-1“ gibt es schon.")
    ui.clear_notes()
    create(USER, "geheim123")
    ui.wait_note(f"Benutzer „{USER}“ angelegt.")
    row = user_row(ui, USER)
    assert ui.column("users-grid", 1)[row] == "schreiben"
    ui.step("Benutzer angelegt")
    ui.clear_notes()

    ui.grid_click("users-grid", row, 0)
    ui.page.select_option("#users-new_role", "read")
    ui.click("users-change_role")
    ui.wait_note(f"Rolle von „{USER}“ geändert.")
    assert ui.column("users-grid", 1)[user_row(ui, USER)] == "nur lesen"
    ui.step("Rolle geändert: nur lesen")

    ui.grid_click("users-grid", user_row(ui, USER), 0)
    ui.page.fill("#users-new_password", "anderes-geheimnis")
    ui.click("users-reset_password")
    ui.wait_note(f"Passwort von „{USER}“ gesetzt.")
    ui.grid_click("users-grid", user_row(ui, USER), 0)
    expect(ui.page.locator("#users-toggle_lock")).to_have_text("Sperren")
    ui.click("users-toggle_lock")
    ui.wait_note(f"„{USER}“ ist jetzt gesperrt.")
    ui.step("Passwort gesetzt, Konto gesperrt")

    # the locked account can't log in, and works again after unlocking
    ui.logout()
    ui.page.fill("#login-user", USER)
    ui.page.fill("#login-password", "anderes-geheimnis")
    ui.page.press("#login-password", "Enter")
    expect(ui.page.locator("#login-failure_text")).to_contain_text("Dieses Konto ist gesperrt.")
    ui.step("Gesperrtes Konto kann sich nicht anmelden")
    ui.login("root", root_password())
    ui.go("users")
    ui.grid_click("users-grid", user_row(ui, USER), 0)
    expect(ui.page.locator("#users-toggle_lock")).to_have_text("Entsperren")
    ui.click("users-toggle_lock")
    ui.wait_note(f"„{USER}“ ist wieder entsperrt.")
    ui.logout()
    ui.login(USER, "anderes-geheimnis")
    assert f"{USER} (nur lesen)" in ui.text("#user_box")
    assert "nav_capture" not in ui.nav_values()
    ui.step("Entsperrt: Anmeldung mit neuem Passwort, nur lesen")

    # one's own account is protected
    ui.logout()
    ui.login("root", root_password())
    ui.go("users")
    names = ui.column("users-grid", 0)
    if "root" in names:
        ui.grid_click("users-grid", names.index("root"), 0)
        expect(ui.page.locator("#users-row_actions")).to_contain_text("Das eigene Konto kann hier nicht gesperrt")
