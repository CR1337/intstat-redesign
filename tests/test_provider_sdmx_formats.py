"""SDMX-ML (XML) and SDMX-JSON files of Eurostat, the OECD, the IMF and the ILO. No database, offline.

Every sample is a real download (provider_samples/<provider>/SOURCES.md) of the same series as an SDMX-CSV sample next
to it: Eurostat tps00001, the OECD's historical population, the IMF's IL (reserves excluding gold), ILOSTAT's
UNE_DEAP_SEX_AGE_RT (SDMX service) and UNE_2EAP_SEX_AGE_RT_A (the API's SDMX facade). Each must be recognised by its
provider alone and give the same observations (dimensions, codes, periods, values, flags) as the CSV, restricted to
the countries and codes it was downloaded with; SDMX-JSON also the same labels.
"""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui"))

import providers  # noqa: E402
from providers import sdmx, sdmx_json, sdmx_ml  # noqa: E402
from providers.base import ProviderMessage  # noqa: E402

pytestmark = pytest.mark.order(0)

SAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "provider_samples")

ESTAT = ("eurostat", "tps00001", "eurostat/tps00001_sdmx-csv-2.0_labels-name.csv")
OECD = ("oecd", "OECD.ELS.SAE,DSD_POPULATION@DF_POP_HIST", "oecd/pop_hist_csvfilewithlabels.csv")
IMF = ("imf", "IMF:IMF.STA/IL", "imf/il_sdmx-csv-2.0_labels-name.csv")
ILO_DX = ("ilo", "ILO:UNE_DEAP_SEX_AGE_RT", "ilo/UNE_DEAP_SEX_AGE_RT_data_explorer_labels.csv")
ILO_FACADE = ("ilo", "ILO:UNE_2EAP_SEX_AGE_RT", "ilo/UNE_2EAP_SEX_AGE_RT_A_sdmx_facade.csv")

# sample, (provider, dataset code, SDMX-CSV of the same series), file format, whether it carries labels
CASES = [
    ("eurostat/tps00001_sdmx-ml-2.1_generic.xml", ESTAT, "SDMX-ML 2.1 (Generic)", False),
    ("eurostat/tps00001_sdmx-ml-2.1_structurespecific.xml", ESTAT, "SDMX-ML 2.1 (StructureSpecific)", False),
    ("eurostat/tps00001_sdmx-ml-3.0_structurespecific.xml", ESTAT, "SDMX-ML 3.0", False),
    ("oecd/pop_hist_sdmx-ml-2.1_generic.xml", OECD, "SDMX-ML 2.1 (Generic)", False),
    ("oecd/pop_hist_sdmx-ml-2.1_structurespecific.xml", OECD, "SDMX-ML 2.1 (StructureSpecific)", False),
    ("oecd/pop_hist_sdmx-ml-3.0.xml", OECD, "SDMX-ML 3.0", False),
    # SDMX-JSON 1.0 of the OECD names only the data structure, not the dataflow
    ("oecd/pop_hist_sdmx-json-1.0.json", ("oecd", "OECD.ELS.SAE,DSD_POPULATION", OECD[2]), "SDMX-JSON 1.0", True),
    ("oecd/pop_hist_sdmx-json-2.0.json", OECD, "SDMX-JSON 2.0", True),
    ("imf/il_sdmx-ml-2.1_structurespecific.xml", IMF, "SDMX-ML 2.1 (StructureSpecific)", False),
    ("imf/il_sdmx-ml-3.0.xml", IMF, "SDMX-ML 3.0", False),
    ("imf/il_sdmx-json-2.0.json", IMF, "SDMX-JSON 2.0", False),
    ("imf/il_portal_sdmx-2.1_sdmx-ml.xml", IMF, "SDMX-ML 2.1 (StructureSpecific)", False),
    ("imf/il_portal_sdmx-2.1_sdmx-json.json", IMF, "SDMX-JSON 1.0", True),
    ("imf/il_portal_sdmx-3.0_sdmx-ml.xml", IMF, "SDMX-ML 3.0", False),
    ("imf/il_portal_sdmx-3.0_sdmx-json.json", IMF, "SDMX-JSON 2.0", False),
    ("ilo/UNE_DEAP_SEX_AGE_RT_data_explorer_sdmx-ml-2.1_structurespecific.xml", ILO_DX, "SDMX-ML 2.1 (StructureSpecific)", False),
    ("ilo/UNE_DEAP_SEX_AGE_RT_data_explorer_sdmx-ml-2.1_generic.xml", ILO_DX, "SDMX-ML 2.1 (Generic)", False),
    ("ilo/UNE_DEAP_SEX_AGE_RT_data_explorer_format-structurespecificdata.xml", ILO_DX, "SDMX-ML 3.0", False),
    ("ilo/UNE_DEAP_SEX_AGE_RT_data_explorer_sdmx-json-1.0.json", ILO_DX, "SDMX-JSON 1.0", True),
    ("ilo/UNE_DEAP_SEX_AGE_RT_data_explorer_sdmx-json-2.0.json", ILO_DX, "SDMX-JSON 2.0", True),
    ("ilo/UNE_2EAP_SEX_AGE_RT_A_sdmx_facade_sdmx-ml.xml", ILO_FACADE, "SDMX-ML 3.1", False),
    ("ilo/UNE_2EAP_SEX_AGE_RT_A_sdmx_facade_sdmx-json.json", ILO_FACADE, "SDMX-JSON 2.1", False),
    ("ilo/UNE_2EAP_SEX_AGE_RT_A_sdmx_facade_json.json", ILO_FACADE, "JSON (SDMX-CSV 2.0)", True),
]


def _content(relative: str) -> bytes:
    path = os.path.join(SAMPLES, relative)
    if not os.path.exists(path):
        pytest.skip(f"provider_samples/{relative} not there")
    with open(path, "rb") as file:
        return file.read()


def _read(relative: str):
    return providers.read(_content(relative), os.path.basename(relative))


@pytest.mark.parametrize("sample, expected, file_format, labelled", CASES, ids=[c[0] for c in CASES])
def test_sample_is_recognised_by_its_provider_alone(sample, expected, file_format, labelled):
    content = _content(sample)
    name = os.path.basename(sample)
    assert [key for key, module in providers.PROVIDERS.items() if module.detect(content, name)] == [expected[0]]
    dataset = providers.read(content, name)
    assert (dataset.provider, dataset.code, dataset.file_format) == (expected[0], expected[1], file_format)


@pytest.mark.parametrize("sample, expected, file_format, labelled", CASES, ids=[c[0] for c in CASES])
def test_sample_gives_the_observations_of_the_sdmx_csv(sample, expected, file_format, labelled):
    dataset = _read(sample)
    reference = _read(expected[2])
    assert set(dataset.dimensions) == set(reference.dimensions)
    assert dataset.geo == reference.geo
    dimensions = sorted(dataset.dimensions)
    observations = dataset.observations
    assert len(observations) > 0
    # the CSV, cut to the codes and periods the sample was downloaded with
    wanted = reference.observations
    for dimension in dimensions:
        wanted = wanted[wanted[dimension].isin(set(observations[dimension]))]
    wanted = wanted[wanted["period"].isin(set(observations["period"]))]
    got = observations.set_index(dimensions + ["period"]).sort_index()
    wanted = wanted.set_index(dimensions + ["period"]).sort_index()
    assert list(got.index) == list(wanted.index)
    for (value, flag), (expected_value, expected_flag) in zip(got[["value", "flag"]].itertuples(index=False),
                                                              wanted[["value", "flag"]].itertuples(index=False)):
        assert (math.isnan(value) and math.isnan(expected_value)) or math.isclose(value, expected_value, rel_tol=1e-12)
        assert flag == expected_flag
    if labelled:
        for dimension in dimensions:
            for code, label in dataset.codes[dimension].items():
                assert label == reference.codes[dimension][code], (dimension, code)


def test_samples_carry_flags():
    """The flags come through: Eurostat's letters (lower case), the IMF's STATUS B, the ILO's OBS_STATUS U."""
    flags = _read("eurostat/tps00001_sdmx-ml-2.1_structurespecific.xml").observations.set_index(["geo", "period"])["flag"]
    assert flags[("AD", "2018")] == "e" and flags[("DE", "2023")] == "b"
    imf_flags = _read("imf/il_portal_sdmx-3.0_sdmx-json.json").observations.set_index(["country", "period"])["flag"]
    assert imf_flags[("HRV", "2023")] == "B" and imf_flags[("LTU", "2015")] == "B" and imf_flags[("DEU", "2014")] == ""
    ilo = _read("ilo/UNE_DEAP_SEX_AGE_RT_data_explorer_sdmx-json-2.0.json").observations
    assert set(ilo["flag"]) == {"", "U"}
    # OECD's 'A' (normal value) and ILOSTAT's 'R' (real value) are no flags
    assert set(_read("oecd/pop_hist_sdmx-ml-3.0.xml").observations["flag"]) == {""}
    assert "R" not in set(_read("ilo/UNE_2EAP_SEX_AGE_RT_A_sdmx_facade_sdmx-ml.xml").observations["flag"])


def test_structure_specific_series_attributes_are_no_dimensions():
    """The OECD writes DECIMALS, the IMF IFS_FLAG, SCALE … into <Series>: attributes, not dimensions."""
    oecd = sdmx_ml.read(_content("oecd/pop_hist_sdmx-ml-2.1_structurespecific.xml"))
    assert list(oecd.dimensions) == ["ref_area", "measure", "unit_measure", "sex", "age", "time_horiz"]
    imf = sdmx_ml.read(_content("imf/il_sdmx-ml-2.1_structurespecific.xml"))
    assert list(imf.dimensions) == ["country", "indicator", "unit", "frequency"]
    # AllDimensions: the attributes after TIME_PERIOD and OBS_VALUE (SOURCE, DECIMALS …) are none either
    ilo = sdmx_ml.read(_content("ilo/UNE_DEAP_SEX_AGE_RT_data_explorer_sdmx-ml-2.1_structurespecific.xml"))
    assert list(ilo.dimensions) == ["ref_area", "freq", "measure", "sex", "age"]


def test_dataflow_of_messages_that_name_only_the_data_structure():
    """IMF SDMX-ML 3.0 names DSD_IL; the portal's citation, its file name or the structure without DSD_ give IL."""
    content = _content("imf/il_sdmx-ml-3.0.xml")
    identity = sdmx.identify(content)
    assert (identity.agency, identity.flow, identity.flow_kind) == ("IMF.STA", "DSD_IL", "datastructure")
    assert providers.read(content, "dataset_DEFAULT_INTEGRATION_IMF.STA_IL_13.0.1.xml").code == "IMF:IMF.STA/IL"
    # the portal's SDMX-JSON 1.0 names neither; its citation does
    assert sdmx.identify(_content("imf/il_portal_sdmx-2.1_sdmx-json.json")).owner == "IMF"


def test_error_answers_raise_provider_message():
    """Eurostat's error answer (a SOAP fault) saved as a file, and SDMX's own error messages."""
    with pytest.raises(ProviderMessage, match="INDIC_DE=NR"):
        _read("eurostat/tps00001_sdmx-ml_error.xml")
    error = (b'<?xml version="1.0" encoding="UTF-8"?><message:Error xmlns:message="http://www.sdmx.org/resources/'
             b'sdmxml/schemas/v2_1/message" xmlns:common="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/common">'
             b'<message:ErrorMessage code="100"><common:Text xml:lang="en">No Results Found</common:Text>'
             b'</message:ErrorMessage></message:Error>')
    assert sdmx.message_kind(error) == "xml"
    with pytest.raises(ProviderMessage, match="No Results Found"):
        providers.read(error, "error.xml")
    json_error = b'{"meta": {"schema": "sdmx-json"}, "errors": [{"code": 404, "title": "NoRecordsFound"}]}'
    assert sdmx.message_kind(json_error) == "json"
    with pytest.raises(ProviderMessage, match="NoRecordsFound"):
        sdmx_json.read(json_error)


def test_other_files_are_no_sdmx_messages():
    assert sdmx.message_kind(b'<?xml version="1.0"?><html><body>403</body></html>') is None
    assert sdmx.message_kind(b'{"version": "2.0", "class": "dataset"}') is None  # JSON-stat
    assert sdmx.message_kind(b"[{\"ref_area\": \"DEU\"}]") is None
