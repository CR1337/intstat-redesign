"""Start page, "Land im Überblick" and the indicator page."""
import re

from playwright.sync_api import expect


def test_start_page(ui, db):
    ui.login("write-1")
    content = ui.page.locator("#start-content")
    expect(content).to_contain_text("Willkommen, write-1")
    boxes = content.locator(".bslib-value-box")
    assert boxes.count() == 4
    values = int(re.sub(r"\D", "", boxes.nth(0).inner_text().split("\n")[-1]))
    assert values == db.value("SELECT COUNT(*) FROM view_daten_aktuell"), "value count tile matches the database"
    for title in ("Meine letzten Änderungen", "Offene Prüfhinweise", "Fällige Aktualisierungen"):
        expect(content).to_contain_text(title)
    ui.step("Startseite mit Kennzahlen und Karten")

    for target in ("feed", "checks", "status"):
        ui.go("start")
        ui.click(f"start-go_{target}")
        ui.idle(800)
        assert ui.active_page() == target, f"'Alle anzeigen' should open {target}"
        ui.step(f"„Alle anzeigen“ öffnet {target}")


def test_country_overview(ui):
    ui.login("read-1")
    ui.go("profile")
    ui.pick("profile-country", ["Frankreich (FRA)"])
    ui.idle(1500)
    content = ui.page.locator("#profile-content")
    expect(content.locator("h3")).to_have_text("Frankreich")
    expect(content).to_contain_text("ISO-Codes: FR / FRA")
    expect(content).to_contain_text("Europäische Union")
    rows = content.locator("table").first.locator("tbody tr")
    assert rows.count() > 15, "one row per indicator plus topic rows"
    assert content.locator("svg polyline").count() > 10, "a sparkline per indicator"
    expect(content).to_contain_text("Quelle:")
    ui.step("Land im Überblick: Frankreich", full_page=False)

    cards = content.locator(".card", has_text="Warenexporte")
    expect(cards.first).to_be_visible()
    cards.first.scroll_into_view_if_needed()
    expect(content).to_contain_text("Untergliederte Indikatoren")
    assert cards.first.locator("tbody tr").count() == 5, "the five largest partner values"
    ui.step("Untergliederte Indikatoren (fünf größte Partner)", cards.first)

    ui.set_lang("en")
    expect(content).to_contain_text("Indicators with a breakdown")
    expect(content.locator("h3")).to_have_text("France")
    ui.step("Englisch")


def test_indicator_page(ui, db):
    ui.login("read-1")
    ui.go("indicator")
    ui.pick("indicator-indicator", ["Lebenserwartung bei Geburt"])
    ui.idle(2000)
    header = ui.page.locator("#indicator-header")
    expect(header.locator("h3")).to_have_text("Lebenserwartung bei Geburt")
    assert header.locator(".bslib-value-box").count() == 4
    expect(header).to_contain_text("Höchster Wert")
    assert ui.page.locator("#indicator-breakdown").count() == 0, "no breakdown for a plain indicator"
    ui.assert_drawn(ui.page.locator("#indicator-map img"), "Weltkarte")
    year = ui.selected("indicator-year")
    expect(ui.page.locator("#indicator-ranking_title")).to_have_text(f"Rangliste {year}")
    assert ui.grid_total("indicator-ranking") > 40
    first = ui.grid_cells("indicator-ranking")
    assert first[0] == "1"
    assert ui.grid_total("indicator-group_averages") >= 5
    ui.step("Indikator mit Kennzahlen, Karte, Rangliste")

    ui.page.select_option("#indicator-year", "2010")
    ui.idle(1500)
    expect(ui.page.locator("#indicator-ranking_title")).to_have_text("Rangliste 2010")
    expected = db.value(
        "SELECT COUNT(*) FROM view_daten_aktuell d JOIN view_indikatoren_aktuell i ON i.indikatoren_id = d.indikatoren_id "
        "WHERE i.name_de = 'Lebenserwartung bei Geburt' AND YEAR(d.datum) = 2010 AND d.ugl_werte_id IS NULL"
    )
    assert ui.grid_total("indicator-ranking") == expected, "ranking lists every country with a value for 2010"
    ui.step("Jahr 2010 gewählt")

    # an indicator with a breakdown gets the breakdown dropdown
    ui.pick("indicator-indicator", ["Warenexporte"])
    ui.idle(1500)
    expect(ui.page.locator("#indicator-breakdown-label")).to_have_text("Untergliederung: Partnerland")
    ui.pick("indicator-breakdown", ["Frankreich"])
    ui.idle(2000)
    expect(header.locator("h3")).to_have_text("Warenexporte (Frankreich)")
    ui.assert_drawn(ui.page.locator("#indicator-map img"), "Weltkarte Warenexporte nach Frankreich")
    ui.step("Indikator mit Untergliederung: Partnerland Frankreich")
