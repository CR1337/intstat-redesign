"""Reading WHO files (GHO OData JSON, data.who.int CSV) and fetching from the GHO OData API. No database, offline.

The excerpts are cut from real downloads (provider_samples/who): HWF_0001 (density of doctors) has the same values
in both formats; WHOSIS_000001 (life expectancy) shows the sex breakdown, whose codes differ between the formats;
HIV_0000000001 has values the GHO states only as bounds ('<500').
"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import providers  # noqa: E402
import providers.apis  # noqa: E402
from providers import api, eurostat, eurostat_api, oecd, oecd_api, who, who_api, worldbank, worldbank_api  # noqa: E402

pytestmark = pytest.mark.order(0)


def _gho(indicator, rows):
    return json.dumps({"@odata.context": f"https://ghoapi.azureedge.net/api/$metadata#{indicator}", "value": rows})


def _row(indicator, kind, spatial, year, value, numeric, sex=None, period=None, date="2026-01-23T13:29:16.4+01:00"):
    period = period or str(year)
    return {
        "Id": 1, "IndicatorCode": indicator, "SpatialDimType": kind, "SpatialDim": spatial, "ParentLocationCode": None,
        "TimeDimType": "YEAR", "ParentLocation": None, "Dim1Type": "SEX" if sex else None, "TimeDim": year, "Dim1": sex,
        "Dim2Type": None, "Dim2": None, "Dim3Type": None, "Dim3": None, "DataSourceDimType": None, "DataSourceDim": None,
        "Value": value, "NumericValue": numeric, "Low": None, "High": None, "Comments": None, "Date": date,
        "TimeDimensionValue": period, "TimeDimensionBegin": f"{period[:4]}-01-01T00:00:00+01:00",
        "TimeDimensionEnd": f"{period[-4:]}-12-31T00:00:00+01:00",
    }


# HWF_0001: the GHO's answer and data.who.int's CSV, same countries and years
HWF_JSON = _gho("HWF_0001", [
    _row("HWF_0001", "COUNTRY", "DEU", 2017, "42.26", 42.26),
    _row("HWF_0001", "COUNTRY", "DEU", 2018, "42.87", 42.87),
    _row("HWF_0001", "COUNTRY", "FRA", 2017, "32.17", 32.17),
    _row("HWF_0001", "COUNTRY", "FRA", 2018, "32.14", 32.14),
    _row("HWF_0001", "REGION", "EUR", 2024, "40", 40.0, period="2016-2024", date="2026-03-11T08:54:21.983+01:00"),
    _row("HWF_0001", "GLOBAL", "GLOBAL", 2024, "18.3", 18.3, period="2016-2024", date="2026-03-11T08:54:21.983+01:00"),
])
HWF_CSV = (
    "﻿IND_ID,IND_CODE,IND_UUID,IND_PER_CODE,DIM_TIME,DIM_TIME_TYPE,DIM_GEO_CODE_M49,DIM_GEO_CODE_TYPE,"
    "DIM_PUBLISH_STATE_CODE,IND_NAME,GEO_NAME_SHORT,RATE_PER_10000_N\n"
    "217795AHWF_0001,HWF_0001,217795A,HWF_0001,2017,YEAR,250,COUNTRY,PUBLISHED,Density of doctors,France,32.17\n"
    "217795AHWF_0001,HWF_0001,217795A,HWF_0001,2018,YEAR,250,COUNTRY,PUBLISHED,Density of doctors,France,32.14\n"
    "217795AHWF_0001,HWF_0001,217795A,HWF_0001,2018,YEAR,276,COUNTRY,PUBLISHED,Density of doctors,Germany,42.87\n"
    "217795AHWF_0001,HWF_0001,217795A,HWF_0001,2017,YEAR,276,COUNTRY,PUBLISHED,Density of doctors,Germany,42.26\n"
    "217795AHWF_0001,HWF_0001,217795A,HWF_0001,2022,YEAR,1,GLOBAL,PUBLISHED,Density of doctors,World,17.2\n"
    "217795AHWF_0001,HWF_0001,217795A,HWF_0001,2022,YEAR,956,WHOREGION,PUBLISHED,Density of doctors,Europe,37.6\n"
)
# WHOSIS_000001 for 2021: the GHO rounds to one decimal, data.who.int doesn't (and is an older release)
LIFE_JSON = _gho("WHOSIS_000001", [
    _row("WHOSIS_000001", "COUNTRY", "DEU", 2021, "80.6 [80.5-80.7]", 80.6, "SEX_BTSX"),
    _row("WHOSIS_000001", "COUNTRY", "DEU", 2021, "82.9 [82.9-83]", 82.9, "SEX_FMLE"),
    _row("WHOSIS_000001", "COUNTRY", "DEU", 2021, "78.3 [78.2-78.3]", 78.3, "SEX_MLE"),
    _row("WHOSIS_000001", "REGION", "EUR", 2021, "76.4 [76.1-76.7]", 76.4, "SEX_BTSX"),
    _row("WHOSIS_000001", "WORLDBANKINCOMEGROUP", "WB_HI", 2021, "78.3 [78.2-78.5]", 78.3, "SEX_BTSX"),
])
LIFE_CSV = (
    "IND_ID,IND_CODE,IND_UUID,IND_PER_CODE,DIM_TIME,DIM_TIME_TYPE,DIM_GEO_CODE_M49,DIM_GEO_CODE_TYPE,"
    "DIM_PUBLISH_STATE_CODE,IND_NAME,GEO_NAME_SHORT,DIM_SEX,AMOUNT_N,AMOUNT_NL,AMOUNT_NU\n"
    "90E2E48WHOSIS_000001,WHOSIS_000001,90E2E48,WHOSIS_000001,2021,YEAR,276,COUNTRY,PUBLISHED,Life expectancy (at birth),"
    "Germany,FEMALE,82.85918032,82.85917696,82.92056694\n"
    "90E2E48WHOSIS_000001,WHOSIS_000001,90E2E48,WHOSIS_000001,2021,YEAR,276,COUNTRY,PUBLISHED,Life expectancy (at birth),"
    "Germany,MALE,78.14950267,78.09050005,78.20850529\n"
    "90E2E48WHOSIS_000001,WHOSIS_000001,90E2E48,WHOSIS_000001,2021,YEAR,276,COUNTRY,PUBLISHED,Life expectancy (at birth),"
    "Germany,TOTAL,80.49140555,80.48998607,80.55839127\n"
    "90E2E48WHOSIS_000001,WHOSIS_000001,90E2E48,WHOSIS_000001,2021,YEAR,956,WHOREGION,PUBLISHED,Life expectancy (at birth),"
    "Europe,TOTAL,76.28728907,76.16793598,76.51919585\n"
    "90E2E48WHOSIS_000001,WHOSIS_000001,90E2E48,WHOSIS_000001,2021,YEAR,910,WORLDBANKINCOMEGROUP,PUBLISHED,"
    "Life expectancy (at birth),High-income economies,TOTAL,79.65119873,79.61368198,79.75914465\n"
    "90E2E48WHOSIS_000001,WHOSIS_000001,90E2E48,WHOSIS_000001,2021,YEAR,630,\"ORGANIZED, UNINCORPORATED TERRITORY\","
    "PUBLISHED,Life expectancy (at birth),Puerto Rico,FEMALE,83.51311535,83.12322747,84.04282446\n"
)
HIV_JSON = _gho("HIV_0000000001", [
    _row("HIV_0000000001", "COUNTRY", "DEU", 2023, "94 000 [82 000 - 100 000]", 94000.0),
    _row("HIV_0000000001", "COUNTRY", "ISL", 2023, "<500 [<500 - <500]", 500.0),
    _row("HIV_0000000001", "COUNTRY", "MDV", 2023, "<100 [<100 - <200]", 100.0),
])


@pytest.fixture(autouse=True)
def registered(monkeypatch):
    """The WHO isn't registered in the shared lists yet."""
    monkeypatch.setitem(providers.PROVIDERS, "who", who)
    monkeypatch.setitem(providers.apis.API_PROVIDERS, "who", who_api)


def _values(dataset, **choices):
    df = dataset.observations
    for dimension, code in choices.items():
        df = df[df[dimension] == code]
    return {(r["country"], r["period"]): (round(r["value"], 2), r["flag"]) for r in df.to_dict("records")}


def test_both_formats_give_the_same_values_and_codes():
    from_api = providers.read(HWF_JSON.encode("utf-8"), "HWF_0001.json")
    from_site = providers.read(HWF_CSV.encode("utf-8"), "217795A_ALL_LATEST.csv")
    assert (from_api.provider, from_api.file_format, from_api.code) == ("who", "GHO OData JSON", "WHO:HWF_0001")
    assert (from_site.file_format, from_site.code, from_site.title) == ("data.who.int CSV", "WHO:HWF_0001", "Density of doctors")
    assert from_api.updated == "2026-03-11", "the newest change of a row"
    countries = {"DEU", "FRA"}
    same = {k: v for k, v in _values(from_api).items() if k[0] in countries}
    assert same == {k: v for k, v in _values(from_site).items() if k[0] in countries} == {
        ("DEU", "2017"): (42.26, ""), ("DEU", "2018"): (42.87, ""), ("FRA", "2017"): (32.17, ""), ("FRA", "2018"): (32.14, ""),
    }
    # M49 numbers become the GHO's codes: countries ISO alpha-3, aggregates the GHO's
    assert set(from_site.codes["country"]) == set(from_api.codes["country"]) == {"DEU", "FRA", "EUR", "GLOBAL"}
    assert from_site.codes["country"]["DEU"] == "Germany" and from_site.codes["country"]["GLOBAL"] == "World"
    assert from_api.dimensions == from_site.dimensions == {"country": "Country, territory or area"}
    assert from_api.geo == from_site.geo == "country"
    # the GHO gives regional values for a span of years
    assert _values(from_api)[("EUR", "2016-2024")] == (40.0, "")


def test_sex_breakdown_has_the_same_codes_in_both_formats():
    from_api = providers.read(LIFE_JSON.encode("utf-8"), "WHOSIS_000001.json")
    from_site = providers.read(LIFE_CSV.encode("utf-8"), "90E2E48_ALL_LATEST.csv")
    assert list(from_api.dimensions) == list(from_site.dimensions) == ["country", "sex"]
    assert set(from_site.codes["sex"]) == set(from_api.codes["sex"]) == {"SEX_BTSX", "SEX_FMLE", "SEX_MLE"}
    assert from_site.codes["sex"]["SEX_BTSX"] == from_api.codes["sex"]["SEX_BTSX"] == "Both sexes"
    assert from_api.default_code("sex") == from_site.default_code("sex") == "SEX_BTSX"
    assert _values(from_api, sex="SEX_BTSX")[("DEU", "2021")] == (80.6, "")
    assert _values(from_site, sex="SEX_BTSX")[("DEU", "2021")] == (80.49, ""), "unrounded, another release"
    assert set(from_site.codes["country"]) == {"DEU", "EUR", "WB_HI", "PRI"}


def test_country_codes_and_aggregates():
    assert [who.country_code(c) for c in ("DEU", "deu", "276", "630", "275", "XKX")] == ["DEU", "DEU", "DEU", "PRI", "PSE", "XKX"]
    # WHO regions, World Bank income groups, the world, former states and their M49 numbers
    for aggregate in ("EUR", "SEAR", "WB_HI", "GLOBAL", "ME1", "SDN736", "1", "956", "910", ""):
        assert who.country_code(aggregate) is None, aggregate
    dataset = providers.read(LIFE_JSON.encode("utf-8"), "x.json")
    assert providers.countries_in(dataset) == [("DEU", "DEU"), ("EUR", None), ("WB_HI", None)]


def test_bounds_become_flags():
    dataset = providers.read(HIV_JSON.encode("utf-8"), "HIV_0000000001.json")
    assert _values(dataset) == {("DEU", "2023"): (94000.0, ""), ("ISL", "2023"): (500.0, "<"), ("MDV", "2023"): (100.0, "<")}
    long = providers.to_long(dataset, {})
    assert providers.flags_in(long) == ["<"]
    assert who.DEFAULT_FOOTNOTES["<"] == "u" and set(who.DEFAULT_FOOTNOTES.values()) <= {"v", "s", "b", "r", "p", "u"}
    assert all(len(texts) == 2 and all(texts) for texts in who.FLAGS.values()), "German and English"
    # without NumericValue the text is read: the number before the interval
    row = _row("HIV_0000000001", "COUNTRY", "DEU", 2024, "<1 000 [<500 - 1 200]", None)
    assert _values(providers.read(_gho("HIV_0000000001", [row]).encode("utf-8"), "x.json")) == {("DEU", "2024"): (1000.0, "<")}


def test_to_long_chooses_a_series():
    dataset = providers.read(LIFE_JSON.encode("utf-8"), "WHOSIS_000001.json")
    long = providers.to_long(dataset, {"sex": "SEX_BTSX"})
    assert list(long["match_key"]) == ["DEU", None, None]
    assert list(long["problem"]) == ["", "aggregate", "aggregate"]
    assert (long["year_raw"].iloc[0], long["value_raw"].iloc[0], long["country_raw"].iloc[0]) == ("2021", "80.6", "DEU")
    site = providers.read(HWF_CSV.encode("utf-8"), "x.csv")
    rows = providers.to_long(site, {}, factor=10)
    germany = rows[(rows["match_key"] == "DEU") & (rows["year_raw"] == "2017")].iloc[0]
    assert (germany["value_raw"], germany["country_raw"]) == ("422.6", "DEU – Germany")
    assert set(rows.loc[rows["problem"] == "aggregate", "country_raw"]) == {"GLOBAL – World", "EUR – Europe"}


def test_detection_keeps_providers_apart():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from test_providers import JSON_STAT, OECD_CSV, SDMX_CSV_1, SDMX_CSV_2_BOTH, TSV, WB_BULK, WB_DATABANK, WB_JSON

    others = [TSV, SDMX_CSV_1, SDMX_CSV_2_BOTH, json.dumps(JSON_STAT), OECD_CSV, WB_BULK, WB_DATABANK, json.dumps(WB_JSON),
              "Land;Jahr;Wert\nDeutschland;2021;80,6\n"]
    for content in others:
        assert not who.detect(content.encode("utf-8"), "x.csv"), content[:40]
    for content in (HWF_JSON, HWF_CSV, LIFE_CSV, HIV_JSON):
        assert who.detect(content.encode("utf-8"), "x"), content[:40]
        for module in (eurostat, oecd, worldbank):
            assert not module.detect(content.encode("utf-8"), "x"), (module.NAME, content[:40])
    # the API's lists are no data
    indicator_list = '{"@odata.context":"https://ghoapi.azureedge.net/api/$metadata#Indicator","value":[{"IndicatorCode":"WHOSIS_000001","IndicatorName":"Life expectancy at birth (years)","Language":"EN"}]}'
    assert not who.detect(indicator_list.encode("utf-8"), "x.json")
    assert providers.read(HIV_JSON.encode("utf-8"), "x.json").provider == "who"


def test_references_and_owners():
    dataset = providers.read(LIFE_JSON.encode("utf-8"), "x.json")
    reference = providers.reference(dataset, {"sex": "SEX_BTSX"})
    assert reference == "WHO:WHOSIS_000001?sex=SEX_BTSX"
    assert providers.parse_reference(reference) == ("who:whosis_000001", {"sex": "SEX_BTSX"})
    references = {3: reference, 4: "WHO:WHOSIS_000001?sex=SEX_MLE", 5: "WHO:HWF_0001"}
    site = providers.read(LIFE_CSV.encode("utf-8"), "x.csv")
    assert providers.indicator_for(site, references, {"sex": "SEX_BTSX"}) == 3, "a reference fits either format"
    assert providers.indicator_for(dataset, references, {"sex": "SEX_MLE"}) == 4
    assert who_api.owns("who:whosis_000001") and who_api.owns("WHO:GHED_GGHE-DGGE_SHA2011")
    for other in ("nama_10_gdp", "sp.pop.totl", "oecd.els.sae,dsd_pop@df_pop", "whosis_000001"):
        assert not who_api.owns(other), other
    for module in (eurostat_api, oecd_api, worldbank_api):
        assert not module.owns("who:whosis_000001"), module.NAME


def test_unreadable_answers():
    with pytest.raises(providers.base.ProviderMessage, match="not valid"):
        who.read(b'{"error": {"code": "", "message": "The query specified in the URI is not valid."}}', "x.json")
    with pytest.raises(ValueError):
        who.read(b"IND_ID,IND_CODE,DIM_GEO_CODE_M49\nx,y,276\n", "x.csv")


# the API, against a local stand-in (tests/fake_who.py)

@pytest.fixture
def fake(monkeypatch):
    from fake_who import FakeWho, life_expectancy, people_with_hiv

    server = FakeWho({"WHOSIS_000001": life_expectancy(), "HIV_0000000001": people_with_hiv()}).start()
    monkeypatch.setenv("INTSTAT_WHO_API", server.url + "/api")
    monkeypatch.setenv("INTSTAT_WHO_TOPICS_API", server.url + "/news")
    api._catalogues.clear()
    who_api._structures.clear()
    who_api._dimension_titles.clear()
    yield server
    server.stop()
    api._catalogues.clear()
    who_api._structures.clear()
    who_api._dimension_titles.clear()


def test_api_catalogue_topics_and_search(fake, monkeypatch):
    monkeypatch.setattr(who_api, "TOPICS_PAGE", 1)  # pages of one entry: all pages are joined
    table = who_api.catalogue("de")
    assert list(table["code"]) == ["WHO:HIV_0000000001", "WHO:WHOSIS_000001"]
    rows = table.set_index("code")
    assert rows.loc["WHO:WHOSIS_000001", "title"] == "Life expectancy at birth (years)", "English only"
    assert rows.loc["WHO:WHOSIS_000001", "topics"] == [
        ("Global Health Estimates: Life expectancy and leading causes of death and disability", "Life expectancy and life tables"),
        ("World Health Statistics", ""),
    ], "a topic named like its theme is the theme itself"
    assert (rows.loc["WHO:HIV_0000000001", "category"], rows.loc["WHO:HIV_0000000001", "subcategory"]) == (
        "HIV", "Data on the size of the HIV epidemic")
    assert list(api.topic_tree(table)) == [
        "Global Health Estimates: Life expectancy and leading causes of death and disability", "HIV", "World Health Statistics"]
    assert list(api.search(table, "life EXPECTANCY")["code"]) == ["WHO:WHOSIS_000001"]
    assert list(api.search(table, "whosis_000001")["code"]) == ["WHO:WHOSIS_000001"]
    assert sum(r.startswith("/news/indicatorgroups") for r in fake.requests) == 3, "three groups, one per page"
    who_api.catalogue("de")
    assert sum(r == "/api/Indicator" for r in fake.requests) == 1, "kept for a day"


def test_api_catalogue_without_the_website(fake, monkeypatch):
    monkeypatch.setenv("INTSTAT_WHO_TOPICS_API", "http://127.0.0.1:9/news")
    table = who_api.catalogue("de")
    assert len(table) == 2 and table["topics"].map(len).sum() == 0, "topics are an extra"


def test_api_structure_and_estimate(fake):
    struct = who_api.structure("who:whosis_000001", "de")  # as a source identifier has it
    assert (struct.code, struct.title, struct.geo) == ("WHO:WHOSIS_000001", "Life expectancy at birth (years)", "country")
    assert struct.dimensions == {"country": "Country, territory or area", "sex": "Sex"}
    assert struct.codes["sex"]["SEX_BTSX"] == "Both sexes" and struct.codes["country"]["DEU"] == "Germany"
    assert struct.default_codes("sex") == ["SEX_BTSX"] and struct.default_codes("country") == []
    assert (struct.values, struct.first, struct.last) == (15, 2020, 2021)
    assert who_api.estimate(struct, {}, "", "", None) == 15
    # the share of the codes chosen: 1 of 4 sexes, 2 of 4 countries, 1 of 2 years (the codes are all of their type,
    # used or not, so it's a rough figure)
    assert who_api.estimate(struct, {"sex": ["SEX_BTSX"], "country": ["DEU", "FRA"]}, "", "", 2021) == 1
    assert who_api.structure("WHO:HIV_0000000001", "de").dimensions == {"country": "Country, territory or area"}
    with pytest.raises(api.ApiError, match="unknown"):
        who_api.structure("WHO:NOPE_1", "de")
    with pytest.raises(api.ApiError):
        who_api.structure("WHO:x' or 1 eq 1", "de")


def test_api_fetch_gives_the_same_dataset_as_a_file(fake):
    who_api.structure("WHO:WHOSIS_000001", "de")
    fetched = who_api.fetch("WHO:WHOSIS_000001", {"sex": ["SEX_BTSX"], "country": ["DEU", "FRA"]}, 2021, "de")
    request = fake.requests[-1]
    assert request.startswith("/api/WHOSIS_000001?$filter=") and "TimeDim%20ge%202021" in request
    assert (fetched.provider, fetched.code, fetched.title, fetched.language) == (
        "who", "WHO:WHOSIS_000001", "Life expectancy at birth (years)", "en")
    assert fetched.origin.startswith(fake.url) and fetched.filters == {"sex": ["SEX_BTSX"], "country": ["DEU", "FRA"]}
    assert _values(fetched) == {("DEU", "2021"): (80.6, ""), ("FRA", "2021"): (82.1, "")}
    assert fetched.codes["country"] == {"DEU": "Germany", "FRA": "France"}, "labels from the structure"
    assert providers.reference(fetched, {"sex": "SEX_BTSX"}) == "WHO:WHOSIS_000001?sex=SEX_BTSX"

    # the same answer saved as a file: the same observations
    import requests
    content = requests.get(fetched.origin, timeout=10).content
    from_file = providers.read(content, "WHOSIS_000001.json")
    assert from_file.provider == "who" and from_file.observations.equals(fetched.observations)
    assert from_file.code == fetched.code and set(from_file.codes) == set(fetched.codes)

    # flags come along
    hiv = who_api.fetch("WHO:HIV_0000000001", {}, None, "de")
    assert _values(hiv)[("ISL", "2023")] == (500.0, "<")


def test_api_errors(fake, monkeypatch):
    with pytest.raises(api.NoData):
        who_api.fetch("WHO:WHOSIS_000001", {"country": ["DEU"]}, 2030, "de")
    with pytest.raises(api.ApiError, match="unknown"):
        who_api.fetch("WHO:NOPE_1", {}, None, "de")
    # an error answer of the API (a query it doesn't understand) keeps its message
    with pytest.raises(api.ApiError, match="property named 'Bogus'"):
        who_api._json(f"{who_api.base_url()}/WHOSIS_000001?$filter=Bogus%20eq%201")
    with pytest.raises(api.ApiError):
        who_api.fetch("bad code!", {}, None, "de")

    answer = fake.answer
    monkeypatch.setattr(fake, "answer", lambda path: (200, "application/json", b'{"data": "new format"}')
                        if path.startswith("/api/WHOSIS") else answer(path))
    with pytest.raises(api.FormatChanged):
        who_api.fetch("WHO:WHOSIS_000001", {}, None, "de")
    monkeypatch.setattr(fake, "answer", lambda path: (200, "application/json", b'{"value": [{"Spatial": "DEU"}]}')
                        if path.startswith("/api/WHOSIS") else answer(path))
    with pytest.raises(api.FormatChanged):
        who_api.fetch("WHO:WHOSIS_000001", {}, None, "de")
    monkeypatch.setattr(fake, "answer", lambda path: (200, "text/html", b"<html>maintenance</html>")
                        if path.startswith("/api/Indicator") else answer(path))
    with pytest.raises(api.FormatChanged):
        who_api.catalogue("de")
    monkeypatch.setattr(fake, "answer", lambda path: (200, "application/json", b'{"value": []}')
                        if path.startswith("/api/Indicator") else answer(path))
    with pytest.raises(api.FormatChanged, match="empty catalogue"):
        who_api.catalogue("de")


def test_api_unreachable(monkeypatch):
    monkeypatch.setenv("INTSTAT_WHO_API", "http://127.0.0.1:9/api")
    monkeypatch.setenv("INTSTAT_WHO_TOPICS_API", "http://127.0.0.1:9/news")
    api._catalogues.clear()
    with pytest.raises(api.ApiError):
        who_api.catalogue("de")
    api._catalogues.clear()
