"""Small bulk archives with the structure of the real ones, built from cut-down real downloads in tests/bulk_samples/
(where each comes from: provider_samples/worldbank/SOURCES.md and provider_samples/fao/SOURCES.md).

- bulk_samples/wdi/: the six CSV files of https://databank.worldbank.org/data/download/WDI_CSV.zip (download of
  2026-12-17, data of 2026-11-16), cut to the countries AFE, BRA, DEU, FRA, IND, WLD and the indicators
  AG.LND.FRST.ZS, EG.CFT.ACCS.ZS, NY.GDP.MKTP.CD, SP.DYN.LE00.IN, SP.POP.TOTL; byte order mark, quoting and CRLF
  line ends as in the original.
- bulk_samples/fao_tm/: the code lists of
  https://bulks-faostat.fao.org/production/Trade_DetailedTradeMatrix_E_All_Data_(Normalized).zip unchanged, its
  data file cut to the reporters Germany and France, wheat and maize, eight partners, 2021 on; and the same
  observations in the header and quoting of the wide file of Trade_DetailedTradeMatrix_E_All_Data.zip.

    path = wdi_zip(tmp_path)  # tmp_path / 'WDI_CSV.zip'
"""
from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Dict

SAMPLES = Path(__file__).resolve().parent / "bulk_samples"
WDI_MEMBERS = ("WDICSV.csv", "WDICountry.csv", "WDISeries.csv", "WDIcountry-series.csv", "WDIfootnote.csv", "WDIseries-time.csv")
TM_STEM = "Trade_DetailedTradeMatrix"
TM_LISTS = ("Elements", "Flags", "ItemCodes", "PartnerCountries", "ReporterCountries")
# the dates of the members in the real ZIPs (the WDI's is its date of update)
WDI_DATE = (2026, 11, 16, 1, 8, 18)
TM_DATE = (2025, 12, 18, 3, 13, 0)


def _add(archive: zipfile.ZipFile, source: Path, name: str, date: tuple) -> None:
    info = zipfile.ZipInfo(name, date_time=date)
    info.compress_type = zipfile.ZIP_DEFLATED
    archive.writestr(info, source.read_bytes())


def wdi_zip(folder: Path, name: str = "WDI_CSV.zip") -> Path:
    """The WDI bulk ZIP: data, country and series lists, notes, in the order of the real one."""
    path = Path(folder) / name
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for member in WDI_MEMBERS:
            _add(archive, SAMPLES / "wdi" / member, member, WDI_DATE)
    return path


def tm_code_lists() -> Dict[str, str]:
    """File suffix ('Elements') -> the real code list."""
    return {suffix: (SAMPLES / "fao_tm" / f"{TM_STEM}_E_{suffix}.csv").read_text(encoding="utf-8") for suffix in TM_LISTS}


def tm_data(wide: bool = False) -> str:
    name = f"{TM_STEM}_E_All_Data.csv" if wide else f"{TM_STEM}_E_All_Data_(Normalized).csv"
    return (SAMPLES / "fao_tm" / name).read_bytes().decode("utf-8")


def tm_zip(folder: Path, wide: bool = False, name: str = "") -> Path:
    """The detailed trade matrix as FAO's bulk ZIP: data file first, then the code lists."""
    data_name = f"{TM_STEM}_E_All_Data.csv" if wide else f"{TM_STEM}_E_All_Data_(Normalized).csv"
    path = Path(folder) / (name or data_name.replace(".csv", ".zip"))
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        _add(archive, SAMPLES / "fao_tm" / data_name, data_name, TM_DATE)
        for suffix in TM_LISTS:
            member = f"{TM_STEM}_E_{suffix}.csv"
            _add(archive, SAMPLES / "fao_tm" / member, member, TM_DATE)
    return path
