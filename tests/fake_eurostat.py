"""A small stand-in for the Eurostat dissemination API, so the API import is tested without internet.

It answers the three requests the import makes, in Eurostat's formats: the catalogue (catalogue/toc/txt), the
structure of a dataset (sdmx/2.1/dataflow/…, SDMX-ML with names in German and English) and the data
(statistics/1.0/data/…, JSON-stat 2.0, filtered by the query like the real service). A dataset marked `too_large`
answers data requests with 413 'ASYNCHRONOUS_RESPONSE', as Eurostat does for big selections.

    fake = FakeEurostat({"demo": FakeDataset(...)}).start()
    os.environ["INTSTAT_EUROSTAT_API"] = fake.url
"""
from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Optional, Tuple
from urllib.parse import parse_qsl, urlparse
from xml.sax.saxutils import escape

Labels = Tuple[str, str]  # German, English


@dataclass
class FakeDataset:
    title: Labels
    # (id, title, {code: (label de, label en)}) in the dataset's order; time comes last and is not listed
    dimensions: List[Tuple[str, Labels, Dict[str, Labels]]]
    # (code per dimension …, period) -> (value or None, flag)
    observations: Dict[Tuple[str, ...], Tuple[Optional[float], str]]
    too_large: bool = False
    # the folders the catalogue files it under: theme and subtheme
    theme: Labels = ("Bevölkerung und soziale Bedingungen", "Population and social conditions")
    subtheme: Labels = ("Demografie", "Demography")

    def periods(self) -> List[str]:
        return sorted({key[-1] for key in self.observations})


@dataclass
class FakeEurostat:
    datasets: Dict[str, FakeDataset]
    requests: List[str] = field(default_factory=list)
    url: str = ""
    _server: Optional[ThreadingHTTPServer] = None

    def start(self) -> "FakeEurostat":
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

    # answers

    def answer(self, path: str) -> Tuple[int, str, bytes]:
        url = urlparse(path)
        query = parse_qsl(url.query)
        lang = dict(query).get("lang", "en").lower()
        parts = url.path.strip("/").split("/")
        if url.path == "/catalogue/toc/txt":
            return 200, "text/plain; charset=utf-8", self.catalogue(lang).encode("utf-8")
        if parts[:3] == ["sdmx", "2.1", "dataflow"] and len(parts) >= 5:
            dataset = self.datasets.get(parts[4].lower())
            if dataset is None:
                return 404, "text/xml", _fault(f"ERR_NOT_FOUND_4: {parts[4]} is not available for dissemination.")
            return 200, "application/xml", self.structure(parts[4].lower(), dataset).encode("utf-8")
        if parts[:3] == ["statistics", "1.0", "data"] and len(parts) == 4:
            dataset = self.datasets.get(parts[3].lower())
            if dataset is None:
                return 404, "application/json", _error(404, f"ERR_NOT_FOUND_4: {parts[3].upper()} is not available.")
            if dataset.too_large:
                return 413, "application/json", _error(413, "ASYNCHRONOUS_RESPONSE. Your request will be treated asynchronously.")
            return 200, "application/json", json.dumps(self.data(parts[3].lower(), dataset, query, lang)).encode("utf-8")
        return 404, "text/plain", b"not found"

    def catalogue(self, lang: str) -> str:
        index = 0 if lang == "de" else 1
        lines = ['"title"\t"code"\t"type"\t"last update of data"\t"last table structure change"\t"data start"\t"data end"\t"values"',
                 '"Datenbank nach Themen"\t"data"\t"folder"\t" "\t" "\t" "\t" "\t']
        folders = set()
        for code, dataset in sorted(self.datasets.items(), key=lambda item: (item[1].theme, item[1].subtheme)):
            periods = dataset.periods()
            for depth, folder in ((1, dataset.theme[index]), (2, dataset.subtheme[index])):
                if (depth, folder) not in folders:
                    folders.add((depth, folder))
                    lines.append(f'"{"    " * depth}{folder}"\t"f{depth}"\t"folder"\t" "\t" "\t" "\t" "\t')
            lines.append(
                f'"            {dataset.title[index]}"\t"{code}"\t"dataset"\t"01.12.2026"\t"01.12.2026"\t'
                f'"{periods[0]}"\t"{periods[-1]}"\t{len(dataset.observations) * (1000 if dataset.too_large else 1)}'
            )
        return "\n".join(lines) + "\n"

    def structure(self, code: str, dataset: FakeDataset) -> str:
        def names(labels: Labels) -> str:
            return "".join(f'<c:Name xml:lang="{lang}">{escape(text)}</c:Name>' for lang, text in zip(("de", "en"), labels))

        used = [{key[i] for key in self.observations_of(dataset)} for i in range(len(dataset.dimensions))]
        codelists = "".join(
            f'<s:Codelist id="{d.upper()}" agencyID="ESTAT" version="1.0">{names(title)}'
            + "".join(f'<s:Code id="{c}">{names(label)}</s:Code>' for c, label in codes.items() if c in used[i])
            + "</s:Codelist>"
            for i, (d, title, codes) in enumerate(dataset.dimensions)
        )
        concepts = "".join(f'<s:Concept id="{d}">{names(title)}</s:Concept>' for d, title, _ in dataset.dimensions)
        dimensions = "".join(
            f'<s:Dimension id="{d}" position="{i + 1}"><s:ConceptIdentity><Ref id="{d}"/></s:ConceptIdentity>'
            f'<s:LocalRepresentation><s:Enumeration><Ref id="{d.upper()}"/></s:Enumeration></s:LocalRepresentation></s:Dimension>'
            for i, (d, _, _) in enumerate(dataset.dimensions)
        )
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<m:Structure xmlns:m="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message" '
            'xmlns:s="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure" '
            'xmlns:c="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/common"><m:Structures>'
            f'<s:Dataflows><s:Dataflow id="{code.upper()}" agencyID="ESTAT" version="1.0">{names(dataset.title)}</s:Dataflow></s:Dataflows>'
            f"<s:Codelists>{codelists}</s:Codelists>"
            f'<s:Concepts><s:ConceptScheme id="ESTAT_CONCEPTS">{concepts}</s:ConceptScheme></s:Concepts>'
            f'<s:DataStructures><s:DataStructure id="{code.upper()}"><s:DataStructureComponents><s:DimensionList>'
            f'{dimensions}<s:TimeDimension id="TIME_PERIOD" position="{len(dataset.dimensions) + 1}"/>'
            "</s:DimensionList></s:DataStructureComponents></s:DataStructure></s:DataStructures>"
            "</m:Structures></m:Structure>"
        )

    @staticmethod
    def observations_of(dataset: FakeDataset) -> Dict[Tuple[str, ...], Tuple[Optional[float], str]]:
        return dataset.observations

    def data(self, code: str, dataset: FakeDataset, query: List[Tuple[str, str]], lang: str) -> dict:
        """JSON-stat 2.0 of the observations the query selects, with only the categories that occur."""
        index = 0 if lang == "de" else 1
        wanted: Dict[str, set] = {}
        since = None
        for name, value in query:
            if name == "sinceTimePeriod":
                since = value
            elif name != "lang":
                wanted.setdefault(name.lower(), set()).add(value)
        ids = [d for d, _, _ in dataset.dimensions]
        selected = {
            key: item for key, item in dataset.observations.items()
            if all(key[i] in wanted[d] for i, d in enumerate(ids) if d in wanted) and (since is None or key[-1] >= since)
        }
        categories = [sorted({key[i] for key in selected}) for i in range(len(ids) + 1)]
        sizes = [len(c) for c in categories]
        values, status = {}, {}
        for key, (value, flag) in selected.items():
            position = 0
            for i, code_ in enumerate(key):
                position = position * sizes[i] + categories[i].index(code_)
            if value is not None:
                values[str(position)] = value
            if flag:
                status[str(position)] = flag
        dimension = {
            d: {"label": title[index], "category": {
                "index": {c: n for n, c in enumerate(categories[i])},
                "label": {c: codes[c][index] for c in categories[i]},
            }}
            for i, (d, title, codes) in enumerate(dataset.dimensions)
        }
        dimension["time"] = {"label": "Time", "category": {"index": {c: n for n, c in enumerate(categories[-1])},
                                                           "label": {c: c for c in categories[-1]}}}
        return {
            "version": "2.0", "class": "dataset", "label": dataset.title[index], "source": "ESTAT",
            "updated": "2026-12-01T11:00:00+0100", "id": ids + ["time"], "size": sizes, "value": values,
            "status": status, "dimension": dimension, "extension": {"id": code.upper()},
        }


def _error(status: int, label: str) -> bytes:
    return json.dumps({"error": [{"status": status, "id": status, "label": label}]}).encode("utf-8")


def _fault(text: str) -> bytes:
    return (f'<?xml version="1.0" encoding="UTF-8"?><S:Fault xmlns:S="http://schemas.xmlsoap.org/soap/envelope/">'
            f"<faultcode>100</faultcode><faultstring>{escape(text)}</faultstring></S:Fault>").encode("utf-8")


def population(year: int) -> FakeDataset:
    """Population on 1 January by unit and sex, for `year`: Germany, France, Greece (provisional) and the EU."""
    people = {"DE": (84_100_000, ""), "FR": (68_900_000, ""), "EL": (10_300_000, "p"), "EU27_2020": (450_000_000, "")}
    observations = {}
    for geo, (value, flag) in people.items():
        for unit, factor in (("NR", 1), ("THS", 0.001)):
            for sex, share in (("T", 1.0), ("F", 0.51)):
                observations[("A", unit, sex, geo, str(year))] = (round(value * factor * share, 1), flag)
    return FakeDataset(
        title=("Bevölkerung am 1. Januar nach Geschlecht", "Population on 1 January by sex"),
        dimensions=[
            ("freq", ("Zeitliche Frequenz", "Time frequency"), {"A": ("Jährlich", "Annual")}),
            ("unit", ("Maßeinheit", "Unit of measure"), {"NR": ("Anzahl", "Number"), "THS": ("Tausend", "Thousand")}),
            ("sex", ("Geschlecht", "Sex"), {"T": ("Insgesamt", "Total"), "F": ("Weiblich", "Females")}),
            ("geo", ("Geopolitische Meldeeinheit", "Geopolitical entity (reporting)"), {
                "DE": ("Deutschland", "Germany"), "FR": ("Frankreich", "France"), "EL": ("Griechenland", "Greece"),
                "EU27_2020": ("Europäische Union - 27 Länder (ab 2020)", "European Union - 27 countries (from 2020)"),
            }),
        ],
        observations=observations,
    )


def huge() -> FakeDataset:
    """A dataset whose data requests Eurostat answers only asynchronously."""
    dataset = population(2020)
    dataset.title = ("Sehr großer Datensatz", "Very large dataset")
    dataset.too_large = True
    dataset.theme = ("Wirtschaft und Finanzen", "Economy and finance")
    dataset.subtheme = ("Volkswirtschaftliche Gesamtrechnungen", "National accounts")
    return dataset


def inhabitants(year: int) -> FakeDataset:
    """The same data as `population` under another title, for a dataset no indicator exists for yet."""
    dataset = population(year)
    dataset.title = ("Einwohner nach Geschlecht", "Inhabitants by sex")
    return dataset
