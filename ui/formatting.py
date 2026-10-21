from __future__ import annotations

import math
from datetime import date, datetime
from typing import Any, Optional

import pandas as pd


def missing(value: Any) -> bool:
    return value is None or (not isinstance(value, str) and pd.isna(value))


def number(value: Any, decimals: int, lang: str) -> str:
    """1234.5 -> '1.234,5' (de) or '1,234.5' (en)."""
    if missing(value):
        return ""
    text = f"{float(value):,.{max(int(decimals), 0)}f}"
    if lang == "de":
        text = text.replace(",", "\0").replace(".", ",").replace("\0", ".")
    return text


def with_unit(value: Any, decimals: int, unit: str, lang: str) -> str:
    text = number(value, decimals, lang)
    return f"{text} {unit}" if text and unit else text


def percent(value: Any, lang: str, decimals: int = 1, signed: bool = True) -> str:
    if missing(value) or not math.isfinite(float(value)):
        return ""
    text = number(value, decimals, lang)
    if signed and float(value) > 0:
        text = "+" + text
    return f"{text} %"


def parse_number(text: Any, lang: str) -> Optional[float]:
    """Inverse of `number`, lenient about thousands separators and spaces. Raises ValueError."""
    if missing(text):
        return None
    if isinstance(text, (int, float)):
        return float(text)
    cleaned = str(text).strip().replace(" ", "").replace(" ", "").replace("'", "")
    if cleaned == "":
        return None

    if "," in cleaned and "." in cleaned:
        # the separator that comes last is the decimal separator
        decimal = "," if cleaned.rfind(",") > cleaned.rfind(".") else "."
    elif "," in cleaned or "." in cleaned:
        separator = "," if "," in cleaned else "."
        digits_after = len(cleaned) - cleaned.rfind(separator) - 1
        if cleaned.count(separator) > 1:
            decimal = "." if separator == "," else ","   # 1.234.567 -> only thousands
        elif digits_after != 3:
            decimal = separator                          # 1234,5 or 1234.56
        else:
            decimal = "," if lang == "de" else "."       # 1.234 is ambiguous, follow the language
    else:
        decimal = "."

    thousands = "." if decimal == "," else ","
    return float(cleaned.replace(thousands, "").replace(decimal, "."))


def day(value: Any, lang: str) -> str:
    if missing(value):
        return ""
    value = pd.Timestamp(value)
    return value.strftime("%d.%m.%Y") if lang == "de" else value.strftime("%Y-%m-%d")


def timestamp(value: Any, lang: str) -> str:
    if missing(value):
        return ""
    value = pd.Timestamp(value)
    return value.strftime("%d.%m.%Y, %H:%M") if lang == "de" else value.strftime("%Y-%m-%d %H:%M")


def year(value: Any) -> Optional[int]:
    if missing(value):
        return None
    if isinstance(value, (date, datetime, pd.Timestamp)):
        return value.year
    return pd.Timestamp(value).year


def year_end(year_: int) -> date:
    """Values are stored per year with the date 31 December."""
    return date(int(year_), 12, 31)
