"""Reading FAOSTAT files and fetching from FAO's bulk downloads. No database, no internet.

The excerpts are cut from real downloads of the domain RL (land use): the normalized and the wide bulk CSV of
2026-10-01 and a website download of 2024-02-22 (provider_samples/fao/SOURCES.md), with the same observations, so
every format must give the same values. The detailed trade matrix (TM) excerpt has partner countries.
"""
import io
import os
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import providers  # noqa: E402
import providers.apis  # noqa: E402
from providers import api, eurostat, eurostat_api, fao, fao_api, oecd, oecd_api, worldbank, worldbank_api  # noqa: E402
from fake_fao import RL_CODE_LISTS, RL_DATA, TM_DATA, FakeFao, land_use, trade_matrix  # noqa: E402

pytestmark = pytest.mark.order(0)

SAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "provider_samples", "fao")

WIDE = (
    "Area Code,Area Code (M49),Area,Item Code,Item,Element Code,Element,Unit,Y2019,Y2019F,Y2019N,Y2020,Y2020F,Y2020N,"
    "Y2021,Y2021F,Y2021N\n"
    '"2","\'004","Afghanistan","6600","Country area","5110","Area","1000 ha","65286.000000","A","","65286.000000","A","","65286.000000","I",""\n'
    '"2","\'004","Afghanistan","6601","Land area","5110","Area","1000 ha","65223.000000","A","","65223.000000","A","","65223.000000","I",""\n'
    '"351","\'159","China","6600","Country area","5110","Area","1000 ha","960001.290000","E","","960001.290000","E","","960001.300000","E",""\n'
    '"79","\'276","Germany","6600","Country area","5110","Area","1000 ha","35758.000000","A","","35759.000000","A","","35759.000000","A",""\n'
    '"79","\'276","Germany","6601","Land area","5110","Area","1000 ha","34939.000000","A","","34939.000000","A","","34939.000000","A",""\n'
    '"5000","\'001","World","6600","Country area","5110","Area","1000 ha","14085308.210000","E","","14095333.800000","E","","14094732.140000","E",""\n'
)
WEBSITE = (
    "﻿Domain Code,Domain,Area Code (M49),Area,Element Code,Element,Item Code,Item,Year Code,Year,Unit,Value,Flag,"
    "Flag Description,Note\n"
    "RL,Land Use,4,Afghanistan,5110,Area,6600,Country area,2019,2019,1000 ha,65286,A,Official figure,\n"
    "RL,Land Use,4,Afghanistan,5110,Area,6600,Country area,2020,2020,1000 ha,65286,A,Official figure,\n"
    "RL,Land Use,4,Afghanistan,5110,Area,6600,Country area,2021,2021,1000 ha,65286,I,Imputed value,\n"
    "RL,Land Use,4,Afghanistan,5110,Area,6601,Land area,2019,2019,1000 ha,65223,A,Official figure,\n"
    "RL,Land Use,4,Afghanistan,5110,Area,6601,Land area,2020,2020,1000 ha,65223,A,Official figure,\n"
    "RL,Land Use,4,Afghanistan,5110,Area,6601,Land area,2021,2021,1000 ha,65223,I,Imputed value,\n"
    "RL,Land Use,159,China,5110,Area,6600,Country area,2019,2019,1000 ha,960001.29,E,Estimated value,\n"
    "RL,Land Use,159,China,5110,Area,6600,Country area,2020,2020,1000 ha,960001.29,E,Estimated value,\n"
    "RL,Land Use,159,China,5110,Area,6600,Country area,2021,2021,1000 ha,960001.3,E,Estimated value,\n"
    "RL,Land Use,276,Germany,5110,Area,6600,Country area,2019,2019,1000 ha,35758,A,Official figure,\n"
    "RL,Land Use,276,Germany,5110,Area,6600,Country area,2020,2020,1000 ha,35759,A,Official figure,\n"
    "RL,Land Use,276,Germany,5110,Area,6600,Country area,2021,2021,1000 ha,35759,A,Official figure,\n"
    "RL,Land Use,276,Germany,5110,Area,6601,Land area,2019,2019,1000 ha,34939,A,Official figure,\n"
    "RL,Land Use,276,Germany,5110,Area,6601,Land area,2020,2020,1000 ha,34939,A,Official figure,\n"
    "RL,Land Use,276,Germany,5110,Area,6601,Land area,2021,2021,1000 ha,34939,A,Official figure,\n"
)
# the same observations in every format; the website excerpt has no World
EXPECTED = {
    ("004", "6600", "2021"): (65286.0, "I"), ("004", "6601", "2019"): (65223.0, ""),
    ("159", "6600", "2021"): (960001.3, "E"), ("276", "6600", "2020"): (35759.0, ""),
    ("276", "6601", "2021"): (34939.0, ""),
}
BULK_NAME = "Inputs_LandUse_E_All_Data_(Normalized).zip"


@pytest.fixture(autouse=True)
def registered(monkeypatch):
    """The provider isn't registered in the shared lists yet."""
    monkeypatch.setitem(providers.PROVIDERS, "fao", fao)
    monkeypatch.setitem(providers.apis.API_PROVIDERS, "fao", fao_api)


def _zip(data: str, code_lists, stem: str = "Inputs_LandUse", suffix: str = "_(Normalized)") -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(f"{stem}_E_All_Data{suffix}.csv", data)
        for name, text in code_lists.items():
            archive.writestr(f"{stem}_E_{name}.csv", text)
    return out.getvalue()


def _observations(dataset):
    df = dataset.observations
    return {(r["area"], r["item"], r["period"]): (r["value"], r["flag"]) for r in df.to_dict("records")}


@pytest.mark.parametrize("content, filename, file_format, code, title", [
    (RL_DATA.encode("utf-8"), "Inputs_LandUse_E_All_Data_(Normalized).csv", "bulk CSV", "FAO:RL", ""),
    (_zip(RL_DATA, RL_CODE_LISTS), BULK_NAME, "bulk CSV", "FAO:RL", ""),
    (WIDE.encode("utf-8"), "Inputs_LandUse_E_All_Data.csv", "bulk CSV (wide)", "FAO:RL", ""),
    (_zip(WIDE, {"NOFLAG": WIDE.replace("Y2019F,", ""), **RL_CODE_LISTS}, suffix=""), "Inputs_LandUse_E_All_Data.zip",
     "bulk CSV (wide)", "FAO:RL", ""),
    (WEBSITE.encode("utf-8"), "FAOSTAT_data_en_12-17-2026.csv", "CSV (FAOSTAT website)", "FAO:RL", "Land Use"),
])
def test_formats_give_the_same_values(content, filename, file_format, code, title):
    dataset = providers.read(content, filename)
    assert dataset is not None and dataset.provider == "fao"
    assert (dataset.file_format, dataset.code, dataset.title, dataset.geo) == (file_format, code, title, "area")
    assert set(dataset.dimensions) == {"area", "item", "element"}
    found = _observations(dataset)
    for key, (value, flag) in EXPECTED.items():
        assert found[key][0] == pytest.approx(value) and found[key][1] == flag, key
    assert dataset.codes["area"]["276"] == "Germany" and dataset.codes["item"]["6601"] == "Land area"
    assert dataset.codes["element"]["5110"] == "Area [1000 ha]", "the unit goes with the element"


def test_windows_1252_and_three_year_periods():
    # older domains (FA, RA) are in Windows-1252; FS has three-year averages ('2000-2002', code 20002002)
    text = ("Area Code,Area Code (M49),Area,Item Code,Item,Element Code,Element,Year Code,Year,Unit,Value,Flag,Note\n"
            '"107","\'384","Côte d\'Ivoire","21010","Average dietary energy supply adequacy (percent) (3-year average)",'
            '"6121","Value","20002002","2000-2002","%","101","E",\n')
    dataset = fao.read(text.encode("cp1252"), "Food_Security_Data_E_All_Data_(Normalized).csv")
    assert dataset.code == "FAO:FS" and dataset.codes["area"]["384"] == "Côte d'Ivoire"
    assert list(dataset.observations["period"]) == ["2000-2002"]
    wide = ("Area Code,Area Code (M49),Area,Item Code,Item,Element Code,Element,Unit,Y20002002,Y20002002F,Y20002002N\n"
            '"107","\'384","Côte d\'Ivoire","21010","Adequacy","6121","Value","%","101","E",""\n')
    assert list(fao.read(wide.encode("utf-8"), "x.csv").observations["period"]) == ["2000-2002"]
    long = providers.to_long(dataset, {"item": "21010", "element": "6121"})
    assert list(long["problem"]) == ["not_annual"]


def test_real_samples_give_the_same_values():
    files = {
        "normalized": BULK_NAME, "wide": "Inputs_LandUse_E_All_Data.zip",
        "website": "Land use - FAOSTAT_data_en_2-22-2024.csv",
    }
    if not all(os.path.exists(os.path.join(SAMPLES, f)) for f in files.values()):
        pytest.skip("provider_samples/fao not there")
    read = {k: providers.read(open(os.path.join(SAMPLES, f), "rb").read(), f) for k, f in files.items()}
    assert {d.code for d in read.values()} == {"FAO:RL"}
    for dataset in read.values():
        found = _observations(dataset)
        for key, (value, flag) in EXPECTED.items():
            assert found[key] == (pytest.approx(value), flag), key
    assert len(read["normalized"].observations) == len(read["wide"].observations)
    crops = "Crops production indicators - FAOSTAT_data_en_2-22-2024 (1).csv"
    dataset = providers.read(open(os.path.join(SAMPLES, crops), "rb").read(), crops)
    assert dataset.code == "FAO:QCL" and dataset.codes["item"]["F1717"] == "Cereals, primary", "CPC codes"


def test_country_codes_and_aggregates():
    assert fao.country_code("276") == "DEU" and fao.country_code("'004") == "AFG" and fao.country_code("4") == "AFG"
    assert fao.country_code("156") == "CHN", "China, mainland"
    assert fao.country_code("158") == "TWN" and fao.country_code("830") == "CHI"
    assert fao.country_code("DEU") == "DEU" and fao.country_code("DE") == "DEU", "ISO codes of the website's options"
    for aggregate in ("001", "002", "097", "159", "901", "097.03", "810", "890", "736", "FAO5000", "WLD"):
        assert fao.country_code(aggregate) is None, aggregate
    dataset = providers.read(RL_DATA.encode("utf-8"), BULK_NAME)
    assert providers.countries_in(dataset) == [
        ("001 – World", None), ("004 – Afghanistan", "AFG"), ("159 – China", None), ("276 – Germany", "DEU")]
    # FAO's own area codes (no M49 column) are turned into M49
    own = RL_DATA.replace("Area Code,Area Code (M49),Area", "Area Code,Area").replace('"\'004",', "").replace(
        '"\'276",', "").replace('"\'159",', "").replace('"\'001",', "")
    assert {k for k, _ in providers.countries_in(fao.read(own.encode("utf-8"), "x.csv"))} >= {"276 – Germany"}


def test_flags():
    dataset = providers.read(RL_DATA.encode("utf-8"), BULK_NAME)
    assert set(dataset.observations["flag"]) == {"", "I", "E"}, "A (official) is no flag"
    long = providers.to_long(dataset, {"item": "6600", "element": "5110"})
    assert providers.flags_in(long) == ["E", "I"]
    assert set(fao.DEFAULT_FOOTNOTES) <= set(fao.FLAGS)
    assert set(fao.DEFAULT_FOOTNOTES.values()) <= {"v", "s", "b", "r", "p", "u"}
    assert all(len(texts) == 2 and all(texts) for texts in fao.FLAGS.values())


def test_to_long():
    dataset = providers.read(WEBSITE.encode("utf-8"), "FAOSTAT_data_en.csv")
    long = providers.to_long(dataset, {"item": "6601", "element": "5110"}, factor=1000)
    assert list(long["match_key"]) == ["AFG"] * 3 + ["DEU"] * 3
    germany = long[(long["match_key"] == "DEU") & (long["year_raw"] == "2021")].iloc[0]
    assert (germany["country_raw"], germany["value_raw"], germany["flag"], germany["problem"]) == (
        "276 – Germany", "34939000", "", "")
    china = providers.to_long(dataset, {"item": "6600", "element": "5110"})
    assert set(china.loc[china["match_key"].isna(), "problem"]) == {"aggregate"}


def test_partner_countries_are_a_breakdown():
    dataset = providers.read(TM_DATA.encode("utf-8"), "Trade_DetailedTradeMatrix_E_All_Data_(Normalized).csv")
    assert dataset.code == "FAO:TM" and dataset.geo == "reporter_country"
    assert dataset.breakdown_candidates() == ["partner_country"]
    long = providers.to_long(dataset, {"item": "0111", "element": "5610"}, breakdown="partner_country")
    assert list(long["breakdown_raw"]) == ["ARG", "AUS"] and set(long["match_key"]) == {"BDI"}
    assert providers.breakdown_values_in(dataset, "partner_country") == ["ARG", "AUS"]
    assert dataset.codes["element"]["5622"] == "Import value [1000 USD]"


def test_detect_does_not_claim_other_files_and_others_not_ours():
    others = {
        "eurostat.tsv": "freq,indic_de,geo\\TIME_PERIOD\t2018 \nA,JAN,AD\t74794 e\n",
        "oecd.csv": "STRUCTURE,STRUCTURE_ID,ACTION,REF_AREA,TIME_PERIOD,OBS_VALUE\nDATAFLOW,OECD.ELS.SAE:DSD_POP@DF_POP(1.0),I,DEU,2020,1\n",
        "wb.csv": '"Country Name","Country Code","Indicator Name","Indicator Code","2020",\n"Germany","DEU","Population","SP.POP.TOTL","1",\n',
        "own.csv": "Land;Jahr;Wert\nDeutschland;2020;1\n",
        "own2.csv": "Country Code,Year,Value\nDEU,2020,1\n",
    }
    for name, text in others.items():
        assert not fao.detect(text.encode("utf-8"), name), name
    for text in (RL_DATA, WIDE, WEBSITE, TM_DATA):
        for module in (eurostat, oecd, worldbank):
            assert not module.detect(text.encode("utf-8"), "x.csv"), module.NAME
        assert fao.detect(text.encode("utf-8"), "x.csv")


def test_references_and_owners():
    dataset = providers.read(RL_DATA.encode("utf-8"), BULK_NAME)
    reference = providers.reference(dataset, {"item": "6600", "element": "5110"})
    assert reference == "FAO:RL?item=6600", "one element only: left out"
    code, choices = providers.parse_reference(reference)
    assert (code, choices) == ("fao:rl", {"item": "6600"}) and fao_api.owns(code)
    assert providers.indicator_for(dataset, {3: reference, 4: "FAO:RL?item=6601"}, {"item": "6600", "element": "5110"}) == 3
    assert fao_api.owns("FAO:QCL") and not fao_api.owns("nama_10_gdp") and not fao_api.owns("sp.pop.totl")
    assert not fao_api.owns("oecd.els.sae,dsd_pop@df_pop")
    for other in (eurostat_api, oecd_api, worldbank_api):
        assert not other.owns("fao:rl") and not other.owns("fao:qcl"), other.NAME


# the API (FAO's bulk downloads), against a local stand-in

@pytest.fixture
def fake(monkeypatch):
    server = FakeFao({"RL": land_use(), "TM": trade_matrix()}).start()
    monkeypatch.setenv("INTSTAT_FAO_API", server.url)
    api._catalogues.clear()
    fao_api._structures.clear()
    fao_api._files.clear()
    yield server
    server.stop()
    api._catalogues.clear()
    fao_api._structures.clear()
    fao_api._files.clear()


def test_api_catalogue_search_and_topics(fake):
    table = fao_api.catalogue("de")
    assert list(table["code"]) == ["FAO:RL", "FAO:TM"]
    row = table.set_index("code").loc["FAO:RL"]
    assert (row["title"], row["category"], row["subcategory"], row["updated"]) == (
        "Land Use", "Land, Inputs and Sustainability", "", "2026-10-02")
    assert row["values"] == 18, "FileRows"
    assert list(api.search(table, "fao:rl")["code"]) == ["FAO:RL"]
    assert list(api.search(table, "trade matrix")["code"]) == ["FAO:TM"]
    assert list(api.topic_tree(table)) == ["Land, Inputs and Sustainability", "Trade"]


def test_api_structure_reads_only_the_end_of_the_zip(fake):
    struct = fao_api.structure("FAO:RL", "de")
    assert (struct.code, struct.title, struct.geo) == ("FAO:RL", "Land Use", "area")
    assert list(struct.dimensions) == ["area", "item", "element"]
    assert struct.codes["area"] == {"004": "Afghanistan", "159": "China", "276": "Germany", "001": "World"}
    assert struct.codes["item"] == {"6600": "Country area", "6601": "Land area"}
    assert all(wanted for path, wanted in fake.requests if path.endswith(".zip")), "only range requests"
    tm = fao_api.structure("fao:tm", "de")
    assert tm.geo == "reporter_country" and tm.codes["partner_country"] == {"032": "Argentina", "036": "Australia"}
    assert tm.codes["item"] == {"0111": "Wheat"}, "CPC codes, as in the data"
    assert fao_api.estimate(struct, {"item": ["6600"]}, "", "", None) == 9
    assert fao_api.estimate(struct, {}, "", "", None) == 18


def test_api_fetch_gives_the_same_dataset_as_a_file(fake):
    fetched = fao_api.fetch("FAO:RL", {"item": ["6600"], "area": ["276", "004"]}, 2020, "de")
    assert fetched.provider == "fao" and fetched.code == "FAO:RL" and fetched.title == "Land Use"
    assert fetched.language == "en" and fetched.filters == {"item": ["6600"], "area": ["276", "004"]}
    assert "structure_changed" not in fetched.notes
    whole = _observations(providers.read(RL_DATA.encode("utf-8"), BULK_NAME))
    got = _observations(fetched)
    assert set(got) == {(a, "6600", y) for a in ("004", "276") for y in ("2020", "2021")}
    assert all(got[k] == whole[k] for k in got)
    assert providers.reference(fetched, {"item": "6600", "element": "5110"}) == "FAO:RL?item=6600"

    partners = fao_api.fetch("FAO:TM", {"element": ["5610"]}, None, "de")
    long = providers.to_long(partners, {"item": "0111", "element": "5610"}, breakdown="partner_country")
    assert list(long["breakdown_raw"]) == ["ARG", "AUS"] and list(long["value_raw"]) == ["27200", "9200"]


def test_api_server_without_ranges(fake, monkeypatch):
    answer = fake.answer
    monkeypatch.setattr(fake, "answer", lambda path, wanted: answer(path, None))
    struct = fao_api.structure("FAO:RL", "de")
    assert struct.codes["item"] == {"6600": "Country area", "6601": "Land area"}


def test_api_errors(fake, monkeypatch):
    with pytest.raises(api.ApiError):
        fao_api.structure("FAO:NOPE", "de")
    with pytest.raises(api.ApiError):
        fao_api.fetch("QCL; drop", {}, None, "de")
    with pytest.raises(api.NoData):
        fao_api.fetch("FAO:RL", {"area": ["276"]}, 2030, "de")
    monkeypatch.setattr(fao_api, "MAX_VALUES", 5)
    with pytest.raises(api.TooLarge):
        fao_api.fetch("FAO:RL", {}, None, "de")


def test_api_too_large_before_downloading(monkeypatch):
    # the trade matrix itself (410792 KB) is downloaded to disk now (test_provider_bulk.py); only more than
    # api.MAX_DISK_BYTES is refused
    server = FakeFao({"TM": trade_matrix(size_kb=api.MAX_DISK_BYTES // 1024 + 1)}).start()
    monkeypatch.setenv("INTSTAT_FAO_API", server.url)
    api._catalogues.clear()
    fao_api._files.clear()
    try:
        with pytest.raises(api.TooLarge):
            fao_api.fetch("FAO:TM", {}, None, "de")
        assert not any(path.endswith(".zip") for path, _ in server.requests)
    finally:
        server.stop()
        api._catalogues.clear()
        fao_api._files.clear()


def test_api_changed_answers_become_format_errors(fake, monkeypatch):
    fake.domains["RL"].garbled = True
    with pytest.raises(api.FormatChanged):
        fao_api.structure("FAO:RL", "de")
    fake.domains["RL"].garbled = False
    fao_api.structure("FAO:RL", "de")  # kept, so only the data answer changes below
    fake.domains["RL"].garbled = True
    with pytest.raises(api.FormatChanged):
        fao_api.fetch("FAO:RL", {}, None, "de")

    # a data file without areas: FAO changed its columns
    other = FakeFao({"XX": land_use()})
    other.domains["XX"].data = "Survey Code,Survey,Element Code,Element,Unit,Value,Flag\n1,A,6121,Value,%,1,A\n"
    other.start()
    monkeypatch.setenv("INTSTAT_FAO_API", other.url)
    api._catalogues.clear()
    fao_api._structures.clear()
    try:
        with pytest.raises(api.FormatChanged):
            fao_api.structure("FAO:XX", "de")
    finally:
        other.stop()

    for body in (b"<html>maintenance</html>", b'{"Datasets": {"Dataset": []}}', b'{"data": 1}'):
        fake.catalogue_body = body
        monkeypatch.setenv("INTSTAT_FAO_API", fake.url)
        api._catalogues.clear()
        with pytest.raises(api.FormatChanged):
            fao_api.catalogue("de")


def test_api_unreachable(monkeypatch):
    monkeypatch.setenv("INTSTAT_FAO_API", "http://127.0.0.1:9")
    api._catalogues.clear()
    with pytest.raises(api.ApiError):
        fao_api.catalogue("de")
    api._catalogues.clear()
