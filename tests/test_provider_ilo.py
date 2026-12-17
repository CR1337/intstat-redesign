"""Reading ILOSTAT files and fetching from the ILOSTAT API (against tests/fake_ilo.py). No database, no internet.

The samples are excerpts of real downloads (provider_samples/ilo, see SOURCES.md): UNE_DEAP_SEX_AGE_RT
(unemployment rate by sex and age) from the bulk API and the SDMX service of the Data Explorer, and
UNE_2EAP_SEX_AGE_RT (ILO modelled estimates, with the world X01) in every bulk format.
"""
import gzip
import json
import math
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ui"))
sys.path.insert(0, HERE)

import providers  # noqa: E402
import providers.apis  # noqa: E402
from providers import api, eurostat, eurostat_api, ilo, ilo_api, oecd, oecd_api, worldbank, worldbank_api  # noqa: E402
from test_providers import JSON_STAT, OECD_CSV, SDMX_CSV_1, SDMX_CSV_2_BOTH, SDMX_CSV_2_NAME, TSV, WB_BULK, WB_DATABANK, WB_JSON  # noqa: E402

pytestmark = pytest.mark.order(0)


@pytest.fixture(autouse=True)
def registered(monkeypatch):
    """The provider isn't registered in the shared modules yet."""
    monkeypatch.setitem(providers.PROVIDERS, "ilo", ilo)
    monkeypatch.setitem(providers.apis.API_PROVIDERS, "ilo", ilo_api)


# UNE_DEAP_SEX_AGE_RT: Germany, France; one value flagged U (unreliable)

DEAP_BULK = (
    "ref_area,source,indicator,sex,classif1,time,obs_value,obs_status,note_classif,note_indicator,note_source\n"
    "DEU,BA:2242,UNE_DEAP_SEX_AGE_RT,SEX_T,AGE_YTHADULT_YGE15,2023,2.978,,,,R1:3513\n"
    "DEU,BA:2242,UNE_DEAP_SEX_AGE_RT,SEX_T,AGE_YTHADULT_YGE15,2022,3.098,,,,R1:3513\n"
    "DEU,BA:2242,UNE_DEAP_SEX_AGE_RT,SEX_F,AGE_AGGREGATE_YGE65,2021,1.041,U,,,R1:3513\n"
    "FRA,BA:148,UNE_DEAP_SEX_AGE_RT,SEX_T,AGE_YTHADULT_YGE15,2023,7.335,,,,R1:3513\n"
    "FRA,BA:148,UNE_DEAP_SEX_AGE_RT,SEX_T,AGE_YTHADULT_YGE15,2022,7.303,,,,R1:3513\n"
)
DEAP_SDMX_CODES = (
    "DATAFLOW,REF_AREA,FREQ,MEASURE,SEX,AGE,TIME_PERIOD,OBS_VALUE,OBS_STATUS,UNIT_MEASURE_TYPE,UNIT_MEASURE,UNIT_MULT,"
    "SOURCE,NOTE_SOURCE,NOTE_INDICATOR,NOTE_CLASSIF,DECIMALS,UPPER_BOUND,LOWER_BOUND\n"
    "ILO:DF_UNE_DEAP_SEX_AGE_RT(1.0),DEU,A,UNE_DEAP_RT,SEX_F,AGE_AGGREGATE_YGE65,2021,1.041,U,RT,PT,0,LFS - EU Labour Force Survey,Repository: ILO-STATISTICS - Micro data processing,,,1,,\n"
    "ILO:DF_UNE_DEAP_SEX_AGE_RT(1.0),DEU,A,UNE_DEAP_RT,SEX_T,AGE_YTHADULT_YGE15,2022,3.099,,RT,PT,0,LFS - EU Labour Force Survey,Repository: ILO-STATISTICS - Micro data processing,,,1,,\n"
    "ILO:DF_UNE_DEAP_SEX_AGE_RT(1.0),DEU,A,UNE_DEAP_RT,SEX_T,AGE_YTHADULT_YGE15,2023,2.978,,RT,PT,0,LFS - EU Labour Force Survey,Repository: ILO-STATISTICS - Micro data processing,,,1,,\n"
    "ILO:DF_UNE_DEAP_SEX_AGE_RT(1.0),FRA,A,UNE_DEAP_RT,SEX_T,AGE_YTHADULT_YGE15,2022,7.303,,RT,PT,0,LFS - Enquête sur l'emploi,Repository: ILO-STATISTICS - Micro data processing,,,1,,\n"
    "ILO:DF_UNE_DEAP_SEX_AGE_RT(1.0),FRA,A,UNE_DEAP_RT,SEX_T,AGE_YTHADULT_YGE15,2023,7.335,,RT,PT,0,LFS - Enquête sur l'emploi,Repository: ILO-STATISTICS - Micro data processing,,,1,,\n"
)
_NAME_HEAD = "DATAFLOW,ILO:DF_UNE_DEAP_SEX_AGE_RT(1.0),Unemployment rate by sex and age,I,"
_NAME_MEASURE = "A,Annual,UNE_DEAP_RT,Unemployment rate (previous ILO definition - ICLS13),"
_NAME_TAIL = "RT,Rate,PT,Percentage,0,Units,{src},,Repository: ILO-STATISTICS - Micro data processing,,,,,,1,1,,,,\n"
DEAP_SDMX_NAMES = (
    "STRUCTURE,STRUCTURE_ID,STRUCTURE_NAME,ACTION,REF_AREA,Reference area,FREQ,Frequency,MEASURE,Measure,SEX,Sex,AGE,Age,"
    "TIME_PERIOD,Time period,OBS_VALUE,Observation value,OBS_STATUS,Observation status,UNIT_MEASURE_TYPE,"
    "Unit of measure type,UNIT_MEASURE,Unit of measure,UNIT_MULT,Unit multiplier,SOURCE,Source,NOTE_SOURCE,Source Notes,"
    "NOTE_INDICATOR,Indicator Notes,NOTE_CLASSIF,Classification Notes,DECIMALS,Decimals,UPPER_BOUND,"
    "Upper bound of Observation Value,LOWER_BOUND,Lower bound of Observation Value\n"
    + _NAME_HEAD + "DEU,Germany," + _NAME_MEASURE + "SEX_F,Female,AGE_AGGREGATE_YGE65,65+,2021,,1.041,,U,Unreliable,"
    + _NAME_TAIL.format(src="LFS - EU Labour Force Survey")
    + _NAME_HEAD + "DEU,Germany," + _NAME_MEASURE + "SEX_T,Total,AGE_YTHADULT_YGE15,15+,2022,,3.099,,,,"
    + _NAME_TAIL.format(src="LFS - EU Labour Force Survey")
    + _NAME_HEAD + "DEU,Germany," + _NAME_MEASURE + "SEX_T,Total,AGE_YTHADULT_YGE15,15+,2023,,2.978,,,,"
    + _NAME_TAIL.format(src="LFS - EU Labour Force Survey")
    + _NAME_HEAD + "FRA,France," + _NAME_MEASURE + "SEX_T,Total,AGE_YTHADULT_YGE15,15+,2022,,7.303,,,,"
    + _NAME_TAIL.format(src="LFS - Enquête sur l'emploi")
    + _NAME_HEAD + "FRA,France," + _NAME_MEASURE + "SEX_T,Total,AGE_YTHADULT_YGE15,15+,2023,,7.335,,,,"
    + _NAME_TAIL.format(src="LFS - Enquête sur l'emploi")
)
_BOTH_HEAD = "DATAFLOW,ILO:DF_UNE_DEAP_SEX_AGE_RT(1.0),I,"
_BOTH_MEASURE = "A: Annual,UNE_DEAP_RT: Unemployment rate (previous ILO definition - ICLS13),"
_BOTH_TAIL = "RT: Rate,PT: Percentage,0: Units,{src},Repository: ILO-STATISTICS - Micro data processing,,,1: 1,,\n"
DEAP_SDMX_BOTH = (
    "STRUCTURE,STRUCTURE_ID,ACTION,REF_AREA: Reference area,FREQ: Frequency,MEASURE: Measure,SEX: Sex,AGE: Age,"
    "TIME_PERIOD: Time period,OBS_VALUE,OBS_STATUS: Observation status,UNIT_MEASURE_TYPE: Unit of measure type,"
    "UNIT_MEASURE: Unit of measure,UNIT_MULT: Unit multiplier,SOURCE: Source,NOTE_SOURCE: Source Notes,"
    "NOTE_INDICATOR: Indicator Notes,NOTE_CLASSIF: Classification Notes,DECIMALS: Decimals,"
    "UPPER_BOUND: Upper bound of Observation Value,LOWER_BOUND: Lower bound of Observation Value\n"
    + _BOTH_HEAD + "DEU: Germany," + _BOTH_MEASURE + "SEX_F: Female,AGE_AGGREGATE_YGE65: 65+,2021,1.041,U: Unreliable,"
    + _BOTH_TAIL.format(src="LFS - EU Labour Force Survey")
    + _BOTH_HEAD + "DEU: Germany," + _BOTH_MEASURE + "SEX_T: Total,AGE_YTHADULT_YGE15: 15+,2022,3.099,,"
    + _BOTH_TAIL.format(src="LFS - EU Labour Force Survey")
    + _BOTH_HEAD + "DEU: Germany," + _BOTH_MEASURE + "SEX_T: Total,AGE_YTHADULT_YGE15: 15+,2023,2.978,,"
    + _BOTH_TAIL.format(src="LFS - EU Labour Force Survey")
    + _BOTH_HEAD + "FRA: France," + _BOTH_MEASURE + "SEX_T: Total,AGE_YTHADULT_YGE15: 15+,2022,7.303,,"
    + _BOTH_TAIL.format(src="LFS - Enquête sur l'emploi")
    + _BOTH_HEAD + "FRA: France," + _BOTH_MEASURE + "SEX_T: Total,AGE_YTHADULT_YGE15: 15+,2023,7.335,,"
    + _BOTH_TAIL.format(src="LFS - Enquête sur l'emploi")
)
# the SDMX service rounds a few values differently in the third decimal (DEU 2022: 3.099 against 3.098)
DEAP_EXPECTED = {
    ("DEU", "SEX_T", "AGE_YTHADULT_YGE15", "2022"): (3.098, ""),
    ("DEU", "SEX_T", "AGE_YTHADULT_YGE15", "2023"): (2.978, ""),
    ("DEU", "SEX_F", "AGE_AGGREGATE_YGE65", "2021"): (1.041, "U"),
    ("FRA", "SEX_T", "AGE_YTHADULT_YGE15", "2022"): (7.303, ""),
    ("FRA", "SEX_T", "AGE_YTHADULT_YGE15", "2023"): (7.335, ""),
}

# UNE_2EAP_SEX_AGE_RT: ILO modelled estimates; R marks observed ('real') values, X01 is the world

EAP_CODES = (
    "ref_area,source,indicator,sex,classif1,time,obs_value,obs_status\n"
    "DEU,XA:2165,UNE_2EAP_SEX_AGE_RT,SEX_T,AGE_YTHADULT_YGE15,2025,3.8,R\n"
    "DEU,XA:2165,UNE_2EAP_SEX_AGE_RT,SEX_T,AGE_YTHADULT_YGE15,2024,3.364,R\n"
    "X01,XA:8405,UNE_2EAP_SEX_AGE_RT,SEX_T,AGE_YTHADULT_YGE15,2025,4.952,\n"
    "X01,XA:8405,UNE_2EAP_SEX_AGE_RT,SEX_T,AGE_YTHADULT_YGE15,2024,4.901,\n"
)
_EAP_LABEL = '"Unemployment rate by sex and age -- ILO modelled estimates, Nov. 2026 (%)"'
EAP_BOTH = (
    "ref_area,ref_area.label,source,source.label,indicator,indicator.label,sex,sex.label,classif1,classif1.label,time,"
    "obs_value,obs_status,obs_status.label\n"
    f'DEU,Germany,XA:2165,ILO - Modelled Estimates,UNE_2EAP_SEX_AGE_RT,{_EAP_LABEL},SEX_T,Total,AGE_YTHADULT_YGE15,"Age (Youth, adults): 15+",2025,3.8,R,Real value\n'
    f'DEU,Germany,XA:2165,ILO - Modelled Estimates,UNE_2EAP_SEX_AGE_RT,{_EAP_LABEL},SEX_T,Total,AGE_YTHADULT_YGE15,"Age (Youth, adults): 15+",2024,3.364,R,Real value\n'
    f'X01,World,XA:8405,ILO - Modelled Estimates,UNE_2EAP_SEX_AGE_RT,{_EAP_LABEL},SEX_T,Total,AGE_YTHADULT_YGE15,"Age (Youth, adults): 15+",2025,4.952,,\n'
    f'X01,World,XA:8405,ILO - Modelled Estimates,UNE_2EAP_SEX_AGE_RT,{_EAP_LABEL},SEX_T,Total,AGE_YTHADULT_YGE15,"Age (Youth, adults): 15+",2024,4.901,,\n'
)
EAP_CSV2 = (
    "ref_area;source;indicator;sex;classif1;time;obs_value;obs_status\n"
    "DEU;XA:2165;UNE_2EAP_SEX_AGE_RT;SEX_T;AGE_YTHADULT_YGE15;2025;3,800;R\n"
    "DEU;XA:2165;UNE_2EAP_SEX_AGE_RT;SEX_T;AGE_YTHADULT_YGE15;2024;3,364;R\n"
    "X01;XA:8405;UNE_2EAP_SEX_AGE_RT;SEX_T;AGE_YTHADULT_YGE15;2025;4,952;\n"
    "X01;XA:8405;UNE_2EAP_SEX_AGE_RT;SEX_T;AGE_YTHADULT_YGE15;2024;4,901;\n"
)
EAP_TSV = EAP_CODES.replace(",", "\t")
EAP_JSON = [
    {"ref_area": "DEU", "source": "XA:2165", "indicator": "UNE_2EAP_SEX_AGE_RT", "sex": "SEX_T", "classif1": "AGE_YTHADULT_YGE15", "time": "2025", "obs_value": 3.8, "obs_status": "R"},
    {"ref_area": "DEU", "source": "XA:2165", "indicator": "UNE_2EAP_SEX_AGE_RT", "sex": "SEX_T", "classif1": "AGE_YTHADULT_YGE15", "time": "2024", "obs_value": 3.364, "obs_status": "R"},
    {"ref_area": "X01", "source": "XA:8405", "indicator": "UNE_2EAP_SEX_AGE_RT", "sex": "SEX_T", "classif1": "AGE_YTHADULT_YGE15", "time": "2025", "obs_value": 4.952},
    {"ref_area": "X01", "source": "XA:8405", "indicator": "UNE_2EAP_SEX_AGE_RT", "sex": "SEX_T", "classif1": "AGE_YTHADULT_YGE15", "time": "2024", "obs_value": 4.901},
]
_FACADE_HEAD = ('dataflow,ILO:DF_UNE_2EAP_SEX_AGE_RT_A(1.0),"Unemployment rate by sex and age -- ILO modelled estimates, '
                'Nov. 2026 (%) - Annual",I,')
_FACADE_MID = ("A,Annual,UNE_2EAP_RT,Unemployment rate (ILO modelled estimates),SEX_T,Total,AGE_YTHADULT_YGE15,"
               '"Age (Youth, adults): 15+",')
EAP_FACADE = (
    "STRUCTURE,STRUCTURE_ID,STRUCTURE_NAME,ACTION,REF_AREA,REF_AREA_LABEL,SOURCE,SOURCE_LABEL,FREQ,FREQ_LABEL,MEASURE,"
    "MEASURE_LABEL,SEX,SEX_LABEL,AGE,AGE_LABEL,TIME_PERIOD,OBS_VALUE,OBS_STATUS,OBS_STATUS_LABEL,UNIT_MEASURE,"
    "UNIT_MEASURE_LABEL,UNIT_MULT,UNIT_MULT_LABEL\n"
    + _FACADE_HEAD + "DEU,Germany,XA:2165,ILO - Modelled Estimates," + _FACADE_MID + "2025,3.8,R,Real value,PT,%,0,units\n"
    + _FACADE_HEAD + "DEU,Germany,XA:2165,ILO - Modelled Estimates," + _FACADE_MID + "2024,3.364,R,Real value,PT,%,0,units\n"
    + _FACADE_HEAD + "X01,World,XA:8405,ILO - Modelled Estimates," + _FACADE_MID + "2025,4.952,,,PT,%,0,units\n"
    + _FACADE_HEAD + "X01,World,XA:8405,ILO - Modelled Estimates," + _FACADE_MID + "2024,4.901,,,PT,%,0,units\n"
)
EAP_EXPECTED = {
    ("DEU", "SEX_T", "AGE_YTHADULT_YGE15", "2025"): (3.8, ""),
    ("DEU", "SEX_T", "AGE_YTHADULT_YGE15", "2024"): (3.364, ""),
    ("X01", "SEX_T", "AGE_YTHADULT_YGE15", "2025"): (4.952, ""),
    ("X01", "SEX_T", "AGE_YTHADULT_YGE15", "2024"): (4.901, ""),
}


def _observations(dataset):
    return {(r["ref_area"], r["sex"], r["age"], r["period"]): (r["value"], r["flag"])
            for r in dataset.observations.to_dict("records")}


def _same(found, expected):
    assert set(found) == set(expected)
    for key, (value, flag) in expected.items():
        assert math.isclose(found[key][0], value, abs_tol=0.0015) and found[key][1] == flag, key


@pytest.mark.parametrize("content, filename, file_format, title", [
    (DEAP_BULK, "UNE_DEAP_SEX_AGE_RT_A.csv", "CSV", ""),
    (DEAP_SDMX_CODES, "x.csv", "SDMX-CSV 1.0", ""),
    (DEAP_SDMX_NAMES, "x.csv", "SDMX-CSV 2.0", "Unemployment rate by sex and age"),
    (DEAP_SDMX_BOTH, "x.csv", "SDMX-CSV 2.0", ""),
])
def test_bulk_and_data_explorer_give_the_same_values(content, filename, file_format, title):
    dataset = providers.read(content.encode("utf-8"), filename)
    assert dataset.provider == "ilo" and dataset.file_format == file_format and dataset.title == title
    assert dataset.code == "ILO:UNE_DEAP_SEX_AGE_RT", "without the frequency, without DF_"
    assert list(dataset.dimensions) == ["ref_area", "freq", "sex", "age"], "source and the one measure are no dimensions"
    assert dataset.geo == "ref_area" and dataset.notes == []
    _same(_observations(dataset), DEAP_EXPECTED)


@pytest.mark.parametrize("content, file_format", [
    (EAP_CODES.encode(), "CSV"),
    (gzip.compress(EAP_CODES.encode()), "CSV"),
    (EAP_BOTH.encode(), "CSV"),
    (EAP_CSV2.encode(), "CSV (;)"),
    (EAP_TSV.encode(), "TSV"),
    (json.dumps(EAP_JSON).encode(), "JSON"),
    (EAP_FACADE.encode(), "SDMX-CSV 2.0"),
])
def test_every_bulk_format_gives_the_same_values(content, file_format):
    dataset = providers.read(content, "UNE_2EAP_SEX_AGE_RT_A.x")
    assert dataset.provider == "ilo" and dataset.file_format == file_format
    assert dataset.code == "ILO:UNE_2EAP_SEX_AGE_RT", "the facade's DF_…_A loses DF_ and the frequency"
    assert list(dataset.dimensions) == ["ref_area", "freq", "sex", "age"]
    assert _observations(dataset) == EAP_EXPECTED, "R ('real value') is no flag"


def test_labels_are_kept():
    dataset = providers.read(EAP_BOTH.encode(), "x.csv")
    assert dataset.title == "Unemployment rate by sex and age -- ILO modelled estimates, Nov. 2026 (%)"
    assert dataset.codes["ref_area"] == {"DEU": "Germany", "X01": "World"}
    assert dataset.codes["age"]["AGE_YTHADULT_YGE15"] == "Age (Youth, adults): 15+"
    assert dataset.codes["freq"] == {"A": "Annual"} and dataset.dimensions["age"] == "Age"
    names = providers.read(DEAP_SDMX_NAMES.encode(), "x.csv")
    assert names.codes["sex"] == {"SEX_F": "Female", "SEX_T": "Total"} and names.dimensions["ref_area"] == "Reference area"


def test_other_providers_and_ilostat_dont_claim_each_others_files():
    mine = [DEAP_BULK, DEAP_SDMX_CODES, DEAP_SDMX_NAMES, DEAP_SDMX_BOTH, EAP_BOTH, EAP_CSV2, EAP_TSV,
            json.dumps(EAP_JSON), EAP_FACADE]
    for text in mine:
        content = text.encode("utf-8")
        assert ilo.detect(content, "x.csv")
        assert not any(m.detect(content, "x.csv") for m in (eurostat, oecd, worldbank)), text[:60]
    others = [TSV, SDMX_CSV_1, SDMX_CSV_2_BOTH, SDMX_CSV_2_NAME, json.dumps(JSON_STAT), OECD_CSV, WB_BULK,
              WB_DATABANK, json.dumps(WB_JSON)]
    for text in others:
        assert not ilo.detect(text.encode("utf-8"), "x.csv"), text[:60]
    assert not ilo.detect(b"Land;Jahr;Wert\nDeutschland;2024;1\n", "x.csv")
    # labels only (type=label): no codes to match countries by, so it is an ordinary file
    assert not ilo.detect(b"ref_area.label,source.label,indicator.label,time,obs_value\nGermany,LFS,x,2024,1\n", "x.csv")


def test_country_codes_and_aggregates():
    assert ilo.country_code("DEU") == "DEU" and ilo.country_code(" fra ") == "FRA"
    assert ilo.country_code("KOS") == "XKX", "Kosovo"
    for aggregate in ("X01", "X06", "X98", "XA1"):
        assert ilo.country_code(aggregate) is None
    assert ilo.country_code("CBR_BRT_DEU") == "DEU", "country of birth"
    assert ilo.country_code("CCT_CTZ_TUR") == "TUR"
    for rest in ("CBR_BRT_TOTAL", "CBR_BRT_X", "CCT_CTZ_XASIA", "SEX_T", "EU27"):
        assert ilo.country_code(rest) is None


def test_flags_and_footnotes():
    assert set(ilo.DEFAULT_FOOTNOTES) <= set(ilo.FLAGS)
    assert ilo.DEFAULT_FOOTNOTES == {"B": "b", "I": "s", "M": "s", "U": "u"}
    assert all(len(texts) == 2 and all(texts) for texts in ilo.FLAGS.values())
    dataset = providers.read(DEAP_BULK.encode(), "x.csv")
    long = providers.to_long(dataset, {"freq": "A", "sex": "SEX_F", "age": "AGE_AGGREGATE_YGE65"})
    assert list(long["flag"]) == ["U"] and providers.flags_in(long) == ["U"]


def test_to_long_and_defaults():
    dataset = providers.read(EAP_BOTH.encode(), "x.csv")
    choices = {d: dataset.default_code(d) for d in dataset.choice_dimensions()}
    assert choices == {"freq": "A", "sex": "SEX_T", "age": "AGE_YTHADULT_YGE15"}
    long = providers.to_long(dataset, choices)
    assert list(long["match_key"]) == ["DEU", "DEU", None, None]
    assert list(long["problem"]) == ["", "", "aggregate", "aggregate"]
    assert long.iloc[0]["country_raw"] == "DEU – Germany" and long.iloc[0]["value_raw"] == "3.8"
    assert providers.countries_in(dataset) == [("DEU – Germany", "DEU"), ("X01 – World", None)]


def test_classifications_are_named_by_their_type():
    text = ("ref_area,source,indicator,sex,classif1,classif2,time,obs_value,obs_status,note_classif,note_indicator,note_source\n"
            "DEU,BA:2242,EAP_DWAP_SEX_AGE_GEO_RT,SEX_T,AGE_YTHADULT_YGE15,GEO_COV_NAT,2025,61.667,,,,R1:2384\n"
            "DEU,BA:2242,EAP_DWAP_SEX_AGE_GEO_RT,SEX_T,AGE_YTHADULT_YGE15,GEO_COV_RUR,2025,62.173,,,,R1:2384\n")
    dataset = providers.read(text.encode(), "x.csv")
    assert list(dataset.dimensions) == ["ref_area", "freq", "sex", "age", "geo"]
    assert dataset.default_code("geo") == "GEO_COV_NAT"
    quarterly = providers.read(DEAP_BULK.replace(",2023,", ",2023Q1,").encode(), "x.csv")
    assert set(quarterly.codes["freq"]) == {"A", "Q"} and "not_annual" in quarterly.notes


def test_references_and_owners():
    dataset = providers.read(DEAP_BULK.encode(), "x.csv")
    choices = {"freq": "A", "sex": "SEX_T", "age": "AGE_YTHADULT_YGE15"}
    reference = providers.reference(dataset, choices)
    assert reference == "ILO:UNE_DEAP_SEX_AGE_RT?age=AGE_YTHADULT_YGE15&sex=SEX_T", "one frequency: no choice"
    code, parsed = providers.parse_reference(reference)
    assert code == "ilo:une_deap_sex_age_rt"
    assert providers.indicator_for(dataset, {4: reference, 5: "ILO:OTHER_X?sex=SEX_T"}, choices) == 4
    # the same identifier finds the indicator in the Data Explorer's file
    explorer = providers.read(DEAP_SDMX_BOTH.encode(), "x.csv")
    assert providers.indicator_for(explorer, {4: reference}, choices) == 4
    assert ilo_api.owns(code) and ilo_api.owns("ILO:UNE_DEAP_SEX_AGE_RT")
    for other in (eurostat_api, oecd_api, worldbank_api):
        assert not other.owns(code), other.NAME
    assert not ilo_api.owns("nama_10_gdp") and not ilo_api.owns("sp.pop.totl") and not ilo_api.owns("oecd.x,df")


# the ILOSTAT API, against the local stand-in

@pytest.fixture
def fake_ilo(monkeypatch):
    from fake_ilo import FakeIlo, employment_by_activity, unemployment

    fake = FakeIlo({"UNE_DEAP_SEX_AGE_RT": unemployment(), "EMP_TEMP_SEX_ECO_NB": employment_by_activity()}).start()
    monkeypatch.setenv("INTSTAT_ILO_API", fake.url)
    api._catalogues.clear()
    ilo_api._structures.clear()
    yield fake
    fake.stop()
    api._catalogues.clear()
    ilo_api._structures.clear()


def test_api_catalogue_search_and_topics(fake_ilo):
    table = ilo_api.catalogue("de")
    assert list(table["code"]) == ["ILO:EMP_TEMP_SEX_ECO_NB", "ILO:UNE_DEAP_SEX_AGE_RT"], "one entry per indicator"
    row = table.set_index("code").loc["ILO:UNE_DEAP_SEX_AGE_RT"]
    assert row["title"] == "Unemployment rate by sex and age (%)", "no German: English"
    assert row["topics"] == [("Unemployment and labour underutilization", "Labour Force Statistics (LFS)")]
    assert (row["start"], row["end"], row["updated"], row["values"]) == ("1947", "2029", "2026-12-06", 6), "annual row"
    assert list(api.topic_tree(table)) == ["Employment", "Unemployment and labour underutilization"]
    assert list(api.search(table, "ilo:une_deap")["code"]) == ["ILO:UNE_DEAP_SEX_AGE_RT"]
    assert list(api.search(table, "unemployment AGE")["code"]) == ["ILO:UNE_DEAP_SEX_AGE_RT"]
    assert ilo_api.catalogue("fr").set_index("code").loc["ILO:UNE_DEAP_SEX_AGE_RT", "title"] == "Taux de chômage par sexe et âge (%)"
    assert ilo_api.CATALOGUE_HAS_SIZES and ilo_api.LANGUAGES[0] == "en"


def test_api_structure_and_estimate(fake_ilo):
    struct = ilo_api.structure("ilo:une_deap_sex_age_rt", "de")
    assert struct.code == "ILO:UNE_DEAP_SEX_AGE_RT" and struct.geo == "ref_area"
    assert list(struct.dimensions) == ["ref_area", "freq", "sex", "age"]
    assert struct.codes["freq"] == {"A": "Annual", "Q": "Quarterly"}
    assert set(struct.codes["ref_area"]) == {"DEU", "FRA", "X01"}
    assert struct.default_codes("freq") == ["A"] and struct.default_codes("sex") == ["SEX_T"]
    assert struct.default_codes("age") == ["AGE_YTHADULT_YGE15"]
    eco = ilo_api.structure("ILO:EMP_TEMP_SEX_ECO_NB", "en")
    assert list(eco.dimensions) == ["ref_area", "freq", "sex", "eco"]
    choices = {"freq": ["A"], "sex": ["SEX_T"], "age": ["AGE_YTHADULT_YGE15"], "ref_area": ["DEU", "FRA"]}
    assert ilo_api.estimate(struct, choices, "1947", "2029", 2020) == 2 * 10
    assert ilo_api.estimate(struct, choices, "", "", None) is None


def test_api_fetch_gives_the_same_dataset_as_a_file(fake_ilo):
    choices = {"freq": ["A"], "sex": ["SEX_T"], "age": ["AGE_YTHADULT_YGE15"]}
    fetched = ilo_api.fetch("ILO:UNE_DEAP_SEX_AGE_RT", choices, 2022, "fr")
    request = fake_ilo.requests[-1]
    assert request.startswith("/data/indicator/?id=UNE_DEAP_SEX_AGE_RT_A&format=.csv&type=both&lang=fr")
    assert "timefrom=2022" in request and "sex=SEX_T" in request and "classif1=AGE_YTHADULT_YGE15" in request
    assert fetched.provider == "ilo" and fetched.code == "ILO:UNE_DEAP_SEX_AGE_RT" and fetched.language == "fr"
    assert fetched.title == "Taux de chômage par sexe et âge (%)" and fetched.origin.startswith(fake_ilo.url)
    assert fetched.filters == choices and fetched.notes == []
    file = providers.read(DEAP_BULK.encode(), "x.csv")
    series = {"freq": "A", "sex": "SEX_T", "age": "AGE_YTHADULT_YGE15"}
    long = providers.to_long(fetched, series)
    from_file = providers.to_long(file, series)
    countries = long[long["problem"] == ""]
    assert sorted(zip(countries["match_key"], countries["year_raw"], countries["value_raw"])) == sorted(
        zip(from_file["match_key"], from_file["year_raw"], from_file["value_raw"]))
    assert list(long.loc[long["problem"] == "aggregate", "country_raw"]) == ["X01 – World"]
    assert providers.reference(fetched, series) == "ILO:UNE_DEAP_SEX_AGE_RT?age=AGE_YTHADULT_YGE15&freq=A&sex=SEX_T"

    # countries are filtered; without a frequency every one is fetched and joined
    both = ilo_api.fetch("ILO:UNE_DEAP_SEX_AGE_RT", {"ref_area": ["DEU"], "sex": ["SEX_T"]}, 2022, "en")
    assert "ref_area=DEU" in fake_ilo.requests[-1] and "UNE_DEAP_SEX_AGE_RT_Q" in fake_ilo.requests[-1]
    assert set(both.codes["freq"]) == {"A", "Q"} and set(both.observations["period"]) == {"2022", "2023", "2026Q3"}


def test_api_errors(fake_ilo, monkeypatch):
    with pytest.raises(api.ApiError):
        ilo_api.structure("ILO:NOPE_X", "de")
    with pytest.raises(api.ApiError):
        ilo_api.structure("ILO:bad code; drop", "de")
    with pytest.raises(api.ApiError):
        ilo_api.fetch("ILO:UNE_DEAP_SEX_AGE_RT", {"freq": ["W"]}, None, "de")
    with pytest.raises(api.NoData):
        ilo_api.fetch("ILO:UNE_DEAP_SEX_AGE_RT", {"freq": ["A"], "ref_area": ["DEU"]}, 2040, "de")
    # an id the API refuses: its own message
    structure = ilo_api.structure("ILO:UNE_DEAP_SEX_AGE_RT", "de")
    answer = fake_ilo.answer
    monkeypatch.setattr(fake_ilo, "answer", lambda path: answer(path.replace("UNE_DEAP_SEX_AGE_RT_A", "GONE_A")))
    with pytest.raises(api.ApiError, match="invalid dataset id=GONE_A"):
        ilo_api.fetch(structure.code, {"freq": ["A"]}, None, "de")


def test_api_unreachable(monkeypatch):
    monkeypatch.setenv("INTSTAT_ILO_API", "http://127.0.0.1:9")
    api._catalogues.clear()
    with pytest.raises(api.ApiError):
        ilo_api.catalogue("en")
    api._catalogues.clear()


def test_changed_answers_become_format_errors(fake_ilo, monkeypatch):
    answer = fake_ilo.answer
    monkeypatch.setattr(fake_ilo, "answer", lambda path: (200, "text/html", b"<html>maintenance</html>"))
    with pytest.raises(api.FormatChanged):
        ilo_api.catalogue("de")
    monkeypatch.setattr(fake_ilo, "answer", lambda path: (200, "text/csv", b"id,indicator,indicator.label,freq\n"))
    with pytest.raises(api.FormatChanged, match="empty catalogue"):
        ilo_api.catalogue("de")

    monkeypatch.setattr(fake_ilo, "answer", answer)
    ilo_api.structure("ILO:UNE_DEAP_SEX_AGE_RT", "de")  # kept, so only the data answer changes below
    monkeypatch.setattr(fake_ilo, "answer", lambda path: (200, "text/csv", b"country,year,value\nDEU,2025,1\n")
                        if path.startswith("/data/") else answer(path))
    with pytest.raises(api.FormatChanged):
        ilo_api.fetch("ILO:UNE_DEAP_SEX_AGE_RT", {"freq": ["A"]}, 2022, "de")
