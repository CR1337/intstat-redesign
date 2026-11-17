"""Erfassen: entering values in the grid, importing files, bulk editing of links.

The tests write values for TEST_YEAR, for which the test data has none, check them in the database and delete
them (with their links) afterwards.
"""
from pathlib import Path

import pytest
from playwright.sync_api import expect

TEST_YEAR = 2025


def value_id(db, indicator, country, year=TEST_YEAR, partner=None):
    return db.value(
        "SELECT d.daten_id FROM view_daten_aktuell d "
        "JOIN view_indikatoren_aktuell i ON i.indikatoren_id = d.indikatoren_id "
        "JOIN view_laender_aktuell l ON l.laender_id = d.laender_id "
        "JOIN view_laendernamen_aktuell n ON n.laendernamen_id = l.laendernamen_de_id "
        "LEFT JOIN view_ugl_werte_aktuell w ON w.ugl_werte_id = d.ugl_werte_id "
        "WHERE i.name_de = %s AND n.name = %s AND YEAR(d.datum) = %s AND "
        + ("w.name = %s" if partner else "d.ugl_werte_id IS NULL"),
        [indicator, country, year] + ([partner] if partner else []),
    )


def links(db, daten_id, zo, column, target, label):
    return [r[0] for r in db.rows(
        f"SELECT t.{label} FROM view_{zo}_aktuell z JOIN view_{target}_aktuell t ON t.{column} = z.{column} "
        "WHERE z.daten_id = %s", [daten_id],
    )]


@pytest.fixture
def free_year(db, cleanup):
    """TEST_YEAR has no values yet; every value of that year created by the test is deleted afterwards."""
    sql = "SELECT daten_id FROM view_daten_aktuell WHERE YEAR(datum) = %s"
    assert not db.rows(sql, [TEST_YEAR]), f"the test data must not have values for {TEST_YEAR}"
    cleanup(lambda: [db.delete_value(i) for (i,) in db.rows(sql, [TEST_YEAR])])
    return TEST_YEAR


def row_of(ui, grid, country) -> int:
    index = ui.page.evaluate(
        "([g, c]) => [...document.querySelectorAll(`#${g} tbody tr`)].filter(r => r.cells.length > 1)"
        ".findIndex(r => r.cells[0].innerText.trim() === c)",
        [grid, country],
    )
    assert index >= 0, f"{country} not in {grid}"
    return index


def edit_cell(ui, grid, row, column, text) -> None:
    cell = ui.page.locator(f"#{grid} tbody tr").filter(has=ui.page.locator("td")).nth(row).locator("td").nth(column)
    cell.scroll_into_view_if_needed()
    cell.dblclick()
    editor = ui.page.locator(f"#{grid} textarea")
    expect(editor).to_be_visible()
    editor.fill(text)
    editor.press("Enter")
    ui.idle(600)


def cell_text(ui, grid, row, column) -> str:
    return ui.page.locator(f"#{grid} tbody tr").filter(has=ui.page.locator("td")).nth(row).locator("td").nth(column).inner_text()


def test_enter_values(ui, db, free_year):
    ui.login("write-1")
    ui.go("entry")
    ui.pick("entry-indicator", ["Bevölkerung"])
    ui.set_number("entry-year", free_year)
    ui.idle(1500)
    expect(ui.page.locator("#entry-header h4")).to_have_text(f"Bevölkerung {free_year}")
    assert ui.page.locator("#entry-breakdown").count() == 0
    countries = db.value("SELECT COUNT(*) FROM view_laender_aktuell")
    assert ui.grid_total("entry-grid") == countries, "one row per country"
    assert f"{free_year - 1} (Mio. Personen)" in ui.grid_header("entry-grid")
    ui.step("Erfassungstabelle für 2025")

    # a country near the top of the table with a value for the previous year, so the change can be shown
    country = ui.page.evaluate(
        "() => [...document.querySelectorAll('#entry-grid tbody tr')].filter(r => r.cells.length > 2)"
        ".find(r => r.cells[1].innerText.trim() !== '').cells[0].innerText.trim()"
    )
    germany = row_of(ui, "entry-grid", country)
    edit_cell(ui, "entry-grid", germany, 2, "500")
    assert cell_text(ui, "entry-grid", germany, 3).startswith("⚠"), "a jump against the previous year is marked"
    ui.step("Großer Sprung ist markiert")
    # 1 % above the previous year: no jump
    previous = float(cell_text(ui, "entry-grid", germany, 1).replace(".", "").replace(",", "."))
    new_value = round(previous * 1.01, 2)
    typed = f"{new_value:.2f}".replace(".", ",")
    edit_cell(ui, "entry-grid", germany, 2, typed)
    change = cell_text(ui, "entry-grid", germany, 3)
    assert change == "+1,0 %", f"change against the previous year: {change}"
    assert cell_text(ui, "entry-grid", germany, 2) == typed
    edit_cell(ui, "entry-grid", germany, 4, "v")

    other = ui.page.evaluate(
        "(c) => [...document.querySelectorAll('#entry-grid tbody tr')].filter(r => r.cells.length > 2)"
        ".map(r => r.cells[0].innerText.trim()).find(n => n !== c)", country,
    )
    france = row_of(ui, "entry-grid", other)
    edit_cell(ui, "entry-grid", france, 2, "abc")
    ui.wait_note("„abc“ ist keine Zahl.")
    edit_cell(ui, "entry-grid", france, 4, "zz")
    ui.wait_note("Unbekannte Fußnote: zz")
    ui.step("Ungültige Eingaben werden gemeldet")
    ui.clear_notes()

    ui.click("entry-save")
    ui.wait_note("1 neue und 0 geänderte Werte gespeichert.")
    ui.step("Gespeichert")
    daten_id = value_id(db, "Bevölkerung", country)
    assert daten_id, "the value is in the database"
    assert db.value("SELECT wert FROM view_daten_aktuell WHERE daten_id = %s", [daten_id]) == pytest.approx(new_value)
    assert links(db, daten_id, "metadaten_zo", "metadaten_id", "metadaten", "kuerzel") == ["v"]
    assert links(db, daten_id, "quellen_zo", "quellen_id", "quellen", "name_kurz_de"), "source taken over from the previous year"
    assert links(db, daten_id, "lizenzen_zo", "lizenzen_id", "lizenzen", "name"), "licence taken over from the previous year"
    assert value_id(db, "Bevölkerung", other) is None, "invalid input is not saved"

    # change the saved value: one new version
    germany = row_of(ui, "entry-grid", country)
    edit_cell(ui, "entry-grid", germany, 2, f"{new_value + 0.1:.2f}".replace(".", ","))
    ui.click("entry-save")
    ui.wait_note("0 neue und 1 geänderte Werte gespeichert.")
    assert db.value("SELECT COUNT(*) FROM tab_daten WHERE daten_id = %s", [daten_id]) == 2, "a second version"
    ui.step("Geändert: zweite Version")


def test_enter_values_with_breakdown(ui, db, free_year):
    ui.login("write-1")
    ui.go("entry")
    ui.pick("entry-indicator", ["Warenexporte"])
    expect(ui.page.locator("#entry-breakdown-label")).to_have_text("Untergliederung: Partnerland")
    ui.pick("entry-breakdown", ["Frankreich"])
    ui.set_number("entry-year", free_year)
    ui.idle(1500)
    expect(ui.page.locator("#entry-header h4")).to_have_text(f"Warenexporte (Frankreich) {free_year}")
    countries = db.value("SELECT COUNT(*) FROM view_laender_aktuell")
    assert ui.grid_total("entry-grid") == countries - 1, "France does not trade with itself"
    edit_cell(ui, "entry-grid", row_of(ui, "entry-grid", "Deutschland"), 2, "120000")
    ui.click("entry-save")
    ui.wait_note("1 neue und 0 geänderte Werte gespeichert.")
    assert value_id(db, "Warenexporte", "Deutschland", partner="Frankreich"), "saved with the partner country"
    ui.step("Wert mit Partnerland gespeichert")


def write_file(tmp_path: Path, name: str, text: str) -> str:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def summary_count(ui, status) -> int:
    text = ui.page.locator("#import-summary .badge", has_text=status).first.inner_text()
    return int(text.rsplit(":", 1)[1])


def test_import(ui, db, free_year, tmp_path):
    long_file = write_file(tmp_path, "bevoelkerung.csv", "\n".join([
        "Land;Jahr;Wert",
        f"Deutschland;{free_year};84,70",
        f"FRA;{free_year};68,90",
        f"Atlantis;{free_year};5",
        f"Italien;{free_year};abc",
        f"Spanien;{free_year};..",
    ]))
    ui.login("write-1")
    ui.go("import")
    ui.pick("import-indicator", ["Bevölkerung"])
    ui.page.set_input_files("#import-file", long_file)
    ui.idle(2500)
    assert ui.page.locator("#import-layout input[value=long]").is_checked(), "long layout recognised"
    assert ui.selected("import-country_column") == "Land"
    assert ui.selected("import-year_column") == "Jahr"
    assert ui.selected("import-value_column") == "Wert"
    assert (summary_count(ui, "neu"), summary_count(ui, "Fehler"), summary_count(ui, "übersprungen")) == (2, 2, 1)
    expect(ui.page.locator("#import-preview")).to_contain_text("Land „Atlantis“ unbekannt")
    expect(ui.page.locator("#import-preview")).to_contain_text("„abc“ ist keine Zahl.")
    ui.step("Vorschau mit Fehlern")

    # an unknown country can be assigned by hand
    expect(ui.page.locator("#import-unmatched")).to_contain_text("1 Länder wurden nicht erkannt")
    ui.pick("import-map_0", ["Portugal"])
    ui.idle(1500)
    assert summary_count(ui, "neu") == 3
    ui.step("Atlantis → Portugal zugeordnet")

    expect(ui.page.locator("#import-apply")).to_have_text("3 Werte übernehmen")
    ui.click("import-apply")
    ui.wait_note("3 neue und 0 geänderte Werte gespeichert.")
    for country in ("Deutschland", "Frankreich", "Portugal"):
        assert value_id(db, "Bevölkerung", country), f"{country} imported"
    ui.step("Übernommen")

    # the same file again: nothing new, nothing changed
    ui.page.set_input_files("#import-file", long_file)
    ui.idle(2500)
    assert summary_count(ui, "unverändert") == 3 and summary_count(ui, "neu") == 0
    ui.step("Gleiche Datei erneut: unverändert")

    wide_file = write_file(tmp_path, "breit.csv", f"Country;{free_year - 1};{free_year}\nDeutschland;84,0;84,75\n")
    ui.page.set_input_files("#import-file", wide_file)
    ui.idle(2500)
    assert ui.page.locator("#import-layout input[value=wide]").is_checked(), "wide layout recognised"
    expect(ui.page.locator("#import-mapping")).to_contain_text("2 Jahresspalten gefunden")
    assert summary_count(ui, "geändert") == 1, f"{free_year}: 84,70 → 84,75"
    assert ui.page.locator("#import-year_column").count() == 0
    ui.step("Breites Format: eine Änderung")

    # switching the layout by hand shows the column choices of that layout
    ui.page.check("#import-layout input[value=long]")
    ui.idle(1500)
    expect(ui.page.locator("#import-year_column")).to_be_visible()
    expect(ui.page.locator("#import-value_column")).to_be_visible()
    ui.step("Aufbau von Hand umgestellt")


def test_import_with_partner_column(ui, db, free_year, tmp_path):
    trade_file = write_file(tmp_path, "handel.csv", "\n".join([
        "Land;Partnerland;Jahr;Wert",
        f"Deutschland;FRA;{free_year};120000,5",
        f"Deutschland;Italy;{free_year};60000",
        f"Deutschland;Atlantis;{free_year};1",
    ]))
    ui.login("write-1")
    ui.go("import")
    ui.pick("import-indicator", ["Warenexporte"])
    expect(ui.page.locator("#import-breakdown-label")).to_have_text("Untergliederung: Partnerland")
    assert ui.selected("import-breakdown") == "column"
    ui.page.set_input_files("#import-file", trade_file)
    ui.idle(2500)
    assert ui.selected("import-breakdown_column") == "Partnerland"
    assert ui.selected("import-country_column") == "Land"
    expect(ui.page.locator("#import-preview")).to_contain_text("Untergliederungswert „Atlantis“ unbekannt")
    assert summary_count(ui, "neu") == 2
    ui.step("Partnerspalte erkannt (FRA, Italy)")
    ui.click("import-apply")
    ui.wait_note("2 neue und 0 geänderte Werte gespeichert.")
    assert value_id(db, "Warenexporte", "Deutschland", partner="Frankreich")
    assert value_id(db, "Warenexporte", "Deutschland", partner="Italien")

    # one breakdown value for the whole file (after saving, the sidebar is redrawn first)
    ui.idle(1500)
    ui.pick("import-breakdown", ["Spanien"])
    ui.idle(1500)
    assert ui.page.locator("#import-breakdown_column").count() == 0, "no partner column needed"
    ui.step("Fester Partner für die ganze Datei")


def test_bulk_editing(ui, db, cleanup):
    prognose = db.value("SELECT metadaten_id FROM view_metadaten_aktuell WHERE kuerzel = 'p'")
    marked = "SELECT COUNT(*) FROM view_metadaten_zo_aktuell WHERE metadaten_id = %s"
    before = db.value(marked, [prognose])

    def remove_test_links():
        for (link_id,) in db.rows(
            "SELECT metadaten_zo_id FROM view_metadaten_zo_aktuell WHERE metadaten_id = %s "
            "AND gueltig_seit > NOW() - INTERVAL 1 HOUR AND ersteller_nutzer_id = "
            "(SELECT nutzer_id FROM view_nutzer_aktuell WHERE name = 'write-1')", [prognose],
        ):
            db.call("delete_from_metadaten_zo", [link_id])

    cleanup(remove_test_links)
    ui.login("write-1")
    ui.go("bulk")
    ui.pick("bulk-indicators", ["Bevölkerung"])
    ui.pick("bulk-group", ["Gruppe der Sieben (G7)"])
    ui.set_number("bulk-first_year", 2020)
    ui.set_number("bulk-last_year", 2021)
    ui.idle(1500)
    total = ui.grid_total("bulk-grid")
    assert 7 <= total <= 14, "G7, population, two years"
    ui.step("Werte eingegrenzt")

    ui.click("bulk-select_all")
    expect(ui.page.locator("#bulk-selection_count")).to_have_text(f"{total} von {total} Werten ausgewählt.")
    ui.page.select_option("#bulk-list", "metadaten")
    ui.idle()
    ui.pick("bulk-target", ["p – Prognose"])
    ui.click("bulk-apply")
    expect(ui.page.locator(".modal")).to_contain_text(f"„p – Prognose“ (Metadaten) zu {total} Werten hinzufügen?")
    ui.step("Sicherheitsabfrage")
    ui.click("bulk-confirmed")
    ui.wait_note(f"Bei {total} Werten hinzugefügt")
    assert db.value(marked, [prognose]) == before + total
    expect(ui.page.locator("#bulk-grid")).to_contain_text("p – Prognose")
    ui.step("Fußnote hinzugefügt")
    ui.clear_notes()

    ui.click("bulk-select_all")
    ui.page.check("#bulk-action input[value=remove]")
    ui.click("bulk-apply")
    ui.click("bulk-confirmed")
    ui.wait_note(f"Bei {total} Werten entfernt.")
    assert db.value(marked, [prognose]) == before
    ui.step("Fußnote wieder entfernt")

    # the sidebar is redrawn after each change; wait for that before ticking the box
    ui.idle(1500)
    ui.page.check("#bulk-without_source")
    ui.idle(1500)
    expect(ui.page.locator("#bulk-without_source")).to_be_checked()
    assert ui.page.locator("#bulk-grid tbody tr td").count() == 0, "all these values have a source"

    ui.pick("bulk-indicators", ["Warenexporte"])
    ui.idle(1500)
    labels = ui.page.locator("label[id^='bulk-breakdown_']")
    expect(labels).to_have_text(["Untergliederung: Partnerland"])
    ui.step("Untergliederung als Filter")
