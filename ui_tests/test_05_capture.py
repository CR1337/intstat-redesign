"""Erfassen: entering values in the grid, importing files, bulk editing of links.

The tests write values for TEST_YEAR, for which the test data has none, check them in the database and delete
them (with their links) afterwards.
"""
import re
import sys
from pathlib import Path

import pytest
from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ui"))
import providers  # noqa: E402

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


def catalogue_codes(ui):
    """The codes in the catalogue grid of the API tab (the rows drawn)."""
    return ui.column("import-api_grid", 0)


def open_catalogue(ui):
    """The catalogue folds away after a fetch; open it again."""
    button = ui.page.locator("#import-api_browser .accordion-button")
    if "collapsed" in (button.get_attribute("class") or ""):
        button.click()
        ui.idle(800)


def summary_count(ui, status) -> int:
    text = ui.page.locator("#import-summary .badge", has_text=status).first.inner_text()
    return int(text.rsplit(":", 1)[1])


def assign(ui, name: str, label: str) -> None:
    """In the import's list of unknown countries or breakdown values, assign `name` to `label`."""
    row = ui.page.locator("#import-unmatched .form-group").filter(has=ui.page.locator("label", has_text=name))
    row.locator("select").select_option(label=label)
    ui.idle(1000)


def current_step(ui) -> str:
    """The step of the import wizard shown now (data, indicator, layout, details, check)."""
    return ui.page.locator("#import-stepper li.active").get_attribute("data-step")


def next_step(ui) -> str:
    ui.click("import-next")
    ui.idle(1500)
    return current_step(ui)


def open_step(ui, name: str) -> None:
    """A click on a step in the bar: also opens steps the data answered."""
    ui.page.locator(f"#import-stepper li[data-step={name}] a").click()
    ui.idle(1200)
    assert current_step(ui) == name


def to_check(ui) -> None:
    """Next until the last step; every step on the way must be complete."""
    for _ in range(4):
        if current_step(ui) == "check":
            return
        next_step(ui)
    assert current_step(ui) == "check"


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
    # before a file: which files can be read, and from where; the other steps wait for data
    overview = ui.page.locator("#import-overview")
    expect(overview).to_contain_text("Welche Dateien lassen sich importieren?")
    for source in ("Eigene Tabellen", "Eurostat", "OECD", "Weltbank", "JSON-stat", "DataBank"):
        expect(overview).to_contain_text(source)
    assert current_step(ui) == "data"
    expect(ui.page.locator("#import-next")).to_be_disabled()
    expect(ui.page.locator("#import-stepper li[data-step=indicator]")).to_have_class(re.compile("disabled"))
    ui.step("Lesbare Dateien")

    # an own table never names its indicator: asked for, nothing preselected
    ui.page.set_input_files("#import-file", long_file)
    ui.idle(2500)
    assert current_step(ui) == "indicator"
    expect(ui.page.locator("#import-overview .loaded-file")).to_contain_text("bevoelkerung.csv: Tabelle mit 5 Zeilen und 3 Spalten")
    expect(ui.page.locator("#import-indicator_intro")).to_contain_text("Eine eigene Tabelle nennt ihren Indikator nicht")
    assert ui.selected("import-indicator") == ""
    expect(ui.page.locator("#import-next")).to_be_disabled()
    expect(ui.page.locator("#import-step_nav")).to_contain_text("Bitte den Indikator wählen.")
    ui.step("Indikator wird erfragt")
    ui.pick("import-indicator", ["Bevölkerung"])
    ui.idle(1000)

    # the columns are recognised by their names, but a country is not: the layout step asks
    assert next_step(ui) == "layout"
    assert ui.page.locator("#import-layout input[value=long]").is_checked(), "long layout recognised"
    assert ui.selected("import-country_column") == "Land"
    assert ui.selected("import-year_column") == "Jahr"
    assert ui.selected("import-value_column") == "Wert"
    expect(ui.page.locator("#import-unmatched")).to_contain_text("1 Länder wurden nicht erkannt")
    assign(ui, "Atlantis", "Portugal")
    ui.step("Atlantis → Portugal zugeordnet")

    # source and licence are not in the file
    assert next_step(ui) == "details"
    expect(ui.page.locator("#import-details_step")).to_contain_text("Quelle und Lizenz stehen nicht in der Datei")
    ui.step("Angaben")
    assert next_step(ui) == "check"
    expect(ui.page.locator("#import-recognised")).to_contain_text("Indikator: Bevölkerung · Quelle: wie im Vorjahr · Lizenz: wie im Vorjahr")
    assert (summary_count(ui, "neu"), summary_count(ui, "Fehler"), summary_count(ui, "übersprungen")) == (3, 1, 1)
    expect(ui.page.locator("#import-preview")).to_contain_text("„abc“ ist keine Zahl.")
    ui.step("Vorschau mit Fehlern")

    expect(ui.page.locator("#import-apply")).to_have_text("3 Werte übernehmen")
    ui.click("import-apply")
    ui.wait_note("3 neue und 0 geänderte Werte gespeichert.")
    for country in ("Deutschland", "Frankreich", "Portugal"):
        assert value_id(db, "Bevölkerung", country), f"{country} imported"
    ui.step("Übernommen")

    # the same file again: Atlantis stays assigned, so only indicator and details are asked; nothing new
    ui.click("import-restart")
    ui.page.set_input_files("#import-file", long_file)
    ui.idle(2500)
    assert current_step(ui) == "indicator" and ui.selected("import-indicator")
    assert next_step(ui) == "details", "the layout is answered"
    to_check(ui)
    assert summary_count(ui, "unverändert") == 3 and summary_count(ui, "neu") == 0
    ui.step("Gleiche Datei erneut: unverändert")

    wide_file = write_file(tmp_path, "breit.csv", f"Country;{free_year - 1};{free_year}\nDeutschland;84,0;84,75\n")
    ui.page.set_input_files("#import-file", wide_file)
    ui.idle(2500)
    expect(ui.page.locator("#import-stepper li[data-step=layout]")).to_contain_text("erkannt")
    open_step(ui, "layout")
    assert ui.page.locator("#import-layout input[value=wide]").is_checked(), "wide layout recognised"
    expect(ui.page.locator("#import-mapping")).to_contain_text("2 Jahresspalten gefunden")
    assert ui.page.locator("#import-year_column").count() == 0
    to_check(ui)
    assert summary_count(ui, "geändert") == 1, f"{free_year}: 84,70 → 84,75"
    ui.step("Breites Format: eine Änderung")

    # switching the layout by hand shows the column choices of that layout
    open_step(ui, "layout")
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
    ui.page.set_input_files("#import-file", trade_file)
    ui.idle(2500)
    assert current_step(ui) == "indicator"
    ui.pick("import-indicator", ["Warenexporte"])
    ui.idle(1000)
    expect(ui.page.locator("#import-breakdown-label")).to_have_text("Untergliederung: Partnerland")
    assert ui.selected("import-breakdown") == "column"
    ui.step("Untergliederter Indikator: Partner aus einer Spalte")
    # the partner column is found by its name, but the partner Atlantis is not known: the layout step asks
    assert next_step(ui) == "layout"
    assert ui.selected("import-breakdown_column") == "Partnerland"
    assert ui.selected("import-country_column") == "Land"
    expect(ui.page.locator("#import-unmatched")).to_contain_text("1 Werte der Untergliederung „Partnerland“ gibt es nicht in der Datenbank")
    ui.step("Partnerspalte erkannt, unbekannter Partner erfragt")
    to_check(ui)
    expect(ui.page.locator("#import-preview")).to_contain_text("Untergliederungswert „Atlantis“ unbekannt")
    assert summary_count(ui, "neu") == 2
    # assigned by hand, the row is taken over
    open_step(ui, "layout")
    assign(ui, "Atlantis", "Spanien")
    open_step(ui, "check")
    assert summary_count(ui, "neu") == 3 and summary_count(ui, "Fehler") == 0
    ui.step("Partner Atlantis → Spanien zugeordnet")
    ui.click("import-apply")
    ui.wait_note("3 neue und 0 geänderte Werte gespeichert.")
    assert value_id(db, "Warenexporte", "Deutschland", partner="Frankreich")
    assert value_id(db, "Warenexporte", "Deutschland", partner="Italien")
    assert value_id(db, "Warenexporte", "Deutschland", partner="Spanien")

    # one breakdown value for the whole file (after saving, the steps are redrawn first)
    ui.idle(1500)
    open_step(ui, "indicator")
    ui.pick("import-breakdown", ["Spanien"])
    ui.idle(1500)
    open_step(ui, "layout")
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


def test_import_eurostat(ui, db, free_year, tmp_path):
    """A Eurostat SDMX-CSV 2.0 file (with labels): asked for the indicator and the series, unit factor, flags as
    footnotes, aggregates."""
    # countries with a population for the previous year; Greece as EL, the code Eurostat uses for it
    known = dict(db.rows(
        "SELECT l.iso2, d.wert FROM view_daten_aktuell d JOIN view_indikatoren_aktuell i ON i.indikatoren_id = d.indikatoren_id "
        "JOIN view_laender_aktuell l ON l.laender_id = d.laender_id "
        "WHERE i.name_de = 'Bevölkerung' AND YEAR(d.datum) = %s AND d.ugl_werte_id IS NULL "
        "AND l.iso2 IN ('GR', 'FR', 'ES', 'NL', 'PL', 'AT', 'BE', 'SE', 'PT', 'IT', 'DE')",
        [free_year - 1],
    ))
    assert "GR" in known and len(known) >= 4, "dummy data has the population of the previous year"
    population = {("EL" if iso2 == "GR" else iso2): value for iso2, value in sorted(known.items())[:3] + [("GR", known["GR"])]}
    lines = [
        "STRUCTURE,STRUCTURE_ID,freq: Time frequency,unit: Unit of measure,geo: Geopolitical entity (reporting),"
        "TIME_PERIOD: Time,OBS_VALUE: Observation value,OBS_FLAG: Observation status (Flag) V2 structure,CONF_STATUS: Confidentiality status (flag)",
    ]
    for code, value in population.items():
        # the previous year exactly as stored, but in persons: unchanged once the factor is applied
        lines.append(f"dataflow,ESTAT:DEMO_PJAN(1.0),A: Annual,NR: Number,{code}: {code},{free_year - 1},{value * 1e6:.0f},,")
        lines.append(f"dataflow,ESTAT:DEMO_PJAN(1.0),A: Annual,THS: Thousand,{code}: {code},{free_year - 1},{value * 1e3:.0f},,")
    lines += [
        # d (definition differs) has no footnote of its own in the database
        f'dataflow,ESTAT:DEMO_PJAN(1.0),A: Annual,NR: Number,DE: Germany,{free_year},84100000,"d: definition differs",',
        f'dataflow,ESTAT:DEMO_PJAN(1.0),A: Annual,NR: Number,EL: Greece,{free_year},10300000,"ep: estimated, provisional",',
        f"dataflow,ESTAT:DEMO_PJAN(1.0),A: Annual,NR: Number,EU27_2020: European Union,{free_year},450000000,,",
        # Liechtenstein is not in the test data
        f"dataflow,ESTAT:DEMO_PJAN(1.0),A: Annual,NR: Number,LI: Liechtenstein,{free_year},40000,,",
    ]
    eurostat_file = write_file(tmp_path, "demo_pjan.csv", "\n".join(lines) + "\n")
    ui.login("write-1")
    ui.go("import")
    ui.page.set_input_files("#import-file", eurostat_file)
    ui.idle(2500)
    expect(ui.page.locator("#import-overview .loaded-file")).to_contain_text("Eurostat: Datensatz demo_pjan (SDMX-CSV 2.0)")
    # no indicator names demo_pjan: asked for, and nothing left over from before
    assert current_step(ui) == "indicator"
    expect(ui.page.locator("#import-indicator_intro")).to_contain_text("Kein Indikator nennt den Datensatz „demo_pjan“ von Eurostat")
    assert ui.selected("import-indicator") == ""
    ui.pick("import-indicator", ["Bevölkerung"])
    ui.idle(1000)
    ui.step("Eurostat-Datei: Indikator erfragt")

    # two units and no usual choice: the series is asked for
    assert next_step(ui) == "layout"
    expect(ui.page.locator("#import-mapping .card-header")).to_contain_text("Eurostat: Datensatz demo_pjan (SDMX-CSV 2.0)")
    expect(ui.page.locator("#import-mapping")).to_contain_text("Nur ein Wert in der Datei: Time frequency: A – Annual")
    assert ui.page.locator("#import-layout").count() == 0, "no column mapping for provider files"
    ui.pick("import-dim_unit", ["NR – Number"])
    ui.idle(1500)
    expect(ui.page.locator("#import-indicator_extras")).to_contain_text("„demo_pjan?unit=NR“")
    # a country the database lacks is listed for assigning; the EU is an aggregate and not listed
    unmatched = ui.page.locator("#import-unmatched")
    expect(unmatched).to_contain_text("1 Länder der Datei gibt es nicht in der Datenbank")
    expect(unmatched).to_contain_text("LI – Liechtenstein")
    expect(unmatched).not_to_contain_text("EU27_2020")
    ui.step("Reihe gewählt, unbekanntes Land angezeigt")

    # source and licence come from Eurostat, but the flag d has no footnote: the details step asks
    assert next_step(ui) == "details"
    assert ui.page.locator("#import-flag_d").count() and ui.selected("import-flag_d") == ""
    ui.step("Kennzeichen ohne passende Fußnote erfragt")
    assert next_step(ui) == "check"
    expect(ui.page.locator("#import-recognised")).to_contain_text(
        "Indikator: Bevölkerung · Quelle: Statistisches Amt der Europäischen Union · Lizenz: CC BY 4.0")
    # persons against million persons: the preview suggests the factor
    expect(ui.page.locator("#import-factor_hint")).to_contain_text("0,000001-Fache")
    ui.click("import-apply_factor")
    ui.idle(2000)
    assert float(ui.page.input_value("#import-factor")) == pytest.approx(1e-6)
    assert (summary_count(ui, "neu"), summary_count(ui, "unverändert"), summary_count(ui, "übersprungen")) == (2, len(population), 2)
    expect(ui.page.locator("#import-preview")).to_contain_text("Ländergruppe oder Region, nicht übernommen")
    expect(ui.page.locator("#import-preview")).to_contain_text("Land nicht in der Datenbank, nicht übernommen")
    ui.step("Faktor übernommen: Vorjahr unverändert, EU übersprungen")

    # flags e and p become the footnotes s and v
    open_step(ui, "details")
    assert ui.page.locator("#import-flag_e").count() and ui.page.locator("#import-flag_p").count()
    assert ui.selected("import-source") and ui.selected("import-licence"), "Eurostat and CC BY 4.0 preselected"
    ui.step("Angaben von Eurostat vorgewählt")
    open_step(ui, "check")
    ui.click("import-apply")
    ui.wait_note("2 neue und 0 geänderte Werte gespeichert.")
    greece = value_id(db, "Bevölkerung", "Griechenland")
    assert db.value("SELECT wert FROM view_daten_aktuell WHERE daten_id = %s", [greece]) == pytest.approx(10.3)
    assert sorted(links(db, greece, "metadaten_zo", "metadaten_id", "metadaten", "kuerzel")) == ["s", "v"]
    assert links(db, greece, "quellen_zo", "quellen_id", "quellen", "name_kurz_de") == ["Eurostat"]
    assert links(db, greece, "lizenzen_zo", "lizenzen_id", "lizenzen", "name") == ["CC BY 4.0"]
    assert links(db, value_id(db, "Bevölkerung", "Deutschland"), "metadaten_zo", "metadaten_id", "metadaten", "kuerzel") == [], "d: no footnote chosen"
    ui.step("Übernommen, mit Fußnoten aus den Kennzeichen")


def test_import_eurostat_api(ui, db, free_year, fake_eurostat, cleanup):
    """Fetching from the Eurostat API (the local stand-in): search, narrow down, fetch, link the indicator once, then
    the same preview as a file; indicator, source, licence and footnotes come with the data."""
    from fake_eurostat import population

    fake_eurostat.datasets["demo_pjan"] = population(free_year)
    indicator_id, old_reference = db.rows(
        "SELECT indikatoren_id, quellen_indikatoren_id FROM view_indikatoren_aktuell WHERE name_de = 'Bevölkerung'"
    )[0]
    cleanup(lambda: db.call("update_value_indikatoren_quellen_indikatoren_id", [indicator_id, old_reference]))
    ui.login("write-1")
    ui.go("import")
    ui.page.click("#import-origin a[data-value=api]")
    ui.idle(2000)
    for field in ("import-file", "import-indicator", "import-source", "import-licence", "import-footnote"):
        expect(ui.page.locator(f"#{field}")).to_be_hidden()
    # the whole catalogue, grouped by Eurostat's themes
    expect(ui.page.locator("#import-api_browser")).to_contain_text("Katalog: Eurostat (3 Einträge)")
    expect(ui.page.locator("#import-api_tree")).to_contain_text("Bevölkerung und soziale Bedingungen")
    expect(ui.page.locator("#import-api_tree")).to_contain_text("Wirtschaft und Finanzen")
    assert sorted(catalogue_codes(ui)) == ["big_set", "demo_pjan", "demo_wizard"]
    expect(ui.page.locator("#import-api_filters")).to_contain_text("Datensatz im Katalog rechts suchen")
    ui.step("Katalog von Eurostat, nach Themen gruppiert")
    ui.page.fill("#import-api_search", "bevölkerung januar")
    ui.idle(2500)
    assert catalogue_codes(ui) == ["demo_pjan"], "one hit is chosen at once"
    ui.idle(1500)
    expect(ui.page.locator("#import-api_filters")).to_contain_text("Bevölkerung am 1. Januar nach Geschlecht")
    assert ui.selected("import-api_dim_sex") == ["T"], "totals preselected"
    assert ui.selected("import-api_dim_unit") == []
    ui.page.evaluate("() => $('#import-api_dim_unit')[0].selectize.setValue(['NR'])")
    ui.idle(1200)
    expect(ui.page.locator("#import-api_estimate")).to_contain_text("Höchstens etwa 4 Werte")
    ui.step("Datensatz gesucht und eingegrenzt")

    ui.click("import-api_fetch")
    ui.idle(2500)
    assert any("unit=NR" in r and "sex=T" in r for r in fake_eurostat.requests), "filtered at Eurostat"
    expect(ui.page.locator("#import-mapping .card-header")).to_contain_text("Eurostat: Datensatz demo_pjan (JSON-stat 2.0), 4 Werte")
    expect(ui.page.locator("#import-mapping")).to_contain_text("abgerufen über die Schnittstelle")
    # no indicator names the series yet: the wizard asks for it, and it is linked once
    assert current_step(ui) == "indicator"
    expect(ui.page.locator("#import-api_meta")).to_contain_text("Kein Indikator verweist auf diese Reihe")
    expect(ui.page.locator("#import-api_meta")).to_contain_text("„demo_pjan?sex=T&unit=NR“")
    ui.pick("import-link_indicator", ["Bevölkerung"])
    ui.idle(800)
    expect(ui.page.locator("#import-api_meta")).to_contain_text(f"Ersetzt die bisherige Kennung „{old_reference}“")
    ui.step("Abgerufen, Indikator noch nicht verknüpft")
    ui.click("import-link")
    ui.wait_note("ist jetzt mit Bevölkerung verknüpft")
    assert db.value("SELECT quellen_indikatoren_id FROM view_indikatoren_aktuell WHERE indikatoren_id = %s", [indicator_id]) == "demo_pjan?sex=T&unit=NR"
    expect(ui.page.locator("#import-api_meta")).to_contain_text("Aus den Daten erkannt: Bevölkerung (Kennung bei der Quelle „demo_pjan?sex=T&unit=NR“)")
    expect(ui.page.locator("#import-details_step")).to_contain_text(
        "Quelle: Statistisches Amt der Europäischen Union · Lizenz: CC BY 4.0")

    open_step(ui, "details")
    ui.set_number("import-factor", "0.000001")
    ui.idle(1000)
    open_step(ui, "check")
    assert (summary_count(ui, "neu"), summary_count(ui, "übersprungen")) == (3, 1)
    ui.step("Indikator verknüpft: dieselbe Vorschau wie bei einer Datei")

    ui.click("import-apply")
    ui.wait_note("3 neue und 0 geänderte Werte gespeichert.")
    greece = value_id(db, "Bevölkerung", "Griechenland")
    assert db.value("SELECT wert FROM view_daten_aktuell WHERE daten_id = %s", [greece]) == pytest.approx(10.3)
    assert links(db, greece, "metadaten_zo", "metadaten_id", "metadaten", "kuerzel") == ["v"]
    assert links(db, greece, "quellen_zo", "quellen_id", "quellen", "name_kurz_de") == ["Eurostat"]
    assert links(db, greece, "lizenzen_zo", "lizenzen_id", "lizenzen", "name") == ["CC BY 4.0"]
    ui.step("Übernommen, mit Quelle, Lizenz und Fußnoten von Eurostat")

    # the linked dataset is marked, and with it chosen the indicator's codes are chosen
    ui.click("import-restart")
    open_catalogue(ui)
    ui.page.fill("#import-api_search", "")
    ui.idle(1500)
    ui.page.select_option("#import-api_linked", "linked")
    ui.idle(2500)
    assert catalogue_codes(ui) == ["demo_pjan"]
    assert ui.column("import-api_grid", 3) == ["★ Bevölkerung"]
    ui.idle(1500)
    assert ui.selected("import-api_dim_unit") == ["NR"] and ui.selected("import-api_dim_sex") == ["T"]
    ui.step("Nur verknüpfte Datensätze")

    # a click on a theme filters the catalogue; a selection Eurostat answers only later: a clear message
    ui.page.select_option("#import-api_linked", "")
    ui.idle(1500)
    ui.page.locator("#import-api_tree a", has_text="Wirtschaft und Finanzen").first.click()
    ui.idle(2500)
    assert catalogue_codes(ui) == ["big_set"]
    assert ui.selected("import-api_topic") == "Wirtschaft und Finanzen"
    ui.step("Thema gewählt")
    ui.click("import-api_fetch")
    ui.wait_note("Die Auswahl ist zu groß")
    ui.step("Zu große Auswahl")



def test_import_eurostat_new_indicator(ui, db, free_year, fake_eurostat, cleanup):
    """A fetched series no indicator holds: the wizard creates the indicator (with a new topic and unit) step by step."""
    from fake_eurostat import inhabitants

    fake_eurostat.datasets["demo_wizard"] = inhabitants(free_year)
    name_de, name_en = "UI-Test Bevölkerung (Assistent)", "UI test population (wizard)"

    def remove():
        # the values first, then the indicator, its unit and topic (the free_year cleanup runs after this one)
        found = db.rows("SELECT indikatoren_id, einheiten_id, themen_id FROM view_indikatoren_aktuell WHERE name_de = %s", [name_de])
        for indicator_id, unit_id, theme_id in found:
            for (daten_id,) in db.rows("SELECT daten_id FROM view_daten_aktuell WHERE indikatoren_id = %s", [indicator_id]):
                db.delete_value(daten_id)
            db.call("delete_from_indikatoren", [indicator_id])
            db.call("delete_from_einheiten", [unit_id])
            db.call("delete_from_themen", [theme_id])
    cleanup(remove)

    ui.login("write-1")
    ui.go("import")
    ui.page.click("#import-origin a[data-value=api]")
    ui.idle(1000)
    ui.page.fill("#import-api_search", "demo_wizard")
    ui.idle(2500)
    ui.page.evaluate("() => $('#import-api_dim_unit')[0].selectize.setValue(['NR'])")
    ui.idle(1200)
    ui.click("import-api_fetch")
    ui.idle(2500)
    assert current_step(ui) == "indicator"
    expect(ui.page.locator("#import-api_meta")).to_contain_text("Kein Indikator verweist auf diese Reihe")
    ui.click("import-new_indicator")
    ui.idle(2500)
    modal = ui.page.locator(".modal-dialog")
    expect(modal).to_contain_text("Neuen Indikator anlegen")
    expect(modal).to_contain_text("1. Bezeichnung")

    # 1. names, suggested in both languages from Eurostat
    assert ui.page.input_value("#import-wizard-wz_name_de") == "Einwohner nach Geschlecht (Insgesamt)"
    assert ui.page.input_value("#import-wizard-wz_name_en") == "Inhabitants by sex (Total)"
    assert "Quelle: Eurostat, Datensatz demo_wizard" in ui.page.input_value("#import-wizard-wz_beschreibung_de")
    expect(modal).to_contain_text("Beschreibung (Deutsch) (optional)")
    expect(modal).to_contain_text("Name (Deutsch) *")
    ui.page.fill("#import-wizard-wz_name_de", "Bevölkerung")
    ui.click("import-wizard-next")
    expect(modal).to_contain_text("Diesen Namen gibt es schon.")
    ui.step("Assistent: Name schon vergeben")
    ui.page.fill("#import-wizard-wz_name_de", name_de)
    ui.page.fill("#import-wizard-wz_name_en", name_en)
    ui.click("import-wizard-next")

    # 2. topic: required, here a new one
    expect(modal).to_contain_text("Thema *")
    ui.click("import-wizard-next")
    expect(modal).to_contain_text("Pflichtangabe, bitte ausfüllen.")
    ui.pick("import-wizard-wz_theme", ["＋ Neues Thema …"])
    ui.idle(800)
    ui.page.fill("#import-wizard-wz_theme_de", "UI-Test Thema")
    ui.page.fill("#import-wizard-wz_theme_en", "UI test topic")
    ui.page.fill("#import-wizard-wz_theme_colour", "#3366cc")
    ui.step("Assistent: neues Thema")
    ui.click("import-wizard-next")

    # 3. unit: Eurostat's "Anzahl" doesn't exist yet, so a new unit is suggested
    assert ui.selected("import-wizard-wz_unit") == "new"
    expect(modal).to_contain_text("Einheit bei Eurostat: Anzahl")
    assert ui.page.input_value("#import-wizard-wz_unit_de") == "Anzahl"
    ui.page.fill("#import-wizard-wz_unit_de", "UI-Test Anzahl")
    ui.page.fill("#import-wizard-wz_unit_en", "UI test number")
    assert ui.page.input_value("#import-wizard-wz_decimals") == "0"
    ui.step("Assistent: neue Einheit")
    ui.click("import-wizard-next")

    # 4. the identifier and everything once more
    assert ui.page.input_value("#import-wizard-wz_reference") == "demo_wizard?sex=T&unit=NR"
    expect(modal).to_contain_text("UI-Test Thema (neu)")
    expect(modal).to_contain_text("UI-Test Anzahl (neu)")
    ui.step("Assistent: Überblick")
    ui.click("import-wizard-back")
    assert ui.page.input_value("#import-wizard-wz_unit_de") == "UI-Test Anzahl", "going back keeps the entries"
    ui.click("import-wizard-next")
    ui.click("import-wizard-create")
    ui.wait_note(f"Indikator „{name_de}“ angelegt.")
    row = db.rows(
        "SELECT i.name_en, i.quellen_indikatoren_id, i.dezimalstellen, i.faktor, i.untergliederungen_id, t.name_de, "
        "t.farbe_r, t.farbe_g, t.farbe_b, e.symbol_de, e.faktor FROM view_indikatoren_aktuell i "
        "JOIN view_themen_aktuell t ON t.themen_id = i.themen_id JOIN view_einheiten_aktuell e ON e.einheiten_id = i.einheiten_id "
        "WHERE i.name_de = %s", [name_de],
    )
    assert [tuple(r) for r in row] == [(name_en, "demo_wizard?sex=T&unit=NR", 0, 1.0, None, "UI-Test Thema", 51, 102, 204, "UI-Test Anzahl", 1.0)]

    # the new indicator is found through its identifier: the preview is there
    expect(ui.page.locator("#import-api_meta")).to_contain_text(f"Aus den Daten erkannt: {name_de}")
    assert next_step(ui) == "check", "everything else comes with the data"
    assert (summary_count(ui, "neu"), summary_count(ui, "übersprungen")) == (3, 1)
    ui.step("Indikator angelegt, Vorschau für ihn")
    ui.click("import-apply")
    ui.wait_note("3 neue und 0 geänderte Werte gespeichert.")
    assert db.value("SELECT wert FROM view_daten_aktuell WHERE daten_id = %s", [value_id(db, name_de, "Griechenland")]) == pytest.approx(10_300_000)
    ui.step("Werte für den neuen Indikator übernommen")

def test_import_worldbank_api(ui, db, free_year, fake_others):
    """The World Bank (local stand-in): the indicator is found by its World Bank code, aggregates are skipped."""
    from fake_providers import worldbank_forest

    _, worldbank = fake_others
    worldbank.indicators["AG.LND.FRST.ZS"] = worldbank_forest(free_year)
    ui.login("write-1")
    ui.go("import")
    ui.page.click("#import-origin a[data-value=api]")
    ui.idle(1000)
    ui.page.click("#import-api_provider input[value=worldbank]")
    ui.idle(2500)
    # the whole catalogue with the World Bank's topics; indicators with its codes are marked
    expect(ui.page.locator("#import-api_tree")).to_contain_text("Environment")
    expect(ui.page.locator("#import-api_tree")).to_contain_text("Health")
    assert sorted(catalogue_codes(ui)) == ["AG.LND.FRST.ZS", "SP.POP.TOTL", "XX.CHANGED"]
    marks = dict(zip(catalogue_codes(ui), ui.column("import-api_grid", 3)))
    assert marks == {"AG.LND.FRST.ZS": "★ Waldfläche", "SP.POP.TOTL": "★ Bevölkerung", "XX.CHANGED": ""}, marks
    # indicators naming World Bank codes the catalogue doesn't have (the stand-in knows only three)
    missing = ui.page.locator("#import-api_browser .missing-refs")
    expect(missing).to_contain_text("verweisen auf Datensätze, die es im Katalog von Weltbank nicht (mehr) gibt")
    missing.locator("summary").click()
    expect(missing).to_contain_text("Bruttoinlandsprodukt (NY.GDP.MKTP.CD)")
    ui.step("Hinweis auf Indikatoren ohne Datensatz im Katalog")
    ui.page.locator("#import-api_tree a", has_text="Environment").first.click()
    ui.idle(2500)
    assert catalogue_codes(ui) == ["AG.LND.FRST.ZS"], "filtered by topic, and the one hit chosen"
    ui.set_number("import-api_since", free_year)
    ui.step("Weltbank gewählt, Indikator gesucht")

    ui.click("import-api_fetch")
    ui.idle(2500)
    assert any(r.startswith("/country/all/indicator/AG.LND.FRST.ZS") for r in worldbank.requests)
    expect(ui.page.locator("#import-mapping .card-header")).to_contain_text("Weltbank: Datensatz AG.LND.FRST.ZS (JSON), 3 Werte")
    # the indicator is found by its World Bank code, so nothing is asked: straight to the preview
    assert current_step(ui) == "check"
    for step in ("indicator", "layout", "details"):
        expect(ui.page.locator(f"#import-stepper li[data-step={step}]")).to_contain_text("erkannt")
    expect(ui.page.locator("#import-recognised")).to_contain_text("Indikator: Waldfläche · Quelle: Weltbank · Lizenz: CC BY 4.0")
    assert (summary_count(ui, "neu"), summary_count(ui, "übersprungen")) == (2, 1), "World (WLD) is an aggregate"
    ui.step("Abgerufen: Indikator über die Weltbank-Kennung gefunden")

    ui.click("import-apply")
    ui.wait_note("2 neue und 0 geänderte Werte gespeichert.")
    germany = value_id(db, "Waldfläche", "Deutschland")
    assert db.value("SELECT wert FROM view_daten_aktuell WHERE daten_id = %s", [germany]) == pytest.approx(32.7)
    assert links(db, germany, "quellen_zo", "quellen_id", "quellen", "name_kurz_de") == ["WB"]
    assert links(db, germany, "lizenzen_zo", "lizenzen_id", "lizenzen", "name") == ["CC BY 4.0"]
    ui.step("Übernommen, mit Quelle und Lizenz der Weltbank")


def test_import_oecd_api(ui, db, free_year, fake_others, cleanup):
    """The OECD (local stand-in): dataflow search, key built from the chosen codes, OBS_STATUS E as footnote."""
    from fake_providers import oecd_population

    oecd, _ = fake_others
    oecd.flows["OECD.ELS.SAE,DSD_POP@DF_POP"] = oecd_population((free_year,))
    indicator_id, old_reference = db.rows(
        "SELECT indikatoren_id, quellen_indikatoren_id FROM view_indikatoren_aktuell WHERE name_de = 'Bevölkerung'"
    )[0]
    cleanup(lambda: db.call("update_value_indikatoren_quellen_indikatoren_id", [indicator_id, old_reference]))
    ui.login("write-1")
    ui.go("import")
    ui.page.click("#import-origin a[data-value=api]")
    ui.idle(1000)
    ui.page.click("#import-api_provider input[value=oecd]")
    ui.idle(1500)
    expect(ui.page.locator("#import-api_tree")).to_contain_text("Society")
    ui.page.fill("#import-api_search", "historical population")
    ui.idle(2500)
    assert catalogue_codes(ui) == ["OECD.ELS.SAE,DSD_POP@DF_POP"]
    ui.idle(1500)
    assert ui.selected("import-api_dim_sex") == ["_T"], "totals preselected"
    expect(ui.page.locator("#import-api_estimate")).to_contain_text("3 Zeitreihen")
    ui.step("OECD gewählt, Datensatz gesucht")

    ui.click("import-api_fetch")
    ui.idle(2500)
    assert any(r.startswith("/data/OECD.ELS.SAE,DSD_POP%40DF_POP,/..._T") for r in oecd.requests), oecd.requests[-3:]
    expect(ui.page.locator("#import-mapping .card-header")).to_contain_text("OECD: Datensatz OECD.ELS.SAE,DSD_POP@DF_POP (SDMX-CSV 2.0), 3 Werte")
    assert current_step(ui) == "indicator"
    expect(ui.page.locator("#import-api_meta")).to_contain_text("„OECD.ELS.SAE,DSD_POP@DF_POP?sex=_T“")
    ui.pick("import-link_indicator", ["Bevölkerung"])
    ui.idle(800)
    ui.click("import-link")
    ui.wait_note("ist jetzt mit Bevölkerung verknüpft")
    expect(ui.page.locator("#import-api_meta")).to_contain_text("Aus den Daten erkannt: Bevölkerung")
    open_step(ui, "details")
    expect(ui.page.locator("#import-details_step")).to_contain_text(
        "Quelle: Organisation für wirtschaftliche Zusammenarbeit und Entwicklung · Lizenz: CC BY 4.0")
    ui.set_number("import-factor", "0.000001")
    ui.idle(1000)
    assert next_step(ui) == "check"
    assert (summary_count(ui, "neu"), summary_count(ui, "übersprungen")) == (2, 1), "the OECD total is an aggregate"
    ui.step("Abgerufen und verknüpft")

    ui.click("import-apply")
    ui.wait_note("2 neue und 0 geänderte Werte gespeichert.")
    france = value_id(db, "Bevölkerung", "Frankreich")
    assert db.value("SELECT wert FROM view_daten_aktuell WHERE daten_id = %s", [france]) == pytest.approx(68.4)
    assert links(db, france, "metadaten_zo", "metadaten_id", "metadaten", "kuerzel") == ["s"], "E (estimated)"
    assert links(db, france, "quellen_zo", "quellen_id", "quellen", "name_kurz_de") == ["OECD"]
    ui.step("Übernommen, geschätzter Wert mit Fußnote")


def test_import_api_changes_at_the_provider(ui, db, fake_others, cleanup):
    """A renamed dimension is followed and shown; an answer in an unknown format gives a clear error."""
    indicator_id, old_reference = db.rows(
        "SELECT indikatoren_id, quellen_indikatoren_id FROM view_indikatoren_aktuell WHERE name_de = 'Bevölkerung'"
    )[0]
    cleanup(lambda: db.call("update_value_indikatoren_quellen_indikatoren_id", [indicator_id, old_reference]))
    # linked when the dimension was still called "unit"; the OECD calls it UNIT_MEASURE now
    db.call("update_value_indikatoren_quellen_indikatoren_id", [indicator_id, "OECD.ELS.SAE,DSD_POP@DF_POP?unit=PS&sex=_T"])
    ui.login("write-1")
    ui.go("import")
    ui.page.click("#import-origin a[data-value=api]")
    ui.idle(1000)
    ui.page.click("#import-api_provider input[value=oecd]")
    ui.idle(1500)
    ui.page.fill("#import-api_search", "OECD.ELS.SAE,DSD_POP@DF_POP")
    ui.idle(2500)
    drift = ui.page.locator("#import-api_filters .drift-box")
    expect(drift).to_contain_text("Bevölkerung: Die Dimension „unit“ heißt jetzt „unit_measure“ – beim Import angepasst.")
    assert ui.selected("import-api_dim_sex") == ["_T"]
    ui.step("Umbenannte Dimension erkannt")
    ui.click("import-api_fetch")
    ui.idle(2500)
    expect(ui.page.locator("#import-api_meta")).to_contain_text("Aus den Daten erkannt: Bevölkerung")
    ui.step("Indikator trotzdem gefunden")

    open_step(ui, "data")
    ui.page.click("#import-api_provider input[value=worldbank]")
    ui.idle(2500)
    ui.page.fill("#import-api_search", "XX.CHANGED")
    ui.idle(2500)
    ui.click("import-api_fetch")
    ui.wait_note("lässt sich nicht lesen – vermutlich hat der Anbieter seine Schnittstelle geändert")
    ui.step("Geändertes Format: klare Meldung")


# the IMF, ILOSTAT, FAO and WHO: a real downloaded file each, and a fetch from the local stand-in of their API
NEW_PROVIDERS = [
    # key, name in German, sample file, its dataset code, catalogue search, the dataset in the catalogue, request seen
    ("imf", "IWF", "imf/il_portal_timeseries-per-row.csv", "IMF:IMF.STA/IL", "liquidity", "IMF:IMF.STA/IL", "/3.0/data/dataflow/IMF.STA/IL/"),
    ("ilo", "ILOSTAT", "ilo/UNE_DEAP_SEX_AGE_RT_A_bulk_codes.csv", "ILO:UNE_DEAP_SEX_AGE_RT", "unemployment rate",
     "ILO:UNE_DEAP_SEX_AGE_RT", "/data/indicator/"),
    ("fao", "FAO", "fao/Land use - FAOSTAT_data_en_2-22-2024.csv", "FAO:RL", "land use", "FAO:RL", "Inputs_LandUse"),
    ("who", "WHO", "who/217795A_ALL_LATEST.csv", "WHO:HWF_0001", "life expectancy", "WHO:WHOSIS_000001", "/api/WHOSIS_000001"),
]


@pytest.mark.parametrize("key,name,sample,file_code,search,api_code,request_part", NEW_PROVIDERS, ids=[p[0] for p in NEW_PROVIDERS])
def test_import_new_provider(ui, db, fake_new, key, name, sample, file_code, search, api_code, request_part):
    """A real file of the provider is recognised as its dataset; its API (local stand-in) gives the same kind of data.

    Nothing is saved: no indicator names these datasets, so the wizard asks for one.
    """
    path = ROOT / "provider_samples" / sample
    if not path.exists():
        pytest.skip(f"sample {sample} missing (provider_samples/ is not in git)")
    ui.login("write-1")
    ui.go("import")
    ui.page.set_input_files("#import-file", str(path))
    ui.idle(4000)
    expect(ui.page.locator("#import-mapping .card-header")).to_contain_text(f"{name}: Datensatz {file_code}", timeout=30000)
    assert current_step(ui) == "indicator", "no indicator names the dataset"
    expect(ui.page.locator("#import-indicator_step")).to_contain_text(file_code)
    ui.step(f"Datei von {name} erkannt")

    open_step(ui, "data")
    ui.page.click("#import-origin a[data-value=api]")
    ui.idle(1000)
    ui.page.click(f"#import-api_provider input[value={key}]")
    ui.idle(3000)
    ui.page.fill("#import-api_search", search)
    ui.idle(3000)
    assert api_code in catalogue_codes(ui), catalogue_codes(ui)
    ui.step(f"{name}: Katalog durchsucht")
    if catalogue_codes(ui) != [api_code]:
        ui.page.locator("#import-api_grid td", has_text=api_code).first.click()
        ui.idle(2500)
    ui.click("import-api_fetch")
    ui.idle(4000)
    assert any(request_part in str(r) for r in fake_new[key].requests), fake_new[key].requests[-3:]
    expect(ui.page.locator("#import-mapping .card-header")).to_contain_text(f"{name}: Datensatz {api_code}", timeout=30000)
    assert current_step(ui) == "indicator"
    # source and licence of the provider, or a question for what the database lacks
    open_step(ui, "details")
    licence = providers.PROVIDERS[key].LICENCE
    known = db.value("SELECT COUNT(*) FROM view_lizenzen_aktuell WHERE name = %s", [licence])
    if known:
        expect(ui.page.locator("#import-details_step")).to_contain_text(f"Lizenz: {licence}")
    else:
        expect(ui.page.locator("#import-details_step")).to_contain_text(f"Die Datenbank kennt die Lizenz „{licence}“ nicht.")
        expect(ui.page.locator("#import-licence")).to_be_attached()
    ui.step(f"{name}: abgerufen, Indikator und Angaben gefragt")


def test_import_bulk_archive(ui, db, tmp_path):
    """A bulk archive too large to read whole (a cut-down WDI_CSV.zip; the test server opens files from 10 KB lazily):
    only its code lists are read, the chosen indicator and countries are read from it, and the wizard goes on as for
    any World Bank file. Nothing is saved."""
    sys.path.insert(0, str(ROOT / "tests"))
    from bulk_archives import wdi_zip

    path = wdi_zip(tmp_path)
    ui.login("write-1")
    ui.go("import")
    ui.page.set_input_files("#import-file", str(path))
    ui.idle(2500)
    box = ui.page.locator("#import-bulk_filters")
    expect(box).to_contain_text("Große Datei: Auswahl")
    expect(box).to_contain_text("World Development Indicators")
    expect(ui.page.locator("#import-overview .loaded-file")).to_contain_text(
        "Weltbank: Massendownload WDI (WDI bulk ZIP) mit 5 × Indicator, 6 × Country")
    # nothing read yet: the wizard waits on the first step
    assert current_step(ui) == "data"
    expect(ui.page.locator("#import-stepper li[data-step=indicator]")).to_have_class(re.compile("disabled"))
    expect(ui.page.locator("#import-bulk_estimate")).to_contain_text("Bitte zuerst wählen: Indicator.")
    expect(ui.page.locator("#import-step_nav")).to_contain_text("was aus der Datei gelesen werden soll")
    # the indicators linked to one of the database come first, marked
    options = ui.options("import-bulk_dim_indicator")
    linked = [o for o in options if o.startswith("★")]
    assert "★ AG.LND.FRST.ZS – Forest area (% of land area)" in linked and "★ SP.POP.TOTL – Population, total" in linked
    assert any(o.startswith("EG.CFT.ACCS.ZS – Access to clean fuels") for o in options), "not linked: not marked"
    ui.step("Große Datei: nur die Codelisten gelesen")

    ui.pick_value("import-bulk_dim_indicator", "AG.LND.FRST.ZS")
    ui.pick_value("import-bulk_dim_country", ["DEU", "FRA"])
    ui.set_number("import-bulk_since", 2015)
    expect(ui.page.locator("#import-bulk_estimate")).to_contain_text("Höchstens etwa 22 Werte.")
    ui.step("Indikator und Länder gewählt")
    ui.click("import-bulk_read")
    ui.idle(3000)
    header = ui.page.locator("#import-mapping .card-header")
    expect(header).to_contain_text("Weltbank: Datensatz AG.LND.FRST.ZS (WDI bulk ZIP)", timeout=30000)
    # the indicator is found by its World Bank code, source and licence are the World Bank's: straight to the check
    assert current_step(ui) == "check"
    expect(ui.page.locator("#import-recognised")).to_contain_text("Indikator: Waldfläche · Quelle: Weltbank · Lizenz: CC BY 4.0")
    read = int(re.search(r"(\d+) Werte", header.inner_text()).group(1))
    statuses = sum(summary_count(ui, s) for s in ("neu", "geändert", "unverändert", "übersprungen", "Fehler"))
    assert read == statuses and 10 <= read <= 22, (read, statuses)
    assert set(ui.column("import-preview", 1)) == {"DEU – Germany", "FRA – France"}
    ui.step("Gelesen: nur die gewählte Reihe, Indikator über die Weltbank-Kennung gefunden")
