"""Excel downloads of the providers (providers.excel). No database, offline.

Every workbook in provider_samples/ was downloaded from the provider (see the SOURCES.md files), together with a CSV
of the same selection where the provider changed its data since the CSV samples: the workbook must be recognised by
the right provider and give the same observations (codes, periods, values, flags) as that CSV. Tests whose sample is
missing are skipped; .xls files need the package xlrd.
"""
import io
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui"))

import providers  # noqa: E402
from providers import excel  # noqa: E402
from providers.base import ProviderMessage  # noqa: E402

pytestmark = pytest.mark.order(0)

SAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "provider_samples")

# (provider, workbook, CSV of the same data, file format, dataset code, codes of the CSV the workbook doesn't show)
PAIRS = [
    ("eurostat", "eurostat/tps00001_databrowser_codes-and-labels.xlsx", "eurostat/tps00001_sdmx-csv-1.0.csv",
     "Excel (.xlsx)", "tps00001", {}),
    ("eurostat", "eurostat/tps00001_databrowser_codes.xlsx", "eurostat/tps00001_sdmx-csv-1.0.csv",
     "Excel (.xlsx)", "tps00001", {}),
    ("eurostat", "eurostat/tps00001_databrowser_codes-and-labels_flags-sheet.xlsx", "eurostat/tps00001_sdmx-csv-1.0.csv",
     "Excel (.xlsx)", "tps00001", {}),
    # the Data Explorer hides dimensions with one value (age _T)
    ("oecd", "oecd/pop_hist_table_both.xlsx", "oecd/pop_hist_csvfilewithlabels.csv",
     "Excel (.xlsx)", "OECD.ELS.SAE,DSD_POPULATION@DF_POP_HIST", {"age": "_T"}),
    ("oecd", "oecd/pop_hist_table_ids.xlsx", "oecd/pop_hist_csvfile.csv",
     "Excel (.xlsx)", "OECD.ELS.SAE,DSD_POPULATION@DF_POP_HIST", {"age": "_T"}),
    ("ilo", "ilo/UNE_2EAP_SEX_AGE_RT_A_bulk.xlsx", "ilo/UNE_2EAP_SEX_AGE_RT_A_bulk_codes.csv",
     "Excel (.xlsx)", "ILO:UNE_2EAP_SEX_AGE_RT", {}),
    ("worldbank", "worldbank/SP.POP.TOTL_excel.xls", "worldbank/SP.POP.TOTL_excel_csv.zip",
     "Excel (.xls)", "SP.POP.TOTL", {}),
    ("worldbank", "worldbank/databank_export_excel.xlsx", "worldbank/databank_export_excel_csv.zip",
     "DataBank Excel (.xlsx)", "SP.POP.TOTL", {}),
    ("fao", "fao/FAOSTAT_data_en_12-17-2026.xls", "fao/FAOSTAT_data_en_12-17-2026.csv",
     "Excel (.xls)", "FAO:RL", {}),
]


def _sample(path: str) -> bytes:
    full = os.path.join(SAMPLES, path)
    if not os.path.exists(full):
        pytest.skip(f"sample missing: {path}")
    if path.endswith(".xls"):
        pytest.importorskip("xlrd")
    with open(full, "rb") as f:
        return f.read()


def _observations(dataset, fixed=None):
    """(codes …, period) -> (value, flag), in the workbook's dimensions."""
    df = dataset.observations
    for dimension, code in (fixed or {}).items():
        df = df[df[dimension] == code]
    return df


@pytest.mark.parametrize("provider, workbook, csv, file_format, code, hidden", PAIRS, ids=[p[1] for p in PAIRS])
def test_workbook_gives_the_csv_observations(provider, workbook, csv, file_format, code, hidden):
    book = providers.read(_sample(workbook), os.path.basename(workbook))
    reference = providers.read(_sample(csv), os.path.basename(csv))
    assert book is not None, "the workbook must be recognised"
    assert book.provider == provider == reference.provider
    assert book.file_format == file_format and book.code == code == reference.code
    assert book.origin == os.path.basename(workbook)
    assert book.geo == reference.geo
    assert set(book.dimensions) == set(reference.dimensions) - set(hidden)
    for dimension in book.dimensions:
        assert set(book.codes[dimension]) <= set(reference.codes[dimension]), dimension
    keys = list(book.dimensions) + ["period"]
    ours = _observations(book).set_index(keys)
    theirs = _observations(reference, hidden).set_index(keys)
    assert len(ours) > 0 and ours.index.is_unique
    # the workbook may be a selection (OECD, DataBank): all of it must be in the CSV, the same
    assert set(ours.index) <= set(theirs.index)
    if provider in ("eurostat", "ilo", "worldbank", "fao"):
        assert set(ours.index) == set(theirs.index), "the whole CSV"
    for key, row in ours.iterrows():
        other = theirs.loc[key]
        if math.isnan(row["value"]):
            assert math.isnan(other["value"])
        else:
            assert math.isclose(row["value"], other["value"], rel_tol=1e-12), key
        assert row["flag"] == other["flag"], key


def test_eurostat_flags_and_labels():
    """Flags next to the value or on their own sheet; labels from the 'both' display."""
    for name in ("tps00001_databrowser_codes-and-labels.xlsx", "tps00001_databrowser_codes-and-labels_flags-sheet.xlsx"):
        dataset = providers.read(_sample(f"eurostat/{name}"), name)
        df = dataset.observations
        row = df[(df["geo"] == "EU27_2020") & (df["period"] == "2017")].iloc[0]
        assert row["value"] == 444609939 and row["flag"] == "be"
        assert dataset.codes["geo"]["DE"] == "Germany" and dataset.dimensions["indic_de"] == "Demographic indicator"
        assert dataset.title == "Population on 1 January" and dataset.updated == "27/10/2026 23:00"
    codes_only = providers.read(_sample("eurostat/tps00001_databrowser_codes.xlsx"), "x.xlsx")
    assert codes_only.codes["geo"]["DE"] == "DE"


def test_indicator_matching_works_on_workbooks():
    dataset = providers.read(_sample("eurostat/tps00001_databrowser_codes.xlsx"), "x.xlsx")
    assert providers.indicator_for(dataset, {7: "tps00001?indic_de=JAN", 8: "demo_pjan"}, {"indic_de": "JAN"}) == 7
    oecd = providers.read(_sample("oecd/pop_hist_table_both.xlsx"), "x.xlsx")
    assert providers.matching_indicators(oecd, {3: "OECD.ELS.SAE,DSD_POPULATION@DF_POP_HIST?sex=_T&unit_measure=PS"}) == [
        (3, {"sex": "_T", "unit_measure": "PS"})]
    rows = providers.to_long(oecd, {"measure": "POP", "time_horiz": "H", "unit_measure": "PS", "sex": "_T"})
    assert set(rows.loc[rows["problem"] == "", "match_key"]) == {"DEU", "FRA"}  # OECD and World are aggregates


@pytest.mark.parametrize("name", ["eurostat/tps00001_databrowser_labels_de.xlsx", "oecd/pop_hist_table_names.xlsx"])
def test_workbooks_without_codes_are_refused_with_a_hint(name):
    """The default download of Eurostat (labels) and the OECD (names) can't be matched by code: say what to choose."""
    with pytest.raises(ProviderMessage) as error:
        providers.read(_sample(name), os.path.basename(name))
    assert "Codes" in str(error.value) or "Identifier" in str(error.value)


def _workbook(rows) -> bytes:
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    sheet = book.active
    for row in rows:
        sheet.append(row)
    book.create_sheet("Notes").append(["made by hand"])
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


@pytest.mark.parametrize("rows", [
    [["Land", "Jahr", "Wert"], ["Deutschland", 2020, 83.2], ["Frankreich", 2020, 67.4]],
    [["Country", "2019", "2020"], ["DEU", 83.1, 83.2]],
    [["TIME", "2019"], ["GEO (Codes)", ""], ["DE", 1]],  # Eurostat-like, but without its first lines
    [],
], ids=["long", "wide", "almost-eurostat", "empty"])
def test_ordinary_workbook_is_no_providers(rows):
    content = _workbook(rows)
    assert excel.is_workbook(content)
    assert providers.read(content, "eigene.xlsx") is None


def test_workbook_cells_keep_their_text():
    content = _workbook([["a", "b", "c"], [3.95, 12, "x"], [None, True, "ü"]])
    book = excel.load(content)
    assert book.names == ["Sheet", "Notes"]
    assert book.rows("Sheet") == [["a", "b", "c"], ["3.95", "12", "x"], ["", "TRUE", "ü"]]
    assert excel.load(b"PK\x03\x04 not a zip") is None and not excel.is_workbook(b"a;b\n1;2\n")
