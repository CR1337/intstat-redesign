"""Reading IMF files and fetching from the IMF's SDMX API (against tests/fake_imf.py). No database, offline.

The excerpts are cut from real downloads of IL (International Liquidity, an IFS successor), reserves excluding gold
in US dollars (provider_samples/imf): every format must give the same values. Croatia 2023 and Lithuania 2015 carry
the STATUS 'B' (break), Kosovo has the IMF code KOS, G001 is the World.
"""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import providers  # noqa: E402
from providers import api, apis, eurostat, eurostat_api, imf, imf_api, oecd, oecd_api, worldbank, worldbank_api  # noqa: E402

pytestmark = pytest.mark.order(0)

SAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "provider_samples", "imf")

EXPECTED = {("DEU", "2014"): (62265928847.91952, ""), ("G001", "2014"): (12011546527337.89, ""),
            ("HRV", "2023"): (3175829868.248048, "B"), ("KOS", "2014"): (783153103.7648532, ""),
            ("LTU", "2015"): (1498930153.84852, "B")}

SDMX_CSV_2 = (
    "STRUCTURE[;],STRUCTURE_ID,ACTION,COUNTRY,INDICATOR,UNIT,FREQUENCY,TIME_PERIOD,OBS_VALUE,STATUS\n"
    "dataflow,IMF.STA:IL(13.0.1),R,DEU,RXF11_REVS,USD,A,2014,62265928847.91952,\n"
    "dataflow,IMF.STA:IL(13.0.1),R,G001,RXF11_REVS,USD,A,2014,12011546527337.89,\n"
    "dataflow,IMF.STA:IL(13.0.1),R,HRV,RXF11_REVS,USD,A,2023,3175829868.248048,B\n"
    "dataflow,IMF.STA:IL(13.0.1),R,KOS,RXF11_REVS,USD,A,2014,783153103.7648532,\n"
    "dataflow,IMF.STA:IL(13.0.1),R,LTU,RXF11_REVS,USD,A,2015,1498930153.84852,B\n"
)
SDMX_CSV_2_NAME = (
    "STRUCTURE[;],STRUCTURE_ID,STRUCTURE_NAME,ACTION,COUNTRY,Country,INDICATOR,Indicator,UNIT,Unit of Measure,"
    "FREQUENCY,Frequency,TIME_PERIOD,Time Period,OBS_VALUE,Observation value,STATUS,Status\n"
    "dataflow,IMF.STA:IL(13.0.1),International Liquidity (IL),R,DEU,Germany,RXF11_REVS,Reserves excluding gold,USD,US dollar,A,Annual,2014,,62265928847.91952,,,\n"
    "dataflow,IMF.STA:IL(13.0.1),International Liquidity (IL),R,G001,World,RXF11_REVS,Reserves excluding gold,USD,US dollar,A,Annual,2014,,12011546527337.89,,,\n"
    'dataflow,IMF.STA:IL(13.0.1),International Liquidity (IL),R,HRV,"Croatia, Republic of",RXF11_REVS,Reserves excluding gold,USD,US dollar,A,Annual,2023,,3175829868.248048,,B,\n'
    'dataflow,IMF.STA:IL(13.0.1),International Liquidity (IL),R,KOS,"Kosovo, Republic of",RXF11_REVS,Reserves excluding gold,USD,US dollar,A,Annual,2014,,783153103.7648532,,,\n'
    'dataflow,IMF.STA:IL(13.0.1),International Liquidity (IL),R,LTU,"Lithuania, Republic of",RXF11_REVS,Reserves excluding gold,USD,US dollar,A,Annual,2015,,1498930153.84852,,B,\n'
)
SDMX_CSV_2_BOTH = (
    "STRUCTURE[;],STRUCTURE_ID,ACTION,COUNTRY: Country,INDICATOR: Indicator,UNIT: Unit of Measure,FREQUENCY: Frequency,"
    "TIME_PERIOD: Time Period,OBS_VALUE: Observation value,STATUS: Status\n"
    "dataflow,IMF.STA:IL(13.0.1): International Liquidity (IL),R,DEU: Germany,RXF11_REVS: Reserves excluding gold,USD: US dollar,A: Annual,2014,62265928847.91952,\n"
    "dataflow,IMF.STA:IL(13.0.1): International Liquidity (IL),R,G001: World,RXF11_REVS: Reserves excluding gold,USD: US dollar,A: Annual,2014,12011546527337.89,\n"
    'dataflow,IMF.STA:IL(13.0.1): International Liquidity (IL),R,"HRV: Croatia, Republic of",RXF11_REVS: Reserves excluding gold,USD: US dollar,A: Annual,2023,3175829868.248048,B\n'
    'dataflow,IMF.STA:IL(13.0.1): International Liquidity (IL),R,"KOS: Kosovo, Republic of",RXF11_REVS: Reserves excluding gold,USD: US dollar,A: Annual,2014,783153103.7648532,\n'
    'dataflow,IMF.STA:IL(13.0.1): International Liquidity (IL),R,"LTU: Lithuania, Republic of",RXF11_REVS: Reserves excluding gold,USD: US dollar,A: Annual,2015,1498930153.84852,B\n'
)
# the API 2.1 / portal 'SDMX 2.1' file: all attributes, shortened here to a few
SDMX_CSV_1 = (
    "DATAFLOW,COUNTRY,INDICATOR,UNIT,FREQUENCY,TIME_PERIOD,OBS_VALUE,SCALE,DERIVATION_TYPE,IFS_FLAG,STATUS,FULL_DESCRIPTION\n"
    'IMF.STA:IL(13.0.1),DEU,RXF11_REVS,USD,A,2014,62265928847.91952,6,O,true,,"International liquidity consists of all the resources, …"\n'
    'IMF.STA:IL(13.0.1),G001,RXF11_REVS,USD,A,2014,12011546527337.89,6,O,true,,"International liquidity …"\n'
    'IMF.STA:IL(13.0.1),HRV,RXF11_REVS,USD,A,2023,3175829868.248048,6,O,true,B,"International liquidity …"\n'
    'IMF.STA:IL(13.0.1),KOS,RXF11_REVS,USD,A,2014,783153103.7648532,6,O,true,,"International liquidity …"\n'
    'IMF.STA:IL(13.0.1),LTU,RXF11_REVS,USD,A,2015,1498930153.84852,6,O,true,B,"International liquidity …"\n'
)
PORTAL = (
    '﻿"DATASET","SERIES_CODE","OBS_MEASURE","COUNTRY","INDICATOR","UNIT","FREQUENCY","2014","2015","2023"\n'
    '"IMF.STA:IL(13.0.1)","KOS.RXF11_REVS.USD.A","OBS_VALUE","Kosovo, Republic of","Reserves excluding gold","US dollar","Annual","783153103.7648532","770550134.5075626","1245423955.078416"\n'
    '"IMF.STA:IL(13.0.1)","DEU.RXF11_REVS.USD.A","OBS_VALUE","Germany","Reserves excluding gold","US dollar","Annual","62265928847.91952","58506810555.42492","100391427874.5271"\n'
    '"IMF.STA:IL(13.0.1)","LTU.RXF11_REVS.USD.A","OBS_VALUE","Lithuania, Republic of","Reserves excluding gold","US dollar","Annual","8503938563.480841","1498930153.84852","5782567555.746371"\n'
    '"IMF.STA:IL(13.0.1)","HRV.RXF11_REVS.USD.A","OBS_VALUE","Croatia, Republic of","Reserves excluding gold","US dollar","Annual","15423620715.61234","14966894623.41563","3175829868.248048"\n'
    '"IMF.STA:IL(13.0.1)","G001.RXF11_REVS.USD.A","OBS_VALUE","World","Reserves excluding gold","US dollar","Annual","12011546527337.89","11294345011743.8","13338354238628.32"\n'
)
PORTAL_IDS = PORTAL.replace('"COUNTRY","INDICATOR","UNIT","FREQUENCY"', '"COUNTRY.ID","INDICATOR.ID","UNIT.ID","FREQUENCY.ID"')
for name, code in (("Kosovo, Republic of", "KOS"), ("Germany", "DEU"), ("Lithuania, Republic of", "LTU"),
                   ("Croatia, Republic of", "HRV"), ("World", "G001"), ("Reserves excluding gold", "RXF11_REVS"),
                   ("US dollar", "USD"), ("Annual", "A")):
    PORTAL_IDS = PORTAL_IDS.replace(f'"{name}"', f'"{code}"')


@pytest.fixture(autouse=True)
def registered(monkeypatch):
    monkeypatch.setitem(providers.PROVIDERS, "imf", imf)
    monkeypatch.setitem(apis.API_PROVIDERS, "imf", imf_api)


def _value(dataset, country, period):
    df = dataset.observations
    row = df[(df["country"] == country) & (df["period"] == period)].iloc[0]
    return row["value"], row["flag"]


@pytest.mark.parametrize("content, file_format, title, flags", [
    (SDMX_CSV_2, "SDMX-CSV 2.0", "", True),
    (SDMX_CSV_2_NAME, "SDMX-CSV 2.0", "International Liquidity (IL)", True),
    (SDMX_CSV_2_BOTH, "SDMX-CSV 2.0", "", True),
    (SDMX_CSV_1, "SDMX-CSV 1.0", "", True),
    (PORTAL, "CSV", "", False),
    (PORTAL_IDS, "CSV", "", False),
])
def test_formats_give_the_same_values(content, file_format, title, flags):
    dataset = providers.read(content.encode("utf-8"), "il.csv")
    assert dataset.provider == "imf" and dataset.file_format == file_format and dataset.title == title
    assert dataset.code == "IMF:IMF.STA/IL" and dataset.geo == "country"
    assert list(dataset.dimensions) == ["country", "indicator", "unit", "frequency"]
    for (country, period), (value, flag) in EXPECTED.items():
        got, got_flag = _value(dataset, country, period)
        assert math.isclose(got, value, rel_tol=1e-12)
        assert got_flag == (flag if flags else ""), "the portal's CSV carries no flags"
    assert dataset.notes == []


def test_labels_are_kept():
    named = providers.read(SDMX_CSV_2_NAME.encode(), "il.csv")
    assert named.codes["country"]["KOS"] == "Kosovo, Republic of" and named.dimensions["unit"] == "Unit of Measure"
    assert providers.read(SDMX_CSV_2_BOTH.encode(), "il.csv").codes["country"]["HRV"] == "Croatia, Republic of"
    assert providers.read(PORTAL.encode(), "il.csv").codes["indicator"]["RXF11_REVS"] == "Reserves excluding gold"
    assert providers.read(PORTAL_IDS.encode(), "il.csv").codes["country"]["DEU"] == "DEU"


def test_real_samples():
    """Every downloaded sample: same values, recognised by the IMF and by no other provider."""
    files = sorted(f for f in os.listdir(SAMPLES) if f.endswith(".csv"))
    assert len(files) >= 8
    for name in files:
        content = open(os.path.join(SAMPLES, name), "rb").read()
        assert [m.NAME for m in (eurostat, oecd, worldbank) if m.detect(content, name)] == [], name
        dataset = providers.read(content, name)
        assert dataset.provider == "imf" and dataset.code == "IMF:IMF.STA/IL", name
        assert len(dataset.observations) == 66, name
        for (country, period), (value, flag) in EXPECTED.items():
            got, got_flag = _value(dataset, country, period)
            assert math.isclose(got, value, rel_tol=1e-12), name
            assert got_flag in (flag, ""), name


def test_other_providers_files_are_not_imf():
    root = os.path.dirname(SAMPLES)
    for folder in ("eurostat", "oecd", "worldbank"):
        for current, _, names in os.walk(os.path.join(root, folder)):
            for name in names:
                content = providers.unpack(open(os.path.join(current, name), "rb").read())
                assert not imf.detect(content, name), name
    # an Eurostat or OECD SDMX-CSV with the IMF's 'STRUCTURE[;]' still isn't the IMF's
    assert not imf.detect(SDMX_CSV_2.replace("IMF.STA:IL", "ESTAT:IL").encode(), "x.csv")
    assert not imf.detect(SDMX_CSV_1.replace("IMF.STA:IL", "OECD.SDD:IL").encode(), "x.csv")
    assert not imf.detect(b"Land;Jahr;Wert\nDEU;2024;1\n", "x.csv")


def test_country_codes_and_aggregates():
    assert imf.country_code("DEU") == "DEU" and imf.country_code(" deu ") == "DEU"
    assert imf.country_code("KOS") == "XKX" and imf.country_code("WBG") == "PSE" and imf.country_code("TMP") == "TLS"
    for aggregate in ("G001", "G163", "GX010", "U019", "AFR", "EUR", "WHD", "BIS", "EZB", "IMF", "CWX", "GASEAN"):
        assert imf.country_code(aggregate) is None, aggregate


def test_flags():
    raw = SDMX_CSV_2.replace("2014,62265928847.91952,", "2014,62265928847.91952,A").replace(
        "2014,783153103.7648532,", "2014,783153103.7648532,/temp removed N/D")
    dataset = providers.read(raw.encode(), "il.csv")
    assert _value(dataset, "DEU", "2014")[1] == "", "A (normal) is no flag"
    assert _value(dataset, "KOS", "2014")[1] == "", "free texts are no flags"
    assert imf.DEFAULT_FOOTNOTES["B"] == "b" and set(imf.DEFAULT_FOOTNOTES) <= set(imf.FLAGS)
    assert all(len(texts) == 2 for texts in imf.FLAGS.values())
    # a dataflow with OBS_STATUS of its own keeps it, STATUS is then something else
    own = SDMX_CSV_2.replace(",STATUS\n", ",OBS_STATUS\n")
    assert _value(providers.read(own.encode(), "x.csv"), "HRV", "2023")[1] == "B"


def test_to_long():
    dataset = providers.read(SDMX_CSV_2_NAME.encode(), "il.csv")
    long = providers.to_long(dataset, {"indicator": "RXF11_REVS", "unit": "USD", "frequency": "A"}, factor=1e-6)
    rows = long.set_index("country_raw")
    assert rows.loc["KOS – Kosovo, Republic of", "match_key"] == "XKX"
    assert rows.loc["G001 – World", "problem"] == "aggregate" and rows.loc["G001 – World", "match_key"] is None
    assert rows.loc["HRV – Croatia, Republic of", "flag"] == "B"
    assert rows.loc["DEU – Germany", "value_raw"] == "62265.9288479"
    assert providers.flags_in(long) == ["B"]
    assert ("G001 – World", None) in providers.countries_in(dataset)


def test_not_annual_and_defaults():
    quarterly = SDMX_CSV_2 + "dataflow,IMF.STA:IL(13.0.1),R,DEU,RXF11_REVS,USD,Q,2024-Q4,96791570856.24264,\n"
    dataset = providers.read(quarterly.encode(), "il.csv")
    assert "not_annual" in dataset.notes and dataset.default_code("frequency") == "A"
    long = providers.to_long(dataset, {"indicator": "RXF11_REVS", "unit": "USD", "frequency": "Q"})
    assert list(long["problem"]) == ["not_annual"]


def test_references_and_owners():
    dataset = providers.read(SDMX_CSV_2.encode(), "il.csv")
    reference = providers.reference(dataset, {"indicator": "RXF11_REVS", "unit": "USD", "frequency": "A"})
    assert reference == "IMF:IMF.STA/IL", "one code per dimension: nothing to name"
    code, _ = providers.parse_reference("IMF:IMF.STA/IL?indicator=RXF11_REVS")
    assert code == "imf:imf.sta/il" and "," not in code
    assert imf_api.owns(code) and imf_api.owns("IMF:IMF.RES/WEO")
    assert providers.matching_indicators(dataset, {7: "IMF:IMF.STA/IL?indicator=RXF11_REVS", 8: "IMF:IMF.STA/CPI"}) == [
        (7, {"indicator": "RXF11_REVS"})]
    for other in (eurostat_api, oecd_api, worldbank_api):
        assert not other.owns(code), other.__name__
    for foreign in ("nama_10_gdp", "oecd.els.sae,dsd_pop@df_pop", "sp.pop.totl"):
        assert not imf_api.owns(foreign)


# the API

@pytest.fixture
def fake_imf(monkeypatch):
    from fake_imf import FakeImf, international_liquidity, world_economic_outlook

    fake = FakeImf({"IMF.STA/IL": international_liquidity(), "IMF.RES/WEO": world_economic_outlook()}).start()
    monkeypatch.setenv("INTSTAT_IMF_API", fake.url)
    api._catalogues.clear()
    imf_api._structures.clear()
    yield fake
    fake.stop()
    api._catalogues.clear()
    imf_api._structures.clear()


def test_api_catalogue_search_and_topics(fake_imf):
    table = imf_api.catalogue("de")
    assert list(table["code"]) == ["IMF:IMF.RES/WEO", "IMF:IMF.STA/IL"], "vintages are left out"
    assert table.set_index("code").loc["IMF:IMF.STA/IL", "topics"] == [
        imf_api.IFS_TOPIC, ("External sector", "")], "an IFS successor, filed under its domain too"
    assert table.set_index("code").loc["IMF:IMF.RES/WEO", "category"] == "Economy and prices"
    assert list(api.search(table, "international LIQUIDITY")["code"]) == ["IMF:IMF.STA/IL"]
    assert api.topic_tree(table)["External sector"] == {"": 1}
    assert api.in_topic(table, imf_api.IFS_TOPIC[0]).sum() == 1


def test_api_structure_and_estimate(fake_imf):
    struct = imf_api.structure("imf:imf.sta/il", "de")
    assert struct.code == "IMF:IMF.STA/IL" and struct.title == "International Liquidity (IL)"
    assert struct.dimensions == {"country": "Country", "indicator": "Indicator", "unit": "Unit of Measure",
                                 "frequency": "Frequency"}
    assert struct.geo == "country" and struct.codes["country"]["KOS"] == "Kosovo, Republic of"
    assert "ZZZ" not in struct.codes["country"], "only the codes the constraint names"
    assert "XX" not in struct.codes["country"], "COUNTRY of another concept scheme"
    assert struct.default_codes("frequency") == ["A"]
    assert struct.series == 6 and struct.start.startswith("2014") and struct.end.startswith("2024")
    assert imf_api.estimate(struct, {"frequency": ["A"]}, "", "", None) == 5 * 11
    assert imf_api.estimate(struct, {"frequency": ["Q"]}, "", "", 2023) == 5 * 4 * 2
    assert any("/2.1/availableconstraint/IMF.STA,IL,/all" in r for r in fake_imf.requests)


def test_api_fetch_gives_the_same_dataset_as_a_file(fake_imf):
    fetched = imf_api.fetch("IMF:IMF.STA/IL", {"frequency": ["A"]}, 2014, "de")
    request = fake_imf.requests[-1]
    assert "/3.0/data/dataflow/IMF.STA/IL/+/*.*.*.A?" in request, "the key: codes per dimension in order"
    assert "attributes=STATUS" in request and "c%5BTIME_PERIOD%5D=ge%3A2014-01-01" in request
    assert fetched.provider == "imf" and fetched.code == "IMF:IMF.STA/IL" and fetched.language == "en"
    assert fetched.filters == {"frequency": ["A"]} and fetched.title == "International Liquidity (IL)"
    for (country, period), (value, flag) in EXPECTED.items():
        got, got_flag = _value(fetched, country, period)
        assert math.isclose(got, value, rel_tol=1e-12) and got_flag == flag
    file = providers.read(SDMX_CSV_2_NAME.encode(), "il.csv")
    assert fetched.codes["country"]["HRV"] == file.codes["country"]["HRV"]
    choice = {"indicator": "RXF11_REVS", "unit": "USD", "frequency": "A"}
    a = providers.to_long(fetched, choice)
    b = providers.to_long(file, choice)
    joined = a.merge(b, on=["country_raw", "year_raw"])
    assert len(joined) == 5 and (joined["value_raw_x"] == joined["value_raw_y"]).all()
    assert (joined["flag_x"] == joined["flag_y"]).all()

    # a dataflow without a flag attribute is asked without attributes (else the IMF answers 403)
    weo = imf_api.fetch("IMF:IMF.RES/WEO", {}, None, "en")
    assert "attributes=none" in fake_imf.requests[-1] and "/+/*.*.*?" in fake_imf.requests[-1]
    assert _value(weo, "DEU", "2024") == (-0.2, "")


def test_api_errors(fake_imf, monkeypatch):
    with pytest.raises(api.ApiError):
        imf_api.structure("IMF:IMF.STA/NOPE", "en")
    with pytest.raises(api.ApiError):
        imf_api.structure("nama_10_gdp", "en")
    with pytest.raises(api.NoData):
        imf_api.fetch("IMF:IMF.STA/IL", {"country": ["DEU"]}, 2030, "en")
    # the IMF changed its format: garbled answers become FormatChanged
    monkeypatch.setattr(fake_imf, "answer", lambda path: (200, "text/html", b"<html>maintenance</html>"))
    api._catalogues.clear()
    with pytest.raises(api.FormatChanged):
        imf_api.catalogue("en")
    with pytest.raises(api.FormatChanged):
        imf_api.fetch("IMF:IMF.STA/IL", {}, None, "en")  # the structure is cached, the data are garbled
    imf_api._structures.clear()
    with pytest.raises(api.FormatChanged):
        imf_api.structure("IMF:IMF.STA/IL", "en")
    monkeypatch.setattr(fake_imf, "answer", lambda path: (
        (200, "application/xml", b"<x/>") if "/2.1/" not in path else (200, "application/xml", b"<a><b/></a>")))
    with pytest.raises(api.FormatChanged):
        imf_api.catalogue("en")
    monkeypatch.setattr(fake_imf, "answer", lambda path: (403, "", b""))
    with pytest.raises(api.ApiError, match="403"):
        imf_api.structure("IMF:IMF.STA/WEO", "en")


def test_api_changed_data_and_unreachable(fake_imf, monkeypatch):
    imf_api.structure("IMF:IMF.STA/IL", "en")
    original = fake_imf.answer
    renamed = (
        "STRUCTURE[;],STRUCTURE_ID,ACTION,REF_AREA,INDICATOR,UNIT,FREQUENCY,TIME_PERIOD,OBS_VALUE,STATUS\n"
        "dataflow,IMF.STA:IL(13.0.1),R,DEU,RXF11_REVS,USD,A,2014,62265928847.91952,\n"
    )
    monkeypatch.setattr(fake_imf, "answer", lambda path: (200, "text/csv", renamed.encode()) if "/3.0/" in path else original(path))
    dataset = imf_api.fetch("IMF:IMF.STA/IL", {"country": ["DEU"]}, None, "en")
    assert "structure_changed" in dataset.notes and dataset.geo == "ref_area"
    monkeypatch.setenv("INTSTAT_IMF_API", "http://127.0.0.1:9")
    api._catalogues.clear()
    with pytest.raises(api.ApiError):
        imf_api.catalogue("en")
