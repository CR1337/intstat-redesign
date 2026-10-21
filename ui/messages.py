"""Turns the technical messages of the procedures into sentences a non-technical user understands."""
from __future__ import annotations

import re
from typing import Optional

from db import error_message
from i18n import field_title, t, table_title

DUPLICATE = re.compile(r"Einfuegen \(INSERT\) von Duplikaten \((?P<columns>.*)\) in (?P<table>\w+) ist nicht erlaubt!")
MISSING_ROW = re.compile(r"Eintrag existiert nicht \(mehr\) in (?P<table>\w+)!")
PROCEDURE_ONLY = "Einfuegen (INSERT) ist nur von der entsprechenden PROCEDURE aus erlaubt!"


def _columns(text: str, lang: str) -> str:
    names = [c[: -len("_id")] if c.endswith("_id") else c for c in text.split()]
    return ", ".join(field_title(n, lang) for n in names)


def friendly(error: Exception | str, lang: str, context: Optional[str] = None) -> str:
    """A plain-language message for a database error. `context` names the affected entry, if known."""
    raw = error if isinstance(error, str) else error_message(error)

    match = DUPLICATE.search(raw)
    if match:
        table = table_title(match["table"], lang)
        columns = _columns(match["columns"], lang)
        if context:
            return t("msg_duplicate_context", lang, table, context, columns)
        return t("msg_duplicate", lang, table, columns)

    match = MISSING_ROW.search(raw)
    if match:
        return t("msg_missing_row", lang, table_title(match["table"], lang))

    if PROCEDURE_ONLY in raw:
        return t("msg_procedure_only", lang)

    if "Access denied" in raw or "command denied" in raw:
        return t("msg_no_permission", lang)

    if "Column" in raw and "cannot be null" in raw:
        column = re.search(r"Column '(\w+)'", raw)
        name = column[1][: -len("_id")] if column and column[1].endswith("_id") else (column[1] if column else "")
        return t("msg_required", lang, field_title(name, lang))

    return t("error", lang, raw)
