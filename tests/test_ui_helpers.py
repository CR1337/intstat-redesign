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
