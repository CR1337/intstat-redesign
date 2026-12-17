"""A small stand-in for the IMF's SDMX API (api.imf.org/external/sdmx), so the IMF import is tested offline.

It answers only the requests providers.imf_api makes, in the IMF's own formats (copied from real answers, 2026-12):

- 2.1/dataflow: all dataflows (SDMX-ML 2.1, prefixes mes/str/com as the IMF writes them), vintages included,
- 2.1/categoryscheme/IMF/DATASETS_BY_DOMAIN/latest?references=categorisation: the domains and categorisations,
- 2.1/dataflow/<agency>/<flow>/latest?…: dataflow, data structure (dimensions without LocalRepresentation: their code
  list hangs on the concept), concept schemes and full code lists; an unknown dataflow gives 204 without a body,
- 2.1/availableconstraint/<agency>,<flow>,/all: the codes used, series_count and the time range,
- 3.0/data/dataflow/<agency>/<flow>/+/<key>?attributes=…&c[TIME_PERIOD]=ge:<year>-01-01: SDMX-CSV 2.0 with
  labels=name ('STRUCTURE[;]' first). An unknown dataflow or attribute gives 403 without a body; no values a single
  row of dataset attributes, as the IMF does.

    imf = FakeImf({"IMF.STA/IL": international_liquidity()}).start()
    os.environ["INTSTAT_IMF_API"] = imf.url
"""
from __future__ import annotations

import csv
import io
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Optional, Tuple
from urllib.parse import parse_qsl, unquote, urlparse
from xml.sax.saxutils import escape

HEAD = (
    "<?xml version='1.0' encoding='UTF-8'?>\n"
    '<mes:Structure xmlns:mes="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message" '
    'xmlns:str="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure" '
    'xmlns:com="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/common" '
    'xmlns:xml="http://www.w3.org/XML/1998/namespace">'
    '<mes:Header><mes:ID>IDREF1</mes:ID><mes:Test>false</mes:Test><mes:Sender id="IMF"/></mes:Header>'
    "<mes:Structures>"
)
TAIL = "</mes:Structures></mes:Structure>"
DOMAINS = {"ECP": "Economy and prices", "F00": "External sector", "G00": "Financial and monetary sector",
           "H00": "Fiscal sector"}


def _name(text: str) -> str:
    return f'<com:Name xml:lang="en">{escape(text)}</com:Name>'


@dataclass
class FakeFlow:
    title: str
    version: str
    # (id, concept scheme, title, code list id, {code: label}) in key order; the time is not listed
    dimensions: List[Tuple[str, str, str, str, Dict[str, str]]]
    # (code per dimension …, period) -> (value, STATUS)
    observations: Dict[Tuple[str, ...], Tuple[float, str]]
    domain: str = "F00"
    attributes: Tuple[str, ...] = ("SCALE", "IFS_FLAG", "STATUS")


@dataclass
class FakeImf:
    flows: Dict[str, FakeFlow]  # 'AGENCY/FLOW' -> flow
    requests: List[str] = field(default_factory=list)
    url: str = ""
    _server: Optional[ThreadingHTTPServer] = None

    def start(self) -> "FakeImf":
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                fake.requests.append(self.path)
                status, kind, body = fake.answer(self.path)
                self.send_response(status)
                if kind:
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
        url = urlparse(path)
        query = dict(parse_qsl(url.query))
        parts = [unquote(p) for p in url.path.strip("/").split("/")]
        xml = "application/vnd.sdmx.structure+xml;version=2.1"
        if parts == ["2.1", "dataflow"]:
            return 200, xml, self.catalogue().encode("utf-8")
        if parts[:4] == ["2.1", "categoryscheme", "IMF", "DATASETS_BY_DOMAIN"]:
            return 200, xml, self.categories().encode("utf-8")
        if parts[:2] == ["2.1", "dataflow"] and len(parts) >= 4:
            code = f"{parts[2]}/{parts[3]}"
            return (200, xml, self.structure(code).encode("utf-8")) if code in self.flows else (204, "", b"")
        if parts[:2] == ["2.1", "availableconstraint"] and len(parts) >= 3:
            agency, flow = parts[2].split(",")[:2]
            code = f"{agency}/{flow}"
            if code not in self.flows:
                return 404, "application/json", b'{"status":404,"code":40400,"message":"No such dataflow found"}'
            return 200, "application/json", self.constraint(code).encode("utf-8")
        if parts[:3] == ["3.0", "data", "dataflow"] and len(parts) == 7:
            code = f"{parts[3]}/{parts[4]}"
            flow = self.flows.get(code)
            attribute = query.get("attributes", "")
            if flow is None or (attribute not in ("", "none", "all") and attribute not in flow.attributes):
                return 403, "", b""
            since = query.get("c[TIME_PERIOD]", "")
            body = self.data(code, parts[6], since[3:7] if since.startswith("ge:") else None, attribute != "none")
            return 200, "application/vnd.sdmx.data+csv;version=2.0.0;labels=name", body.encode("utf-8")
        return 404, "application/json", b'{"status":404,"code":40400,"message":"not found"}'

    # structures

    def catalogue(self) -> str:
        flows = ""
        for code, flow in self.flows.items():
            agency, flow_id = code.split("/")
            for suffix, title in (("", flow.title), ("_2026_APR_VINTAGE", f"{flow.title} 2026 April")):
                flows += (
                    f'<str:Dataflow agencyID="{agency}" id="{flow_id}{suffix}" version="{flow.version}" isFinal="true">'
                    f'<com:Annotations><com:Annotation id="lastUpdatedAt"/></com:Annotations>{_name(title)}'
                    f'<str:Structure><Ref agencyID="{agency}" id="DSD_{flow_id}" version="{flow.version}" '
                    'package="datastructure" class="DataStructure"/></str:Structure></str:Dataflow>'
                )
        return f"{HEAD}<str:Dataflows>{flows}</str:Dataflows>{TAIL}"

    def categories(self) -> str:
        scheme = "".join(f'<str:Category id="{i}">{_name(n)}</str:Category>' for i, n in DOMAINS.items())
        links = ""
        for number, (code, flow) in enumerate(self.flows.items()):
            agency, flow_id = code.split("/")
            links += (
                f'<str:Categorisation agencyID="SDMX" id="c{number}" version="1.0.0">{_name("Categorisation")}'
                f'<str:Source><Ref agencyID="{agency}" id="{flow_id}" version="{flow.version}" package="datastructure" '
                'class="Dataflow"/></str:Source><str:Target><Ref maintainableParentID="DATASETS_BY_DOMAIN" '
                f'maintainableParentVersion="1.0.0" agencyID="IMF" id="{flow.domain}" package="categoryscheme" '
                'class="Category"/></str:Target></str:Categorisation>'
            )
        return (f'{HEAD}<str:CategorySchemes><str:CategoryScheme agencyID="IMF" id="DATASETS_BY_DOMAIN" '
                f'version="1.0.0">{_name("by Domain")}{scheme}</str:CategoryScheme></str:CategorySchemes>'
                f"<str:Categorisations>{links}</str:Categorisations>{TAIL}")

    def structure(self, code: str) -> str:
        agency, flow_id = code.split("/")
        flow = self.flows[code]
        codelists = concepts = dimensions = ""
        schemes: Dict[str, str] = {}
        for position, (dimension, scheme, title, codelist, codes) in enumerate(flow.dimensions):
            # the full code list, also codes without data, as the IMF's referencepartial gives it
            items = "".join(f'<str:Code id="{c}">{_name(l)}</str:Code>' for c, l in {**codes, "ZZZ": "Unused"}.items())
            codelists += f'<str:Codelist agencyID="IMF" id="{codelist}" version="1.0.0">{_name(codelist)}{items}</str:Codelist>'
            concept_id = "FREQ" if dimension == "FREQUENCY" else dimension
            schemes[scheme] = schemes.get(scheme, "") + (
                f'<str:Concept id="{concept_id}">{_name(title)}<str:CoreRepresentation><str:Enumeration>'
                f'<Ref agencyID="IMF" id="{codelist}" version="1.0.0" package="codelist" class="Codelist"/>'
                "</str:Enumeration></str:CoreRepresentation></str:Concept>")
            dimensions += (
                f'<str:Dimension id="{dimension}" position="{position}"><str:ConceptIdentity>'
                f'<Ref maintainableParentID="{scheme}" maintainableParentVersion="1.0.0" agencyID="IMF" '
                f'id="{concept_id}" package="conceptscheme" class="Concept"/></str:ConceptIdentity></str:Dimension>')
        # the same concept id in another scheme with another code list must not be taken
        schemes["CS_OTHER"] = schemes.get("CS_OTHER", "") + (
            f'<str:Concept id="COUNTRY">{_name("Other country")}<str:CoreRepresentation><str:Enumeration>'
            '<Ref agencyID="IMF" id="CL_OTHER" version="1.0.0" package="codelist" class="Codelist"/>'
            "</str:Enumeration></str:CoreRepresentation></str:Concept>")
        codelists += f'<str:Codelist agencyID="IMF" id="CL_OTHER" version="1.0.0">{_name("x")}<str:Code id="XX">{_name("x")}</str:Code></str:Codelist>'
        for scheme, body in schemes.items():
            concepts += f'<str:ConceptScheme agencyID="IMF" id="{scheme}" version="1.0.0">{_name(scheme)}{body}</str:ConceptScheme>'
        attributes = "".join(f'<str:Attribute id="{a}"/>' for a in flow.attributes)
        return (
            f'{HEAD}<str:Dataflows><str:Dataflow agencyID="{agency}" id="{flow_id}" version="{flow.version}">'
            f'{_name(flow.title)}<str:Structure><Ref agencyID="{agency}" id="DSD_{flow_id}" version="{flow.version}" '
            'package="datastructure" class="DataStructure"/></str:Structure></str:Dataflow></str:Dataflows>'
            f"<str:Codelists>{codelists}</str:Codelists><str:Concepts>{concepts}</str:Concepts>"
            f'<str:DataStructures><str:DataStructure agencyID="{agency}" id="DSD_{flow_id}" version="{flow.version}">'
            f"{_name(flow.title)}<str:DataStructureComponents><str:DimensionList id=\"DimensionDescriptor\">{dimensions}"
            '<str:TimeDimension id="TIME_PERIOD" position="99"/></str:DimensionList>'
            f'<str:AttributeList id="AttributeDescriptor">{attributes}</str:AttributeList>'
            f"</str:DataStructureComponents></str:DataStructure></str:DataStructures>{TAIL}"
        )

    def constraint(self, code: str) -> str:
        flow = self.flows[code]
        values = "".join(
            f'<com:KeyValue id="{d}">' + "".join(f"<com:Value>{c}</com:Value>" for c in codes) + "</com:KeyValue>"
            for d, _, _, _, codes in flow.dimensions)
        periods = sorted(key[-1] for key in flow.observations)
        series = len({key[:-1] for key in flow.observations})
        notes = "".join(
            f'<com:Annotation id="{i}"><com:AnnotationTitle>{t}</com:AnnotationTitle>'
            "<com:AnnotationType>sdmx_metrics</com:AnnotationType></com:Annotation>"
            for i, t in (("series_count", series), ("time_period_start", f"{periods[0]}-01-01"),
                         ("time_period_end", f"{periods[-1]}-01-01")))
        # the IMF sends XML although it says application/json
        return (f'{HEAD}<str:Constraints><str:ContentConstraint id="{code.split("/")[1]}" type="Actual">'
                f'<com:Annotations>{notes}</com:Annotations>{_name("Data Constraint")}'
                f'<str:CubeRegion include="true">{values}</str:CubeRegion></str:ContentConstraint></str:Constraints>{TAIL}')

    # data

    def data(self, code: str, key: str, since: Optional[str], status: bool = True) -> str:
        agency, flow_id = code.split("/")
        flow = self.flows[code]
        wanted = [None if p in ("*", "") else set(p.split("+")) for p in key.split(".")]
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        header = ["STRUCTURE[;]", "STRUCTURE_ID", "STRUCTURE_NAME", "ACTION"]
        for dimension, _, title, _, _ in flow.dimensions:
            header += [dimension, title]
        header += ["TIME_PERIOD", "Time Period", "OBS_VALUE", "Observation value"] + (["STATUS", "Status"] if status else [])
        writer.writerow(header)
        structure = f"{agency}:{flow_id}({flow.version})"
        rows = 0
        for (*codes, period), (value, flag) in flow.observations.items():
            if any(w is not None and c not in w for w, c in zip(wanted, codes)):
                continue
            if since and period[:4] < since:
                continue
            row = ["dataflow", structure, flow.title, "R"]
            for (_, _, _, _, labels), c in zip(flow.dimensions, codes):
                row += [c, labels[c]]
            writer.writerow(row + [period, "", repr(value), ""] + ([flag, ""] if status else []))
            rows += 1
        if not rows:
            writer.writerow(["dataflow", structure, flow.title, "R"] + [""] * (len(header) - 4))
        return out.getvalue()


def international_liquidity() -> FakeFlow:
    """IL, reserves excluding gold in US dollars, from the real answer (provider_samples/imf), Germany, Croatia,
    Lithuania, Kosovo and the World 2014, 2015, 2023, 2024; plus a made-up quarterly value for Germany."""
    countries = {"DEU": "Germany", "HRV": "Croatia, Republic of", "LTU": "Lithuania, Republic of",
                 "KOS": "Kosovo, Republic of", "G001": "World"}
    values = {
        "DEU": (62265928847.91952, 58506810555.42492, 100391427874.5271, 96791570856.24264),
        "HRV": (15423620715.61234, 14966894623.41563, 3175829868.248048, 3335294932.654488),
        "LTU": (8503938563.480841, 1498930153.84852, 5782567555.746371, 6919199882.10623),
        "KOS": (783153103.7648532, 770550134.5075626, 1245423955.078416, 1310096686.956578),
        "G001": (12011546527337.89, 11294345011743.8, 13338354238628.32, 13325844924629.1),
    }
    status = {("HRV", "2023"): "B", ("LTU", "2015"): "B"}
    observations: Dict[Tuple[str, ...], Tuple[float, str]] = {}
    for country, numbers in values.items():
        for period, value in zip(("2014", "2015", "2023", "2024"), numbers):
            observations[(country, "RXF11_REVS", "USD", "A", period)] = (value, status.get((country, period), ""))
    observations[("DEU", "RXF11_REVS", "USD", "Q", "2024-Q4")] = (96791570856.24264, "")
    return FakeFlow(
        title="International Liquidity (IL)", version="13.0.1",
        dimensions=[
            ("COUNTRY", "CS_IL", "Country", "CL_IL_COUNTRY", countries),
            ("INDICATOR", "CS_IL", "Indicator", "CL_IL_INDICATOR", {"RXF11_REVS": "Reserves excluding gold"}),
            ("UNIT", "CS_MASTER_DATA", "Unit of Measure", "CL_UNIT", {"USD": "US dollar"}),
            ("FREQUENCY", "CS_MASTER_SYSTEM", "Frequency", "CL_FREQ", {"A": "Annual", "Q": "Quarterly"}),
        ],
        observations=observations,
    )


def world_economic_outlook() -> FakeFlow:
    """WEO (IMF.RES), real GDP growth (illustrative values); its structure has no flag attribute."""
    return FakeFlow(
        title="World Economic Outlook (WEO)", version="9.0.0", domain="ECP", attributes=("SCALE",),
        dimensions=[
            ("COUNTRY", "CS_MASTER_DATA", "Country", "CL_WEO_COUNTRY", {"DEU": "Germany", "FRA": "France"}),
            ("INDICATOR", "CS_WEO", "Indicator", "CL_WEO_INDICATOR",
             {"NGDP_RPCH": "Gross domestic product (GDP), Constant prices, Percent change"}),
            ("FREQUENCY", "CS_MASTER_SYSTEM", "Frequency", "CL_FREQ", {"A": "Annual"}),
        ],
        observations={("DEU", "NGDP_RPCH", "A", "2024"): (-0.2, ""), ("FRA", "NGDP_RPCH", "A", "2024"): (1.1, "")},
    )
