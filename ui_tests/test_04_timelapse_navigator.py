"""Zeitraffer (animated bubble chart) and Datennavigator (ER diagram of the data)."""
import re

from playwright.sync_api import expect


def year_label(ui) -> int:
    return int(ui.text(".tl-year-label"))


def set_slider(ui, value: float) -> None:
    ui.page.evaluate(
        "(v) => { const s = document.querySelector('.tl-slider'); s.value = v; s.dispatchEvent(new Event('input')); }", value
    )
    ui.page.wait_for_timeout(300)


def test_timelapse_controls(ui):
    ui.login("read-1")
    ui.go("timelapse")
    ui.idle(2500)
    expect(ui.page.locator("#timelapse-header")).to_contain_text("Lebenserwartung bei Geburt im Verhältnis zu")
    bubbles = ui.page.locator(".tl-bubble")
    assert bubbles.count() > 50
    ui.assert_drawn(ui.page.locator(".tl-chart"), "Blasendiagramm, Startjahr")

    # slider and play / pause
    set_slider(ui, 0)
    assert year_label(ui) == 2000
    ui.page.click(".tl-play")
    expect(ui.page.locator(".tl-play")).to_contain_text("Anhalten")
    ui.page.wait_for_timeout(2500)
    playing_year = year_label(ui)
    assert playing_year > 2000, "the years run"
    ui.step("Abspielen läuft", note=str(playing_year))
    ui.page.click(".tl-play")
    expect(ui.page.locator(".tl-play")).to_contain_text("Abspielen")
    stopped = year_label(ui)
    ui.page.wait_for_timeout(1200)
    assert year_label(ui) == stopped, "pause stops the animation"
    set_slider(ui, 10)
    assert year_label(ui) == 2010

    # tooltip
    ui.page.locator(".tl-bubble:visible").first.dispatch_event("mouseenter")
    expect(ui.page.locator(".tl-tip")).to_be_visible()
    expect(ui.page.locator(".tl-tip")).to_contain_text("Lebenserwartung bei Geburt")
    ui.step("Tooltip über einer Blase")
    ui.page.locator(".tl-bubble:visible").first.dispatch_event("mouseleave")

    # selecting by search and by click: label and trail
    ui.page.fill(".tl-search", "Japan")
    ui.page.dispatch_event(".tl-search", "change")
    expect(ui.page.locator(".tl-labels text")).to_have_text(["Japan"])
    assert ui.page.locator(".tl-trail").count() == 1
    assert ui.page.locator(".tl-bubble.selected").count() == 1
    ui.page.locator(".tl-bubble:not(.selected):visible").nth(3).dispatch_event("click")
    assert ui.page.locator(".tl-bubble.selected").count() == 2
    ui.assert_drawn(ui.page.locator(".tl-chart"), "Japan und ein angeklicktes Land mit Spur")
    ui.page.click(".tl-clear")
    assert ui.page.locator(".tl-bubble.selected").count() == 0

    # legend switches a continent off
    hidden_before = ui.page.locator(".tl-bubble[style*='display: none']").count()
    first_item = ui.page.locator(".tl-legend-item").first
    first_item.click()
    expect(first_item).to_have_class("tl-legend-item off")
    assert ui.page.locator(".tl-bubble[style*='display: none']").count() > hidden_before
    ui.step("Kontinent in der Legende ausgeblendet")
    first_item.click()

    # group highlight, log axis, same size
    ui.pick("timelapse-group", ["Europäische Union"])
    ui.idle(1500)
    assert ui.page.locator(".tl-bubble.outside").count() > 20, "countries outside the EU are faded"
    ui.step("EU hervorgehoben")
    assert "logarithmisch" in ui.page.locator(".tl-axis-title").first.text_content()
    ui.page.uncheck("#timelapse-log_x")
    ui.idle(1500)
    assert "logarithmisch" not in ui.page.locator(".tl-axis-title").first.text_content()
    ui.pick_value("timelapse-size", "")
    ui.idle(1500)
    assert ui.page.locator(".tl-size-note").count() == 0, "no size legend when all bubbles have the same size"
    ui.assert_drawn(ui.page.locator(".tl-chart"), "lineare x-Achse, gleich große Blasen")


def test_timelapse_breakdown_and_explorer(ui):
    ui.login("read-1")
    ui.go("timelapse")
    ui.idle(2000)
    ui.pick("timelapse-y", ["Warenexporte"])
    ui.idle(1500)
    expect(ui.page.locator("#timelapse-y_breakdown-label")).to_have_text("Untergliederung: Partnerland")
    ui.pick("timelapse-y_breakdown", ["China"])
    ui.idle(2500)
    expect(ui.page.locator("#timelapse-header")).to_contain_text("Warenexporte (China)")
    ui.assert_drawn(ui.page.locator(".tl-chart"), "senkrechte Achse: Warenexporte nach China")

    ui.page.fill(".tl-search", "Japan")
    ui.page.dispatch_event(".tl-search", "change")
    ui.idle()
    ui.click("timelapse-to_explorer")
    ui.idle(2000)
    assert ui.active_page() == "explorer"
    assert ui.page.evaluate(
        "() => $('#explorer-countries').val().map(v => $('#explorer-countries')[0].selectize.options[v].label)"
    ) == ["Japan"]
    ui.step("Im Explorer: Japan, Warenexporte nach China")


def box(ui, title):
    exact = re.compile(f"^{re.escape(title)}$")
    return ui.page.locator("#navigator-canvas .nav-box").filter(
        has=ui.page.locator(".nav-box-title", has_text=exact)
    ).first


def only_input(ui, table) -> str:
    """Id of the "Nur diese Einträge" input of a table (it gets a new id with every rendering)."""
    expect(ui.page.locator(f"select[id^='navigator-only_{table}_']")).to_have_count(1)
    return ui.page.locator(f"select[id^='navigator-only_{table}_']").get_attribute("id")


def count_line(ui, title) -> str:
    return box(ui, title).locator(".nav-line.count").text_content()


def view_box(ui) -> str:
    return ui.page.locator("#navigator-canvas svg").get_attribute("viewBox")


def test_navigator_overview_and_filters(ui, db):
    ui.login("read-1")
    ui.go("navigator")
    ui.idle(2500)
    assert ui.page.locator("#navigator-canvas .nav-box").count() == 13
    ui.assert_drawn(ui.page.locator("#navigator-canvas"), "Übersicht aller Tabellen")

    box(ui, "Kontinente").locator(".nav-box-head").click()
    ui.idle(1500)
    expect(box(ui, "Kontinente")).to_have_class("nav-box selected")
    ui.pick(only_input(ui, "kontinente"), ["Europa"])
    ui.idle(2000)
    expect(box(ui, "Kontinente")).to_have_class("nav-box filtered selected")
    europe = db.value(
        "SELECT COUNT(*) FROM view_laender_aktuell l JOIN view_kontinente_aktuell k ON k.kontinente_id = l.kontinente_id "
        "WHERE k.name_de = 'Europa'"
    )
    total = db.value("SELECT COUNT(*) FROM view_laender_aktuell")
    assert count_line(ui, "Länder") == f"{europe} von {total}", "the filter reaches the countries"
    expect(ui.page.locator("#navigator-side .nav-chip")).to_contain_text("Kontinente: Europa")
    ui.assert_drawn(ui.page.locator("#navigator-canvas"), "Filter Europa wirkt auf alle Tabellen")

    # years of the values
    ui.page.evaluate("() => $('#navigator-years').data('ionRangeSlider').update({from: 2020, to: 2024})")
    ui.idle(2000)
    values = db.value(
        "SELECT COUNT(*) FROM view_daten_aktuell d JOIN view_laender_aktuell l ON l.laender_id = d.laender_id "
        "JOIN view_kontinente_aktuell k ON k.kontinente_id = l.kontinente_id WHERE k.name_de = 'Europa' "
        "AND YEAR(d.datum) BETWEEN 2020 AND 2024"
    )
    assert count_line(ui, "Daten").replace(".", "").startswith(f"{values} von"), "values of Europe 2020–2024"
    ui.step("Jahre 2020–2024")

    # explorer and export take the selection
    ui.click("navigator-to_export")
    ui.idle(1500)
    assert ui.active_page() == "export"
    assert len(ui.selected("export-indicators")) > 0
    ui.go("navigator")
    ui.page.locator("#navigator-side .nav-chip button").click()
    ui.idle(1500)
    assert ui.page.locator("#navigator-side .nav-chip").count() == 0, "✕ removes the filter"
    assert count_line(ui, "Länder").endswith(f"{total} von {total}") or "Einträge" in count_line(ui, "Länder")
    ui.step("Filter entfernt")

    # moving and zooming the drawing, fitting it again
    before = view_box(ui)
    canvas = ui.page.locator("#navigator-canvas svg").bounding_box()
    ui.page.mouse.move(canvas["x"] + 50, canvas["y"] + canvas["height"] - 40)
    ui.page.mouse.down()
    ui.page.mouse.move(canvas["x"] + 250, canvas["y"] + canvas["height"] - 140, steps=8)
    ui.page.mouse.up()
    assert view_box(ui) != before, "dragging moves the view"
    ui.page.mouse.move(canvas["x"] + canvas["width"] / 2, canvas["y"] + canvas["height"] / 2)
    moved = view_box(ui)
    ui.page.mouse.wheel(0, -400)
    ui.page.wait_for_timeout(300)
    assert view_box(ui) != moved, "the mouse wheel zooms"
    ui.step("Verschoben und gezoomt")
    ui.page.locator("button", has_text="Ansicht einpassen").click()
    assert view_box(ui) != moved
    ui.step("Ansicht eingepasst")


def test_navigator_record_view(ui):
    ui.login("write-1")
    ui.go("navigator")
    ui.idle(2500)
    box(ui, "Länder").locator(".nav-box-head").click()
    ui.idle(1500)
    ui.grid_click("navigator-rows", 0, 1)
    ui.idle(2500)
    centre = ui.page.locator("#navigator-canvas .nav-box.centre")
    expect(centre).to_be_visible()
    first_country = ui.text("#navigator-side h5")
    expect(ui.page.locator("#navigator-side")).to_contain_text("Länder")
    ui.assert_drawn(ui.page.locator("#navigator-canvas"), f"Einzelansicht: {first_country}")
    expect(ui.page.locator("#navigator-history_box")).to_contain_text("Historie")

    # back to the overview stays there, and the same row opens the record again
    ui.click("navigator-back")
    ui.idle(1500)
    expect(centre).to_have_count(0)
    ui.step("Zurück zur Übersicht")
    ui.grid_click("navigator-rows", 0, 1)
    ui.idle(2500)
    expect(centre).to_be_visible()
    assert ui.text("#navigator-side h5") == first_country

    # walk to a linked record and back
    ui.page.locator("#navigator-canvas .nav-box:not(.centre) .nav-line.clickable").first.click()
    ui.idle(2500)
    expect(ui.page.locator("#navigator-side .nav-crumbs")).to_contain_text(first_country)
    ui.step("Weitergegangen, Brotkrumen")
    ui.page.locator("#navigator-side .nav-crumbs a").first.click()
    ui.idle(2000)
    assert ui.text("#navigator-side h5") == first_country
    ui.step("Über die Brotkrumen zurück")

    ui.click("navigator-to_profile")
    ui.idle(1500)
    assert ui.active_page() == "profile"
    expect(ui.page.locator("#profile-content h3")).to_have_text(first_country)
    ui.go("navigator")
    ui.click("navigator-open_table")
    ui.idle(2000)
    assert ui.active_page() == "tables"
    expect(ui.page.locator("#tables-header")).to_contain_text("Länder")
    ui.step("In Tabelle geöffnet")

    ui.go("navigator")
    ui.click("navigator-use_filter")
    ui.idle(2000)
    expect(ui.page.locator("#navigator-side .nav-chip")).to_contain_text(f"Länder: {first_country}")
    ui.step("Als Filter verwendet")
    ui.click("navigator-clear")
    assert ui.page.locator("#navigator-side .nav-chip").count() == 0, "„Alle Filter entfernen“"
