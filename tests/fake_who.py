"""A small stand-in for the WHO's GHO OData API and the GHO website's content API, so the WHO import is tested offline.

It answers only the requests providers/who_api.py makes, in the formats of the real services (checked against real
answers in December 2026):

- GHO OData (under /api): `Indicator` (optionally `$filter=IndicatorCode eq '…'`), `Dimension`,
  `DIMENSION/<type>/DimensionValues` and an indicator's data `/<code>` with `$filter`, `$select`, `$orderby=TimeDim`,
  `$top` and `$count`. Filters understand what the module sends: eq, ne, ge, in (…), and, or, null, parentheses.
  An unknown indicator gives 404 with an empty body, an unknown property 400 with the API's error JSON, a selection
  without values an empty `value` list, like the real service.
- the website (under /news): `themes` (with Topics and their IndicatorGroups' Id) and `indicatorgroups` (with
  Indicators and their IndicatorDefinition's Code), 100 per page with `$top`, `$skip` and `$count`.

    fake = FakeWho({"WHOSIS_000001": life_expectancy()}).start()
    os.environ["INTSTAT_WHO_API"] = fake.url + "/api"
    os.environ["INTSTAT_WHO_TOPICS_API"] = fake.url + "/news"
"""
from __future__ import annotations

import json
import re
import threading
import uuid
import zlib
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Optional, Tuple
from urllib.parse import parse_qsl, unquote, urlparse

CONTEXT = "https://ghoapi.azureedge.net/api/$metadata#"
FIELDS = ("Id", "IndicatorCode", "SpatialDimType", "SpatialDim", "ParentLocationCode", "TimeDimType", "ParentLocation",
          "Dim1Type", "TimeDim", "Dim1", "Dim2Type", "Dim2", "Dim3Type", "Dim3", "DataSourceDimType", "DataSourceDim",
          "Value", "NumericValue", "Low", "High", "Comments", "Date", "TimeDimensionValue", "TimeDimensionBegin",
          "TimeDimensionEnd")
PARENTS = {"DEU": ("EUR", "Europe"), "FRA": ("EUR", "Europe"), "ISL": ("EUR", "Europe"), "MDV": ("SEAR", "South-East Asia")}
DIMENSIONS = {
    "COUNTRY": ("Country, territory or area", {"DEU": "Germany", "FRA": "France", "ISL": "Iceland", "MDV": "Maldives"}),
    "SEX": ("Sex", {"SEX_BTSX": "Both sexes", "SEX_FMLE": "Female", "SEX_MLE": "Male", "SEX_NOA": "Not applicable"}),
    "REGION": ("WHO regions", {"EUR": "Europe", "SEAR": "South-East Asia"}),
}


def gho_row(indicator: str, spatial: str, year: int, value: str, numeric: Optional[float], sex: Optional[str] = None,
            date: str = "2026-10-01T16:11:13.08+02:00", period: Optional[str] = None) -> dict:
    """One observation as the GHO delivers it."""
    kind = "COUNTRY" if spatial in PARENTS else "GLOBAL" if spatial == "GLOBAL" else "WORLDBANKINCOMEGROUP" if spatial.startswith("WB_") else "REGION"
    parent = PARENTS.get(spatial, (None, None))
    first, last = (period or str(year)).split("-")[0], (period or str(year)).split("-")[-1]
    row = {
        "Id": zlib.crc32(f"{indicator}{spatial}{year}{sex}".encode()) % 10_000_000, "IndicatorCode": indicator, "SpatialDimType": kind,
        "SpatialDim": spatial, "ParentLocationCode": parent[0], "TimeDimType": "YEAR", "ParentLocation": parent[1],
        "Dim1Type": "SEX" if sex else None, "TimeDim": year, "Dim1": sex, "Dim2Type": None, "Dim2": None,
        "Dim3Type": None, "Dim3": None, "DataSourceDimType": None, "DataSourceDim": None, "Value": value,
        "NumericValue": numeric, "Low": None, "High": None, "Comments": None, "Date": date,
        "TimeDimensionValue": period or str(year), "TimeDimensionBegin": f"{first}-01-01T00:00:00+01:00",
        "TimeDimensionEnd": f"{last}-12-31T00:00:00+01:00",
    }
    return {name: row[name] for name in FIELDS}


@dataclass
class FakeIndicator:
    name: str
    rows: List[dict]
    # (theme, topic, indicator group) of the website it is filed under
    filed: Tuple[Tuple[str, str, str], ...] = ()


def life_expectancy() -> FakeIndicator:
    """WHOSIS_000001 for Germany, France and aggregates, 2020–2021, three sexes (values of the real API)."""
    values = {
        ("DEU", 2020): {"SEX_BTSX": "80.8 [80.7-80.9]", "SEX_FMLE": "83.1 [83-83.1]", "SEX_MLE": "78.5 [78.5-78.6]"},
        ("DEU", 2021): {"SEX_BTSX": "80.6 [80.5-80.7]", "SEX_FMLE": "82.9 [82.9-83]", "SEX_MLE": "78.3 [78.2-78.3]"},
        ("FRA", 2020): {"SEX_BTSX": "82 [81.9-82]", "SEX_FMLE": "84.7 [84.6-84.7]", "SEX_MLE": "79.1 [79.1-79.2]"},
        ("FRA", 2021): {"SEX_BTSX": "82.1 [82-82.2]", "SEX_FMLE": "84.8 [84.7-84.9]", "SEX_MLE": "79.3 [79.2-79.4]"},
        ("EUR", 2021): {"SEX_BTSX": "76.4 [76.1-76.7]"},
        ("WB_HI", 2021): {"SEX_BTSX": "78.3 [78.2-78.5]"},
        ("GLOBAL", 2021): {"SEX_BTSX": "71.5 [70.2-72.7]"},
    }
    rows = [gho_row("WHOSIS_000001", spatial, year, text, float(text.split()[0]), sex)
            for (spatial, year), by_sex in values.items() for sex, text in by_sex.items()]
    return FakeIndicator("Life expectancy at birth (years)", rows, (
        ("World Health Statistics", "World Health Statistics", "Life expectancy"),
        ("Global Health Estimates: Life expectancy and leading causes of death and disability",
         "Life expectancy and life tables", "Life expectancy and healthy life expectancy"),
    ))


def people_with_hiv() -> FakeIndicator:
    """HIV_0000000001: values the GHO states only as bounds ('<500'), no breakdown (real values)."""
    date = "2026-07-31T13:20:25.203+02:00"
    rows = [
        gho_row("HIV_0000000001", "DEU", 2023, "94 000 [82 000 - 100 000]", 94000.0, date=date),
        gho_row("HIV_0000000001", "ISL", 2023, "<500 [<500 - <500]", 500.0, date=date),
        gho_row("HIV_0000000001", "MDV", 2023, "<100 [<100 - <200]", 100.0, date=date),
        gho_row("HIV_0000000001", "EUR", 2023, "2 900 000 [2 600 000 - 3 200 000]", 2900000.0, date=date),
    ]
    return FakeIndicator("Estimated number of people (all ages) living with HIV", rows,
                         (("HIV", "Data on the size of the HIV epidemic", "HIV, Data on the size of the HIV epidemic"),))


class FilterError(ValueError):
    pass


def _matcher(condition: str):
    """An OData $filter as a test on a row: the operators the module uses, translated to Python."""
    tokens = re.findall(r"'(?:[^']|'')*'|\d+|[A-Za-z_][A-Za-z0-9_]*|[(),]", condition)
    if re.sub(r"\s+", "", "".join(tokens)) != re.sub(r"\s+", "", condition):
        raise FilterError(condition)
    words = {"eq": "==", "ne": "!=", "ge": ">=", "gt": ">", "le": "<=", "lt": "<", "and": "and", "or": "or",
             "null": "None", "in": "in", "not": "not"}
    out: List[str] = []
    brackets: List[str] = []  # the closing character per open parenthesis
    for token in tokens:
        if token.startswith("'"):
            # the service compares text without regard to case
            out.append(repr(token[1:-1].replace("''", "'").casefold()))
        elif token.isdigit():
            out.append(token)
        elif token == "(":
            in_list = bool(out) and out[-1] == "in"
            out.append("[" if in_list else "(")
            brackets.append("]" if in_list else ")")
        elif token == ")":
            out.append(brackets.pop())
        elif token == ",":
            out.append(",")
        elif token in words:
            out.append(words[token])
        else:
            if token not in FIELDS:
                raise FilterError(f"Could not find a property named '{token}' on type 'Default.GHO'.")
            out.append(f"fold(row[{token!r}])")
    expression = " ".join(out)
    def fold(value):
        return value.casefold() if isinstance(value, str) else value

    return lambda row: bool(eval(expression, {"__builtins__": {}}, {"row": row, "fold": fold}))  # noqa: S307 (test stand-in)


@dataclass
class FakeWho:
    indicators: Dict[str, FakeIndicator]
    requests: List[str] = field(default_factory=list)
    url: str = ""
    _server: Optional[ThreadingHTTPServer] = None

    def start(self) -> "FakeWho":
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                fake.requests.append(self.path)
                status, kind, body = fake.answer(self.path)
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def stop(self) -> None:
        if self._server:
            self._server.shutdown()

    @staticmethod
    def _json(body: dict, status: int = 200) -> Tuple[int, str, bytes]:
        return status, "application/json; odata.metadata=minimal; odata.streaming=true", json.dumps(body).encode("utf-8")

    def answer(self, path: str) -> Tuple[int, str, bytes]:
        url = urlparse(path)
        query = dict(parse_qsl(url.query))
        parts = [unquote(p) for p in url.path.strip("/").split("/")]
        if parts[0] == "news" and len(parts) == 2:
            return self.website(parts[1], query)
        if parts[0] != "api" or len(parts) < 2:
            return 404, "text/html", b""
        if parts[1:] == ["Indicator"]:
            rows = [{"IndicatorCode": code, "IndicatorName": i.name, "Language": "EN"} for code, i in self.indicators.items()]
            return self._answer("Indicator", rows, query)
        if parts[1:] == ["Dimension"]:
            return self._json({"@odata.context": CONTEXT + "Dimension",
                               "value": [{"Code": code, "Title": title} for code, (title, _) in DIMENSIONS.items()]})
        if parts[1] == "DIMENSION" and len(parts) == 4 and parts[3] == "DimensionValues":
            _, values = DIMENSIONS.get(parts[2], ("", {}))
            return self._json({"@odata.context": CONTEXT + "Collection(Default.DIMENSION_VALUE)", "value": [
                {"Code": code, "Title": title, "ParentDimension": None, "Dimension": parts[2], "ParentCode": None,
                 "ParentTitle": None} for code, title in values.items()]})
        # the entity sets are not case sensitive
        found = {c.upper(): c for c in self.indicators}.get(parts[1].upper())
        if len(parts) != 2 or found is None:
            return 404, "text/html", b""
        return self._answer(found, self.indicators[found].rows, query)

    def _answer(self, name: str, rows: List[dict], query: Dict[str, str]) -> Tuple[int, str, bytes]:
        try:
            if query.get("$filter"):
                test = _matcher(query["$filter"])
                rows = [r for r in rows if test({**{f: None for f in FIELDS}, **r, "IndicatorCode": r.get("IndicatorCode")})]
        except FilterError as e:
            return self._json({"error": {"code": "", "message": f"The query specified in the URI is not valid. {e}",
                                         "details": []}}, 400)
        order = query.get("$orderby", "")
        if order.startswith("TimeDim"):
            rows = sorted(rows, key=lambda r: r["TimeDim"], reverse=order.endswith("desc"))
        body: dict = {"@odata.context": CONTEXT + name}
        if query.get("$count") == "true":
            body["@odata.count"] = len(rows)
        if "$top" in query:
            rows = rows[: int(query["$top"])]
        if "$select" in query:
            chosen = query["$select"].split(",")
            body["@odata.context"] = CONTEXT + f"{name}({query['$select']})"
            rows = [{c: r.get(c) for c in chosen} for r in rows]
        body["value"] = rows
        return self._json(body)

    # the website's content API

    def _groups(self) -> Dict[str, List[str]]:
        """Indicator group -> GHO codes."""
        groups: Dict[str, List[str]] = {}
        for code, indicator in self.indicators.items():
            for _, _, group in indicator.filed:
                groups.setdefault(group, []).append(code)
        return groups

    @staticmethod
    def _id(name: str) -> str:
        return str(uuid.uuid5(uuid.NAMESPACE_URL, name))

    def website(self, entity: str, query: Dict[str, str]) -> Tuple[int, str, bytes]:
        if entity == "themes":
            themes: Dict[str, Dict[str, List[str]]] = {}
            for indicator in self.indicators.values():
                for theme, topic, group in indicator.filed:
                    groups = themes.setdefault(theme, {}).setdefault(topic, [])
                    if group not in groups:
                        groups.append(group)
            entries = [{"Title": theme, "Topics": [
                {"Title": topic, "IndicatorGroups": [{"Id": self._id(g)} for g in groups]} for topic, groups in topics.items()
            ]} for theme, topics in themes.items()]
        elif entity == "indicatorgroups":
            entries = [{"Id": self._id(group), "Indicators": [
                {"Id": self._id(group + code), "IndicatorDefinition": {"Code": code}} for code in codes
            ]} for group, codes in self._groups().items()]
        else:
            return 404, "text/html", b""
        top = int(query.get("$top", 50))
        if top > 100:
            return self._json({"error": {"code": "BadRequest", "message": f"The limit of '100' for Top query has been exceeded. The value from the incoming request is '{top}'."}}, 400)
        skip = int(query.get("$skip", 0))
        body: dict = {"@odata.context": f"http://www.who.int/api/news/$metadata#{entity}"}
        if query.get("$count") == "true":
            body["@odata.count"] = len(entries)
        body["value"] = entries[skip: skip + top]
        return self._json(body)
