"""FAOSTAT downloads (FAO, Food and Agriculture Organization of the United Nations): normalized and wide bulk CSV, and
the website's CSV download.

FAOSTAT's datasets are its *domains*, e.g. QCL (crops and livestock products) or RL (land use). Every format has one
pair of columns per dimension, a code and a label ('Element Code', 'Element'), sometimes the code in a second scheme
too ('Area Code (M49)', 'Item Code (CPC)'):
- Bulk, normalized (https://bulks-faostat.fao.org/production/<Name>_E_All_Data_(Normalized).zip, listed in
  datasets_E.json): a ZIP with '<Name>_E_All_Data_(Normalized).csv' and code lists (AreaCodes, Elements, ItemCodes,
  Flags …). 'Area Code, Area Code (M49), Area, Item Code, Item Code (CPC), Item, Element Code, Element, Year Code, Year,
  Unit, Value, Flag, Note'; codes in the second scheme start with an apostrophe ("'004"). A few older domains are
  in Windows-1252, not UTF-8.
- Bulk, wide (the same address without '_(Normalized)'): one line per series, the years as columns Y1961, Y1961F
  (flag), Y1961N (note) …; the ZIP also holds a '…_NOFLAG.csv' without flags.
- Website download (www.fao.org/faostat/en/#data/<domain> → Download data → CSV): 'Domain Code, Domain, Area Code
  (M49), Area, Element Code, Element, Item Code (CPC), Item, Year Code, Year, Unit, Value, Flag, Flag Description,
  Note', with a byte order mark; the M49 codes sometimes without leading zeros ('4').
Domains about surveys (HCES, MDDW, RLIS, HS) have no areas and years and are not read. 'Year' can be a range of three
years ('2000-2002', Year Code 20002002); monthly domains (CP, PE, PP, ET) keep 'Months' as a dimension with
'Annual value' (7021) or 'Meteorological year' (7020) preselected.

Countries are kept as M49 codes ('004'), the scheme of the website download and of the bulk files; country_code turns
them into ISO 3166 alpha-3. FAO's regions and groups (World 001, Africa 002, European Union 097, LIFDCs 901 …), China
as FAO counts it (159: mainland, Hong Kong, Macao and Taiwan) and former countries (USSR, Yugoslav SFR, Sudan (former)
…) are aggregates. The dataset code is 'FAO:<domain>', e.g. 'FAO:QCL'.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

from providers.base import Dataset, make_dataset

NAME: str = "FAO"
# the short names a source of this provider may have in quellen
SOURCE_NAMES: Tuple[str, ...] = ("FAO", "FAOSTAT")
# FAOSTAT is published under CC BY 4.0 (FAO Statistical Database Terms of Use); name as in lizenzen.name
LICENCE: str = "CC BY 4.0"
# the language of the labels in downloaded files (the English bulk files and website)
FILE_LANGUAGE: str = "en"
PREFIX: str = "FAO:"
# the reporting countries: 'Area' in most domains, the reporter in the trade matrices, the recipient of food aid
GEO_DIMENSIONS: Tuple[str, ...] = ("area", "reporter_country", "recipient_country")
# the partner of the detailed trade matrices (TM, RFM)
BREAKDOWN_DIMENSIONS: Tuple[str, ...] = ("partner_country",)
# preselected codes: annual values of monthly domains, both sexes
PREFERRED_CODES: Dict[str, Tuple[str, ...]] = {
    "months": ("7021", "7020"),
    "sex": ("1",),
}

# the flags of FAOSTAT's Flags.csv files (A = official figure has no flag)
FLAGS: Dict[str, Tuple[str, str]] = {
    "B": ("Bruch in der Zeitreihe", "time series break"),
    "E": ("geschätzt", "estimated value"),
    "F": ("Prognose", "forecast value"),
    "I": ("imputiert", "imputed value"),
    "L": ("fehlt, nicht erhoben", "missing value, data exist but were not collected"),
    "M": ("fehlt, kann nicht vorliegen", "missing value, data cannot exist"),
    "O": ("fehlt", "missing value"),
    "P": ("vorläufig", "provisional value"),
    "Q": ("fehlt, unterdrückt", "missing value, suppressed"),
    "U": ("geringe Zuverlässigkeit", "low reliability"),
    "X": ("von einer internationalen Organisation", "figure from international organizations"),
}
DEFAULT_FOOTNOTES: Dict[str, str] = {"B": "b", "E": "s", "I": "s", "F": "p", "P": "v", "U": "u"}
NORMAL = "A"

# UN M49 code, ISO 3166 alpha-2 and alpha-3, FAO area code ('-' if FAOSTAT has none), from the M49 overview of the UN
# Statistics Division (https://unstats.un.org/unsd/methodology/m49/overview/) and FAOSTAT's AreaCodes.csv files
COUNTRY_TABLE = """
    004 AF AFG 2  008 AL ALB 3  010 AQ ATA 30  012 DZ DZA 4  016 AS ASM 5  020 AD AND 6
    024 AO AGO 7  028 AG ATG 8  031 AZ AZE 52  032 AR ARG 9  036 AU AUS 10  040 AT AUT 11
    044 BS BHS 12  048 BH BHR 13  050 BD BGD 16  051 AM ARM 1  052 BB BRB 14  056 BE BEL 255
    060 BM BMU 17  064 BT BTN 18  068 BO BOL 19  070 BA BIH 80  072 BW BWA 20  074 BV BVT 31
    076 BR BRA 21  084 BZ BLZ 23  086 IO IOT 24  090 SB SLB 25  092 VG VGB 239  096 BN BRN 26
    100 BG BGR 27  104 MM MMR 28  108 BI BDI 29  112 BY BLR 57  116 KH KHM 115  120 CM CMR 32
    124 CA CAN 33  132 CV CPV 35  136 KY CYM 36  140 CF CAF 37  144 LK LKA 38  148 TD TCD 39
    152 CL CHL 40  156 CN CHN 41  162 CX CXR 42  166 CC CCK 43  170 CO COL 44  174 KM COM 45
    175 YT MYT 270  178 CG COG 46  180 CD COD 250  184 CK COK 47  188 CR CRI 48  191 HR HRV 98
    192 CU CUB 49  196 CY CYP 50  203 CZ CZE 167  204 BJ BEN 53  208 DK DNK 54  212 DM DMA 55
    214 DO DOM 56  218 EC ECU 58  222 SV SLV 60  226 GQ GNQ 61  231 ET ETH 238  232 ER ERI 178
    233 EE EST 63  234 FO FRO 64  238 FK FLK 65  239 GS SGS 271  242 FJ FJI 66  246 FI FIN 67
    248 AX ALA 284  250 FR FRA 68  254 GF GUF 69  258 PF PYF 70  260 TF ATF 71  262 DJ DJI 72
    266 GA GAB 74  268 GE GEO 73  270 GM GMB 75  275 PS PSE 299  276 DE DEU 79  288 GH GHA 81
    292 GI GIB 82  296 KI KIR 83  300 GR GRC 84  304 GL GRL 85  308 GD GRD 86  312 GP GLP 87
    316 GU GUM 88  320 GT GTM 89  324 GN GIN 90  328 GY GUY 91  332 HT HTI 93  334 HM HMD 92
    336 VA VAT 94  340 HN HND 95  344 HK HKG 96  348 HU HUN 97  352 IS ISL 99  356 IN IND 100
    360 ID IDN 101  364 IR IRN 102  368 IQ IRQ 103  372 IE IRL 104  376 IL ISR 105  380 IT ITA 106
    384 CI CIV 107  388 JM JAM 109  392 JP JPN 110  398 KZ KAZ 108  400 JO JOR 112  404 KE KEN 114
    408 KP PRK 116  410 KR KOR 117  414 KW KWT 118  417 KG KGZ 113  418 LA LAO 120  422 LB LBN 121
    426 LS LSO 122  428 LV LVA 119  430 LR LBR 123  434 LY LBY 124  438 LI LIE 125  440 LT LTU 126
    442 LU LUX 256  446 MO MAC 128  450 MG MDG 129  454 MW MWI 130  458 MY MYS 131  462 MV MDV 132
    466 ML MLI 133  470 MT MLT 134  474 MQ MTQ 135  478 MR MRT 136  480 MU MUS 137  484 MX MEX 138
    492 MC MCO 140  496 MN MNG 141  498 MD MDA 146  499 ME MNE 273  500 MS MSR 142  504 MA MAR 143
    508 MZ MOZ 144  512 OM OMN 221  516 NA NAM 147  520 NR NRU 148  524 NP NPL 149  528 NL NLD 150
    531 CW CUW 279  533 AW ABW 22  534 SX SXM 280  535 BQ BES 278  540 NC NCL 153  548 VU VUT 155
    554 NZ NZL 156  558 NI NIC 157  562 NE NER 158  566 NG NGA 159  570 NU NIU 160  574 NF NFK 161
    578 NO NOR 162  580 MP MNP 163  581 UM UMI 232  583 FM FSM 145  584 MH MHL 127  585 PW PLW 180
    586 PK PAK 165  591 PA PAN 166  598 PG PNG 168  600 PY PRY 169  604 PE PER 170  608 PH PHL 171
    612 PN PCN 172  616 PL POL 173  620 PT PRT 174  624 GW GNB 175  626 TL TLS 176  630 PR PRI 177
    634 QA QAT 179  638 RE REU 182  642 RO ROU 183  643 RU RUS 185  646 RW RWA 184  652 BL BLM 282
    654 SH SHN 187  659 KN KNA 188  660 AI AIA 258  662 LC LCA 189  663 MF MAF 281  666 PM SPM 190
    670 VC VCT 191  674 SM SMR 192  678 ST STP 193  682 SA SAU 194  686 SN SEN 195  688 RS SRB 272
    690 SC SYC 196  694 SL SLE 197  702 SG SGP 200  703 SK SVK 199  704 VN VNM 237  705 SI SVN 198
    706 SO SOM 201  710 ZA ZAF 202  716 ZW ZWE 181  724 ES ESP 203  728 SS SSD 277  729 SD SDN 276
    732 EH ESH 205  740 SR SUR 207  744 SJ SJM 260  748 SZ SWZ 209  752 SE SWE 210  756 CH CHE 211
    760 SY SYR 212  762 TJ TJK 208  764 TH THA 216  768 TG TGO 217  772 TK TKL 218  776 TO TON 219
    780 TT TTO 220  784 AE ARE 225  788 TN TUN 222  792 TR TUR 223  795 TM TKM 213  796 TC TCA 224
    798 TV TUV 227  800 UG UGA 226  804 UA UKR 230  807 MK MKD 154  818 EG EGY 59  826 GB GBR 229
    831 GG GGY 274  832 JE JEY 283  833 IM IMN 264  834 TZ TZA 215  840 US USA 231  850 VI VIR 240
    854 BF BFA 233  858 UY URY 234  860 UZ UZB 235  862 VE VEN 236  876 WF WLF 243  882 WS WSM 244
    887 YE YEM 249  894 ZM ZMB 251
"""
# areas with an ISO code but without one in M49: Taiwan (in FAOSTAT 'China; Taiwan Province of') and, like the World
# Bank's CHI, the Channel Islands
EXTRA_COUNTRIES = """
    158 TW TWN 214  830 -- CHI 259
"""


def _table() -> Tuple[Dict[str, str], Dict[str, str], Dict[str, str]]:
    m49, iso2, fao = {}, {}, {}
    words = (COUNTRY_TABLE + EXTRA_COUNTRIES).split()
    for code, alpha2, alpha3, fao_code in zip(words[0::4], words[1::4], words[2::4], words[3::4]):
        m49[code] = alpha3
        if alpha2 != "--":
            iso2[alpha2] = alpha3
        if fao_code != "-":
            fao[fao_code] = code
    return m49, iso2, fao


M49_TO_ISO3, ISO2_TO_ISO3, FAO_TO_M49 = _table()
ISO3_CODES = frozenset(M49_TO_ISO3.values())

# bulk file names (without '_E_All_Data…') -> domain, from datasets_E.json; for files named otherwise the name is used
BULK_FILES: Dict[str, str] = {stem: domain for domain, stem in zip(*[iter("""
    AE ASTI_Expenditures AF ASTI_Researchers BE Environment_Bioenergy CAHD Cost_Affordability_Healthy_Diet_(CoAHD)
    CB CommodityBalances_(non-food)_(2010-) CBH CommodityBalances_(non-food)_(-2013_old_methodology)
    CP ConsumerPriceIndices CS Investment_CapitalStock EA Development_Assistance_to_Agriculture
    EI Environment_Emissions_intensities EK Environment_LivestockPatterns EM Climate_change_Emissions_indicators
    EMN Environment_LivestockManure ESB Environment_Cropland_nutrient_budget ET Environment_Temperature_change
    FA Food_Aid_Shipments_WFP FBS FoodBalanceSheets FBSH FoodBalanceSheetsHistoric
    FDI Investment_ForeignDirectInvestment FDIQ Individual_Quantitative_Dietary_Data_Food_and_Diet FO Forestry
    FOP Forestry_Pulp_Paper_Survey FS Food_Security_Data FT Forestry_Trade_Flows GCE Emissions_crops
    GF Emissions_Land_Use_Forests GFDI Value_shares_industry_primary_factors GI Emissions_Land_Use_Fires
    GLE Emissions_livestock GN Emissions_Agriculture_Energy GPP Emissions_Pre_Post_Production GT Emissions_Totals
    GV Emissions_Drained_Organic_Soils HCES Household_Consumption_and_Expenditure_Surveys_Food_and_Diet
    HS Indicators_from_Household_Surveys IC Investment_CreditAgriculture IG Investment_GovernmentExpenditure
    LC Environment_LandCover MDDW Minimum_Dietary_Diversity_for_Women_(MDD-W)_Food_and_Diet
    MK Macro-Statistics_Key_Indicators OA Population OEA Employment_Indicators_Agriculture
    OER Employment_Indicators_Rural PA PricesArchive PD Deflators PE Exchange_rate PP Prices
    QCL Production_Crops_Livestock QI Production_Indices QV Value_of_Production RA Inputs_FertilizersArchive
    RFB Inputs_FertilizersProduct RFM Fertilizers_DetailedTradeMatrix RFN Inputs_FertilizersNutrient RL Inputs_LandUse
    RLIS Rural_Livelihoods_Indicators RM Investment_Machinery RP Inputs_Pesticides_Use RT Inputs_Pesticides_Trade
    RY Investment_MachineryArchive SCL SUA_Crops_Livestock SDGB SDG_BulkDownloads
    SUA Supply_Utilization_Accounts_Food_and_Diet SXS Suite_of_gender_indicators TCL Trade_CropsLivestock
    TCLI Trade_CropsLivestockIndicators TI Trade_Indices TM Trade_DetailedTradeMatrix WCAD World_Census_Agriculture
""".split())] * 2)}
BULK_SUFFIX = re.compile(r"_[EFS]_All_Data(_\(Normalized\)|_NOFLAG)?$", re.I)

CODE_COLUMN = re.compile(r"^(?P<base>.+?) [Cc]ode(?: \((?P<scheme>[^)]+)\))?$")
WIDE_YEAR = re.compile(r"^Y(\d{4}(?:\d{4})?)$")
# columns that are no dimension
OTHER_COLUMNS = ("Domain Code", "Domain", "Unit", "Value", "Flag", "Flag Description", "Note")
PERIOD_BASES = ("Year", "Census Year")
# which of several code columns of a dimension is used: M49 for areas (as in the website download), CPC for items
SCHEMES = ("M49", "ISO3", "ISO2", "CPC", "")
GEO_BASES = ("area", "reporter_country", "recipient_country", "partner_country")
COUNTRY_SCHEMES = ("M49", "ISO3", "ISO2")


@dataclass
class Group:
    """One dimension of a FAOSTAT file: its id, title and the columns of its code and label."""
    id: str
    title: str
    code_column: str
    scheme: str  # 'M49', 'CPC' … or '' for FAO's own code
    label_column: Optional[str] = None


@dataclass
class Layout:
    """The columns of a FAOSTAT file."""
    groups: List[Group] = field(default_factory=list)
    period_code: Optional[str] = None
    period_label: Optional[str] = None
    wide: List[str] = field(default_factory=list)  # Y1961 … in the wide bulk file
    domain: bool = False  # website download: Domain Code, Domain

    @property
    def geo(self) -> Optional[str]:
        return next((g.id for g in self.groups if g.id in GEO_DIMENSIONS), None)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


def layout(header: Sequence[str]) -> Layout:
    """The dimensions of a header: code columns ('<X> Code', '<X> Code (<scheme>)') and the label column after them."""
    header = [h.strip() for h in header]
    result = Layout(domain="Domain Code" in header)
    i = 0
    while i < len(header):
        match = CODE_COLUMN.match(header[i])
        if header[i] in OTHER_COLUMNS or not match:
            if WIDE_YEAR.match(header[i]):
                result.wide.append(header[i])
            i += 1
            continue
        base = match.group("base")
        codes: Dict[str, str] = {}
        while i < len(header) and (m := CODE_COLUMN.match(header[i])) and m.group("base") == base:
            codes[(m.group("scheme") or "").strip()] = header[i]
            i += 1
        label = None
        if i < len(header) and header[i] not in OTHER_COLUMNS and not CODE_COLUMN.match(header[i]) \
                and not WIDE_YEAR.match(header[i]):
            label = header[i]
            i += 1
        if base in PERIOD_BASES:
            result.period_code, result.period_label = codes.get("") or next(iter(codes.values())), label
            continue
        scheme = next((s for s in SCHEMES if s in codes), next(iter(codes)))
        result.groups.append(Group(slug(base), label or base, codes[scheme], scheme, label))
    return result


def normal_code(group_id: str, scheme: str, code: str) -> str:
    """A code as the Dataset keeps it: without the bulk files' apostrophe; countries as three-digit M49 codes."""
    code = str(code).strip().lstrip("'")
    if group_id in GEO_BASES:
        if scheme == "M49":
            head, dot, tail = code.partition(".")
            return (head.zfill(3) if head.isdigit() else head) + dot + tail
        if scheme not in COUNTRY_SCHEMES:
            # FAO's own area code: to M49 where it is a country, else kept with a marker
            return FAO_TO_M49.get(code, f"FAO{code}")
    return code


def normal_codes(group: Group, column: pd.Series) -> pd.Series:
    """normal_code for a whole column (the same, only faster for the common cases)."""
    column = column.astype(str).str.strip().str.lstrip("'")
    if group.id not in GEO_BASES:
        return column
    if group.scheme == "M49":
        digits = column.str.isdigit()
        return column.where(~digits, column.str.zfill(3)).map(
            lambda c: c if "." not in c else normal_code(group.id, group.scheme, c))
    return column.map(lambda c: normal_code(group.id, group.scheme, c))


def country_code(code: str) -> Optional[str]:
    """The ISO alpha-3 code of an M49 (or ISO alpha-3/alpha-2) code; None for regions, groups and former countries."""
    code = str(code).strip().lstrip("'").upper()
    if code.isdigit():
        return M49_TO_ISO3.get(code.zfill(3))
    if len(code) == 3 and code in ISO3_CODES:
        return code
    if len(code) == 2:
        return ISO2_TO_ISO3.get(code)
    return None


# reading

def _text(content: bytes) -> str:
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1252", errors="replace")


def _header(content: bytes) -> List[str]:
    line = content[:4000].split(b"\n", 1)[0].decode("utf-8-sig", errors="replace")
    return [c.strip() for c in next(csv.reader([line.strip("\r")]), [])]


def detect(content: bytes, filename: str) -> bool:
    """A FAOSTAT file: a code column of areas, reporters or recipients, and years as rows or Y-columns."""
    header = _header(content)
    found = layout(header)
    return found.geo is not None and ((found.period_code is not None and "Value" in header) or bool(found.wide))


def read(content: bytes, filename: str) -> Dataset:
    text = _text(content)
    frame = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    frame.columns = [str(c).strip() for c in frame.columns]
    found = layout(frame.columns)
    if found.wide:
        long, file_format = _melt_wide(frame, found), "bulk CSV (wide)"
    else:
        long = frame
        long["period"] = long[found.period_label] if found.period_label else long[found.period_code]
        long["flag"] = long["Flag"] if "Flag" in long else ""
        file_format = "CSV (FAOSTAT website)" if found.domain else "bulk CSV"
    long["period"] = long["period"].astype(str).str.strip().map(_period)
    long["value"] = pd.to_numeric(long["Value"].astype(str).str.strip().replace("", None), errors="coerce")
    long["flag"] = long["flag"].astype(str).str.strip().str.upper()
    long["flag"] = long["flag"].where(long["flag"] != NORMAL, "")
    codes: Dict[str, Dict[str, str]] = {}
    dimensions: Dict[str, str] = {}
    out = pd.DataFrame(index=long.index)
    for group in found.groups:
        column = normal_codes(group, long[group.code_column])
        out[group.id] = column
        dimensions[group.id] = group.title
        labels = long[group.label_column] if group.label_column else column
        codes[group.id] = dict(zip(column, labels.astype(str).str.strip()))
    _units(long, out, found, codes)
    for name in ("period", "value", "flag"):
        out[name] = long[name]
    code, title = _code_and_title(frame, found, filename)
    return make_dataset("fao", GEO_DIMENSIONS, file_format, code, title, "", dimensions, out, codes)


def _melt_wide(frame: pd.DataFrame, found: Layout) -> pd.DataFrame:
    """Y1961, Y1961F, Y1961N … -> one row per series and year with Value and flag."""
    keys = [c for c in frame.columns if not WIDE_YEAR.match(c) and not re.match(r"^Y\d{4,8}[FN]$", c)]
    parts = []
    for column in found.wide:
        part = frame[keys].copy()
        part["Value"] = frame[column]
        part["flag"] = frame[column + "F"] if column + "F" in frame else ""
        part["period"] = column[1:]
        parts.append(part)
    return pd.concat(parts, ignore_index=True) if parts else frame[keys].assign(Value="", flag="", period="")


def _period(text: str) -> str:
    """'20002002' (the code of a three-year average) -> '2000-2002'; years stay."""
    return f"{text[:4]}-{text[4:]}" if re.fullmatch(r"\d{8}", text) else text


def _units(long: pd.DataFrame, out: pd.DataFrame, found: Layout, codes: Dict[str, Dict[str, str]]) -> None:
    """The unit belongs to the element (else indicator or item): 'Production [t]', several if it differs by item."""
    if "Unit" not in long:
        return
    target = next((d for d in ("element", "indicator", "item") if d in codes), None)
    if target is None:
        return
    pairs = pd.DataFrame({"code": out[target], "unit": long["Unit"].astype(str).str.strip()})
    pairs = pairs[pairs["unit"] != ""].drop_duplicates()
    for code, units in pairs.groupby("code", sort=False)["unit"]:
        if code in codes[target]:
            codes[target][code] = f"{codes[target][code]} [{', '.join(units)}]"


def domain_of(filename: str) -> str:
    """'Inputs_LandUse_E_All_Data_(Normalized).zip' -> 'RL'; 'FAO:QCL.csv' (fetched) -> 'QCL'; else the file name."""
    name = re.split(r"[\\/]", filename or "")[-1]
    if name.upper().startswith(PREFIX):
        return re.sub(r"\.\w+$", "", name[len(PREFIX):]).upper()
    stem = re.sub(r"(\.(csv|zip|txt))+$", "", name, flags=re.I)
    stem = BULK_SUFFIX.sub("", stem)
    return BULK_FILES.get(stem, stem)


def _code_and_title(frame: pd.DataFrame, found: Layout, filename: str) -> Tuple[str, str]:
    if found.domain and len(frame):
        return PREFIX + str(frame["Domain Code"].iloc[0]).strip().upper(), str(frame["Domain"].iloc[0]).strip()
    return PREFIX + domain_of(filename), ""


def open_bulk(path: str, filename: str):
    """A bulk ZIP too large to read whole (the trade matrices TCL, TM) as a providers.bulk.Bulk; None for other files.

    Its dimensions and codes come from the code lists in the ZIP, the data are filtered on demand (fao_api).
    """
    from providers import fao_api

    return fao_api.open_bulk_file(path, filename)
