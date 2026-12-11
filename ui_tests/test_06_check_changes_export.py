"""Prüfen (Prüfliste, Abdeckung, Aktualität), Änderungen (Verlauf, Stände vergleichen) and the Excel export."""
import re
import time
from datetime import date, timedelta

import openpyxl
from playwright.sync_api import expect


def badge_count(ui, label) -> int:
    text = ui.page.locator("#checks-summary .badge", has_text=label).first.inner_text()
    return int(text.rsplit(":", 1)[1].replace(".", ""))


def wait_grid_total(ui, output_id, check, timeout_s=60):
    """Recalculating the checks takes a few seconds: wait until the grid's row count passes `check`."""
    end = time.monotonic() + timeout_s
    while True:
        n = ui.grid_total(output_id)
        if check(n):
            return n
        assert time.monotonic() < end, f"{output_id}: {n} rows"
        ui.page.wait_for_timeout(500)


def test_checks(ui, db):
    ui.login("write-1")
    ui.go("checks")
    ui.idle(4000)
    total = ui.grid_total("checks-grid")
    assert total > 0
    assert "Untergliederungswert" in ui.grid_header("checks-grid"), "findings of trade values name the partner"
    ui.step("Prüfliste mit allen Prüfungen")

    # only one kind of check
    for kind in ("jump_points", "outlier", "no_source", "no_licence", "provisional", "decimals"):
        ui.page.uncheck(f"#checks-kinds input[value={kind}]")
    ui.idle(3000)
    jumps = badge_count(ui, "Sprung zum Vorjahr:")
    wait_grid_total(ui, "checks-grid", lambda n: n == jumps)
    assert ui.grid_total("checks-grid") == jumps and badge_count(ui, "Ausreißer") == 0
    assert set(ui.column("checks-grid", 0)) == {"Sprung zum Vorjahr"}
    ui.step("Nur Sprünge zum Vorjahr")

    # a higher threshold finds fewer jumps
    ui.set_number("checks-jump_percent", 60)
    # recalculating all checks takes a few seconds: wait for the new count
    ui.page.wait_for_function(
        "(n) => [...document.querySelectorAll('#checks-summary .badge')].some("
        "b => b.innerText.startsWith('Sprung zum Vorjahr:') && parseInt(b.innerText.split(':')[1].replace('.', '')) < n)",
        arg=jumps, timeout=60_000,
    )
    assert badge_count(ui, "Sprung zum Vorjahr:") < jumps
    ui.step("Schwelle 60 %")

    ui.pick("checks-indicators", ["Säuglingssterblichkeit"])
    ui.idle(3000)
    assert set(ui.column("checks-grid", 2)) <= {"Säuglingssterblichkeit"}

    # an indicator's own threshold: with 1000 % no value of it needs checking any more
    ui.set_number("checks-jump_percent", 25)
    wait_grid_total(ui, "checks-grid", lambda n: n > 0)
    before = ui.grid_total("checks-grid")
    infant = db.value("SELECT indikatoren_id FROM view_indikatoren_aktuell WHERE name_de = 'Säuglingssterblichkeit'")
    expect(ui.page.locator("#checks-own_thresholds")).to_contain_text("Alle Indikatoren nutzen diese Schwellen")
    ui.click("checks-edit_own")
    expect(ui.page.locator(f"#checks-own_{infant}")).to_be_visible()
    ui.set_number(f"checks-own_{infant}", 1000)
    ui.step("Eigene Schwelle für Säuglingssterblichkeit")
    ui.click("checks-save_own")
    expect(ui.page.locator("#checks-own_thresholds")).to_contain_text("Säuglingssterblichkeit: 1.000,0 %")
    wait_grid_total(ui, "checks-grid", lambda n: n == 0)
    assert ui.grid_total("checks-grid") == 0
    ui.step("Keine Befunde mehr für Säuglingssterblichkeit")

    # the own threshold also applies to the start page; resetting brings the findings back
    ui.click("checks-edit_own")
    expect(ui.page.locator(f"#checks-own_{infant}")).to_have_value("1000")
    ui.click("checks-reset_own")
    expect(ui.page.locator("#checks-own_thresholds")).to_contain_text("Alle Indikatoren nutzen diese Schwellen")
    wait_grid_total(ui, "checks-grid", lambda n: n == before)

    # a finding opens the explorer and the entry page
    expect(ui.page.locator("#checks-row_actions")).to_contain_text("Einen Befund auswählen")
    if ui.grid_total("checks-grid") == 0:
        ui.set_number("checks-jump_percent", 25)
        ui.idle(3000)
    country = ui.column("checks-grid", 1)[0]
    year = ui.column("checks-grid", ui.grid_header("checks-grid").index("Jahr"))[0]
    ui.grid_click("checks-grid", 0, 1)
    expect(ui.page.locator("#checks-to_entry")).to_be_visible()
    ui.step("Befund ausgewählt")
    ui.click("checks-to_explorer")
    ui.idle(2000)
    assert ui.active_page() == "explorer"
    assert ui.page.evaluate(
        "() => $('#explorer-countries').val().map(v => $('#explorer-countries')[0].selectize.options[v].label)"
    ) == [country]
    ui.step(f"Im Explorer: {country}")
    ui.go("checks")
    ui.grid_click("checks-grid", 0, 1)
    ui.click("checks-to_entry")
    ui.idle(2000)
    assert ui.active_page() == "entry"
    expect(ui.page.locator("#entry-header h4")).to_have_text(f"Säuglingssterblichkeit {year}")
    ui.step("Wert korrigieren öffnet die Erfassung")


def summary_numbers(ui):
    text = ui.text("#coverage-summary")
    complete, countries = re.search(r"vollständig: (\d+) von (\d+)", text).groups()
    return text, int(complete), int(countries)


def test_coverage(ui, db):
    ui.login("read-1")
    ui.go("coverage")
    ui.pick("coverage-indicator", ["Arbeitslosenquote"])
    ui.idle(3000)
    heatmap = ui.page.locator("#coverage-heatmap img")
    ui.assert_drawn(heatmap, "Abdeckung Arbeitslosenquote")
    text, _, countries = summary_numbers(ui)
    assert countries == db.value("SELECT COUNT(*) FROM view_laender_aktuell")

    ui.pick("coverage-continent", ["Europa"])
    ui.idle(2500)
    europe = db.value(
        "SELECT COUNT(*) FROM view_laender_aktuell l JOIN view_kontinente_aktuell k ON k.kontinente_id = l.kontinente_id "
        "WHERE k.name_de = 'Europa'"
    )
    assert summary_numbers(ui)[2] == europe
    ui.assert_drawn(heatmap, "nur Europa")

    before = heatmap.screenshot()
    ui.page.check("#coverage-sort input[value=name]")
    ui.idle(2500)
    assert heatmap.screenshot() != before, "sorting by name reorders the rows"
    ui.set_number("coverage-first_year", 2020)
    ui.idle(2500)
    ui.assert_drawn(heatmap, "nach Name, ab 2020")

    ui.pick_value("coverage-continent", "")
    ui.pick("coverage-indicator", ["Warenimporte"])
    ui.idle(2500)
    expect(ui.page.locator("#coverage-breakdown-label")).to_have_text("Untergliederung: Partnerland")
    assert ui.page.evaluate("() => $('#coverage-breakdown')[0].selectize.getItem('any').text()") == "alle Werte zusammen"
    ui.assert_drawn(heatmap, "Warenimporte, alle Partner zusammen")
    ui.pick("coverage-breakdown", ["Japan"])
    ui.idle(2500)
    assert summary_numbers(ui)[2] == countries - 1, "Japan does not trade with itself"
    ui.assert_drawn(heatmap, "Warenimporte aus Japan")


def test_up_to_dateness(ui, db):
    ui.login("write-1")
    ui.go("status")
    ui.idle(3000)
    assert ui.grid_total("status-grid") == db.value("SELECT COUNT(*) FROM view_indikatoren_aktuell")
    names = ui.column("status-grid", 1)
    assert "Warenexporte" in names or ui.grid_total("status-grid") > len(names), "indicators with a breakdown are listed"
    lights = set(ui.column("status-grid", 0))
    assert lights <= {"● vollständig", "● teilweise", "● im Rückstand"}, lights
    expect(ui.page.locator("#status-header")).to_contain_text("Vollständig: mindestens 90 %")
    ui.step("Aktualität je Indikator")

    expected = ui.column("status-grid", 5)[0]
    ui.grid_click("status-grid", 0, 1)
    button = ui.page.locator("#status-to_entry")
    expect(button).to_have_text(f"Werte für {expected} erfassen")
    ui.click("status-to_entry")
    ui.idle(2000)
    assert ui.active_page() == "entry"
    assert ui.page.locator("#entry-year").input_value() == expected
    ui.step("Werte für das erwartete Jahr erfassen")

    # without write rights there is nothing to enter
    ui.logout()
    ui.login("read-1")
    ui.go("status")
    ui.grid_click("status-grid", 0, 1)
    assert ui.page.locator("#status-to_entry").count() == 0


def test_change_feed(ui):
    ui.login("read-1")
    ui.go("feed")
    ui.set_date("feed-since", (date.today() - timedelta(days=30)).isoformat())
    ui.idle(3000)
    header = ui.text("#feed-header")
    assert re.search(r"\d+ Änderungen vom", header)
    assert ui.grid_total("feed-grid") > 0
    ui.step("Verlauf der letzten 30 Tage")

    ui.pick("feed-person", ["write-1"])
    ui.idle(2500)
    assert set(ui.column("feed-grid", 1)) == {"write-1"}
    ui.step("Nur write-1")

    ui.pick_value("feed-person", "")
    ui.pick("feed-tables", ["Indikatoren"])
    ui.idle(2500)
    assert all("Indikator" in sentence for sentence in ui.column("feed-grid", 2)), "only changes of indicators"
    ui.step("Nur der Bereich Indikatoren")

    # levels: values summarised per indicator, every value on its own, only master data
    grouped = re.compile(r" hat [\d.]+ (Werte von|Verknüpfungen) ")
    ui.page.check("#feed-level input[value=indicators]")
    ui.idle(3000)
    expect(ui.page.locator("#feed-areas_box")).to_contain_text("je Person, Tag und Indikator")
    assert any(grouped.search(sentence) for sentence in ui.column("feed-grid", 2)), "values summarised per indicator"
    ui.step("Je Indikator zusammengefasst")

    ui.page.check("#feed-level input[value=values]")
    ui.idle(3000)
    sentences = ui.column("feed-grid", 2)
    assert sentences and not any(grouped.search(s) or " Einträge in " in s for s in sentences), "every value on its own"
    assert all(re.search(r" hat (Wert|Daten ↔ \w+) „", s) for s in sentences), sentences[:3]
    ui.step("Einzelne Werte")

    ui.page.check("#feed-level input[value=master]")
    ui.idle(3000)
    assert "Daten" not in ui.options("feed-tables") and "Indikatoren" in ui.options("feed-tables")
    assert not any(re.search(r" hat (Wert|Daten ↔ \w+) „", s) for s in ui.column("feed-grid", 2)), "no values"
    ui.step("Nur Stammdaten")
    ui.page.check("#feed-level input[value=all]")
    ui.idle(2000)

    ui.set_date("feed-since", "2000-01-01")
    ui.set_date("feed-until", "2000-12-31")
    ui.idle(2000)
    assert ui.text("#feed-header").startswith("Verlauf\n0 Änderungen") or "0 Änderungen" in ui.text("#feed-header")


def test_compare_states(ui, db, cleanup, tmp_path):
    # a value created now is "new" between yesterday and today
    indicator = db.value("SELECT indikatoren_id FROM view_indikatoren_aktuell WHERE name_de = 'Fläche'")
    country = db.value("SELECT laender_id FROM view_laender_aktuell WHERE iso3 = 'DEU'")
    assert not db.value(
        "SELECT COUNT(*) FROM view_daten_aktuell WHERE indikatoren_id = %s AND laender_id = %s AND datum = '2025-12-31'",
        [indicator, country],
    )
    daten_id = db.call("insert_into_daten", ["2025-12-31", 357600, 0, country, indicator, None, 0])[-1]
    cleanup(lambda: db.delete_value(daten_id))

    ui.login("read-1")
    ui.go("compare")
    # UTC day of the new version, as the comparison uses the stored (UTC) times
    today = db.value("SELECT DATE(gueltig_seit) FROM tab_daten WHERE daten_id = %s", [daten_id]).isoformat()
    yesterday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    ui.set_date("compare-first", yesterday)
    ui.set_date("compare-second", today)
    ui.pick("compare-indicators", ["Fläche"])
    ui.idle(3000)
    expect(ui.page.locator("#compare-summary")).to_contain_text("1 neue")
    assert ui.column("compare-grid", 0) == ["neu"]
    assert ui.column("compare-grid", 1) == ["Deutschland"]
    ui.step("Neuer Wert zwischen gestern und heute")

    with ui.page.expect_download() as download:
        ui.page.click("#compare-excel")
    path = tmp_path / "vergleich.xlsx"
    download.value.save_as(path)
    sheet = openpyxl.load_workbook(path).active
    assert sheet.max_row == 2 and "neu" in [c.value for c in sheet[2]]


def test_export(ui, tmp_path):
    ui.login("read-1")
    ui.go("export")
    expect(ui.page.locator("#export-header")).to_contain_text("Indikatoren auswählen")
    ui.pick("export-indicators", ["Bevölkerung", "Bruttoinlandsprodukt"])
    ui.pick("export-countries", ["Deutschland", "Frankreich", "Italien"])
    ui.idle(2500)
    expect(ui.page.locator("#export-header")).to_contain_text("Vorschau des ersten von 2 Tabellenblättern")
    header = ui.grid_header("export-preview")
    assert header[0] == "Land" and header[1].isdigit()
    assert ui.column("export-preview", 0) == ["Deutschland", "Frankreich", "Italien"]
    ui.step("Vorschau: Länder in Zeilen")

    ui.page.check("#export-layout input[value=years]")
    ui.idle(2000)
    assert ui.grid_header("export-preview")[:4] == ["Jahr", "Deutschland", "Frankreich", "Italien"]
    ui.step("Jahre in Zeilen")

    with ui.page.expect_download() as download:
        ui.page.click("#export-excel")
    path = tmp_path / download.value.suggested_filename
    download.value.save_as(path)
    workbook = openpyxl.load_workbook(path)
    assert workbook.sheetnames == ["Bevölkerung", "Bruttoinlandsprodukt"]
    sheet = workbook["Bevölkerung"]
    assert sheet["A1"].value == "Bevölkerung"
    assert sheet["A2"].value.startswith("Einheit:")
    texts = [str(c.value) for row in sheet.iter_rows() for c in row if c.value is not None]
    assert any(t.startswith("Quelle:") and "Stand:" in t for t in texts), "citation below the table"
    assert any(c.comment for row in sheet.iter_rows() for c in row), "footnotes as cell comments"

    # an indicator with a breakdown: one row per country and partner
    ui.pick("export-indicators", ["Warenexporte"])
    ui.page.check("#export-layout input[value=countries]")
    ui.idle(1500)
    partner_input = ui.page.locator("select[id^='export-breakdown_']").get_attribute("id")
    ui.pick(partner_input, ["Frankreich", "China"])
    ui.idle(2500)
    assert ui.grid_header("export-preview")[0] == "Land · Partnerland"
    rows = ui.column("export-preview", 0)
    assert rows and all(r.endswith("· China") or r.endswith("· Frankreich") for r in rows)
    ui.step("Warenexporte nach Frankreich und China")
