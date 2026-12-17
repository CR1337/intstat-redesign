"""Bulk archives too large to read whole, opened lazily: the World Bank's WDI_CSV.zip and FAOSTAT's trade matrix TM,
as an uploaded file and (FAO) fetched over the download cap. No database, no internet.

The archives are built from cut-down real downloads (tests/bulk_archives.py): the same members, code lists and
formats as the real ones, only fewer rows.
"""
import os
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import providers  # noqa: E402
from providers import api, bulk, fao_api  # noqa: E402
from bulk_archives import SAMPLES, tm_data, tm_zip, wdi_zip  # noqa: E402
from fake_fao import FakeFao, land_use, trade_matrix_excerpt  # noqa: E402

pytestmark = pytest.mark.order(0)

PROVIDER_SAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "provider_samples")
TM_NAME = "Trade_DetailedTradeMatrix_E_All_Data_(Normalized).zip"


def _observations(dataset) -> dict:
    df = dataset.observations
    keys = [d for d in dataset.dimensions] + ["period"]
    return {tuple(r[k] for k in keys): (r["value"], r["flag"]) for r in df.to_dict("records")}


# when a file is opened lazily

def test_only_large_files_are_opened_lazily(tmp_path, monkeypatch):
    path = wdi_zip(tmp_path)
    assert providers.open_bulk(str(path), path.name) is None, "under the threshold (100 MB): read whole as before"
    monkeypatch.setenv("INTSTAT_BULK_BYTES", "1000")
    assert bulk.threshold() == 1000
    assert providers.open_bulk(str(path), path.name) is not None
    monkeypatch.setenv("INTSTAT_BULK_BYTES", "nonsense")
    assert bulk.threshold() == bulk.DEFAULT_THRESHOLD


def test_other_files_are_no_bulk_archives(tmp_path):
    csv_file = tmp_path / "table.csv"
    csv_file.write_text("Land;2020\nDeutschland;1\n", encoding="utf-8")
    broken = tmp_path / "broken.zip"
    broken.write_bytes(b"PK\x03\x04 not really")
    plain_zip = tmp_path / "other.zip"
    with zipfile.ZipFile(plain_zip, "w") as archive:
        archive.writestr("data.csv", "a,b\n1,2\n")
    for path in (csv_file, broken, plain_zip):
        assert providers.open_bulk(str(path), path.name, min_bytes=0) is None, path.name
    sample = os.path.join(PROVIDER_SAMPLES, "worldbank", "SP.POP.TOTL_bulk_csv.zip")
    if os.path.exists(sample):
        assert providers.open_bulk(sample, "SP.POP.TOTL_bulk_csv.zip", min_bytes=0) is None, "one indicator: no code lists"


# the World Bank's WDI

@pytest.fixture
def wdi(tmp_path):
    path = wdi_zip(tmp_path)
    return providers.open_bulk(str(path), path.name, min_bytes=0)


def test_wdi_structure_from_the_code_lists(wdi):
    struct = wdi.structure
    assert (wdi.provider, struct.code, struct.title, struct.geo) == ("worldbank", "WDI", "World Development Indicators", "country")
    assert list(struct.dimensions) == ["indicator", "country"]
    assert struct.codes["indicator"]["SP.POP.TOTL"] == "Population, total"
    assert len(struct.codes["indicator"]) == 5 and len(struct.codes["country"]) == 6
    assert struct.codes["country"]["DEU"] == "Germany"
    assert wdi.single == ("indicator",), "one indicator is one World Bank dataset"
    assert wdi.groups["indicator"]["SP.POP.TOTL"] == "Health: Population: Structure"
    assert wdi.missing({}) == ["indicator"] and wdi.missing({"indicator": ["SP.POP.TOTL"]}) == []
    assert wdi.estimate({"indicator": ["SP.POP.TOTL"]}, 2020) == 6 * 6, "6 countries, 2020–2025"
    assert wdi.estimate({"indicator": ["SP.POP.TOTL"], "country": ["DEU"]}, None) == 66
    with pytest.raises(ValueError):
        wdi.read({}, None)


def test_wdi_read_gives_the_dataset_of_the_indicator(wdi):
    dataset = wdi.read({"indicator": ["SP.POP.TOTL"], "country": ["DEU", "FRA", "WLD"]}, 2015)
    assert (dataset.provider, dataset.code, dataset.title) == ("worldbank", "SP.POP.TOTL", "Population, total")
    assert dataset.updated == "2026-11-16" and dataset.origin == "WDI_CSV.zip" and dataset.file_format == "WDI bulk ZIP"
    assert set(dataset.observations["country"]) == {"DEU", "FRA", "WLD"}
    assert dataset.observations["period"].astype(int).min() == 2015
    # the same values as the data file read whole
    whole = providers.read((SAMPLES / "wdi" / "WDICSV.csv").read_bytes(), "WDICSV.csv")
    expected = {k: v for k, v in _observations(whole).items()
                if k[0] == "SP.POP.TOTL" and k[1] in ("DEU", "FRA", "WLD") and int(k[2]) >= 2015}
    assert _observations(dataset) == expected and len(expected) > 20
    # found by the World Bank code of the indicator, like a download of the indicator's page or the API
    assert providers.reference(dataset, {"indicator": "SP.POP.TOTL"}) == "SP.POP.TOTL"
    assert providers.indicator_for(dataset, {7: "SP.POP.TOTL", 8: "NY.GDP.MKTP.CD"}, {"indicator": "SP.POP.TOTL"}) == 7
    long = providers.to_long(dataset, {"indicator": "SP.POP.TOTL"})
    assert set(long.loc[long["problem"] == "aggregate", "match_key"].isna()) == {True}, "WLD is an aggregate"

    sample = os.path.join(PROVIDER_SAMPLES, "worldbank", "SP.POP.TOTL_bulk_csv.zip")
    if os.path.exists(sample):
        page = providers.read(open(sample, "rb").read(), "SP.POP.TOTL_bulk_csv.zip")
        assert (page.code, list(page.dimensions), page.geo) == (dataset.code, list(dataset.dimensions), dataset.geo)


def test_wdi_all_countries_no_data_and_guard(wdi, monkeypatch):
    dataset = wdi.read({"indicator": ["NY.GDP.MKTP.CD"]}, None)
    assert set(dataset.observations["country"]) == {"AFE", "BRA", "DEU", "FRA", "IND", "WLD"}
    with pytest.raises(api.NoData):
        wdi.read({"indicator": ["SP.POP.TOTL"]}, 2090)
    monkeypatch.setattr(bulk, "MAX_VALUES", 66 * 3)
    with pytest.raises(api.TooLarge):
        wdi.read({"indicator": ["SP.POP.TOTL"]}, None)


def test_progress_is_reported(wdi):
    seen = []
    with api.reporting(lambda stage, share, done: seen.append((stage, share))):
        wdi.read({"indicator": ["SP.POP.TOTL"]}, None)
    assert seen and all(stage == "read" for stage, _ in seen)
    assert seen[-1][1] == pytest.approx(1.0)


# FAOSTAT's trade matrix, uploaded

def test_fao_trade_matrix_structure_from_the_code_lists(tmp_path):
    path = tm_zip(tmp_path)
    opened = providers.open_bulk(str(path), TM_NAME, min_bytes=0)
    struct = opened.structure
    assert (opened.provider, struct.code, struct.geo) == ("fao", "FAO:TM", "reporter_country")
    assert list(struct.dimensions) == ["reporter_country", "partner_country", "item", "element"]
    # FAO's whole code lists, not only what the excerpt has
    assert len(struct.codes["reporter_country"]) == 232 and len(struct.codes["item"]) == 572
    assert struct.codes["reporter_country"]["276"] == "Germany" and struct.codes["item"]["0111"] == "Wheat"
    assert opened.single == () and opened.data_bytes > 0
    whole = opened.estimate({}, None)
    assert 300 <= whole <= 450, "the rows, guessed from the length of the first lines"
    assert opened.estimate({"reporter_country": ["276"]}, None) == round(whole / 232)


@pytest.mark.parametrize("wide", [False, True], ids=["normalized", "wide"])
def test_fao_trade_matrix_read_gives_the_same_as_the_whole_file(tmp_path, wide):
    path = tm_zip(tmp_path, wide=wide)
    opened = providers.open_bulk(str(path), path.name, min_bytes=0)
    choices = {"reporter_country": ["276"], "item": ["0111"], "element": ["5610"]}
    dataset = opened.read(choices, 2022)
    assert (dataset.provider, dataset.code) == ("fao", "FAO:TM")
    assert dataset.filters == choices and dataset.origin == path.name
    assert dataset.file_format == ("bulk ZIP (wide)" if wide else "bulk ZIP")
    whole = providers.read(path.read_bytes(), path.name)
    expected = {k: v for k, v in _observations(whole).items()
                if k[0] == "276" and k[2] == "0111" and k[3] == "5610" and int(k[4]) >= 2022}
    assert _observations(dataset) == expected and len(expected) >= 5
    # chosen codes count as choices in the source identifier, as for the API
    assert providers.reference(dataset, {"item": "0111", "element": "5610"}) == "FAO:TM?element=5610&item=0111"
    long = providers.to_long(dataset, {"item": "0111", "element": "5610"}, breakdown="partner_country")
    assert set(long["match_key"]) == {"DEU"} and "USA" in set(long["breakdown_raw"])


def test_fao_bulk_guard_and_no_data(tmp_path, monkeypatch):
    path = tm_zip(tmp_path)
    opened = providers.open_bulk(str(path), TM_NAME, min_bytes=0)
    with pytest.raises(api.NoData):
        opened.read({"reporter_country": ["004"]}, None)
    monkeypatch.setattr(fao_api, "MAX_VALUES", 10)
    with pytest.raises(api.TooLarge):
        opened.read({"reporter_country": ["276"]}, None)


def test_filter_reads_windows_1252(tmp_path):
    path = tmp_path / "data.csv"
    path.write_bytes("Area,Value\nCôte d'Ivoire,1\nAlbania,2\n".encode("cp1252"))
    frame = bulk.filter_csv(lambda: open(path, "rb"), ["Area", "Value"], {"Area": ["Côte d'Ivoire"]})
    assert frame.to_dict("records") == [{"Area": "Côte d'Ivoire", "Value": "1"}]


# FAOSTAT's trade matrix, fetched: over the download cap it goes to a temporary file

@pytest.fixture
def fake_tm(monkeypatch, tmp_path):
    server = FakeFao({"TM": trade_matrix_excerpt(size_kb=410792), "RL": land_use()}).start()
    monkeypatch.setenv("INTSTAT_FAO_API", server.url)
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    monkeypatch.setattr("tempfile.tempdir", str(downloads))
    for cache in (api._catalogues, fao_api._structures, fao_api._files):
        cache.clear()
    yield server, downloads
    server.stop()
    for cache in (api._catalogues, fao_api._structures, fao_api._files):
        cache.clear()


def test_api_fetch_over_the_download_cap(fake_tm, monkeypatch):
    server, downloads = fake_tm
    # the excerpt's ZIP is far over this cap: held in memory, it would be refused
    monkeypatch.setattr(api, "MAX_DOWNLOAD_BYTES", 1024)
    seen = []
    with api.reporting(lambda stage, share, done: seen.append(stage)):
        fetched = fao_api.fetch("FAO:TM", {"reporter_country": ["276"], "item": ["0111"]}, 2022, "de")
    assert fetched.code == "FAO:TM" and set(fetched.observations["reporter_country"]) == {"276"}
    assert fetched.observations["period"].astype(int).min() == 2022
    assert "download" in seen and "read" in seen
    assert list(downloads.iterdir()) == [], "the temporary file is removed"
    whole = providers.read(tm_data().encode("utf-8"), TM_NAME)
    expected = {k: v for k, v in _observations(whole).items() if k[0] == "276" and k[2] == "0111" and int(k[4]) >= 2022}
    assert _observations(fetched) == expected
    # normal domains take the same way
    assert fao_api.fetch("FAO:RL", {"area": ["276"]}, None, "de").code == "FAO:RL"
    assert list(downloads.iterdir()) == []


def test_api_fetch_guards_leave_no_file(fake_tm, monkeypatch):
    server, downloads = fake_tm
    monkeypatch.setattr(fao_api, "MAX_VALUES", 10)
    with pytest.raises(api.TooLarge):
        fao_api.fetch("FAO:TM", {}, None, "de")
    assert list(downloads.iterdir()) == []
    monkeypatch.setattr(fao_api, "MAX_VALUES", 2_000_000)
    with pytest.raises(api.NoData):
        fao_api.fetch("FAO:TM", {"reporter_country": ["004"]}, None, "de")
    assert list(downloads.iterdir()) == []
    # the catalogue says less than the server sends: the download stops at the cap on disk
    monkeypatch.setattr(api, "MAX_DISK_BYTES", 512)
    with pytest.raises(api.TooLarge):
        fao_api.fetch("FAO:RL", {}, None, "de")
    assert list(downloads.iterdir()) == []
    # and a server that fails
    server.domains["TM"].garbled = True
    monkeypatch.setattr(api, "MAX_DISK_BYTES", 2 * 1024 ** 3)
    with pytest.raises(api.FormatChanged):
        fao_api.fetch("FAO:TM", {}, None, "de")
    assert list(downloads.iterdir()) == []


def test_download_errors_become_api_errors(fake_tm):
    server, downloads = fake_tm
    with pytest.raises(api.ApiError):
        api.download(server.url + "/nothing_here.zip")
    with pytest.raises(api.ApiError):
        api.download("http://127.0.0.1:9/x.zip")
    assert list(downloads.iterdir()) == []
