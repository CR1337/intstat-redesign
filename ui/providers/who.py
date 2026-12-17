"""WHO downloads: the Global Health Observatory's OData JSON and the indicator CSV of data.who.int.

- GHO OData JSON (https://ghoapi.azureedge.net/api/<IndicatorCode>, e.g. WHOSIS_000001, also filtered with
  `$filter=…`): {"@odata.context": "…/api/$metadata#<code>", "value": [rows]}, one row per observation with
  IndicatorCode, SpatialDimType/SpatialDim (COUNTRY: ISO 3166 alpha-3; REGION, WORLDBANKINCOMEGROUP, GLOBAL … are
  aggregates), TimeDim/TimeDimensionValue, up to three breakdowns Dim1Type/Dim1 … Dim3Type/Dim3 (e.g. SEX/SEX_BTSX)
  plus DataSourceDimType/DataSourceDim, Value (text such as '72.4 [70.1-74.6]' or '<500 [<200 - 740]'),
  NumericValue, Low, High, Comments and Date (last change). This is what the API module fetches, and what a person
  gets saving the API's answer from the browser. The GHO website's indicator pages no longer offer data downloads
  (their data tab is a Power BI view exporting only PDF and PNG).
- data.who.int CSV (the *Download* link of an indicator page, https://srhdpeuwpubsa.blob.core.windows.net/whdh/
  DATADOT/INDICATOR/<uuid>_ALL_LATEST.csv): IND_ID, IND_CODE (the GHO code), IND_UUID, IND_PER_CODE, DIM_TIME,
  DIM_TIME_TYPE, DIM_GEO_CODE_M49 (UN M49 numbers: 276 = Germany, 953–958 WHO regions, 1 world), DIM_GEO_CODE_TYPE,
  DIM_PUBLISH_STATE_CODE, IND_NAME, GEO_NAME_SHORT, the breakdowns as DIM_SEX, DIM_AGE … and the value in
  <VALUE_TYPE>_N (AMOUNT_N, RATE_PER_1000_N …) with its bounds in …_NL and …_NU. Always the whole indicator.

Both give the dataset code 'WHO:<IndicatorCode>', countries as ISO alpha-3 codes (M49 numbers are translated) and
aggregates under the GHO's codes (AFR, EUR, WB_HI, GLOBAL …), so a source identifier fits either. data.who.int's
sex codes are translated to the GHO's (TOTAL → SEX_BTSX …); its other breakdowns keep their own codes. The two
platforms are not always on the same release: data.who.int may carry unrounded or older values.

Neither format has observation flags. Values the GHO only states as a bound ('<500') become 500 with the flag '<'.
"""
from __future__ import annotations

import io
import json
import math
import re
from typing import Dict, Optional, Tuple

import pandas as pd

from providers.base import Dataset, ProviderMessage, make_dataset

NAME: str = "WHO"
NAMES: Dict[str, str] = {"de": "WHO", "en": "WHO"}
# the short names a source of this provider may have in quellen
SOURCE_NAMES: Tuple[str, ...] = ("WHO", "GHO", "World Health Organization", "Weltgesundheitsorganisation")
# the GHO's data fall under WHO's terms and conditions for datasets
# (https://www.who.int/about/policies/publishing/data-policy/terms-and-conditions), not under a Creative Commons
# licence; data.who.int publishes its datasets under CC BY 4.0 with additional terms. Name as in lizenzen.name
LICENCE: str = "WHO Data Terms"
# the GHO and data.who.int deliver English labels only
FILE_LANGUAGE: str = "en"
GEO_DIMENSIONS: Tuple[str, ...] = ("country",)
# the GHO has no partner country breakdown
BREAKDOWN_DIMENSIONS: Tuple[str, ...] = ()
# preselected codes: both sexes, all ages, totals (GHO codes; data.who.int's own codes where they differ)
PREFERRED_CODES: Dict[str, Tuple[str, ...]] = {
    "sex": ("SEX_BTSX",),
    "agegroup": ("AGEGROUP_YEARSALL", "AGEGROUP_AGEAll", "AGEGROUP_ALLAges"),
    "wealthquintile": ("WEALTHQUINTILE_TOTL",),
    "wealthdecile": ("WEALTHDECILE_TOTL",),
    "residenceareatype": ("RESIDENCEAREATYPE_TOTL",),
    "educationlevel": ("EDUCATIONLEVEL_TOTL",),
    "pop_wealth_quintile": ("TOTAL",),
    "deg_urb": ("TOTAL",),
}
# the GHO has no observation flags; a value given only as a bound ('<100', '>95') gets one
FLAGS: Dict[str, Tuple[str, str]] = {
    "<": ("Obergrenze: der Wert liegt darunter", "upper bound: the value is below"),
    ">": ("Untergrenze: der Wert liegt darüber", "lower bound: the value is above"),
}
# a bound is no measured value: low reliability
DEFAULT_FOOTNOTES: Dict[str, str] = {"<": "u", ">": "u"}

PREFIX = "WHO:"
COUNTRY_TITLE = "Country, territory or area"
# code for a breakdown a row doesn't have (rows of one indicator with different breakdowns)
NOT_APPLICABLE = "_Z"
# the GHO's breakdown slots: type column, code column
SLOTS: Tuple[Tuple[str, str], ...] = (
    ("Dim1Type", "Dim1"), ("Dim2Type", "Dim2"), ("Dim3Type", "Dim3"), ("DataSourceDimType", "DataSourceDim"),
)
# titles of common GHO dimension types (the API's own list, /api/Dimension, has them all)
DIMENSION_TITLES: Dict[str, str] = {
    "sex": "Sex", "agegroup": "Age Group", "wealthquintile": "Wealth Quintile", "residenceareatype": "Residence Area Type",
    "educationlevel": "Education Level", "datasource": "Data source", "age": "Age",
    "pop_wealth_quintile": "Wealth quintile", "deg_urb": "Degree of urbanisation",
}
SEX_LABELS: Dict[str, str] = {"SEX_BTSX": "Both sexes", "SEX_MLE": "Male", "SEX_FMLE": "Female", "SEX_NOA": "Not applicable"}
# data.who.int's sex codes as the GHO's
DATADOT_SEX: Dict[str, str] = {"TOTAL": "SEX_BTSX", "MALE": "SEX_MLE", "FEMALE": "SEX_FMLE"}

DATADOT_HEADER = re.compile(r"^﻿?\"?IND_ID\"?,\"?IND_CODE\"?,")
DATADOT_FIXED = ("DIM_TIME", "DIM_TIME_TYPE", "DIM_GEO_CODE_M49", "DIM_GEO_CODE_TYPE", "DIM_PUBLISH_STATE_CODE")
VALUE_COLUMN = re.compile(r"^[A-Z0-9_]+_N$")

# UN M49 numbers of the aggregates data.who.int uses, as the GHO's codes
M49_AGGREGATES: Dict[int, str] = {
    1: "GLOBAL", 953: "AFR", 954: "AMR", 955: "SEAR", 956: "EUR", 957: "EMR", 958: "WPR",
    910: "WB_HI", 911: "WB_LI", 912: "WB_LMI", 914: "WB_UMI",
}
# ISO 3166 numeric (= M49) -> alpha-3 of every country and area in WHO's reference list (xmart REF_COUNTRY,
# CODE_ISO_NUMERIC, CODE_ISO_3), December 2026
_M49 = """
4:AFG 8:ALB 12:DZA 16:ASM 20:AND 24:AGO 28:ATG 31:AZE 32:ARG 36:AUS 40:AUT 44:BHS 48:BHR 50:BGD 51:ARM 52:BRB 56:BEL
60:BMU 64:BTN 68:BOL 70:BIH 72:BWA 74:BVT 76:BRA 84:BLZ 86:IOT 90:SLB 92:VGB 96:BRN 100:BGR 104:MMR 108:BDI 112:BLR
116:KHM 120:CMR 124:CAN 132:CPV 136:CYM 140:CAF 144:LKA 148:TCD 152:CHL 156:CHN 158:TWN 162:CXR 166:CCK 170:COL
174:COM 175:MYT 178:COG 180:COD 184:COK 188:CRI 191:HRV 192:CUB 196:CYP 203:CZE 204:BEN 208:DNK 212:DMA 214:DOM
218:ECU 222:SLV 226:GNQ 231:ETH 232:ERI 233:EST 234:FRO 238:FLK 239:SGS 242:FJI 246:FIN 248:ALA 250:FRA 254:GUF
258:PYF 260:ATF 262:DJI 266:GAB 268:GEO 270:GMB 275:PSE 276:DEU 288:GHA 292:GIB 296:KIR 300:GRC 304:GRL 308:GRD
312:GLP 316:GUM 320:GTM 324:GIN 328:GUY 332:HTI 334:HMD 336:VAT 340:HND 344:HKG 348:HUN 352:ISL 356:IND 360:IDN
364:IRN 368:IRQ 372:IRL 376:ISR 380:ITA 384:CIV 388:JAM 392:JPN 398:KAZ 400:JOR 404:KEN 408:PRK 410:KOR 414:KWT
417:KGZ 418:LAO 422:LBN 426:LSO 428:LVA 430:LBR 434:LBY 438:LIE 440:LTU 442:LUX 446:MAC 450:MDG 454:MWI 458:MYS
462:MDV 466:MLI 470:MLT 474:MTQ 478:MRT 480:MUS 484:MEX 492:MCO 496:MNG 498:MDA 499:MNE 500:MSR 504:MAR 508:MOZ
512:OMN 516:NAM 520:NRU 524:NPL 528:NLD 531:CUW 533:ABW 534:SXM 535:BES 540:NCL 548:VUT 554:NZL 558:NIC 562:NER
566:NGA 570:NIU 574:NFK 578:NOR 580:MNP 581:UMI 583:FSM 584:MHL 585:PLW 586:PAK 591:PAN 598:PNG 600:PRY 604:PER
608:PHL 612:PCN 616:POL 620:PRT 624:GNB 626:TLS 630:PRI 634:QAT 638:REU 642:ROU 643:RUS 646:RWA 652:BLM 654:SHN
659:KNA 660:AIA 662:LCA 663:MAF 666:SPM 670:VCT 674:SMR 678:STP 682:SAU 686:SEN 688:SRB 690:SYC 694:SLE 702:SGP
703:SVK 704:VNM 705:SVN 706:SOM 710:ZAF 716:ZWE 724:ESP 728:SSD 729:SDN 732:ESH 740:SUR 744:SJM 748:SWZ 752:SWE
756:CHE 760:SYR 762:TJK 764:THA 768:TGO 772:TKL 776:TON 780:TTO 784:ARE 788:TUN 792:TUR 795:TKM 796:TCA 798:TUV
800:UGA 804:UKR 807:MKD 818:EGY 826:GBR 831:GGY 832:JEY 833:IMN 834:TZA 840:USA 850:VIR 854:BFA 858:URY 860:UZB
862:VEN 876:WLF 882:WSM 887:YEM 894:ZMB
"""
M49_TO_ISO3: Dict[int, str] = {int(n): c for n, c in (pair.split(":") for pair in _M49.split())}
# Kosovo has a WHO code but no ISO number
COUNTRIES = frozenset(M49_TO_ISO3.values()) | {"XKX"}


def country_code(code: str) -> Optional[str]:
    """The ISO alpha-3 code to look the country up by (also from an M49 number); None for regions, income groups,
    the world and former states (the GHO's ME1, SDN736)."""
    code = str(code).strip().upper()
    if code.isdigit():
        return M49_TO_ISO3.get(int(code))
    return code if code in COUNTRIES else None


def dataset_code(indicator: str) -> str:
    """'WHOSIS_000001' -> 'WHO:WHOSIS_000001', the dataset code in source identifiers."""
    return PREFIX + indicator.strip()


def indicator_code(code: str) -> str:
    """'WHO:WHOSIS_000001' (or 'who:whosis_000001') -> 'WHOSIS_000001' (case as given)."""
    code = code.strip()
    return code[len(PREFIX):] if code.upper().startswith(PREFIX) else code


def detect(content: bytes, filename: str) -> bool:
    head = content[:4000].decode("utf-8-sig", errors="replace").lstrip()
    if head.startswith("{"):
        # an indicator's data, not the API's lists (Indicator, Dimension) or another OData service
        return '"@odata.context"' in head and '"SpatialDim"' in head and '"IndicatorCode"' in head
    first_line = head.split("\n", 1)[0]
    return bool(DATADOT_HEADER.match(first_line)) and "DIM_GEO_CODE_M49" in first_line


def read(content: bytes, filename: str) -> Dataset:
    text = content.decode("utf-8-sig", errors="replace")
    if text.lstrip().startswith("{"):
        return _read_odata(json.loads(text))
    return _read_datadot(text)


def _number(text: object) -> Tuple[float, str]:
    """A value text of the GHO without NumericValue: '72.4 [70.1-74.6]' -> 72.4; '<500' -> 500 with flag '<'."""
    match = re.match(r"\s*([<>]?)\s*(-?[\d ]*\.?\d+)", str(text or ""))
    if not match:
        return math.nan, ""
    return float(match.group(2).replace(" ", "")), match.group(1)


def _read_odata(data: dict) -> Dataset:
    if not isinstance(data, dict) or "error" in data:
        error = data.get("error") if isinstance(data, dict) else None
        raise ProviderMessage(str(error.get("message") if isinstance(error, dict) else error or "no data"))
    rows = data.get("value")
    if not isinstance(rows, list):
        raise ValueError("no 'value' list")
    dimensions: Dict[str, str] = {"country": COUNTRY_TITLE}
    records = []
    for row in rows:
        if not isinstance(row, dict) or "SpatialDim" not in row or not {"NumericValue", "Value"} & set(row):
            raise ValueError(f"not an observation: {str(row)[:100]}")
        record = {"country": str(row.get("SpatialDim") or "")}
        for type_column, code_column in SLOTS:
            kind = row.get(type_column)
            if kind:
                dimension = str(kind).lower()
                dimensions.setdefault(dimension, DIMENSION_TITLES.get(dimension, str(kind).capitalize()))
                record[dimension] = str(row.get(code_column) or NOT_APPLICABLE)
        text = str(row.get("Value") or "").strip()
        flag = text[0] if text[:1] in FLAGS else ""
        value = row.get("NumericValue")
        if value is None:
            value, flag = _number(text)
        record["period"] = str(row.get("TimeDimensionValue") or row.get("TimeDim") or "")
        record["value"] = value
        record["flag"] = flag
        records.append(record)
    long = pd.DataFrame(records, columns=list(dimensions) + ["period", "value", "flag"])
    for dimension in dimensions:
        long[dimension] = long[dimension].fillna(NOT_APPLICABLE)
    long["value"] = pd.to_numeric(long["value"], errors="coerce")
    indicators = sorted({str(r.get("IndicatorCode") or "") for r in rows} - {""})
    if not indicators:
        # an empty answer names its indicator only in the context: …/$metadata#WHOSIS_000001
        match = re.search(r"#([A-Za-z0-9_.\-]+)", str(data.get("@odata.context") or ""))
        indicators = [match.group(1)] if match else []
    updated = max((str(r.get("Date") or "")[:10] for r in rows), default="")
    codes = _labels(dimensions)
    dataset = make_dataset("who", GEO_DIMENSIONS, "GHO OData JSON", "", "", updated, dimensions, long, codes)
    if len(indicators) == 1:
        dataset.code = dataset_code(indicators[0])
    return dataset


def _read_datadot(text: str) -> Dataset:
    frame = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    frame.columns = [c.strip() for c in frame.columns]
    value_columns = [c for c in frame.columns if VALUE_COLUMN.match(c) and not c.startswith("DIM_")]
    if not value_columns:
        raise ValueError("no value column (…_N)")
    breakdowns = [c for c in frame.columns if c.startswith("DIM_") and c not in DATADOT_FIXED]
    dimensions: Dict[str, str] = {"country": COUNTRY_TITLE}
    long = pd.DataFrame({"country": frame["DIM_GEO_CODE_M49"].map(_geo)})
    for column in breakdowns:
        dimension = column[len("DIM_"):].lower()
        dimensions[dimension] = DIMENSION_TITLES.get(dimension, dimension.replace("_", " ").capitalize())
        codes = frame[column].str.strip().replace("", NOT_APPLICABLE)
        long[dimension] = codes.map(lambda c: DATADOT_SEX.get(c, c)) if dimension == "sex" else codes
    long["period"] = frame["DIM_TIME"].str.strip()
    long["value"] = pd.to_numeric(frame[value_columns[0]].str.strip(), errors="coerce")
    long["flag"] = ""
    codes = _labels(dimensions)
    codes["country"] = dict(zip(long["country"], frame["GEO_NAME_SHORT"].str.strip()))
    indicators = sorted(set(frame["IND_CODE"].str.strip()) - {""})
    titles = sorted(set(frame["IND_NAME"].str.strip()) - {""})
    dataset = make_dataset("who", GEO_DIMENSIONS, "data.who.int CSV", "", "", "", dimensions, long, codes)
    if len(indicators) == 1:
        dataset.code = dataset_code(indicators[0])
        dataset.title = titles[0] if len(titles) == 1 else ""
    return dataset


def _geo(m49: str) -> str:
    """An M49 number of data.who.int as the GHO's code: ISO alpha-3 for countries, AFR … for aggregates."""
    text = str(m49).strip()
    if not text.isdigit():
        return text
    number = int(text)
    return M49_TO_ISO3.get(number) or M49_AGGREGATES.get(number) or text


def _labels(dimensions: Dict[str, str]) -> Dict[str, Dict[str, str]]:
    """The labels the formats lack: sexes and 'not applicable'."""
    codes: Dict[str, Dict[str, str]] = {d: {NOT_APPLICABLE: "Not applicable"} for d in dimensions if d != "country"}
    if "sex" in codes:
        codes["sex"].update(SEX_LABELS)
    return codes

