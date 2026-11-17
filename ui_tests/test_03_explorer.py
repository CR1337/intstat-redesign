"""Daten-Explorer: time series, display modes, groups, breakdowns, scatter tab, downloads, saved views."""
import re

from playwright.sync_api import expect

COUNTRIES = ["Deutschland", "Frankreich"]


def count_values(db, indicator, countries, first_year=2000, partner=None):
    sql = (
        "SELECT COUNT(*) FROM view_daten_aktuell d "
        "JOIN view_indikatoren_aktuell i ON i.indikatoren_id = d.indikatoren_id "
        "JOIN view_laender_aktuell l ON l.laender_id = d.laender_id "
        "JOIN view_laendernamen_aktuell n ON n.laendernamen_id = l.laendernamen_de_id "
        "LEFT JOIN view_ugl_werte_aktuell w ON w.ugl_werte_id = d.ugl_werte_id "
        f"WHERE i.name_de = %s AND n.name IN ({', '.join(['%s'] * len(countries))}) AND YEAR(d.datum) >= %s "
        + ("AND w.name = %s" if partner else "AND d.ugl_werte_id IS NULL")
    )
    return db.value(sql, [indicator, *countries, first_year] + ([partner] if partner else []))


def test_time_series_and_display_modes(ui, db):
    ui.login("read-1")
    ui.go("explorer")
    ui.pick("explorer-indicator", ["Bruttoinlandsprodukt je Einwohner"])
    ui.pick("explorer-countries", COUNTRIES)
    ui.idle(1500)
    chart = ui.page.locator("#explorer-chart img")
    ui.assert_drawn(chart, "Zeitverlauf zweier Länder")
    assert ui.grid_total("explorer-values_grid") == count_values(db, "Bruttoinlandsprodukt je Einwohner", COUNTRIES)
    assert "Wert (US-$)" in ui.grid_header("explorer-values_grid")

    # a whole country group at once
    ui.pick("explorer-group", ["Gruppe der Sieben (G7)"])
    ui.click("explorer-add_group")
    countries = ui.selected("explorer-countries")
    g7 = db.value(
        "SELECT COUNT(*) FROM view_laendergruppen_zo_aktuell z JOIN view_laendergruppen_aktuell g "
        "ON g.laendergruppen_id = z.laendergruppen_id WHERE g.name_de = 'Gruppe der Sieben (G7)'"
    )
    assert len(countries) == g7, "the G7 members were added (Germany and France were already there)"
    ui.assert_drawn(chart, "G7 hinzugefügt")

    # period
    # through the date picker, as a click in its calendar does
    ui.page.evaluate("() => $('#explorer-period input').first().bsDatepicker('setDate', new Date(2015, 0, 1))")
    ui.idle(1500)
    assert ui.page.locator("#explorer-period input").first.input_value() == "2015-01-01"
    years = set(ui.page.evaluate(
        "() => [...document.querySelectorAll('#explorer-values_grid tbody tr')].filter(r => r.cells.length > 2).map(r => parseInt(r.cells[2].innerText))"
    ))
    assert years and min(years) >= 2015, f"only values from 2015 on ({min(years)})"
    ui.step("Zeitraum ab 2015")

    # display modes
    ui.page.check("#explorer-mode input[value=index]")
    ui.idle(1500)
    assert "Index (2015 = 100)" in ui.grid_header("explorer-values_grid")
    ui.assert_drawn(chart, "Darstellung Index, Basisjahr 2015")
    ui.set_number("explorer-base_year", 2020)
    ui.idle(1200)
    assert "Index (2020 = 100)" in ui.grid_header("explorer-values_grid")
    ui.step("Basisjahr 2020")
    ui.page.check("#explorer-mode input[value=change]")
    ui.idle(1500)
    assert "% zum Vorjahr" in ui.grid_header("explorer-values_grid")
    ui.assert_drawn(chart, "Veränderung zum Vorjahr")
    ui.page.check("#explorer-mode input[value=absolute]")
    ui.idle(1500)

    # group averages as extra lines change the chart
    before = chart.screenshot()
    ui.pick("explorer-averages", ["Europäische Union"])
    ui.idle(1500)
    assert chart.screenshot() != before, "the chart shows the EU average line"
    ui.assert_drawn(chart, "Durchschnitt EU als gestrichelte Linie")


def test_breakdown_dropdown(ui, db):
    ui.login("read-1")
    ui.go("explorer")
    ui.pick("explorer-indicator", ["Bevölkerung"])
    ui.pick("explorer-countries", COUNTRIES)
    assert ui.page.locator("#explorer-breakdown").count() == 0, "no breakdown for population"
    ui.step("Bevölkerung: keine Untergliederung")

    ui.pick("explorer-indicator", ["Warenexporte"])
    ui.idle(1500)
    expect(ui.page.locator("#explorer-breakdown-label")).to_have_text("Untergliederung: Partnerland")
    partners = db.value(
        "SELECT COUNT(*) FROM view_ugl_werte_aktuell w JOIN view_ugl_aktuell u ON u.ugl_id = w.untergliederungen_id "
        "WHERE u.name = 'Partnerland'"
    )
    assert len(ui.options("explorer-breakdown")) == partners, "all partner countries are offered"
    ui.pick("explorer-breakdown", ["Italien"])
    ui.idle(1500)
    assert ui.grid_total("explorer-values_grid") == count_values(db, "Warenexporte", COUNTRIES, partner="Italien")
    ui.assert_drawn(ui.page.locator("#explorer-chart img"), "Warenexporte nach Italien")


def test_value_details_and_downloads(ui, tmp_path):
    ui.login("read-1")
    ui.go("explorer")
    ui.pick("explorer-indicator", ["Bevölkerung"])
    ui.pick("explorer-countries", ["Deutschland"])
    ui.idle(1500)

    details = ui.page.locator("#explorer-details")
    expect(details).to_contain_text("Einen Wert in der Tabelle auswählen")
    ui.grid_click("explorer-values_grid", 0, 1)
    ui.idle(800)
    expect(details).to_contain_text("Quellen:")
    assert "Lizenzen: —" not in details.inner_text(), "the value has a licence"
    ui.step("Details zum ausgewählten Wert", details.locator(".card"))

    for button, check in (
        ("explorer-png", lambda data: data[:8] == b"\x89PNG\r\n\x1a\n"),
        ("explorer-svg", lambda data: b"<svg" in data[:2000]),
        ("explorer-download", lambda data: "Land;Jahr" in data.decode("utf-8")),
    ):
        with ui.page.expect_download() as download:
            ui.page.click(f"#{button}")
        path = tmp_path / download.value.suggested_filename
        download.value.save_as(path)
        data = path.read_bytes()
        assert len(data) > 200 and check(data), f"{button}: unexpected file {download.value.suggested_filename}"

    ui.click("explorer-copy_citation")
    ui.wait_note("In die Zwischenablage kopiert")
    expect(ui.page.locator("#explorer-chart_tools")).to_contain_text("Stand:")
    ui.step("Downloads geprüft, Quellenangabe kopiert")


def test_scatter_tab(ui):
    ui.login("read-1")
    ui.go("explorer")
    ui.pick("explorer-indicator", ["Lebenserwartung bei Geburt"])
    ui.page.click("#explorer-tab a[data-value=scatter]")
    ui.idle(1200)
    ui.pick("explorer-x_indicator", ["Bruttoinlandsprodukt je Einwohner"])
    ui.page.select_option("#explorer-scatter_year", "2020")
    ui.idle(2000)
    ui.assert_drawn(ui.page.locator("#explorer-scatter img"), "Zusammenhang BIP je Einwohner / Lebenserwartung 2020")

    ui.pick("explorer-x_indicator", ["Warenimporte"])
    ui.idle(1200)
    expect(ui.page.locator("#explorer-x_breakdown-label")).to_have_text("Untergliederung: Partnerland")
    ui.pick("explorer-x_breakdown", ["China"])
    ui.idle(2000)
    ui.assert_drawn(ui.page.locator("#explorer-scatter img"), "x-Achse: Warenimporte aus China")


def test_saved_views_and_links(ui):
    ui.login("read-1")
    ui.go("explorer")
    ui.pick("explorer-indicator", ["Arbeitslosenquote"])
    ui.pick("explorer-countries", ["Spanien", "Italien"])

    ui.page.fill("#explorer-view_name", "UI-Test Ansicht")
    ui.click("explorer-save_view")
    ui.wait_note("Ansicht „UI-Test Ansicht“ gespeichert")
    assert "UI-Test Ansicht" in ui.options("explorer-view")
    ui.step("Ansicht gespeichert")

    ui.pick("explorer-indicator", ["Inflationsrate"])
    ui.pick("explorer-view", ["UI-Test Ansicht"])
    ui.idle(1500)
    assert ui.page.evaluate("() => $('#explorer-indicator')[0].selectize.getItem($('#explorer-indicator').val()).text()") == "Arbeitslosenquote"
    ui.step("Ansicht geladen: wieder Arbeitslosenquote")

    ui.click("explorer-copy_link")
    note = ui.wait_note("Link kopiert")
    link = re.search(r"(\?ansicht=\S+)", note).group(1)
    ui.clear_notes()

    # the link opens the same view after login, also for someone else
    ui.logout()
    ui.login("read-2", query=link)
    ui.idle(1500)
    assert ui.active_page() == "explorer"
    assert sorted(ui.page.evaluate(
        "() => $('#explorer-countries').val().map(v => $('#explorer-countries')[0].selectize.options[v].label)"
    )) == ["Italien", "Spanien"]
    ui.step("Link geöffnet von read-2: gleiche Ansicht")

    ui.logout()
    ui.login("read-1")
    ui.go("explorer")
    ui.pick("explorer-view", ["UI-Test Ansicht"])
    ui.click("explorer-delete_view")
    assert "UI-Test Ansicht" not in ui.options("explorer-view")
    ui.step("Ansicht gelöscht")
