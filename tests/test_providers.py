"""Reading data provider files (Eurostat, OECD, World Bank) and fetching from their APIs. No database.

The samples are cut from real downloads of the dataset tps00001 (population on 1 January) and nama_10_gdp (GDP),
each with the same observations, so every format must give the same values.
"""
import gzip
import json
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui"))

import providers  # noqa: E402
from providers import api, eurostat, eurostat_api, oecd_api, worldbank_api  # noqa: E402

pytestmark = pytest.mark.order(0)

# Greece 2018 (estimated), 2019, 2026 (estimated, provisional); Andorra 2019 has no value in TSV; the EU aggregate
EXPECTED = {("EL", "2018"): (10741165.0, "e"), ("EL", "2019"): (10724599.0, ""), ("EL", "2026"): (10366586.0, "ep"),
            ("EU27_2020", "2019"): (446446444.0, "b")}

TSV = (
    "freq,indic_de,geo\\TIME_PERIOD\t2018 \t2019 \t2026 \n"
    "A,JAN,AD\t74794 e\t: \t89058 \n"
    "A,JAN,EL\t10741165 e\t10724599 \t10366586 ep\n"
    "A,JAN,EU27_2020\t: \t446446444 b\t: \n"
)
SDMX_CSV_1 = (
    "DATAFLOW,LAST UPDATE,freq,indic_de,geo,TIME_PERIOD,OBS_VALUE,OBS_FLAG,CONF_STATUS\n"
    "ESTAT:TPS00001(1.0),27/10/26 23:00:00,A,JAN,AD,2018,74794,e,\n"
    "ESTAT:TPS00001(1.0),27/10/26 23:00:00,A,JAN,AD,2026,89058,,\n"
    "ESTAT:TPS00001(1.0),27/10/26 23:00:00,A,JAN,EL,2018,10741165,e,\n"
    "ESTAT:TPS00001(1.0),27/10/26 23:00:00,A,JAN,EL,2019,10724599,,\n"
    "ESTAT:TPS00001(1.0),27/10/26 23:00:00,A,JAN,EL,2026,10366586,ep,\n"
    "ESTAT:TPS00001(1.0),27/10/26 23:00:00,A,JAN,EU27_2020,2019,446446444,b,\n"
)
SDMX_CSV_2_BOTH = (
    "STRUCTURE,STRUCTURE_ID,freq: Time frequency,indic_de: Demographic indicator,geo: Geopolitical entity (reporting),"
    "TIME_PERIOD: Time,OBS_VALUE: Observation value,OBS_FLAG: Observation status (Flag) V2 structure,"
    "CONF_STATUS: Confidentiality status (flag)\n"
    "dataflow,ESTAT:TPS00001(1.0),A: Annual,JAN: Population on 1 January - total,AD: Andorra,2018,74794,e: estimated,\n"
    "dataflow,ESTAT:TPS00001(1.0),A: Annual,JAN: Population on 1 January - total,EL: Greece,2018,10741165,e: estimated,\n"
    "dataflow,ESTAT:TPS00001(1.0),A: Annual,JAN: Population on 1 January - total,EL: Greece,2019,10724599,,\n"
    'dataflow,ESTAT:TPS00001(1.0),A: Annual,JAN: Population on 1 January - total,EL: Greece,2026,10366586,"ep: estimated, provisional",\n'
    "dataflow,ESTAT:TPS00001(1.0),A: Annual,JAN: Population on 1 January - total,"
    "EU27_2020: European Union - 27 countries (from 2020),2019,446446444,b: break in time series,\n"
)
SDMX_CSV_2_NAME = (
    "STRUCTURE,STRUCTURE_ID,STRUCTURE_NAME,freq,Time frequency,indic_de,Demographic indicator,geo,"
    "Geopolitical entity (reporting),TIME_PERIOD,Time,OBS_VALUE,Observation value,OBS_FLAG,"
    "Observation status (Flag) V2 structure,CONF_STATUS,Confidentiality status (flag)\n"
    "dataflow,ESTAT:TPS00001(1.0),Population on 1 January,A,Annual,JAN,Population on 1 January - total,EL,Greece,2018,,10741165,,e,estimated,,\n"
    "dataflow,ESTAT:TPS00001(1.0),Population on 1 January,A,Annual,JAN,Population on 1 January - total,EL,Greece,2019,,10724599,,,,,\n"
    'dataflow,ESTAT:TPS00001(1.0),Population on 1 January,A,Annual,JAN,Population on 1 January - total,EL,Greece,2026,,10366586,,ep,"estimated, provisional",,\n'
    "dataflow,ESTAT:TPS00001(1.0),Population on 1 January,A,Annual,JAN,Population on 1 January - total,"
    "EU27_2020,European Union - 27 countries (from 2020),2019,,446446444,,b,break in time series,,\n"
)
JSON_STAT = {
    "version": "2.0", "class": "dataset", "label": "Population on 1 January", "source": "ESTAT",
    "updated": "2026-11-26T11:00:00+0100",
    "id": ["freq", "indic_de", "geo", "time"], "size": [1, 1, 2, 3],
    "dimension": {
        "freq": {"label": "Time frequency", "category": {"index": {"A": 0}, "label": {"A": "Annual"}}},
        "indic_de": {"label": "Demographic indicator", "category": {"index": {"JAN": 0}, "label": {"JAN": "Population on 1 January - total"}}},
        "geo": {"label": "Geopolitical entity (reporting)",
                "category": {"index": {"EU27_2020": 0, "EL": 1}, "label": {"EU27_2020": "European Union - 27 countries (from 2020)", "EL": "Greece"}}},
        "time": {"label": "Time", "category": {"index": {"2018": 0, "2019": 1, "2026": 2}, "label": {"2018": "2018", "2019": "2019", "2026": "2026"}}},
    },
    "value": {"1": 446446444, "3": 10741165, "4": 10724599, "5": 10366586},
    "status": {"1": "b", "3": "e", "5": "ep"},
    "extension": {"id": "TPS00001"},
}


def _observations(dataset):
    df = dataset.observations
    return {(r["geo"], r["period"]): (r["value"], r["flag"]) for r in df.to_dict("records")}


@pytest.mark.parametrize(
    "content, filename, file_format, title",
    [
        (TSV.encode(), "estat_tps00001.tsv", "TSV", ""),
        (gzip.compress(TSV.encode()), "estat_tps00001.tsv.gz", "TSV", ""),
        (SDMX_CSV_1.encode(), "tps00001.csv", "SDMX-CSV 1.0", ""),
        (SDMX_CSV_2_BOTH.encode(), "tps00001.csv", "SDMX-CSV 2.0", ""),
        (SDMX_CSV_2_NAME.encode(), "tps00001.csv", "SDMX-CSV 2.0", "Population on 1 January"),
        (json.dumps(JSON_STAT).encode(), "tps00001.json", "JSON-stat 2.0", "Population on 1 January"),
    ],
    ids=["tsv", "tsv-gz", "sdmx-csv-1", "sdmx-csv-2-both", "sdmx-csv-2-name", "json-stat"],
)
def test_eurostat_formats_give_the_same_values(content, filename, file_format, title):
    dataset = providers.read(content, filename)
    assert dataset is not None and dataset.provider == "eurostat"
    assert dataset.file_format == file_format
    assert dataset.code == "tps00001"
    assert dataset.title == title
    assert dataset.geo == "geo"
    assert dataset.choice_dimensions() == ["freq", "indic_de"]
    observed = _observations(dataset)
    for key, expected in EXPECTED.items():
        assert observed[key] == expected
    # empty cells are dropped, not kept as missing values
    assert ("AD", "2019") not in observed


def test_labels_are_kept():
    dataset = providers.read(SDMX_CSV_2_BOTH.encode(), "x.csv")
    assert dataset.codes["geo"]["EL"] == "Greece"
    assert dataset.dimensions["geo"] == "Geopolitical entity (reporting)"
    # codes only: the code is its own label
    assert providers.read(TSV.encode(), "x.tsv").codes["geo"]["EL"] == "EL"


def test_ordinary_files_are_not_provider_files():
    assert providers.read(b"Land;2019;2020\nDeutschland;1;2\n", "werte.csv") is None
    assert providers.read(b"country,year,value\nDEU,2019,1\n", "werte.csv") is None
    assert providers.read(b'{"a": 1}', "x.json") is None


def test_country_codes():
    assert eurostat.country_code("EL") == "GR"
    assert eurostat.country_code("UK") == "GB"
    assert eurostat.country_code("DE") == "DE"
    assert eurostat.country_code("CN_X_HK") == "CN"
    for aggregate in ("EU27_2020", "EA20", "EA", "EU", "DE1", "DE_TOT"):
        assert eurostat.country_code(aggregate) is None


def test_to_long_chooses_a_series_and_converts():
    dataset = providers.read(SDMX_CSV_1.encode(), "x.csv")
    long = providers.to_long(dataset, {"freq": "A", "indic_de": "JAN"}, factor=1e-6)
    greece = long[long["match_key"] == "GR"].set_index("year_raw")
    assert greece.loc["2018", "value_raw"] == "10.741165"
    assert greece.loc["2026", "flag"] == "ep"
    assert greece.loc["2018", "country_raw"] == "EL"
    assert set(long.loc[long["country_raw"] == "EU27_2020", "problem"]) == {"aggregate"}
    assert set(long.loc[long["country_raw"] != "EU27_2020", "problem"]) == {""}
    assert providers.flags_in(long) == ["b", "e", "p"]
    assert list(long.columns[:5]) == ["row", "country_raw", "match_key", "breakdown_raw", "year_raw"]


def test_to_long_breakdown_and_periods():
    text = (
        "freq,partner,geo\\TIME_PERIOD\t2020 \t2020-Q1 \n"
        "A,EL,DE\t5 \t: \n"
        "Q,EL,DE\t: \t1 \n"
        "A,UK,DE\t7 p\t: \n"
        "A,EU27_2020,DE\t9 \t: \n"
    )
    dataset = providers.read(text.encode(), "x.tsv")
    assert dataset.breakdown_candidates() == ["partner"]
    assert "not_annual" in dataset.notes
    long = providers.to_long(dataset, {"freq": "A"}, breakdown="partner")
    assert sorted(long["breakdown_raw"]) == ["EU27_2020", "GB", "GR"]
    # an aggregate partner is skipped like an aggregate reporter
    assert list(long.loc[long["breakdown_raw"] == "EU27_2020", "problem"]) == ["aggregate"]
    quarterly = providers.to_long(dataset, {"freq": "Q"}, breakdown="partner")
    assert list(quarterly["problem"]) == ["not_annual"]


def test_default_codes():
    text = "freq,unit,sex,geo\\TIME_PERIOD\t2020 \nA,PC,F,DE\t1 \nA,NR,T,DE\t2 \nA,NR,M,DE\t3 \nQ,NR,T,DE\t4 \n"
    dataset = providers.read(text.encode(), "x.tsv")
    assert dataset.default_code("freq") == "A"
    assert dataset.default_code("sex") == "T"
    # no rule: the code with the most values
    assert dataset.default_code("unit") == "NR"


def test_references():
    dataset = providers.read(
        b"freq,unit,na_item,geo\\TIME_PERIOD\t2020 \nA,CP_MEUR,B1GQ,DE\t1 \nA,CLV05_MEUR,B1GQ,DE\t2 \nA,CP_MEUR,B1G,DE\t3 \n",
        "estat_nama_10_gdp.tsv",
    )
    assert dataset.code == "nama_10_gdp"
    assert providers.reference(dataset, {"freq": "A", "unit": "CP_MEUR", "na_item": "B1GQ"}) == "nama_10_gdp?na_item=B1GQ&unit=CP_MEUR"
    assert providers.parse_reference(" NAMA_10_GDP?unit=CP_MEUR&na_item=B1GQ ") == ("nama_10_gdp", {"unit": "CP_MEUR", "na_item": "B1GQ"})
    references = {1: "nama_10_gdp", 2: "nama_10_gdp?unit=CP_MEUR&na_item=B1GQ", 3: "nama_10_gdp?unit=XX", 4: "tps00001", 5: None}
    assert providers.matching_indicators(dataset, references) == [(2, {"unit": "CP_MEUR", "na_item": "B1GQ"}), (1, {})]


def test_indicator_follows_the_chosen_series():
    dataset = providers.read(
        b"freq,unit,na_item,geo\\TIME_PERIOD\t2020 \nA,CP_MEUR,B1GQ,DE\t1 \nA,CLV05_MEUR,B1GQ,DE\t2 \nA,CP_MEUR,B1G,DE\t3 \n",
        "estat_nama_10_gdp.tsv",
    )
    references = {1: "nama_10_gdp?unit=CP_MEUR&na_item=B1GQ", 2: "nama_10_gdp?unit=CLV05_MEUR&na_item=B1GQ", 3: "SP.POP.TOTL"}
    chosen = {"freq": "A", "unit": "CP_MEUR", "na_item": "B1GQ"}
    assert providers.indicator_for(dataset, references, chosen) == 1
    assert providers.indicator_for(dataset, references, {**chosen, "unit": "CLV05_MEUR"}) == 2
    assert providers.indicator_for(dataset, references, {**chosen, "na_item": "B1G"}) is None
    # a dataset named without codes stands for any series of it
    assert providers.indicator_for(dataset, {4: "NAMA_10_GDP"}, {**chosen, "na_item": "B1G"}) == 4
    # all codes named per dataset: fetched together, every indicator's series arrives in one request
    assert providers.referenced_datasets({**references, 4: None, 5: "nama_10_gdp?unit=CP_MEUR"}) == {
        "nama_10_gdp": {"unit": ["CP_MEUR", "CLV05_MEUR"], "na_item": ["B1GQ"]},
        "sp.pop.totl": {},
    }


def test_suggest_factor():
    assert providers.suggest_factor([10_000_000, 80_000_000, 5_000_000], [10.1, 79.5, 5.0]) == pytest.approx(1e-6)
    assert providers.suggest_factor([1.0, 2.0, 3.0], [1.1, 2.0, 2.9]) is None
    assert providers.suggest_factor([1.0, 2.0], [1000.0, 2000.0]) is None  # too few pairs
    assert math.isclose(providers.suggest_factor([1.0, 2.0, 3.0], [1000.0, 2100.0, 2900.0]), 1000.0)


# the Eurostat API, against a local stand-in (tests/fake_eurostat.py), so no internet is needed

@pytest.fixture
def fake_api(monkeypatch):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from fake_eurostat import FakeEurostat, huge, population

    fake = FakeEurostat({"demo_pjan": population(2025), "big_set": huge()}).start()
    monkeypatch.setenv("INTSTAT_EUROSTAT_API", fake.url)
    api._catalogues.clear()
    yield fake
    fake.stop()
    api._catalogues.clear()


def test_api_catalogue_and_search(fake_api):
    table = eurostat_api.catalogue("de")
    assert set(table["code"]) == {"demo_pjan", "big_set"}, "folders are left out"
    rows = table.set_index("code")
    assert (rows.loc["demo_pjan", "category"], rows.loc["demo_pjan", "subcategory"]) == ("Bevölkerung und soziale Bedingungen", "Demografie")
    assert api.topic_tree(table) == {"Bevölkerung und soziale Bedingungen": {"Demografie": 1},
                                     "Wirtschaft und Finanzen": {"Volkswirtschaftliche Gesamtrechnungen": 1}}
    assert list(table[api.in_topic(table, "Wirtschaft und Finanzen")]["code"]) == ["big_set"]
    assert len(api.search(table, "", limit=None)) == 2, "without words and limit: the whole catalogue"
    assert table.set_index("code").loc["demo_pjan", "title"] == "Bevölkerung am 1. Januar nach Geschlecht"
    assert list(eurostat_api.search(table, "bevölkerung JANUAR")["code"]) == ["demo_pjan"]
    assert list(eurostat_api.search(table, "big_set")["code"]) == ["big_set"]
    assert eurostat_api.search(table, "").empty
    # kept for a day: a second call doesn't ask again
    eurostat_api.catalogue("de")
    assert sum("catalogue" in r for r in fake_api.requests) == 1


def test_api_structure(fake_api):
    struct = eurostat_api.structure("demo_pjan", "de")
    assert struct.title == "Bevölkerung am 1. Januar nach Geschlecht"
    assert list(struct.dimensions) == ["freq", "unit", "sex", "geo"]
    assert struct.dimensions["sex"] == "Geschlecht"
    assert struct.codes["geo"]["EL"] == "Griechenland"
    assert struct.geo == "geo"
    assert struct.default_codes("sex") == ["T"] and struct.default_codes("unit") == [] and struct.default_codes("freq") == []
    assert eurostat_api.structure("demo_pjan", "en").codes["sex"]["F"] == "Females"
    with pytest.raises(eurostat_api.ApiError, match="not available"):
        eurostat_api.structure("nosuchset", "de")


def test_api_fetch_gives_the_same_dataset_as_a_file(fake_api):
    choices = {"unit": ["NR"], "sex": ["T"]}
    fetched = eurostat_api.fetch("demo_pjan", choices, 2020, "de")
    assert "unit=NR" in fake_api.requests[-1] and "sinceTimePeriod=2020" in fake_api.requests[-1]
    assert fetched.file_format == "JSON-stat 2.0" and fetched.code == "demo_pjan"
    assert fetched.origin.startswith(fake_api.url) and fetched.filters == {"unit": ["NR"], "sex": ["T"]}
    assert set(fetched.codes["unit"]) == {"NR"}, "filtered by Eurostat"
    long = providers.to_long(fetched, {"freq": "A", "unit": "NR", "sex": "T"}, factor=1e-6)
    greece = long[long["match_key"] == "GR"].iloc[0]
    assert (greece["value_raw"], greece["flag"], greece["year_raw"]) == ("10.3", "p", "2025")
    # the filters belong to the indicator's source code, although only one code came back
    assert providers.reference(fetched, {"freq": "A", "unit": "NR", "sex": "T"}) == "demo_pjan?sex=T&unit=NR"

    # the same data as a downloaded JSON-stat file: the same intermediate form
    import requests
    content = requests.get(fetched.origin, timeout=10).content
    from_file = providers.read(content, "demo_pjan.json")
    assert from_file.observations.equals(fetched.observations)
    assert from_file.codes == fetched.codes and from_file.dimensions == fetched.dimensions


def test_api_estimate_and_errors(fake_api):
    struct = eurostat_api.structure("demo_pjan", "de")
    assert eurostat_api.estimate(struct, {}, "2020", "2025", None) == 1 * 2 * 2 * 4 * 6
    assert eurostat_api.estimate(struct, {"unit": ["NR"]}, "2020", "2025", 2024) == 1 * 1 * 2 * 4 * 2
    assert eurostat_api.estimate(struct, {}, "", "2025", None) is None
    with pytest.raises(eurostat_api.TooLarge):
        eurostat_api.fetch("big_set", {}, None, "de")
    with pytest.raises(eurostat_api.ApiError):
        eurostat_api.fetch("nosuchset", {}, None, "de")


def test_api_unreachable(monkeypatch):
    monkeypatch.setenv("INTSTAT_EUROSTAT_API", "http://127.0.0.1:9")
    api._catalogues.clear()
    with pytest.raises(eurostat_api.ApiError):
        eurostat_api.catalogue("de")


# a new indicator for a series (the import page's wizard)

def test_new_indicator_suggestions_and_checks():
    import pandas as pd
    import new_indicator
    from new_indicator import NEW, Draft

    dataset = providers.read(
        b"freq,unit,na_item,geo\\TIME_PERIOD\t2020 \t2021 \nA,CP_MEUR,B1GQ,DE\t3400000.5 \t3600000.25 \n"
        b"A,CP_MEUR,B1G,DE\t3 \t4 \nA,PC_GDP,B1GQ,DE\t100 \t100 \n",
        "estat_nama_10_gdp.tsv",
    )
    codes = {"freq": "A", "unit": "CP_MEUR", "na_item": "B1GQ"}
    german = new_indicator.Labels("BIP", {"unit": "Maßeinheit", "na_item": "Merkmal"},
                                  {"unit": {"CP_MEUR": "Millionen Euro"}, "na_item": {"B1GQ": "Bruttoinlandsprodukt"}})
    english = new_indicator.Labels("GDP", {"unit": "Unit", "na_item": "Item"},
                                   {"unit": {"CP_MEUR": "Million euro"}, "na_item": {"B1GQ": "Gross domestic product"}})
    units = pd.DataFrame({"einheiten_id": [7], "symbol_de": ["Mio. €"], "symbol_en": ["Million euro"]})
    draft = new_indicator.suggest(dataset, codes, {"de": german, "en": english}, [3400000.5, 3600000.25], units, pd.DataFrame())
    # the item tells this series apart, the unit goes into the unit, the frequency nowhere
    assert (draft.name_de, draft.name_en) == ("BIP (Bruttoinlandsprodukt)", "GDP (Gross domestic product)")
    assert draft.beschreibung_de == "BIP. Maßeinheit: Millionen Euro; Merkmal: Bruttoinlandsprodukt. Quelle: Eurostat, Datensatz nama_10_gdp."
    assert draft.unit == "7", "existing unit with the same English symbol"
    assert draft.decimals == "2" and draft.factor == "1" and draft.breakdown == ""
    assert draft.reference == "nama_10_gdp?na_item=B1GQ&unit=CP_MEUR"
    # without the other language its fields stay empty, to be filled in
    only_german = new_indicator.suggest(dataset, codes, {"de": german}, [], pd.DataFrame(columns=units.columns), pd.DataFrame())
    assert only_german.name_en == "" and only_german.unit == NEW and only_german.unit_de == "Millionen Euro"

    indicators = pd.DataFrame({"name_de": ["Bevölkerung"], "name_en": ["Population"]})
    themes = pd.DataFrame({"name_de": ["Wirtschaft"], "name_en": ["Economy"]})
    check = lambda step, d: new_indicator.problems(step, d, indicators, themes, units)  # noqa: E731
    assert check("names", Draft(name_de=" bevölkerung ", name_en="")) == [("name_de", "wizard_taken"), ("name_en", "wizard_required")]
    assert check("names", Draft(name_de="BIP", name_en="GDP")) == []
    assert check("placement", Draft()) == [("theme", "wizard_required")]
    assert check("placement", Draft(theme=NEW, theme_de="WIRTSCHAFT", theme_en="Trade", theme_colour="blue")) == [
        ("theme_de", "wizard_taken"), ("theme_colour", "wizard_bad_colour")]
    assert check("placement", Draft(theme=NEW, theme_de="Handel", theme_en="Trade", theme_colour="#3366cc")) == []
    assert check("unit", Draft(unit=NEW, unit_de="Mio. €", unit_en="x", decimals="1,5", factor="a")) == [
        ("unit_de", "wizard_taken"), ("decimals", "wizard_bad_decimals"), ("factor", "wizard_bad_number")]
    assert check("unit", Draft(unit="7", decimals="2", factor="1")) == []
    assert check("reference", Draft(reference="x" * 129)) == [("reference", "wizard_too_long")]


def test_new_indicator_breakdown_and_decimals():
    import pandas as pd
    import new_indicator

    dataset = providers.read(
        b"freq,partner,geo\\TIME_PERIOD\t2020 \nA,FR,DE\t1 \nA,US,DE\t2 \n", "estat_ext_lt_maineu.tsv",
    )
    breakdowns = pd.DataFrame({"ugl_id": [17], "name": ["Partnerland"]})
    labels = new_indicator.labels_of(dataset)
    draft = new_indicator.suggest(dataset, {"freq": "A", "partner": "FR"}, {"de": labels}, [1, 2], pd.DataFrame(), breakdowns)
    assert (draft.breakdown, draft.breakdown_dimension) == ("17", "partner")
    assert draft.reference == "ext_lt_maineu", "the breakdown dimension is not part of the identifier"
    draft.breakdown = ""
    assert new_indicator.reference(dataset, {"freq": "A", "partner": "FR"}, draft) == "ext_lt_maineu?partner=FR"
    assert new_indicator.suggest_decimals([1.0, 2.5, 3.25]) == 2
    assert new_indicator.suggest_decimals([1 / 3]) == new_indicator.MAX_DECIMALS
    assert new_indicator.suggest_decimals([float("nan"), 4.0]) == 0


# the OECD: SDMX-CSV 2.0 from the Data Explorer and the API, cut from a real download of DF_POP_HIST

OECD_CSV = (
    "STRUCTURE,STRUCTURE_ID,STRUCTURE_NAME,ACTION,REF_AREA,Reference area,MEASURE,Measure,UNIT_MEASURE,Unit of measure,"
    "SEX,Sex,TIME_PERIOD,Time period,OBS_VALUE,Observation value,OBS_STATUS,Observation status,UNIT_MULT,Unit multiplier\r\n"
    "DATAFLOW,OECD.ELS.SAE:DSD_POPULATION@DF_POP_HIST(1.0),Historical population data,I,FRA,France,POP,Population,PS,Persons,"
    "_T,Total,2025,,68966992,,E,Estimated value,0,Units\r\n"
    "DATAFLOW,OECD.ELS.SAE:DSD_POPULATION@DF_POP_HIST(1.0),Historical population data,I,DEU,Germany,POP,Population,PS,Persons,"
    "_T,Total,2025,,83522129,,A,Normal value,0,Units\r\n"
    "DATAFLOW,OECD.ELS.SAE:DSD_POPULATION@DF_POP_HIST(1.0),Historical population data,I,DEU,Germany,POP,Population,PS,Persons,"
    "F,Female,2025,,42500000,,A,Normal value,0,Units\r\n"
    "DATAFLOW,OECD.ELS.SAE:DSD_POPULATION@DF_POP_HIST(1.0),Historical population data,I,OECD,OECD,POP,Population,PS,Persons,"
    "_T,Total,2025,,1390000000,,A,Normal value,0,Units\r\n"
)


def test_oecd_file():
    dataset = providers.read(OECD_CSV.encode("utf-8"), "OECD.ELS.SAE,DSD_POPULATION@DF_POP_HIST,1.0+all.csv")
    assert dataset.provider == "oecd", "an OECD agency, not Eurostat"
    assert dataset.code == "OECD.ELS.SAE,DSD_POPULATION@DF_POP_HIST" and dataset.title == "Historical population data"
    assert dataset.geo == "ref_area" and dataset.codes["ref_area"]["DEU"] == "Germany"
    assert dataset.dimensions["sex"] == "Sex" and dataset.choice_dimensions() == ["measure", "unit_measure", "sex"]
    long = providers.to_long(dataset, {"measure": "POP", "unit_measure": "PS", "sex": "_T"})
    rows = long.set_index("country_raw")
    assert rows.loc["FRA – France", "flag"] == "E" and rows.loc["DEU – Germany", "flag"] == "", "A (normal) is no flag"
    assert rows.loc["FRA – France", "match_key"] == "FRA" and rows.loc["OECD", "problem"] == "aggregate"
    assert providers.oecd.DEFAULT_FOOTNOTES["E"] == "s"
    # an ESTAT file in the same format still belongs to Eurostat
    estat = OECD_CSV.replace("OECD.ELS.SAE:DSD_POPULATION@DF_POP_HIST", "ESTAT:DEMO_PJAN")
    assert providers.read(estat.encode("utf-8"), "x.csv").provider == "eurostat"


# the World Bank: bulk CSV (also zipped), DataBank export, API JSON

WB_BULK = (
    '﻿"Data Source","World Development Indicators",\n\n"Last Updated Date","2026-11-11",\n\n'
    '"Country Name","Country Code","Indicator Name","Indicator Code","2023","2024","2025",\n'
    '"Germany","DEU","Population, total","SP.POP.TOTL","83287273","83516593","",\n'
    '"France","FRA","Population, total","SP.POP.TOTL","68287487","68516699","68700000",\n'
    '"World","WLD","Population, total","SP.POP.TOTL","8064976955","8142056445","",\n'
)
WB_DATABANK = (
    '"Country Name","Country Code","Series Name","Series Code","2023 [YR2023]","2024 [YR2024]"\n'
    '"Germany","DEU","Population, total","SP.POP.TOTL","83287273","83516593"\n'
    '"Germany","DEU","GDP (current US$)","NY.GDP.MKTP.CD","4525703903627",".."\n'
    '"France","FRA","Population, total","SP.POP.TOTL","68287487",".."\n'
    '\n\n"Data from database: World Development Indicators",,,,,\n"Last Updated: 11/11/2026",,,,,\n'
)
WB_JSON = [
    {"page": 1, "pages": 1, "per_page": 50, "total": 3, "sourceid": "2", "lastupdated": "2026-11-11"},
    [{"indicator": {"id": "SP.POP.TOTL", "value": "Population, total"}, "country": {"id": "DE", "value": "Germany"},
      "countryiso3code": "DEU", "date": "2024", "value": 83516593, "unit": "", "obs_status": "", "decimal": 0},
     {"indicator": {"id": "SP.POP.TOTL", "value": "Population, total"}, "country": {"id": "DE", "value": "Germany"},
      "countryiso3code": "DEU", "date": "2023", "value": 83287273, "unit": "", "obs_status": "", "decimal": 0},
     {"indicator": {"id": "SP.POP.TOTL", "value": "Population, total"}, "country": {"id": "1W", "value": "World"},
      "countryiso3code": "WLD", "date": "2024", "value": 8142056445, "unit": "", "obs_status": "", "decimal": 0}],
]


def test_worldbank_formats_give_the_same_values():
    import io
    import zipfile

    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("Metadata_Indicator_API_SP.POP.TOTL_DS2_en_csv_v2_1.csv", '"INDICATOR_CODE","INDICATOR_NAME"\n')
        z.writestr("API_SP.POP.TOTL_DS2_en_csv_v2_1.csv", WB_BULK.encode("utf-8"))
        z.writestr("Metadata_Country_API_SP.POP.TOTL_DS2_en_csv_v2_1.csv", '"Country Code","Region"\n"DEU","Europe"\n')
    read = {
        "csv": providers.read(WB_BULK.encode("utf-8"), "API_SP.POP.TOTL.csv"),
        "zip": providers.read(archive.getvalue(), "API_SP.POP.TOTL_DS2_en_csv_v2_1.zip"),
        "json": providers.read(json.dumps(WB_JSON).encode("utf-8"), "SP.POP.TOTL.json"),
    }
    for name, dataset in read.items():
        assert dataset.provider == "worldbank", name
        assert (dataset.code, dataset.title, dataset.geo) == ("SP.POP.TOTL", "Population, total", "country"), name
        values = {(c, p): v for c, p, v in zip(dataset.observations["country"], dataset.observations["period"], dataset.observations["value"])}
        assert values[("DEU", "2024")] == 83516593 and values[("WLD", "2024")] == 8142056445, name
        assert ("DEU", "2025") not in values, "empty cells are no observations"
    assert read["csv"].updated == "2026-11-11" and read["json"].updated == "2026-11-11"
    long = providers.to_long(read["zip"], {"indicator": "SP.POP.TOTL"})
    assert set(long.loc[long["problem"] == "aggregate", "match_key"].fillna("")) == {""}
    assert set(long.loc[long["problem"] == "", "match_key"]) == {"DEU", "FRA"}, "World (WLD) is an aggregate"


def test_worldbank_databank_export():
    dataset = providers.read(WB_DATABANK.encode("utf-8"), "Data_Extract_From_World_Development_Indicators.csv")
    assert dataset.provider == "worldbank" and dataset.file_format == "DataBank CSV"
    assert dataset.code == "" and set(dataset.codes["indicator"]) == {"SP.POP.TOTL", "NY.GDP.MKTP.CD"}
    assert dataset.choice_dimensions() == ["indicator"], "several series: the indicator is chosen like a dimension"
    gdp = providers.to_long(dataset, {"indicator": "NY.GDP.MKTP.CD"})
    assert list(gdp["year_raw"]) == ["2023"] and list(gdp["match_key"]) == ["DEU"], "'..' is no value"



# DataBank's ZIP holds '<uuid>_Data.csv' and '<uuid>_Series - Metadata.csv'; the latter repeats the data and adds a
# table describing the series after the footer (structure as in a real download, texts shortened)
WB_DATABANK_METADATA = (
    "Country Name,Country Code,Series Name,Series Code,2022 [YR2022],2023 [YR2023]\n"
    'Germany,DEU,"Population, total",SP.POP.TOTL,83177813,83287273\n'
    'Brazil,BRA,"Population, total",SP.POP.TOTL,210306415,211140729\n'
    ",,,,,\n,,,,,\n,,,,,\nData from database: World Development Indicators,,,,,\nLast Updated: 11/11/2026,,,,,\n"
    "Code,License Type,Indicator Name,Long definition,Source,Topic,Dataset,Unit of measure,Periodicity,"
    "Reference period,Aggregation method,Statistical concept and methodology,Development relevance,"
    "Limitations and exceptions,Other notes,License URL\n"
    'SP.POP.TOTL,CC BY-4.0,"Population, total","Total population is based on the de facto definition.",'
    '"World Population Prospects,\nNational Statistical Offices",Health: Population: Structure,,,Annual,,Sum,,,,,'
    "https://datacatalog.worldbank.org/public-licenses#cc-by\n"
)


def test_worldbank_databank_zip_and_metadata_file():
    import io
    import zipfile

    data_file = WB_DATABANK_METADATA.split(",,,,,\n")[0] + ",,,,,\n,,,,,\nData from database: World Development Indicators,,,,,\n"
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("07e800d6_Data.csv", data_file)
        z.writestr("07e800d6_Series - Metadata.csv", WB_DATABANK_METADATA)
    assert providers.unpack(archive.getvalue()).decode() == data_file, "the data file, not the larger metadata file"
    for name, content in {"zip": archive.getvalue(), "metadata": WB_DATABANK_METADATA.encode()}.items():
        dataset = providers.read(content, "P_Data_Extract_From_World_Development_Indicators.zip")
        assert dataset.file_format == "DataBank CSV", name
        assert len(dataset.observations) == 4 and set(dataset.observations["country"]) == {"DEU", "BRA"}, name


def test_countries_and_breakdown_values_of_a_dataset():
    """What the import lists for assigning, whatever series is chosen: reporting countries with their code (None for
    aggregates) and partners as ISO codes (aggregates left out)."""
    dataset = providers.read(WB_BULK.encode("utf-8"), "API_SP.POP.TOTL.csv")
    assert providers.countries_in(dataset) == [("DEU – Germany", "DEU"), ("FRA – France", "FRA"), ("WLD – World", None)]
    eurostat_rows = (
        "freq,partner,geo\\TIME_PERIOD\t2023 \n"
        "A,FR,DE\t5 \nA,EU27_2020,DE\t9 \nA,EL,DE\t3 \n"
    )
    trade = providers.read(eurostat_rows.encode("utf-8"), "ext.tsv")
    assert providers.breakdown_values_in(trade, "partner") == ["FR", "GR"], "EL is Greece, the EU no partner"

def test_unreadable_file_messages():
    import io

    import pandas as pd
    from messages import unreadable_file
    from providers.base import ProviderMessage

    with pytest.raises(ValueError) as parser_error:
        pd.read_csv(io.StringIO("a,b\n1,2\n1,2,3,4\n"))
    assert unreadable_file(parser_error.value, "de") == (
        "Die Datei kann nicht gelesen werden: Zeile 3 hat 4 Felder, die Kopfzeile aber 2. Vermutlich stehen mehrere "
        "Tabellen in der Datei, etwa Metadaten. Bitte die Datendatei wählen."
    )
    with pytest.raises(ValueError) as json_error:
        json.loads("{nope")
    assert unreadable_file(json_error.value, "en") == "The file cannot be read: its layout matches none of the readable formats."
    assert "character encoding" in unreadable_file(UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid"), "en")
    assert unreadable_file(ProviderMessage("Dataset not found"), "en") == "The file cannot be read: Dataset not found"

# the OECD and World Bank APIs, against local stand-ins (tests/fake_providers.py)

@pytest.fixture
def fake_others(monkeypatch):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from fake_providers import FakeOecd, FakeWorldBank, oecd_population, worldbank_forest, worldbank_population

    oecd = FakeOecd({"OECD.ELS.SAE,DSD_POP@DF_POP": oecd_population()}).start()
    wb = FakeWorldBank({"SP.POP.TOTL": worldbank_population(), "AG.LND.FRST.ZS": worldbank_forest()}).start()
    monkeypatch.setenv("INTSTAT_OECD_API", oecd.url)
    monkeypatch.setenv("INTSTAT_WORLDBANK_API", wb.url)
    api._catalogues.clear()
    oecd_api._structures.clear()
    yield oecd, wb
    oecd.stop()
    wb.stop()
    api._catalogues.clear()
    oecd_api._structures.clear()


def test_oecd_api(fake_others):
    oecd, _ = fake_others
    table = oecd_api.catalogue("de")
    assert list(table["code"]) == ["OECD.ELS.SAE,DSD_POP@DF_POP"]
    assert table["title"].iloc[0] == "Historical population data", "no German: English"
    assert table["topics"].iloc[0] == [("Society", "Demography")], "from the category scheme OECDCS1"
    assert list(api.search(table, "historical POPULATION")["code"]) == ["OECD.ELS.SAE,DSD_POP@DF_POP"]
    assert oecd_api.catalogue("fr")["title"].iloc[0] == "Données historiques sur la population"

    struct = oecd_api.structure("OECD.ELS.SAE,DSD_POP@DF_POP", "de")
    assert list(struct.dimensions) == ["ref_area", "measure", "unit_measure", "sex"] and struct.geo == "ref_area"
    assert struct.default_codes("sex") == ["_T"]
    assert oecd_api.estimate(struct, {"sex": ["_T"]}, "", "", None) is None, "the catalogue has no years"
    assert oecd_api.estimate(struct, {"sex": ["_T"]}, "", "", 2025) == 3 * 1 * 1 * 1 * (__import__("datetime").date.today().year - 2024)

    fetched = oecd_api.fetch("OECD.ELS.SAE,DSD_POP@DF_POP", {"sex": ["_T"]}, 2024, "de")
    assert "/data/OECD.ELS.SAE,DSD_POP%40DF_POP,/..._T?" in oecd.requests[-1], "the key: codes per dimension in order"
    assert "startPeriod=2024" in oecd.requests[-1]
    assert fetched.provider == "oecd" and fetched.code == "OECD.ELS.SAE,DSD_POP@DF_POP" and fetched.language == "en"
    assert fetched.filters == {"sex": ["_T"]} and set(fetched.codes["sex"]) == {"_T"}
    long = providers.to_long(fetched, {"measure": "POP", "unit_measure": "PS", "sex": "_T"})
    france = long[(long["match_key"] == "FRA") & (long["year_raw"] == "2025")].iloc[0]
    assert france["flag"] == "E" and len(long) == 6
    assert providers.reference(fetched, {"measure": "POP", "unit_measure": "PS", "sex": "_T"}) == "OECD.ELS.SAE,DSD_POP@DF_POP?sex=_T"

    with pytest.raises(api.NoData):
        oecd_api.fetch("OECD.ELS.SAE,DSD_POP@DF_POP", {"ref_area": ["DEU"]}, 2030, "de")
    with pytest.raises(api.ApiError):
        oecd_api.structure("OECD.X,NOPE", "de")
    with pytest.raises(api.ApiError):
        oecd_api.structure("no comma; drop", "de")


def test_worldbank_api(fake_others, monkeypatch):
    _, wb = fake_others
    table = worldbank_api.catalogue("de")
    assert list(table["code"]) == ["AG.LND.FRST.ZS", "SP.POP.TOTL"]
    assert list(api.search(table, "sp.pop.totl")["code"]) == ["SP.POP.TOTL"]
    assert table.set_index("code").loc["SP.POP.TOTL", "topics"] == [("Health", ""), ("Climate Change", "")]
    assert list(api.topic_tree(table)) == ["Climate Change", "Environment", "Health"]
    struct = worldbank_api.structure("SP.POP.TOTL", "de")
    assert (struct.title, struct.dimensions, struct.geo) == ("Population, total", {}, "country")

    # the answer comes in pages, which are joined
    monkeypatch.setattr(worldbank_api, "PER_PAGE", 4)
    fetched = worldbank_api.fetch("SP.POP.TOTL", {}, 2023, "de")
    pages = [r for r in wb.requests if r.startswith("/country/all/indicator/SP.POP.TOTL")]
    assert len(pages) == 3 and "date=2023%3A" in pages[0] and "source=2" in pages[0]
    assert fetched.provider == "worldbank" and fetched.code == "SP.POP.TOTL" and fetched.updated == "2026-11-11"
    assert len(fetched.observations) == 8, "France 2025 has no value"
    long = providers.to_long(fetched, {"indicator": "SP.POP.TOTL"})
    assert set(long.loc[long["problem"] == "", "match_key"]) == {"DEU", "FRA"}
    assert providers.reference(fetched, {"indicator": "SP.POP.TOTL"}) == "SP.POP.TOTL", "the code is the indicator"

    with pytest.raises(api.ApiError, match="Invalid value"):
        worldbank_api.structure("NOPE.X", "de")
    with pytest.raises(api.ApiError):
        worldbank_api.fetch("bad code!", {}, None, "de")
    monkeypatch.setattr(worldbank_api, "MAX_PAGES", 1)
    with pytest.raises(api.TooLarge):
        worldbank_api.fetch("SP.POP.TOTL", {}, None, "de")


# changes at the provider: followed where it is safe, reported otherwise

def test_resolve_follows_renames_and_reports_what_is_gone():
    codes = {"freq": {"A": "Annual"}, "unit_measure": {"PS": "Persons"}, "sex": {"_T": "Total", "F": "Female"}}
    resolved, changes = providers.resolve(codes, {"unit": "PS", "sex": "_t", "age": "Y15-64", "freq": "Q"})
    assert resolved == {"unit_measure": "PS", "sex": "_T"}
    assert [(c.kind, c.dimension, c.code, c.now) for c in changes] == [
        (providers.RENAMED_DIMENSION, "unit", "PS", "unit_measure"),
        (providers.RENAMED_CODE, "sex", "_t", "_T"),
        (providers.GONE_DIMENSION, "age", "Y15-64", ""),
        (providers.GONE_CODE, "freq", "Q", ""),
    ]
    assert providers.resolve(codes, {"sex": "F"}) == ({"sex": "F"}, []), "nothing changed"


def test_indicator_found_after_a_dimension_was_renamed():
    dataset = providers.read(OECD_CSV.encode("utf-8"), "x.csv")
    code = "OECD.ELS.SAE,DSD_POPULATION@DF_POP_HIST"
    references = {7: f"{code}?unit=PS&sex=_T", 8: f"{code}?sex=X"}
    assert providers.matching_indicators(dataset, references) == [(7, {"unit_measure": "PS", "sex": "_T"})]
    assert providers.indicator_for(dataset, references, {"measure": "POP", "unit_measure": "PS", "sex": "_T"}) == 7
    drift = providers.reference_drift(dataset.codes, code, references)
    assert [c.kind for c in drift[7]] == [providers.RENAMED_DIMENSION] and [c.kind for c in drift[8]] == [providers.GONE_CODE]


def test_reference_owners():
    assert eurostat_api.owns("nama_10_gdp") and not eurostat_api.owns("sp.pop.totl") and not eurostat_api.owns("oecd.x,df")
    assert worldbank_api.owns("sp.pop.totl") and not worldbank_api.owns("nama_10_gdp") and not worldbank_api.owns("oecd.x,df")
    assert oecd_api.owns("oecd.els.sae,dsd_pop@df_pop") and not oecd_api.owns("sp.pop.totl")


def test_changed_answers_become_format_errors(fake_others, monkeypatch):
    oecd, wb = fake_others
    monkeypatch.setattr(wb, "answer", lambda path: (200, "application/json", b'{"data": "new format"}'))
    with pytest.raises(api.FormatChanged):
        worldbank_api.catalogue("de")
    monkeypatch.setattr(wb, "answer", lambda path: (200, "application/json", b'[{"page": 1}, []]'))
    with pytest.raises(api.FormatChanged, match="empty catalogue"):
        worldbank_api.catalogue("de")

    oecd_api.structure("OECD.ELS.SAE,DSD_POP@DF_POP", "de")  # kept, so only the data answer changes below
    answer = oecd.answer
    monkeypatch.setattr(oecd, "answer", lambda path: (200, "text/csv", b"STRUCTURE,REF_AREA,PERIOD,VALUE\nDATAFLOW,DEU,2025,1\n")
                        if path.startswith("/data/") else answer(path))
    with pytest.raises(api.FormatChanged):
        oecd_api.fetch("OECD.ELS.SAE,DSD_POP@DF_POP", {}, 2024, "de")
    monkeypatch.setattr(oecd, "answer", lambda path: (200, "application/xml", b"<html>maintenance</html>")
                        if path.startswith("/dataflow/all") else answer(path))
    api._catalogues.clear()
    with pytest.raises(api.FormatChanged):
        oecd_api.catalogue("de")


def test_data_with_other_dimensions_than_the_structure_get_a_note():
    dataset = providers.read(OECD_CSV.encode("utf-8"), "x.csv")
    same = api.read_answer(lambda: dataset, expected=["sex"], known=list(dataset.dimensions))
    assert "structure_changed" not in same.notes
    changed = api.read_answer(lambda: providers.read(OECD_CSV.encode("utf-8"), "x.csv"), expected=["age"])
    assert "structure_changed" in changed.notes
