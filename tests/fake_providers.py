"""Small stand-ins for the OECD's SDMX API and the World Bank's Indicators API, so their imports are tested offline.

Both answer only the requests the import makes, in the providers' own formats (checked against real answers):

- FakeOecd: the catalogue (dataflow/all, SDMX-ML), the structure of a dataflow (dataflow/<agency>/<flow>/latest,
  SDMX-ML) and the data (data/<agency>,<flow>,/<key>, SDMX-CSV 2.0 with labels), filtered by the key and
  startPeriod. No values give 404 'NoRecordsFound', an unknown dataflow 404 as well, like the real service.
- FakeWorldBank: the indicator list of source 2 (JSON), one indicator (JSON) and the data per country and year
  (JSON, in pages of per_page rows, filtered by date=<from>:<to>). An unknown indicator gives the API's error JSON.

    oecd = FakeOecd({"OECD.ELS.SAE,DSD_POP@DF_POP": FakeFlow(...)}).start()
    os.environ["INTSTAT_OECD_API"] = oecd.url
"""
from __future__ import annotations

import csv
import io
import json
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Optional, Tuple
from urllib.parse import parse_qsl, unquote, urlparse
from xml.sax.saxutils import escape

Labels = Tuple[str, str]  # English, French


class _Server:
    requests: List[str]
    url: str
    _server: Optional[ThreadingHTTPServer]

    def start(self):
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

    def answer(self, path: str) -> Tuple[int, str, bytes]:
        raise NotImplementedError


# the OECD

@dataclass
class FakeFlow:
    title: Labels
    # (id, title, {code: label}) in key order; the time is not listed
    dimensions: List[Tuple[str, str, Dict[str, str]]]
    # (code per dimension …, period) -> (value, OBS_STATUS)
    observations: Dict[Tuple[str, ...], Tuple[float, str]]
    # categories of the scheme OECDCS1 it is filed under, as 'TOPIC.SUBTOPIC'
    categories: Tuple[str, ...] = ("SOC.SOC_DEM",)


@dataclass
class FakeOecd(_Server):
    flows: Dict[str, FakeFlow]  # 'AGENCY,FLOW' -> flow
    requests: List[str] = field(default_factory=list)
    url: str = ""
    _server: Optional[ThreadingHTTPServer] = None

    def answer(self, path: str) -> Tuple[int, str, bytes]:
        url = urlparse(path)
        query = dict(parse_qsl(url.query))
        parts = [unquote(p) for p in url.path.strip("/").split("/")]
        if parts == ["dataflow", "all"]:
            return 200, "application/xml", self.catalogue().encode("utf-8")
        if parts[:3] == ["categoryscheme", "OECD", "OECDCS1"]:
            return 200, "application/xml", self.categories().encode("utf-8")
        if parts[0] == "dataflow" and len(parts) >= 3:
            code = f"{parts[1]},{parts[2]}"
            if code not in self.flows:
                return 404, "text/plain", b"NoResultsFound: Could not find requested structures"
            return 200, "application/xml", self.structure(code).encode("utf-8")
        if parts[0] == "data" and len(parts) == 3:
            agency, flow = parts[1].split(",")[:2]
            code = f"{agency},{flow}"
            if code not in self.flows:
                return 404, "text/plain", b"Could not find Dataflow and/or DSD related with this data request"
            body = self.data(code, parts[2], query.get("startPeriod"))
            if body is None:
                return 404, "text/plain", b"NoRecordsFound"
            return 200, "application/vnd.sdmx.data+csv; charset=utf-8", body.encode("utf-8")
        return 404, "text/plain", b"not found"

    @staticmethod
    def _names(labels: Labels) -> str:
        return "".join(f'<c:Name xml:lang="{lang}">{escape(text)}</c:Name>' for lang, text in zip(("en", "fr"), labels))

    def _message(self, body: str) -> str:
        return (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<message:Structure xmlns:message="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message" '
            'xmlns:structure="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure" '
            'xmlns:common="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/common">'
            f"<message:Structures>{body}</message:Structures></message:Structure>"
        ).replace("<s:", "<structure:").replace("</s:", "</structure:").replace("<c:", "<common:").replace("</c:", "</common:")

    def catalogue(self) -> str:
        flows = "".join(
            f'<s:Dataflow id="{code.split(",")[1]}" agencyID="{code.split(",")[0]}" version="1.0">{self._names(flow.title)}</s:Dataflow>'
            for code, flow in self.flows.items()
        )
        return self._message(f"<s:Dataflows>{flows}</s:Dataflows>")

    TOPICS = {"SOC": (("Society", "Société"), {"SOC_DEM": ("Demography", "Démographie")}),
              "ECO": (("Economy", "Économie"), {"ECO_NAD": ("National accounts", "Comptes nationaux")})}

    def categories(self) -> str:
        """The category scheme OECDCS1 with the categorisations of every flow."""
        categories = "".join(
            f'<s:Category id="{topic}">{self._names(names)}'
            + "".join(f'<s:Category id="{sub}">{self._names(sub_names)}</s:Category>' for sub, sub_names in subs.items())
            + "</s:Category>"
            for topic, (names, subs) in self.TOPICS.items()
        )
        links = "".join(
            f'<s:Categorisation id="C{i}_{j}" agencyID="OECD" version="1.0"><s:Source><Ref id="{code.split(",")[1]}" '
            f'agencyID="{code.split(",")[0]}" version="1.0" class="Dataflow"/></s:Source><s:Target><Ref id="{category}" '
            f'maintainableParentID="OECDCS1" agencyID="OECD" class="Category"/></s:Target></s:Categorisation>'
            for i, (code, flow) in enumerate(self.flows.items()) for j, category in enumerate(flow.categories)
        )
        return self._message(
            f'<s:CategorySchemes><s:CategoryScheme id="OECDCS1" agencyID="OECD" version="5.4">{self._names(("Topic", "Thème"))}'
            f"{categories}</s:CategoryScheme></s:CategorySchemes><s:Categorisations>{links}</s:Categorisations>"
        )

    def structure(self, code: str) -> str:
        agency, flow_id = code.split(",")
        flow = self.flows[code]
        codelists = "".join(
            f'<s:Codelist id="CL_{d}" agencyID="OECD" version="1.0">{self._names((d, d))}'
            + "".join(f'<s:Code id="{c}">{self._names((label, label))}</s:Code>' for c, label in codes.items())
            + "</s:Codelist>"
            for d, _, codes in flow.dimensions
        )
        concepts = "".join(f'<s:Concept id="{d}">{self._names((title, title))}</s:Concept>' for d, title, _ in flow.dimensions)
        dimensions = "".join(
            f'<s:Dimension id="{d}" position="{i + 1}"><s:ConceptIdentity><Ref id="{d}"/></s:ConceptIdentity>'
            f'<s:LocalRepresentation><s:Enumeration><Ref id="CL_{d}"/></s:Enumeration></s:LocalRepresentation></s:Dimension>'
            for i, (d, _, _) in enumerate(flow.dimensions)
        )
        return self._message(
            f'<s:Dataflows><s:Dataflow id="{flow_id}" agencyID="{agency}" version="1.0">{self._names(flow.title)}</s:Dataflow></s:Dataflows>'
            f"<s:Codelists>{codelists}</s:Codelists>"
            f'<s:Concepts><s:ConceptScheme id="CS">{concepts}</s:ConceptScheme></s:Concepts>'
            f'<s:DataStructures><s:DataStructure id="DSD"><s:DataStructureComponents><s:DimensionList>'
            f'{dimensions}<s:TimeDimension id="TIME_PERIOD" position="{len(flow.dimensions) + 1}"/>'
            "</s:DimensionList></s:DataStructureComponents></s:DataStructure></s:DataStructures>"
        )

    def data(self, code: str, key: str, since: Optional[str]) -> Optional[str]:
        """SDMX-CSV 2.0, labels=name, as the OECD sends with format=csvfilewithlabels; None without any value."""
        flow = self.flows[code]
        wanted = [set(p.split("+")) if p else None for p in key.split(".")] if key != "all" else [None] * len(flow.dimensions)
        rows = [
            (k, v) for k, v in flow.observations.items()
            if all(w is None or k[i] in w for i, w in enumerate(wanted)) and (since is None or k[-1] >= since)
        ]
        if not rows:
            return None
        agency, flow_id = code.split(",")
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\r\n")
        header = ["STRUCTURE", "STRUCTURE_ID", "STRUCTURE_NAME", "ACTION"]
        for d, title, _ in flow.dimensions:
            header += [d, title]
        header += ["TIME_PERIOD", "Time period", "OBS_VALUE", "Observation value", "OBS_STATUS", "Observation status"]
        writer.writerow(header)
        status_names = {"A": "Normal value", "E": "Estimated value", "P": "Provisional value"}
        for k, (value, status) in rows:
            row = ["DATAFLOW", f"{agency}:{flow_id}(1.0)", flow.title[0], "I"]
            for i, (_, _, codes) in enumerate(flow.dimensions):
                row += [k[i], codes[k[i]]]
            row += [k[-1], "", f"{value:g}", "", status, status_names.get(status, "")]
            writer.writerow(row)
        return out.getvalue()


def oecd_population(years: Tuple[int, ...] = (2023, 2024, 2025)) -> FakeFlow:
    """Population by measure and sex in `years`: Germany, France (the last year estimated) and the OECD total."""
    people = {"DEU": ("Germany", 83_500_000), "FRA": ("France", 68_400_000), "OECD": ("OECD", 1_390_000_000)}
    observations = {}
    for area, (_, value) in people.items():
        for year in years:
            for sex, share in (("_T", 1.0), ("F", 0.51)):
                status = "E" if area == "FRA" and year == years[-1] else "A"
                observations[(area, "POP", "PS", sex, str(year))] = (round(value * share + (year - years[0]) * 1000), status)
    return FakeFlow(
        title=("Historical population data", "Données historiques sur la population"),
        dimensions=[
            ("REF_AREA", "Reference area", {a: n for a, (n, _) in people.items()}),
            ("MEASURE", "Measure", {"POP": "Population"}),
            ("UNIT_MEASURE", "Unit of measure", {"PS": "Persons"}),
            ("SEX", "Sex", {"_T": "Total", "F": "Female"}),
        ],
        observations=observations,
    )


# the World Bank

@dataclass
class FakeIndicator:
    name: str
    # (ISO3 or aggregate code, country name, year) -> value or None
    values: Dict[Tuple[str, str, int], Optional[float]]
    topics: Tuple[str, ...] = ()
    # answers data requests in a format the import doesn't know, as after a change of the API
    changed_format: bool = False


@dataclass
class FakeWorldBank(_Server):
    indicators: Dict[str, FakeIndicator]
    requests: List[str] = field(default_factory=list)
    url: str = ""
    _server: Optional[ThreadingHTTPServer] = None

    @staticmethod
    def _error(value: str) -> bytes:
        return json.dumps([{"message": [{"id": "120", "key": "Invalid value", "value": value}]}]).encode("utf-8")

    def answer(self, path: str) -> Tuple[int, str, bytes]:
        url = urlparse(path)
        query = dict(parse_qsl(url.query))
        parts = [unquote(p) for p in url.path.strip("/").split("/")]
        per_page, page = int(query.get("per_page", 50)), int(query.get("page", 1))
        if parts == ["source", "2", "indicator"]:
            rows = [{"id": c, "name": i.name, "unit": "", "source": {"id": "2", "value": "World Development Indicators"},
                     "sourceNote": "", "sourceOrganization": "",
                     # the API pads topic names with blanks
                     "topics": [{"id": str(n), "value": f"{topic} "} for n, topic in enumerate(i.topics)]}
                    for c, i in self.indicators.items()]
            return 200, "application/json", json.dumps([self._meta(page, per_page, len(rows)), rows]).encode("utf-8")
        if parts[0] == "indicator" and len(parts) == 2:
            found = self.indicators.get(parts[1])
            if found is None:
                return 200, "application/json", self._error("The provided parameter value is not valid")
            return 200, "application/json", json.dumps([self._meta(1, 50, 1), [{"id": parts[1], "name": found.name}]]).encode("utf-8")
        if parts[:3] == ["country", "all", "indicator"] and len(parts) == 4:
            found = self.indicators.get(parts[3])
            if found is None:
                return 200, "application/json", self._error("The provided parameter value is not valid")
            if found.changed_format:
                return 200, "application/json", json.dumps({"data": [{"economy": "DEU", "time": "YR2025", "val": 1}]}).encode("utf-8")
            first, last = (int(y) for y in query["date"].split(":")) if "date" in query else (0, 9999)
            rows = [
                {"indicator": {"id": parts[3], "value": found.name}, "country": {"id": code[:2], "value": name},
                 "countryiso3code": code, "date": str(year), "value": value, "unit": "", "obs_status": "", "decimal": 0}
                for (code, name, year), value in sorted(found.values.items(), key=lambda item: (item[0][0], -item[0][2]))
                if first <= year <= last
            ]
            meta = self._meta(page, per_page, len(rows))
            meta.update({"sourceid": "2", "lastupdated": "2026-11-11"})
            return 200, "application/json", json.dumps([meta, rows[(page - 1) * per_page: page * per_page]]).encode("utf-8")
        return 200, "application/json", self._error("The provided parameter value is not valid")

    @staticmethod
    def _meta(page: int, per_page: int, total: int) -> dict:
        return {"page": page, "pages": max(1, -(-total // per_page)), "per_page": per_page, "total": total}


def worldbank_population() -> FakeIndicator:
    """Total population 2022–2025: Germany, France (2025 missing) and the world (an aggregate)."""
    people = {("DEU", "Germany"): 83_000_000, ("FRA", "France"): 68_000_000, ("WLD", "World"): 8_000_000_000}
    values: Dict[Tuple[str, str, int], Optional[float]] = {}
    for (code, name), value in people.items():
        for year in (2022, 2023, 2024, 2025):
            values[(code, name, year)] = None if code == "FRA" and year == 2025 else float(value + (year - 2022) * 100_000)
    return FakeIndicator("Population, total", values, ("Health", "Climate Change"))


def worldbank_forest(year: int = 2022) -> FakeIndicator:
    """Forest area in one year: Germany, France and the world."""
    return FakeIndicator("Forest area (% of land area)", {
        ("DEU", "Germany", year): 32.7, ("FRA", "France", year): 31.6, ("WLD", "World", year): 31.1,
    }, ("Environment",))
