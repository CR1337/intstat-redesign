"""Large, human readable dummy data set for trying out the UI.

All values are invented. They are only roughly plausible (derived from a few rounded key
figures per country), so they must never be used as real statistics.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import mysql.connector

SEED: int = 42
FIRST_YEAR: int = 2000
LAST_YEAR: int = 2024
TRADE_FIRST_YEAR: int = 2020       # trade by partner country only for the last years (about 12,000 values per year)
MISSING_SHARE: float = 0.02         # random gaps in the time series
LATEST_YEAR_SHARE: float = 0.7      # share of countries that already reported the last year
REVISION_COUNT: int = 400           # values revised later by write-1 and write-2
MARKER_ISO3: str = "DEU"            # if this country exists, the dummy data is already loaded
GOODS_SHARE: float = 0.7            # goods in exports of goods and services
CIF_MARKUP: float = 1.08            # imports include freight and insurance (CIF), exports don't (FOB)
TRADE_BLOCS: Tuple[str, ...] = ("EU", "ASEAN", "MERCOSUR", "AU")


@dataclass
class Country:
    iso2: str
    iso3: str
    name_de: str
    name_en: str
    continent: str        # name_de of the continent
    population: float     # million inhabitants, 2020
    gdp_per_capita: float # thousand US dollars, 2020
    area: float           # thousand km²
    groups: Tuple[str, ...]


COUNTRY_GROUPS: Dict[str, Tuple[str, str]] = {
    "EU": ("Europäische Union", "European Union"),
    "G7": ("Gruppe der Sieben (G7)", "Group of Seven (G7)"),
    "G20": ("Gruppe der Zwanzig (G20)", "Group of Twenty (G20)"),
    "OECD": ("OECD-Mitgliedstaaten", "OECD member countries"),
    "NATO": ("NATO-Mitgliedstaaten", "NATO member countries"),
    "BRICS": ("BRICS-Staaten", "BRICS countries"),
    "ASEAN": ("ASEAN-Staaten", "ASEAN countries"),
    "AU": ("Afrikanische Union", "African Union"),
    "MERCOSUR": ("Mercosur", "Mercosur"),
}

C = Country
COUNTRIES: List[Country] = [
    # Europe
    C("DE", "DEU", "Deutschland", "Germany", "Europa", 83.2, 46.2, 357.6, ("EU", "G7", "G20", "OECD", "NATO")),
    C("FR", "FRA", "Frankreich", "France", "Europa", 67.4, 39.0, 551.7, ("EU", "G7", "G20", "OECD", "NATO")),
    C("IT", "ITA", "Italien", "Italy", "Europa", 59.6, 31.9, 302.1, ("EU", "G7", "G20", "OECD", "NATO")),
    C("ES", "ESP", "Spanien", "Spain", "Europa", 47.4, 27.1, 506.0, ("EU", "OECD", "NATO")),
    C("PL", "POL", "Polen", "Poland", "Europa", 37.9, 15.7, 312.7, ("EU", "OECD", "NATO")),
    C("NL", "NLD", "Niederlande", "Netherlands", "Europa", 17.4, 52.3, 41.5, ("EU", "OECD", "NATO")),
    C("BE", "BEL", "Belgien", "Belgium", "Europa", 11.5, 45.6, 30.7, ("EU", "OECD", "NATO")),
    C("SE", "SWE", "Schweden", "Sweden", "Europa", 10.4, 52.8, 450.3, ("EU", "OECD", "NATO")),
    C("AT", "AUT", "Österreich", "Austria", "Europa", 8.9, 48.6, 83.9, ("EU", "OECD")),
    C("DK", "DNK", "Dänemark", "Denmark", "Europa", 5.8, 61.0, 42.9, ("EU", "OECD", "NATO")),
    C("FI", "FIN", "Finnland", "Finland", "Europa", 5.5, 49.0, 338.4, ("EU", "OECD", "NATO")),
    C("IE", "IRL", "Irland", "Ireland", "Europa", 5.0, 85.3, 70.3, ("EU", "OECD")),
    C("PT", "PRT", "Portugal", "Portugal", "Europa", 10.3, 22.2, 92.2, ("EU", "OECD", "NATO")),
    C("GR", "GRC", "Griechenland", "Greece", "Europa", 10.7, 17.6, 132.0, ("EU", "OECD", "NATO")),
    C("CZ", "CZE", "Tschechien", "Czechia", "Europa", 10.7, 22.9, 78.9, ("EU", "OECD", "NATO")),
    C("HU", "HUN", "Ungarn", "Hungary", "Europa", 9.8, 16.1, 93.0, ("EU", "OECD", "NATO")),
    C("RO", "ROU", "Rumänien", "Romania", "Europa", 19.3, 12.9, 238.4, ("EU", "NATO")),
    C("BG", "BGR", "Bulgarien", "Bulgaria", "Europa", 6.9, 10.1, 111.0, ("EU", "NATO")),
    C("HR", "HRV", "Kroatien", "Croatia", "Europa", 4.0, 14.1, 56.6, ("EU", "NATO")),
    C("SK", "SVK", "Slowakei", "Slovakia", "Europa", 5.5, 19.3, 49.0, ("EU", "OECD", "NATO")),
    C("SI", "SVN", "Slowenien", "Slovenia", "Europa", 2.1, 25.5, 20.3, ("EU", "OECD", "NATO")),
    C("LT", "LTU", "Litauen", "Lithuania", "Europa", 2.8, 20.4, 65.3, ("EU", "OECD", "NATO")),
    C("LV", "LVA", "Lettland", "Latvia", "Europa", 1.9, 17.7, 64.6, ("EU", "OECD", "NATO")),
    C("EE", "EST", "Estland", "Estonia", "Europa", 1.3, 23.0, 45.3, ("EU", "OECD", "NATO")),
    C("LU", "LUX", "Luxemburg", "Luxembourg", "Europa", 0.63, 115.9, 2.6, ("EU", "OECD", "NATO")),
    C("CY", "CYP", "Zypern", "Cyprus", "Europa", 0.89, 28.0, 9.3, ("EU",)),
    C("MT", "MLT", "Malta", "Malta", "Europa", 0.52, 29.5, 0.32, ("EU",)),
    C("GB", "GBR", "Vereinigtes Königreich", "United Kingdom", "Europa", 67.1, 40.3, 243.6, ("G7", "G20", "OECD", "NATO")),
    C("NO", "NOR", "Norwegen", "Norway", "Europa", 5.4, 67.3, 323.8, ("OECD", "NATO")),
    C("CH", "CHE", "Schweiz", "Switzerland", "Europa", 8.6, 87.1, 41.3, ("OECD",)),
    C("IS", "ISL", "Island", "Iceland", "Europa", 0.37, 59.2, 103.0, ("OECD", "NATO")),
    C("UA", "UKR", "Ukraine", "Ukraine", "Europa", 44.1, 3.7, 603.6, ()),
    C("RU", "RUS", "Russland", "Russia", "Europa", 144.1, 10.1, 17098.2, ("G20", "BRICS")),
    # Americas
    C("US", "USA", "Vereinigte Staaten", "United States", "Amerika", 331.5, 63.5, 9833.5, ("G7", "G20", "OECD", "NATO")),
    C("CA", "CAN", "Kanada", "Canada", "Amerika", 38.0, 43.3, 9984.7, ("G7", "G20", "OECD", "NATO")),
    C("MX", "MEX", "Mexiko", "Mexico", "Amerika", 128.9, 8.3, 1964.4, ("G20", "OECD")),
    C("BR", "BRA", "Brasilien", "Brazil", "Amerika", 212.6, 6.8, 8515.8, ("G20", "BRICS", "MERCOSUR")),
    C("AR", "ARG", "Argentinien", "Argentina", "Amerika", 45.4, 8.5, 2780.4, ("G20", "MERCOSUR")),
    C("CL", "CHL", "Chile", "Chile", "Amerika", 19.1, 13.1, 756.1, ("OECD",)),
    C("CO", "COL", "Kolumbien", "Colombia", "Amerika", 50.9, 5.3, 1141.7, ("OECD",)),
    C("PE", "PER", "Peru", "Peru", "Amerika", 33.0, 6.1, 1285.2, ()),
    C("UY", "URY", "Uruguay", "Uruguay", "Amerika", 3.5, 15.6, 176.2, ("MERCOSUR",)),
    C("PY", "PRY", "Paraguay", "Paraguay", "Amerika", 7.1, 5.0, 406.8, ("MERCOSUR",)),
    C("CU", "CUB", "Kuba", "Cuba", "Amerika", 11.3, 9.5, 109.9, ()),
    # Asia
    C("CN", "CHN", "China", "China", "Asien", 1411.1, 10.4, 9597.0, ("G20", "BRICS")),
    C("IN", "IND", "Indien", "India", "Asien", 1380.0, 1.9, 3287.3, ("G20", "BRICS")),
    C("JP", "JPN", "Japan", "Japan", "Asien", 125.8, 40.0, 377.9, ("G7", "G20", "OECD")),
    C("KR", "KOR", "Republik Korea", "Republic of Korea", "Asien", 51.8, 31.6, 100.4, ("G20", "OECD")),
    C("ID", "IDN", "Indonesien", "Indonesia", "Asien", 273.5, 3.9, 1904.6, ("G20", "ASEAN")),
    C("SA", "SAU", "Saudi-Arabien", "Saudi Arabia", "Asien", 34.8, 20.1, 2149.7, ("G20",)),
    C("TR", "TUR", "Türkei", "Türkiye", "Asien", 84.3, 8.5, 783.6, ("G20", "OECD", "NATO")),
    C("IL", "ISR", "Israel", "Israel", "Asien", 9.2, 44.2, 22.1, ("OECD",)),
    C("TH", "THA", "Thailand", "Thailand", "Asien", 69.8, 7.2, 513.1, ("ASEAN",)),
    C("VN", "VNM", "Vietnam", "Viet Nam", "Asien", 97.3, 3.5, 331.2, ("ASEAN",)),
    C("PH", "PHL", "Philippinen", "Philippines", "Asien", 109.6, 3.3, 300.0, ("ASEAN",)),
    C("MY", "MYS", "Malaysia", "Malaysia", "Asien", 32.4, 10.4, 330.8, ("ASEAN",)),
    C("SG", "SGP", "Singapur", "Singapore", "Asien", 5.7, 60.7, 0.73, ("ASEAN",)),
    C("PK", "PAK", "Pakistan", "Pakistan", "Asien", 220.9, 1.2, 796.1, ()),
    C("BD", "BGD", "Bangladesch", "Bangladesh", "Asien", 164.7, 2.0, 147.6, ()),
    C("IR", "IRN", "Iran", "Iran", "Asien", 84.0, 2.8, 1648.2, ()),
    C("AE", "ARE", "Vereinigte Arabische Emirate", "United Arab Emirates", "Asien", 9.9, 37.6, 83.6, ()),
    C("KZ", "KAZ", "Kasachstan", "Kazakhstan", "Asien", 18.8, 9.1, 2724.9, ()),
    C("MN", "MNG", "Mongolei", "Mongolia", "Asien", 3.3, 4.0, 1564.1, ()),
    # Africa
    C("ZA", "ZAF", "Südafrika", "South Africa", "Afrika", 59.3, 5.7, 1221.0, ("G20", "BRICS", "AU")),
    C("NG", "NGA", "Nigeria", "Nigeria", "Afrika", 206.1, 2.1, 923.8, ("AU",)),
    C("EG", "EGY", "Ägypten", "Egypt", "Afrika", 102.3, 3.6, 1001.5, ("AU",)),
    C("ET", "ETH", "Äthiopien", "Ethiopia", "Afrika", 115.0, 0.9, 1104.3, ("AU",)),
    C("KE", "KEN", "Kenia", "Kenya", "Afrika", 53.8, 1.8, 580.4, ("AU",)),
    C("MA", "MAR", "Marokko", "Morocco", "Afrika", 36.9, 3.1, 446.6, ("AU",)),
    C("GH", "GHA", "Ghana", "Ghana", "Afrika", 31.1, 2.2, 238.5, ("AU",)),
    C("DZ", "DZA", "Algerien", "Algeria", "Afrika", 43.9, 3.3, 2381.7, ("AU",)),
    C("TZ", "TZA", "Tansania", "Tanzania", "Afrika", 59.7, 1.1, 947.3, ("AU",)),
    C("SN", "SEN", "Senegal", "Senegal", "Afrika", 16.7, 1.5, 196.7, ("AU",)),
    C("NA", "NAM", "Namibia", "Namibia", "Afrika", 2.5, 4.2, 824.3, ("AU",)),
    C("RW", "RWA", "Ruanda", "Rwanda", "Afrika", 13.0, 0.8, 26.3, ("AU",)),
    # Oceania
    C("AU", "AUS", "Australien", "Australia", "Ozeanien", 25.7, 51.7, 7692.0, ("G20", "OECD")),
    C("NZ", "NZL", "Neuseeland", "New Zealand", "Ozeanien", 5.1, 41.4, 268.0, ("OECD",)),
    C("FJ", "FJI", "Fidschi", "Fiji", "Ozeanien", 0.9, 5.0, 18.3, ()),
    C("PG", "PNG", "Papua-Neuguinea", "Papua New Guinea", "Ozeanien", 9.0, 2.6, 462.8, ()),
]

# name_de, name_en, short_de, short_en, url, licence
SOURCES: List[Tuple[str, str, str, str, str, str]] = [
    ("Weltbank", "World Bank", "WB", "WB", "https://data.worldbank.org", "CC BY 4.0"),
    ("Internationaler Währungsfonds", "International Monetary Fund", "IWF", "IMF", "https://www.imf.org/en/Data", "IMF-Nutzungsbedingungen"),
    ("Statistisches Amt der Europäischen Union", "Statistical Office of the European Union", "Eurostat", "Eurostat", "https://ec.europa.eu/eurostat", "CC BY 4.0"),
    ("Organisation für wirtschaftliche Zusammenarbeit und Entwicklung", "Organisation for Economic Co-operation and Development", "OECD", "OECD", "https://data.oecd.org", "OECD-Nutzungsbedingungen"),
    ("Vereinte Nationen, Bevölkerungsabteilung", "United Nations, Population Division", "UN DESA", "UN DESA", "https://population.un.org", "CC BY 3.0 IGO"),
    ("Weltgesundheitsorganisation", "World Health Organization", "WHO", "WHO", "https://www.who.int/data", "WHO Data Terms"),
    ("Internationale Arbeitsorganisation", "International Labour Organization", "ILO", "ILO", "https://ilostat.ilo.org", "CC BY 4.0"),
    ("UNESCO-Institut für Statistik", "UNESCO Institute for Statistics", "UIS", "UIS", "https://uis.unesco.org", "CC BY-SA 3.0 IGO"),
    ("Ernährungs- und Landwirtschaftsorganisation", "Food and Agriculture Organization", "FAO", "FAO", "https://www.fao.org/faostat", "CC BY 4.0"),
    ("Internationale Fernmeldeunion", "International Telecommunication Union", "ITU", "ITU", "https://www.itu.int/itu-d/ict/statistics", "ITU-Nutzungsbedingungen"),
    ("Statistisches Bundesamt", "Federal Statistical Office", "Destatis", "Destatis", "https://www.destatis.de", "Datenlizenz Deutschland 2.0"),
    ("Vereinte Nationen, Comtrade-Datenbank", "United Nations Comtrade Database", "UN Comtrade", "UN Comtrade", "https://comtradeplus.un.org", "UN-Comtrade-Nutzungsbedingungen"),
]

# name, url, extra conditions
LICENCES: List[Tuple[str, str, bool]] = [
    ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/", False),
    ("CC BY 3.0 IGO", "https://creativecommons.org/licenses/by/3.0/igo/", False),
    ("CC BY-SA 3.0 IGO", "https://creativecommons.org/licenses/by-sa/3.0/igo/", False),
    ("CC BY-NC-SA 3.0 IGO", "https://creativecommons.org/licenses/by-nc-sa/3.0/igo/", True),
    ("Datenlizenz Deutschland 2.0", "https://www.govdata.de/dl-de/by-2-0", False),
    ("IMF-Nutzungsbedingungen", "https://www.imf.org/en/About/copyright-and-terms", True),
    ("WHO Data Terms", "https://www.who.int/about/policies/publishing/data-policy/terms-and-conditions", True),
    ("OECD-Nutzungsbedingungen", "https://www.oecd.org/termsandconditions/", True),
    ("ITU-Nutzungsbedingungen", "https://www.itu.int/en/about/Pages/terms-of-use.aspx", True),
    ("UN-Comtrade-Nutzungsbedingungen", "https://comtradeplus.un.org/Legal", True),
]

# kuerzel, bezeichnung
FOOTNOTES: Dict[str, str] = {
    "v": "Vorläufiger Wert",
    "s": "Geschätzter Wert",
    "b": "Bruch in der Zeitreihe",
    "r": "Revidierter Wert",
    "p": "Prognose",
    "u": "Geringe Zuverlässigkeit",
}

# the only breakdown: trade by partner country, with one breakdown value per country
PARTNER_BREAKDOWN: str = "Partnerland"

# symbol_de, symbol_en, factor relative to the base unit, base unit symbol_de
UNITS: List[Tuple[str, str, float, Optional[str]]] = [
    ("Personen", "persons", 1, None),
    ("Mio. Personen", "million persons", 1e6, "Personen"),
    ("Einw. je km²", "inhabitants per km²", 1, None),
    ("US-$", "US$", 1, None),
    ("Mrd. US-$", "bn US$", 1e9, "US-$"),
    ("Mio. US-$", "million US$", 1e6, "US-$"),
    ("%", "%", 1, None),
    ("% des BIP", "% of GDP", 1, "%"),
    ("Jahre", "years", 1, None),
    ("je 1 000 Lebendgeborene", "per 1,000 live births", 1, None),
    ("t je Einwohner", "t per capita", 1, None),
    ("Kinder je Frau", "children per woman", 1, None),
]


class Economy:
    """Smooth, invented time series for one country."""

    def __init__(self, country: Country, rng: random.Random):
        self.c = country
        self.rng = rng
        rich = min(country.gdp_per_capita / 60, 1.5)
        self.population_growth = 0.028 - 0.022 * rich + rng.uniform(-0.004, 0.004)
        self.unemployment = rng.uniform(3, 9) + (8 if country.gdp_per_capita < 8 else 0)
        self.debt = rng.uniform(20, 110)
        self.forest = rng.uniform(2, 68)
        self.exports_share = min(0.15 + 3.0 / math.sqrt(country.population + 1) + rng.uniform(0, 0.2), 1.6)
        self.education = rng.uniform(3, 7)
        self.internet_midpoint = 2002 + 16 * math.exp(-country.gdp_per_capita / 12) + rng.uniform(-2, 2)
        self.growth = self._growth_rates()
        self.gdp_index = self._gdp_index()

    def _growth_rates(self) -> Dict[int, float]:
        catch_up = 0.045 if self.c.gdp_per_capita < 10 else 0.015
        rates = {}
        for year in range(FIRST_YEAR, LAST_YEAR + 1):
            shock = {2009: -0.05, 2020: -0.055, 2021: 0.03}.get(year, 0.0)
            rates[year] = catch_up + shock + self.rng.gauss(0, 0.012)
        return rates

    def _gdp_index(self) -> Dict[int, float]:
        """GDP per capita relative to 2020."""
        index = {2020: 1.0}
        for year in range(2021, LAST_YEAR + 1):
            index[year] = index[year - 1] * (1 + self.growth[year])
        for year in range(2019, FIRST_YEAR - 1, -1):
            index[year] = index[year + 1] / (1 + self.growth[year + 1])
        return index

    def population(self, year: int) -> float:
        return self.c.population * (1 + self.population_growth) ** (year - 2020)

    def gdp_per_capita(self, year: int) -> float:
        return self.c.gdp_per_capita * self.gdp_index[year]

    def noise(self, scale: float) -> float:
        return self.rng.gauss(0, scale)


@dataclass
class Indicator:
    name_de: str
    name_en: str
    description_de: str
    description_en: str
    source_code: str
    topic: str            # name_de of the topic
    unit: str             # symbol_de of the unit
    decimals: int
    source: str           # short name of the main source
    value: Callable[[Economy, int], float]
    calculated: bool = False


INDICATORS: List[Indicator] = [
    Indicator("Bevölkerung", "Population",
              "Einwohnerzahl zur Jahresmitte.", "Mid-year population.",
              "SP.POP.TOTL", "Bevölkerung und Migration", "Mio. Personen", 2, "UN DESA",
              lambda e, y: e.population(y)),
    Indicator("Fläche", "Area",
              "Gesamtfläche einschließlich Binnengewässer.", "Total area including inland waters.",
              "AG.SRF.TOTL.K2", "Allgemein Informationen", "km²", 0, "FAO",
              lambda e, y: e.c.area * 1000),
    Indicator("Bevölkerungsdichte", "Population density",
              "Einwohner je Quadratkilometer Fläche.", "Inhabitants per square kilometre.",
              "EN.POP.DNST", "Bevölkerung und Migration", "Einw. je km²", 1, "WB",
              lambda e, y: e.population(y) * 1000 / e.c.area, calculated=True),
    Indicator("Bruttoinlandsprodukt", "Gross domestic product",
              "Bruttoinlandsprodukt zu aktuellen Preisen.", "Gross domestic product at current prices.",
              "NY.GDP.MKTP.CD", "Wirtschaft und Finanzen", "Mrd. US-$", 1, "IWF",
              lambda e, y: e.population(y) * e.gdp_per_capita(y)),
    Indicator("Bruttoinlandsprodukt je Einwohner", "GDP per capita",
              "Bruttoinlandsprodukt geteilt durch die Bevölkerung zur Jahresmitte.", "GDP divided by mid-year population.",
              "NY.GDP.PCAP.CD", "Wirtschaft und Finanzen", "US-$", 0, "WB",
              lambda e, y: e.gdp_per_capita(y) * 1000, calculated=True),
    Indicator("Wirtschaftswachstum", "Economic growth",
              "Reale Veränderung des Bruttoinlandsprodukts gegenüber dem Vorjahr.", "Real change of GDP on the previous year.",
              "NY.GDP.MKTP.KD.ZG", "Wirtschaft und Finanzen", "%", 1, "IWF",
              lambda e, y: e.growth[y] * 100),
    Indicator("Inflationsrate", "Inflation rate",
              "Veränderung der Verbraucherpreise gegenüber dem Vorjahr.", "Change of consumer prices on the previous year.",
              "FP.CPI.TOTL.ZG", "Wirtschaft und Finanzen", "%", 1, "IWF",
              lambda e, y: max(-1.5, 2 + 6 * math.exp(-e.c.gdp_per_capita / 8)
                               + (5 if y == 2022 else 2.5 if y == 2023 else 0)
                               + (35 if e.c.iso3 == "ARG" and y >= 2018 else 0) + e.noise(1.0))),
    Indicator("Arbeitslosenquote", "Unemployment rate",
              "Anteil der Arbeitslosen an den Erwerbspersonen (ILO-Konzept).", "Unemployed as a share of the labour force (ILO concept).",
              "SL.UEM.TOTL.ZS", "Arbeitsmarkt", "%", 1, "ILO",
              lambda e, y: max(0.8, e.unemployment + (2.5 if y in (2009, 2010) else 1.5 if y == 2020 else 0) + e.noise(0.6))),
    Indicator("Lebenserwartung bei Geburt", "Life expectancy at birth",
              "Durchschnittliche Lebenserwartung Neugeborener.", "Average life expectancy of newborns.",
              "SP.DYN.LE00.IN", "Gesundheit", "Jahre", 1, "WHO",
              lambda e, y: 54 + 28 * (1 - math.exp(-e.gdp_per_capita(y) / 12)) + 0.15 * (y - FIRST_YEAR)
              - (1.2 if y in (2020, 2021) else 0) + e.noise(0.2)),
    Indicator("Säuglingssterblichkeit", "Infant mortality",
              "Gestorbene Säuglinge im ersten Lebensjahr je 1 000 Lebendgeborene.", "Infant deaths in the first year per 1,000 live births.",
              "SP.DYN.IMRT.IN", "Gesundheit", "je 1 000 Lebendgeborene", 1, "WHO",
              lambda e, y: 2 + 75 * math.exp(-e.gdp_per_capita(y) / 5) * 0.97 ** (y - FIRST_YEAR) + abs(e.noise(0.3))),
    Indicator("Geburtenrate", "Fertility rate",
              "Durchschnittliche Zahl der Kinder je Frau.", "Average number of children per woman.",
              "SP.DYN.TFRT.IN", "Bevölkerung und Migration", "Kinder je Frau", 2, "UN DESA",
              lambda e, y: 1.2 + 4.8 * math.exp(-e.gdp_per_capita(y) / 3.5) - 0.01 * (y - FIRST_YEAR) + e.noise(0.03)),
    Indicator("CO₂-Emissionen je Einwohner", "CO₂ emissions per capita",
              "Energiebedingte CO₂-Emissionen in Tonnen je Einwohner.", "Energy-related CO₂ emissions in tonnes per capita.",
              "EN.ATM.CO2E.PC", "Umwelt und Energie", "t je Einwohner", 2, "WB",
              lambda e, y: max(0.1, min(0.4 + 0.22 * e.gdp_per_capita(y), 22) * (0.985 ** (y - FIRST_YEAR) if e.c.gdp_per_capita > 30 else 1)
                               * (0.93 if y == 2020 else 1) + e.noise(0.1))),
    Indicator("Internetnutzung", "Internet users",
              "Anteil der Bevölkerung, der das Internet nutzt.", "Share of the population using the internet.",
              "IT.NET.USER.ZS", "Wissenschaft, Forschung, Technologie", "%", 1, "ITU",
              lambda e, y: min(99.5, 100 / (1 + math.exp(-(y - e.internet_midpoint) / 3.2)) + e.noise(0.5))),
    Indicator("Staatsverschuldung", "Government debt",
              "Bruttoschulden des Staates in Prozent des Bruttoinlandsprodukts.", "Gross government debt as a share of GDP.",
              "GC.DOD.TOTL.GD.ZS", "Wirtschaft und Finanzen", "% des BIP", 1, "IWF",
              lambda e, y: max(5, e.debt + 0.6 * (y - FIRST_YEAR) + (12 if y >= 2009 else 0) + (14 if y >= 2020 else 0) + e.noise(1.5))),
    Indicator("Exporte von Waren und Dienstleistungen", "Exports of goods and services",
              "Wert der Exporte zu aktuellen Preisen.", "Value of exports at current prices.",
              "NE.EXP.GNFS.CD", "Außenhandel", "Mrd. US-$", 1, "WB",
              lambda e, y: e.population(y) * e.gdp_per_capita(y) * e.exports_share * (0.9 if y == 2020 else 1) * (1 + e.noise(0.03))),
    Indicator("Waldfläche", "Forest area",
              "Waldfläche in Prozent der Landfläche.", "Forest area as a share of land area.",
              "AG.LND.FRST.ZS", "Land- und Forstwirtschaft", "%", 1, "FAO",
              lambda e, y: max(0.5, e.forest - 0.05 * (y - FIRST_YEAR) * (1 if e.c.gdp_per_capita < 10 else -0.5))),
    Indicator("Öffentliche Bildungsausgaben", "Public expenditure on education",
              "Öffentliche Ausgaben für Bildung in Prozent des Bruttoinlandsprodukts.", "Public expenditure on education as a share of GDP.",
              "SE.XPD.TOTL.GD.ZS", "Bildung", "% des BIP", 1, "UIS",
              lambda e, y: max(1.5, e.education + e.noise(0.15))),
]

# trade by partner country: one indicator per direction, broken down by partner country
TRADE_SOURCE: str = "UN Comtrade"
EXPORTS: Indicator = Indicator(
    "Warenexporte", "Exports of goods",
    "Ausfuhr von Waren in das Partnerland zu aktuellen Preisen (FOB), wie vom berichtenden Land gemeldet.",
    "Exports of goods to the partner country at current prices (FOB), as reported by the reporting country.",
    "TX.VAL.PARTNER", "Außenhandel", "Mio. US-$", 1, TRADE_SOURCE, lambda e, y: 0.0,
)
IMPORTS: Indicator = Indicator(
    "Warenimporte", "Imports of goods",
    "Einfuhr von Waren aus dem Partnerland zu aktuellen Preisen (CIF), wie vom berichtenden Land gemeldet.",
    "Imports of goods from the partner country at current prices (CIF), as reported by the reporting country.",
    "TM.VAL.PARTNER", "Außenhandel", "Mio. US-$", 1, TRADE_SOURCE, lambda e, y: 0.0,
)


def trade_flows(economies: Dict[str, "Economy"], year: int, pair_factor: Dict[Tuple[str, str], float]) -> Dict[Tuple[str, str], float]:
    """Exports of goods in million US$ per (exporter, importer).

    A simple gravity model: each country's goods exports are split over its partners by their economic size,
    with more trade inside a continent and inside a trade bloc.
    """
    gdp = {iso3: e.population(year) * e.gdp_per_capita(year) for iso3, e in economies.items()}
    flows = {}
    for exporter, e in economies.items():
        total = gdp[exporter] * e.exports_share * GOODS_SHARE * 1000  # billion -> million US$
        weights = {}
        for importer, other in economies.items():
            if importer == exporter:
                continue
            affinity = 3.0 if other.c.continent == e.c.continent else 1.0
            if set(other.c.groups) & set(e.c.groups) & set(TRADE_BLOCS):
                affinity *= 2.0
            weights[importer] = gdp[importer] ** 0.9 * affinity * pair_factor[(exporter, importer)]
        weight_sum = sum(weights.values())
        for importer, weight in weights.items():
            flows[(exporter, importer)] = total * weight / weight_sum
    return flows


# second source for some indicators, stored as download source
DOWNLOAD_SOURCES: Dict[str, str] = {"UN DESA": "WB", "IWF": "WB", "ILO": "OECD", "WHO": "WB", "UIS": "WB"}


class Loader:
    def __init__(self, connection):
        self.connection = connection
        self.cursor = connection.cursor()
        self.calls = 0

    def insert(self, table: str, *args) -> int:
        self.calls += 1
        return self.cursor.callproc(f"insert_into_{table}", list(args) + [0])[-1]

    def lookup(self, table: str, column: str) -> Dict[str, int]:
        self.cursor.execute(f"SELECT {column}, {table}_id FROM view_{table}_aktuell;")
        return {name: id_ for name, id_ in self.cursor.fetchall()}

    def ensure(self, table: str, column: str, value: str, *args) -> int:
        existing = self.lookup(table, column)
        if value in existing:
            return existing[value]
        return self.insert(table, *args)


def _progress(text: str) -> None:
    print(text, flush=True)


def fill(connection, write_connections: Sequence) -> None:
    rng = random.Random(SEED)
    db = Loader(connection)

    db.cursor.execute("SELECT 1 FROM view_laender_aktuell WHERE iso3 = %s;", [MARKER_ISO3])
    if db.cursor.fetchall():
        _progress(f"Dummy data is already loaded ({MARKER_ISO3} exists), nothing to do.")
        return

    continents = db.lookup("kontinente", "name_de")
    topics = db.lookup("themen", "name_de")
    missing = {c.continent for c in COUNTRIES} - set(continents) | {i.topic for i in INDICATORS} - set(topics)
    if missing:
        raise SystemExit(f"Seed data missing ({', '.join(sorted(missing))}), run fill_db.py without --dummy first.")

    _progress("Reference data …")
    units = db.lookup("einheiten", "symbol_de")
    for symbol_de, symbol_en, factor, base in UNITS:
        if symbol_de not in units:
            units[symbol_de] = db.insert("einheiten", factor, symbol_de, symbol_en, units.get(base) if base else None)

    licences = {name: db.insert("lizenzen", name, url, extra) for name, url, extra in LICENCES}
    sources = {}
    source_licence = {}
    for name_de, name_en, short_de, short_en, url, licence in SOURCES:
        sources[short_de] = db.insert("quellen", name_de, name_en, short_de, short_en, url)
        source_licence[short_de] = licences[licence]
    footnotes = {k: db.insert("metadaten", k, text) for k, text in FOOTNOTES.items()}
    groups = {k: db.insert("laendergruppen", de, en) for k, (de, en) in COUNTRY_GROUPS.items()}

    _progress(f"{len(COUNTRIES)} countries …")
    countries: Dict[str, int] = {}
    for c in COUNTRIES:
        name_de = db.insert("laendernamen", c.name_de, None)
        # names are unique, so a country with the same name in both languages uses one entry twice
        name_en = db.insert("laendernamen", c.name_en, None) if c.name_en != c.name_de else name_de
        countries[c.iso3] = db.insert("laender", c.iso2, c.iso3, continents[c.continent], name_de, name_en)
        for group in c.groups:
            db.insert("laendergruppen_zo", countries[c.iso3], groups[group])

    partner_breakdown = db.insert("ugl", PARTNER_BREAKDOWN)
    partners = {c.iso3: db.insert("ugl_werte", c.name_de, partner_breakdown, countries[c.iso3]) for c in COUNTRIES}

    _progress(f"{len(INDICATORS)} indicators …")
    indicators = {
        i.name_de: db.insert(
            "indikatoren", 1, i.decimals, i.name_de, i.name_en, i.description_de, i.description_en,
            i.source_code, topics[i.topic], units[i.unit], None,
        )
        for i in INDICATORS
    }

    economies = {c.iso3: Economy(c, rng) for c in COUNTRIES}
    reporting_latest = {c.iso3 for c in COUNTRIES if rng.random() < LATEST_YEAR_SHARE}
    # daten_id, indicator, country, year, value, breakdown value (partner) or None
    values: List[Tuple[int, Indicator, Country, int, float, Optional[int]]] = []

    for n, indicator in enumerate(INDICATORS, start=1):
        count = 0
        for c in COUNTRIES:
            economy = economies[c.iso3]
            # poorer countries start reporting later for some indicators
            first_year = FIRST_YEAR + (rng.randint(0, 8) if c.gdp_per_capita < 5 and rng.random() < 0.5 else 0)
            for year in range(first_year, LAST_YEAR + 1):
                if year == LAST_YEAR and c.iso3 not in reporting_latest:
                    continue
                if rng.random() < MISSING_SHARE:
                    continue
                value = round(indicator.value(economy, year), indicator.decimals)
                daten_id = db.insert(
                    "daten", f"{year}-12-31", value, indicator.calculated, countries[c.iso3], indicators[indicator.name_de], None
                )
                values.append((daten_id, indicator, c, year, value, None))
                count += 1

                source = sources[indicator.source]
                db.insert("quellen_zo", daten_id, source)
                db.insert("lizenzen_zo", daten_id, source_licence[indicator.source])
                if indicator.source in DOWNLOAD_SOURCES:
                    db.insert("downloadquellen_zo", daten_id, sources[DOWNLOAD_SOURCES[indicator.source]])

                if year == LAST_YEAR:
                    db.insert("metadaten_zo", daten_id, footnotes["v"])
                elif rng.random() < 0.03:
                    db.insert("metadaten_zo", daten_id, footnotes[rng.choice(["s", "u"])])
        _progress(f"  [{n:2}/{len(INDICATORS)}] {indicator.name_de}: {count} values ({db.calls} procedure calls so far)")

    values += fill_trade(db, rng, economies, countries, reporting_latest, units, topics, sources, source_licence, footnotes, partner_breakdown, partners, indicators)

    _progress(f"Revising {REVISION_COUNT} values as {', '.join(c.user for c in write_connections)} …")
    for daten_id, indicator, c, year, value, partner in rng.sample(values, min(REVISION_COUNT, len(values))):
        writer = rng.choice(write_connections).cursor()
        revised = round(value * (1 + rng.uniform(-0.04, 0.04)), indicator.decimals)
        writer.callproc(
            "update_daten",
            [daten_id, f"{year}-12-31", revised, indicator.calculated, countries[c.iso3], indicators[indicator.name_de], partner],
        )
        writer.callproc("insert_into_metadaten_zo", [daten_id, footnotes["r"], 0])
        writer.close()

    # some history on reference data: a renamed indicator and a deleted country group
    writer = write_connections[0].cursor()
    writer.callproc("update_value_indikatoren_name_en", [indicators["Internetnutzung"], "Internet users (share)"])
    writer.callproc("update_value_indikatoren_name_en", [indicators["Internetnutzung"], "Individuals using the internet"])
    old_group = db.insert("laendergruppen", "Gruppe der Acht (G8)", "Group of Eight (G8)")
    writer.callproc("delete_from_laendergruppen", [old_group])
    writer.close()

    _progress(f"Done: {len(values)} values, {db.calls} procedure calls.")


def fill_trade(
    db: Loader, rng: random.Random, economies: Dict[str, Economy], countries: Dict[str, int], reporting_latest: set,
    units: Dict[str, int], topics: Dict[str, int], sources: Dict[str, int], source_licence: Dict[str, int],
    footnotes: Dict[str, int], partner_breakdown: int, partners: Dict[str, int], indicators: Dict[str, int],
) -> List[Tuple[int, Indicator, Country, int, float, Optional[int]]]:
    """Exports and imports of goods: one value per reporting country, partner country and year."""
    _progress(f"Trade by partner country, {TRADE_FIRST_YEAR}–{LAST_YEAR} …")
    for i in (EXPORTS, IMPORTS):
        indicators[i.name_de] = db.insert(
            "indikatoren", 1, i.decimals, i.name_de, i.name_en, i.description_de, i.description_en,
            i.source_code, topics[i.topic], units[i.unit], partner_breakdown,
        )
    # some countries trade more with each other than size and distance explain
    pair_factor = {(a.iso3, b.iso3): rng.lognormvariate(0, 0.5) for a in COUNTRIES for b in COUNTRIES if a is not b}
    flows = {year: trade_flows(economies, year, pair_factor) for year in range(TRADE_FIRST_YEAR, LAST_YEAR + 1)}

    source = sources[TRADE_SOURCE]
    licence = source_licence[TRADE_SOURCE]
    values = []
    for n, reporter in enumerate(COUNTRIES, start=1):
        for partner in COUNTRIES:
            if partner is reporter:
                continue
            for year in range(TRADE_FIRST_YEAR, LAST_YEAR + 1):
                if year == LAST_YEAR and reporter.iso3 not in reporting_latest:
                    continue
                # what the reporter exported to the partner, and what it imported from it (the partner's exports, CIF)
                reported = [
                    (EXPORTS, flows[year][(reporter.iso3, partner.iso3)] * (1 + rng.gauss(0, 0.02))),
                    (IMPORTS, flows[year][(partner.iso3, reporter.iso3)] * CIF_MARKUP * (1 + rng.gauss(0, 0.05))),
                ]
                for indicator, value in reported:
                    if rng.random() < MISSING_SHARE:
                        continue
                    value = round(max(value, 0.1), indicator.decimals)
                    daten_id = db.insert(
                        "daten", f"{year}-12-31", value, indicator.calculated, countries[reporter.iso3],
                        indicators[indicator.name_de], partners[partner.iso3],
                    )
                    values.append((daten_id, indicator, reporter, year, value, partners[partner.iso3]))
                    db.insert("quellen_zo", daten_id, source)
                    db.insert("lizenzen_zo", daten_id, licence)
                    if year == LAST_YEAR:
                        db.insert("metadaten_zo", daten_id, footnotes["v"])
        if n % 10 == 0 or n == len(COUNTRIES):
            _progress(f"  {n}/{len(COUNTRIES)} reporting countries: {len(values)} values ({db.calls} procedure calls so far)")
    return values


def connect(user: str, password: str = "password"):
    return mysql.connector.connect(
        host="127.0.0.1", port=3306, user=user, password=password, database="intstat2", autocommit=True
    )
