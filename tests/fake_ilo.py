"""A small stand-in for the ILOSTAT API (https://rplumber.ilo.org), so its import is tested offline.

It answers only the requests the import makes, in the API's own formats (copied from real answers, December 2026):

- `metadata/toc/indicator/?lang=…&format=.csv`: the table of contents, one row per indicator and frequency,
- `metadata/dataset?id=…&var=<ref_area|sex|classif1|classif2>&format=.csv`: code,label,label_short of a variable;
  an unknown id gives 404 {"error":"Dataset dictionary not found"},
- `data/indicator/?id=…&format=.csv&type=both&lang=…`: the bulk CSV with labels, filtered by ref_area, sex, classif1,
  classif2 ('+' between codes) and timefrom; an unknown id gives 400 {"error":"deprecated or invalid dataset id=…"},
  no values a CSV with only its header.

    ilo = FakeIlo({"UNE_DEAP_SEX_AGE_RT": unemployment()}).start()
    os.environ["INTSTAT_ILO_API"] = ilo.url
"""
from __future__ import annotations

import csv
import io
import json
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Optional, Tuple
from urllib.parse import parse_qsl, urlparse

TOC_HEADER = [
    "id", "indicator", "indicator.label", "description.label", "freq", "freq.label", "rep_var", "rep_var.label",
    "classification", "classif.labels", "unit_measure", "unit_measure.label", "unit_mult", "unit_mult.label",
    "data.start", "data.end", "last.update", "n.records", "n.records.all", "n.ref_area", "with.region", "subject",
    "subject.label", "database", "database.label",
]
DATA_HEADER = [
    "ref_area", "ref_area.label", "source", "source.label", "indicator", "indicator.label", "sex", "sex.label",
    "classif1", "classif1.label", "time", "obs_value", "obs_status", "obs_status.label",
]
FREQUENCIES = {"A": "Annual", "Q": "Quarterly", "M": "Monthly"}
STATUS = {"U": "Unreliable", "B": "Break in series", "R": "Real value"}
VARIABLES = ("ref_area", "sex", "classif1", "classif2")


@dataclass
class FakeIndicator:
    labels: Dict[str, str]  # lang -> name
    subject: Tuple[str, str]  # code, label
    database: Tuple[str, str]
    # var (ref_area, sex, classif1) -> code -> label
    variables: Dict[str, Dict[str, str]]
    # (freq, ref_area, sex, classif1, time) -> (value, obs_status, source)
    observations: Dict[Tuple[str, str, str, str, str], Tuple[float, str, str]]
    start: str = "1947"
    end: str = "2029"
    updated: str = "06/12/2026 07:27:30"

    def frequencies(self) -> List[str]:
        return [f for f in FREQUENCIES if any(key[0] == f for key in self.observations)]


@dataclass
class FakeIlo:
    indicators: Dict[str, FakeIndicator]  # indicator (without frequency) -> data
    requests: List[str] = field(default_factory=list)
    url: str = ""
    _server: Optional[ThreadingHTTPServer] = None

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

    def _find(self, dataset_id: str) -> Optional[Tuple[str, str, FakeIndicator]]:
        indicator, _, freq = dataset_id.rpartition("_")
        found = self.indicators.get(indicator)
        if found is None or freq not in found.frequencies():
            return None
        return indicator, freq, found

    def answer(self, path: str) -> Tuple[int, str, bytes]:
        url = urlparse(path)
        query = dict(parse_qsl(url.query))
        route = url.path.strip("/")
        if route == "metadata/toc/indicator":
            return 200, "application/octet-stream", self.toc(query.get("lang", "en")).encode("utf-8")
        if route == "metadata/dataset":
            found = self._find(query.get("id", ""))
            if found is None:
                return 404, "application/json", json.dumps({"error": "Dataset dictionary not found"}).encode()
            return 200, "application/octet-stream", self.dictionary(found[2], query.get("var", "")).encode("utf-8")
        if route == "data/indicator":
            dataset_id = query.get("id", "")
            found = self._find(dataset_id)
            if found is None:
                return 400, "application/json", json.dumps({
                    "error": f"deprecated or invalid dataset id={dataset_id}",
                    "documentation": "check workflow and id with: https://rplumber.ilo.org/metadata/toc/indicator?lang=en&format=.csv",
                }).encode()
            return 200, "application/octet-stream", self.data(*found, query).encode("utf-8")
        return 404, "application/json", b'{"error":"404 - Resource Not Found"}'

    @staticmethod
    def _csv(header: List[str], rows: List[List[str]]) -> str:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
        return out.getvalue()

    def toc(self, lang: str) -> str:
        rows = []
        for indicator, data in self.indicators.items():
            for freq in data.frequencies():
                count = sum(1 for key in data.observations if key[0] == freq)
                rows.append([
                    f"{indicator}_{freq}", indicator, data.labels.get(lang, data.labels["en"]), "<p>Description</p>",
                    freq, FREQUENCIES[freq], "", "", "SEX_AGE", "sex, age", "PT", "%", "0", "units", data.start,
                    data.end, data.updated, str(count), str(count), str(len(data.variables["ref_area"])), "Y",
                    data.subject[0], data.subject[1], data.database[0], data.database[1],
                ])
        return self._csv(TOC_HEADER, rows)

    @staticmethod
    def dictionary(data: FakeIndicator, var: str) -> str:
        codes = data.variables.get(var, {})
        if var == "ref_area":
            return FakeIlo._csv(["code", "label"], [[c, l] for c, l in codes.items()])
        return FakeIlo._csv(["code", "label", "label_short"], [[c, l, l.split(": ", 1)[-1]] for c, l in codes.items()])

    def data(self, indicator: str, freq: str, data: FakeIndicator, query: Dict[str, str]) -> str:
        def wanted(var: str) -> Optional[set]:
            text = query.get(var)
            return set(text.replace("+", " ").split()) if text else None

        areas, sexes, classifs = wanted("ref_area"), wanted("sex"), wanted("classif1")
        since = query.get("timefrom")
        label = data.labels.get(query.get("lang", "en"), data.labels["en"])
        rows = []
        for (f, area, sex, classif, period), (value, status, source) in sorted(data.observations.items(), reverse=True):
            if f != freq or (areas and area not in areas) or (sexes and sex not in sexes):
                continue
            if (classifs and classif not in classifs) or (since and period[:4] < since):
                continue
            rows.append([
                area, data.variables["ref_area"].get(area, area), source, "LFS - EU Labour Force Survey", indicator,
                label, sex, data.variables["sex"].get(sex, sex).split(": ", 1)[-1], classif,
                data.variables["classif1"].get(classif, classif), period, repr(value), status, STATUS.get(status, ""),
            ])
        return self._csv(DATA_HEADER, rows)


def unemployment() -> FakeIndicator:
    """UNE_DEAP_SEX_AGE_RT: real values of Germany and France (2021 flagged U, a quarter of 2026) and, as an aggregate,
    the world (its value from the ILO modelled estimates UNE_2EAP_SEX_AGE_RT)."""
    return FakeIndicator(
        labels={"en": "Unemployment rate by sex and age (%)", "fr": "Taux de chômage par sexe et âge (%)"},
        subject=("LUU", "Unemployment and labour underutilization"),
        database=("LFS", "Labour Force Statistics (LFS)"),
        variables={
            "ref_area": {"DEU": "Germany", "FRA": "France", "X01": "World"},
            "sex": {"SEX_T": "Sex: Total", "SEX_F": "Sex: Female"},
            "classif1": {"AGE_YTHADULT_YGE15": "Age (Youth, adults): 15+", "AGE_AGGREGATE_YGE65": "Age (Aggregate bands): 65+"},
        },
        observations={
            ("A", "DEU", "SEX_T", "AGE_YTHADULT_YGE15", "2022"): (3.098, "", "BA:2242"),
            ("A", "DEU", "SEX_T", "AGE_YTHADULT_YGE15", "2023"): (2.978, "", "BA:2242"),
            ("A", "DEU", "SEX_F", "AGE_AGGREGATE_YGE65", "2021"): (1.041, "U", "BA:2242"),
            ("A", "FRA", "SEX_T", "AGE_YTHADULT_YGE15", "2022"): (7.303, "", "BA:148"),
            ("A", "FRA", "SEX_T", "AGE_YTHADULT_YGE15", "2023"): (7.335, "", "BA:148"),
            ("A", "X01", "SEX_T", "AGE_YTHADULT_YGE15", "2023"): (4.952, "", "XA:8405"),
            ("Q", "DEU", "SEX_T", "AGE_YTHADULT_YGE15", "2026Q3"): (4.2, "", "BA:2242"),
        },
    )


def employment_by_activity() -> FakeIndicator:
    """A second indicator in another topic, classified by economic activity (an illustrative value)."""
    return FakeIndicator(
        labels={"en": "Employment by sex and economic activity (thousands)"},
        subject=("EMP", "Employment"),
        database=("LFS", "Labour Force Statistics (LFS)"),
        variables={
            "ref_area": {"DEU": "Germany"},
            "sex": {"SEX_T": "Sex: Total"},
            "classif1": {"ECO_SECTOR_TOTAL": "Economic activity (Broad sector): Total"},
        },
        observations={("A", "DEU", "SEX_T", "ECO_SECTOR_TOTAL", "2023"): (43421.0, "", "BA:2242")},
        start="1970", end="2025",
    )
