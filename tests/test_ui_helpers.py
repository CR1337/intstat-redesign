"""Tests for UI helpers that need no database."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui"))

from formatting import number, parse_number, percent  # noqa: E402
from messages import friendly  # noqa: E402
from state import decode_view, encode_view  # noqa: E402

pytestmark = pytest.mark.order(0)


@pytest.mark.parametrize(
    "value, decimals, lang, expected",
    [
        (1234.5, 1, "de", "1.234,5"),
        (1234.5, 1, "en", "1,234.5"),
        (1234567, 0, "de", "1.234.567"),
        (0.125, 2, "en", "0.12"),
        (None, 1, "de", ""),
        (float("nan"), 1, "de", ""),
    ],
)
def test_number(value, decimals, lang, expected):
    assert number(value, decimals, lang) == expected


def test_percent():
    assert percent(12.34, "de") == "+12,3 %"
    assert percent(-5, "en", 0) == "-5 %"
    assert percent(3, "en", 0, signed=False) == "3 %"


@pytest.mark.parametrize(
    "text, lang, expected",
    [
        ("1.234,5", "de", 1234.5),
        ("1,234.5", "en", 1234.5),
        ("1234,5", "en", 1234.5),    # decimal comma also works in English
        ("1234.5", "de", 1234.5),    # decimal point also works in German
        ("1.234", "de", 1234.0),     # ambiguous: follows the language
        ("1.234", "en", 1.234),
        ("1.234.567", "en", 1234567.0),
        (" 12 345 ", "de", 12345.0),
        ("", "de", None),
        (7, "de", 7.0),
    ],
)
def test_parse_number(text, lang, expected):
    assert parse_number(text, lang) == expected


def test_parse_number_rejects_text():
    with pytest.raises(ValueError):
        parse_number("abc", "de")


def test_friendly_duplicate():
    message = "Einfuegen (INSERT) von Duplikaten ( laender_id  indikatoren_id  datum ) in daten ist nicht erlaubt!"
    assert friendly(message, "de") == "In „Daten“ gibt es bereits einen Eintrag mit denselben Angaben (Land, Indikator, Datum)."
    assert "Deutschland · BIP · 2023" in friendly(message, "en", "Deutschland · BIP · 2023")


def test_friendly_other_messages():
    assert "existiert nicht mehr" in friendly("Eintrag existiert nicht (mehr) in laender!", "de")
    assert friendly("Einfuegen (INSERT) ist nur von der entsprechenden PROCEDURE aus erlaubt!", "en") == (
        "Changes are only possible through the interface."
    )
    assert friendly("something unexpected", "de") == "Fehler: something unexpected"


# import parsing

import pandas as pd  # noqa: E402

import importing  # noqa: E402

WORLD_BANK_CSV = (
    '"Data Source","World Development Indicators",\n'
    "\n"
    '"Last Updated Date","2026-07-01",\n'
    "\n"
    '"Country Name","Country Code","Indicator Name","Indicator Code","2021","2022","2023",\n'
    '"Germany","DEU","Life expectancy","SP.DYN.LE00.IN","80.9","80.7","81.2",\n'
    '"Frankreich","FRA","Life expectancy","SP.DYN.LE00.IN","82.3","..","82.9",\n'
    '"Atlantis","ATL","Life expectancy","SP.DYN.LE00.IN","70","71","72",\n'
).encode()

LONG_CSV = "Land;Jahr;Wert\nDeutschland;2022;1.234,5\nÖsterreich;2022;98,7\n".encode()

COUNTRIES = pd.DataFrame(
    [
        {"laender_id": 1, "iso2": "DE", "iso3": "DEU", "name_de": "Deutschland", "name_en": "Germany"},
        {"laender_id": 2, "iso2": "FR", "iso3": "FRA", "name_de": "Frankreich", "name_en": "France"},
        {"laender_id": 3, "iso2": "AT", "iso3": "AUT", "name_de": "Österreich", "name_en": "Austria"},
    ]
)


def test_import_wide_world_bank_layout():
    frame = importing.read_file(WORLD_BANK_CSV, "API_SP.DYN.LE00.IN.csv")
    assert importing.detect_layout(frame) == "wide"
    assert importing.year_columns(frame) == ["2021", "2022", "2023"]
    columns = importing.guess_columns(frame, "wide")
    long = importing.to_long(frame, "wide", columns["country"])
    assert len(long) == 9
    assert importing.decimal_language(long["value_raw"]) == "en"
    assert importing.parse_value("..", "en") == (None, True)
    assert importing.parse_value("80.9", "en") == (80.9, False)


def test_import_long_layout_with_decimal_comma():
    frame = importing.read_file(LONG_CSV, "werte.csv")
    assert importing.detect_layout(frame) == "long"
    columns = importing.guess_columns(frame, "long")
    assert columns == {"country": "Land", "year": "Jahr", "value": "Wert"}
    long = importing.to_long(frame, "long", **columns)
    language = importing.decimal_language(long["value_raw"])
    assert language == "de"
    assert [importing.parse_value(v, language)[0] for v in long["value_raw"]] == [1234.5, 98.7]
    assert importing.parse_year("2022") == 2022


def test_country_matching():
    lookup = importing.country_lookup(COUNTRIES)
    assert importing.match_country("Germany", lookup) == 1
    assert importing.match_country("deu", lookup) == 1
    assert importing.match_country("Oesterreich", lookup) == 3
    assert importing.match_country("Türkei", importing.country_lookup(pd.DataFrame([{"laender_id": 9, "name_de": "Türkei"}]))) == 9
    assert importing.match_country("Österreich", lookup) == 3
    assert importing.match_country("Atlantis", lookup) is None
    assert importing.match_country("Atlantis", lookup, manual={"Atlantis": 2}) == 2


def test_view_link_round_trip():
    config = {"indicator": "3", "countries": ["1", "7"], "period": ["2010-01-01", "2024-12-31"], "mode": "index"}
    text = encode_view(config)
    assert "=" not in text and "+" not in text and "/" not in text
    assert decode_view(text) == config
    assert decode_view("kaputt!") is None
    assert decode_view(encode_view([1, 2])) is None


def _snapshot():
    """Two continents, three countries, two indicators and a few values with sources."""
    import pandas as pd
    from erd import Snapshot

    return Snapshot({
        "kontinente": pd.DataFrame({"kontinente_id": [1, 2]}),
        "laender": pd.DataFrame({"laender_id": [10, 11, 12], "kontinente_id": [1, 1, 2]}),
        "indikatoren": pd.DataFrame({"indikatoren_id": [20, 21]}),
        "daten": pd.DataFrame({
            "daten_id": [100, 101, 102, 103],
            "laender_id": [10, 11, 12, 10],
            "indikatoren_id": [20, 20, 20, 21],
        }),
        "quellen": pd.DataFrame({"quellen_id": [30, 31, 32]}),
        "quellen_zo": pd.DataFrame({"quellen_zo_id": [1, 2], "daten_id": [100, 102], "quellen_id": [30, 31]}),
        "downloadquellen_zo": pd.DataFrame({"downloadquellen_zo_id": [1], "daten_id": [103], "quellen_id": [32]}),
    })


def test_navigator_layers():
    from erd import layout

    y = {table: position[1] for table, position in layout().items()}
    assert y["daten"] > y["laender"] > y["kontinente"]
    assert y["daten"] > y["indikatoren"]
    # m:n partners sit below their main table
    assert y["quellen"] > y["daten"]
    assert "nutzer" not in y


def test_navigator_filter_spreads_along_relations():
    from erd import propagate

    matching = propagate(_snapshot(), {"kontinente": {1}})
    assert matching["laender"] == {10, 11}
    assert matching["daten"] == {100, 101, 103}
    # sources and download sources both count
    assert matching["quellen"] == {30, 32}
    assert matching["indikatoren"] == {20, 21}


def test_navigator_filters_combine():
    from erd import propagate

    matching = propagate(_snapshot(), {"laender": {10}, "indikatoren": {20}})
    assert matching["daten"] == {100}
    assert matching["quellen"] == {30}
    assert matching["laender"] == {10}


def test_navigator_neighbourhood():
    from erd import neighbourhood

    groups = {(g.direction, g.table, g.edge.name): g.ids for g in neighbourhood(_snapshot(), "daten", 100)}
    assert groups[("parent", "laender", "laender")] == [10]
    assert groups[("parent", "indikatoren", "indikatoren")] == [20]
    assert groups[("mn", "quellen", "quellen")] == [30]
    assert groups[("mn", "quellen", "downloadquellen")] == []


def test_navigator_filters_on_distant_tables_join():
    from erd import propagate

    # source 31 only delivers value 102, of a country on continent 2
    assert propagate(_snapshot(), {"kontinente": {1}, "quellen": {31}})["daten"] == set()
    matching = propagate(_snapshot(), {"kontinente": {1}, "quellen": {30}})
    assert matching["daten"] == {100}
    assert matching["laender"] == {10}
    assert matching["indikatoren"] == {20}


def test_timelapse_chart_data():
    import pandas as pd
    from bubbles import chart_data

    values = pd.DataFrame({
        "laender_id": [1, 1, 1, 2],
        "indikatoren_id": [10, 11, 10, 10],
        "jahr": [2000, 2000, 2002, 2001],
        "wert": [5.0, 70.0, 7.0, 3.0],
    })
    countries = pd.DataFrame({
        "laender_id": [1, 2, 3], "iso3": ["AAA", "BBB", "CCC"], "name_de": ["A", "B", "C"], "name_en": ["A", "B", "C"],
        "kontinente_id": [1, 2, 1], "kontinent_de": ["Europa", "Asien", "Europa"], "kontinent_en": ["Europe", "Asia", "Europe"],
    })
    indicators = pd.DataFrame({
        "name_de": ["X", "Y"], "name_en": ["X", "Y"], "einheit_de": ["€", "Jahre"], "einheit_en": ["€", "years"],
        "dezimalstellen": [0, 1],
    }, index=[10, 11])
    per_axis = {"x": values[values["indikatoren_id"] == 10], "y": values[values["indikatoren_id"] == 11]}
    data = chart_data(per_axis, countries, indicators, {"x": 10, "y": 11, "size": None}, "de", {"y": "Y (Frankreich)"})
    assert data["years"] == [2000, 2001, 2002]
    # a country needs both axes; years without a value stay empty
    assert [b["name"] for b in data["bubbles"]] == ["A"]
    assert data["bubbles"][0]["x"] == [5.0, None, 7.0]
    assert data["bubbles"][0]["y"] == [70.0, None, None]
    assert [c["name"] for c in data["continents"]] == ["Asien", "Europa"]
    assert data["axes"]["y"]["unit"] == "Jahre"
    assert data["axes"]["y"]["name"] == "Y (Frankreich)" and data["axes"]["x"]["name"] == "X"


def test_values_without_rows_are_numeric():
    """An indicator without values must not break rounding or plotting (Explorer, Export)."""
    import pandas as pd
    import queries

    class NoRows:
        def fetch_df(self, sql, params=None):
            columns = ["daten_id", "laender_id", "indikatoren_id", "datum", "jahr", "wert", "berechnet", "gueltig_seit", "ersteller_nutzer_id"]
            return pd.DataFrame([], columns=columns)

    for df in (queries.values(NoRows(), indicator_ids=[1]), queries.values(NoRows(), country_ids=[])):
        assert df.empty
        df["wert"].round(1)
        assert pd.api.types.is_numeric_dtype(df["jahr"])


def test_values_breakdown_filter():
    """By default only values without a breakdown value, so pages with one value per country don't mix partners."""
    import pandas as pd
    import queries

    class Recorder:
        def fetch_df(self, sql, params=None):
            self.sql, self.params = sql, params
            columns = ["daten_id", "laender_id", "indikatoren_id", "datum", "jahr", "wert", "berechnet", "gueltig_seit", "ersteller_nutzer_id", "ugl_werte_id"]
            return pd.DataFrame([], columns=columns)

    db = Recorder()
    queries.values(db, indicator_ids=[1])
    assert "ugl_werte_id IS NULL" in db.sql
    queries.values(db, indicator_ids=[1], breakdown=queries.ANY_BREAKDOWN)
    assert "ugl_werte_id" not in db.sql.split("WHERE", 1)[1]
    queries.values(db, indicator_ids=[1], breakdown=7)
    assert "ugl_werte_id = %s" in db.sql and db.params[0] == 7


def test_import_partner_column():
    """A trade file: reporting country, partner country (as ISO code or name), year, value."""
    import pandas as pd
    import importing

    frame = pd.DataFrame({
        "Land": ["Deutschland", "Deutschland", "Frankreich"],
        "Partnerland": ["FRA", "Vereinigte Staaten", "Germany"],
        "Jahr": ["2023", "2023", "2023"],
        "Wert": ["1,5", "2,5", "3"],
    })
    guess = importing.guess_columns(frame, "long")
    assert guess["country"] == "Land"
    assert importing.guess_breakdown_column(frame, exclude=[guess["country"]]) == "Partnerland"
    long = importing.to_long(frame, "long", "Land", "Jahr", "Wert", breakdown="Partnerland")
    assert list(long["breakdown_raw"]) == ["FRA", "Vereinigte Staaten", "Germany"]

    countries = pd.DataFrame({
        "laender_id": [1, 2, 3], "iso2": ["DE", "FR", "US"], "iso3": ["DEU", "FRA", "USA"],
        "name_de": ["Deutschland", "Frankreich", "Vereinigte Staaten"], "name_en": ["Germany", "France", "United States"],
    })
    partners = pd.DataFrame({"ugl_werte_id": [11, 12, 13], "name": ["Deutschland", "Frankreich", "Vereinigte Staaten"], "laender_id": [1, 2, 3]})
    lookup = importing.breakdown_lookup(partners, countries)
    assert [lookup.get(importing.normalise(v)) for v in long["breakdown_raw"]] == [12, 13, 11]


def test_jumps_per_breakdown_value():
    """Exports to France and to the USA are separate series: going from one to the other is no jump."""
    import pandas as pd
    from quality import jumps

    df = pd.DataFrame({
        "daten_id": [1, 2, 3, 4], "laender_id": [1, 1, 1, 1], "indikatoren_id": [5, 5, 5, 5],
        "ugl_werte_id": [12, 13, 12, 13], "jahr": [2022, 2022, 2023, 2023], "wert": [100.0, 1000.0, 105.0, 2000.0],
    })
    found = jumps(df, 25, 10, rates=[])
    assert list(found["daten_id"]) == [4]


def test_help_texts_complete_and_used():
    """Every "?" button names an explanation that exists, and every explanation has both languages."""
    import glob
    import re

    from help import render_body
    from i18n import HELP

    ui_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui")
    used = set()
    for path in glob.glob(os.path.join(ui_dir, "**", "*.py"), recursive=True):
        text = open(path, encoding="utf-8").read()
        for call in re.finditer(r"\b(help_button|labelled)\(", text):
            # the call up to its closing bracket; its last string literal is the key
            depth, end = 1, call.end()
            while depth:
                depth += {"(": 1, ")": -1}.get(text[end], 0)
                end += 1
            literals = re.findall(r'"([a-z_]+)"', text[call.end():end])
            if literals and not text[call.start() - 4:call.start()].startswith("def "):
                used.add(literals[-1])
    assert used, "no help buttons found"
    assert used <= set(HELP), f"unknown help keys: {used - set(HELP)}"
    assert set(HELP) - used == set(), f"explanations without a button: {set(HELP) - used}"
    for key, (title, body) in HELP.items():
        assert all(title) and all(len(b) > 80 for b in body), key
        for text in body:
            assert render_body(text), key


def test_help_markup():
    import re

    from help import render_body

    html = "".join(str(tag) for tag in render_body("Ein **fetter** Satz.\n\n- erster *Punkt*\n- zweiter"))
    html = re.sub(r"\s*\n\s*", "", html)
    assert "<p>Ein <strong>fetter</strong> Satz.</p>" in html
    assert "<li>erster <em>Punkt</em></li>" in html and "<li>zweiter</li>" in html
