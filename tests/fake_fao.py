"""A small stand-in for FAOSTAT's bulk downloads (https://bulks-faostat.fao.org/production), so the FAO import is tested
offline.

It answers only what providers.fao_api asks, in FAO's own formats (copied from real answers):
- datasets_E.json: the catalogue {"Datasets": {"Dataset": [...]}} with DatasetCode, DatasetName, DateUpdate, FileSize,
  FileRows, FileLocation …,
- the ZIP of a domain ('<Name>_E_All_Data_(Normalized).zip'): the normalized CSV first, then the code lists, like
  FAO's; with a Range header ('bytes=-N' or 'bytes=a-b') only that part, 206 and Content-Range, like Amazon S3,
- anything else: 403 with S3's AccessDenied XML.

    fake = FakeFao({"RL": land_use()}).start()
    os.environ["INTSTAT_FAO_API"] = fake.url
"""
from __future__ import annotations

import io
import json
import re
import threading
import zipfile
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Optional, Tuple
from urllib.parse import unquote, urlparse

ACCESS_DENIED = (b'<?xml version="1.0" encoding="UTF-8"?>\n<Error><Code>AccessDenied</Code><Message>Access Denied'
                 b'</Message><RequestId>0</RequestId><HostId>0</HostId></Error>')


@dataclass
class FakeDomain:
    name: str  # DatasetName, 'Group: Domain'
    stem: str  # the file name without '_E_All_Data_(Normalized).zip'
    data: str  # the normalized CSV, header included
    code_lists: Dict[str, str]  # file suffix ('AreaCodes') -> CSV
    size_kb: Optional[int] = None  # FileSize; by default that of the ZIP
    garbled: bool = False  # the ZIP is no ZIP any more, as after a change at FAO

    def zip_name(self) -> str:
        return f"{self.stem}_E_All_Data_(Normalized).zip"

    def zip_bytes(self) -> bytes:
        if self.garbled:
            return b"<html>maintenance</html>"
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(f"{self.stem}_E_All_Data_(Normalized).csv", self.data)
            for suffix, text in self.code_lists.items():
                archive.writestr(f"{self.stem}_E_{suffix}.csv", text)
        return out.getvalue()


@dataclass
class FakeFao:
    domains: Dict[str, FakeDomain]  # DatasetCode -> domain
    requests: List[Tuple[str, Optional[str]]] = field(default_factory=list)  # (path, Range)
    url: str = ""
    catalogue_body: Optional[bytes] = None  # replaces the catalogue, e.g. by something unreadable
    _server: Optional[ThreadingHTTPServer] = None

    def start(self) -> "FakeFao":
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                wanted = self.headers.get("Range")
                fake.requests.append((self.path, wanted))
                status, kind, body, headers = fake.answer(self.path, wanted)
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                for name, value in headers.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}/production"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def stop(self) -> None:
        if self._server:
            self._server.shutdown()

    def catalogue(self) -> bytes:
        entries = []
        for code, domain in self.domains.items():
            size = domain.size_kb if domain.size_kb is not None else max(1, len(domain.zip_bytes()) // 1024)
            entries.append({
                "DatasetCode": code, "DatasetName": domain.name, "Topic": "", "DatasetDescription": "",
                "Contact": "Food and Agriculture Organization of the United Nations (FAO): Statistics Division (ESS)",
                "Email": "faostat@fao.org", "DateUpdate": "2026-10-02T00:00:00", "CompressionFormat": "zip",
                "FileType": "csv", "FileSize": f"{size}KB", "FileRows": domain.data.count("\n") - 1,
                "FileLocation": f"https://bulks-faostat.fao.org/production/{domain.zip_name()}",
            })
        body = {"Datasets": {"-xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance", "Dataset": entries}}
        return json.dumps(body, indent="\t").encode("utf-8")

    def answer(self, path: str, wanted: Optional[str]) -> Tuple[int, str, bytes, Dict[str, str]]:
        name = unquote(urlparse(path).path).rsplit("/", 1)[-1]
        if name == "datasets_E.json":
            return 200, "application/json", self.catalogue_body or self.catalogue(), {}
        domain = next((d for d in self.domains.values() if d.zip_name() == name), None)
        if domain is None:
            return 403, "application/xml", ACCESS_DENIED, {}
        body = domain.zip_bytes()
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", wanted or "")
        if not match:
            return 200, "application/x-zip-compressed", body, {"Accept-Ranges": "bytes"}
        first, last = match.groups()
        if first == "":
            start, end = max(0, len(body) - int(last)), len(body) - 1
        else:
            start, end = int(first), min(len(body) - 1, int(last) if last else len(body) - 1)
        return 206, "application/x-zip-compressed", body[start:end + 1], {
            "Accept-Ranges": "bytes", "Content-Range": f"bytes {start}-{end}/{len(body)}"}


# excerpts of real files (RL from Inputs_LandUse_E_All_Data_(Normalized).zip, 2026-10-01; TM from the start of
# Trade_DetailedTradeMatrix_E_All_Data_(Normalized).zip)

RL_DATA = (
    "Area Code,Area Code (M49),Area,Item Code,Item,Element Code,Element,Year Code,Year,Unit,Value,Flag,Note\n"
    '"2","\'004","Afghanistan","6600","Country area","5110","Area","2019","2019","1000 ha","65286.000000","A",\n'
    '"2","\'004","Afghanistan","6600","Country area","5110","Area","2020","2020","1000 ha","65286.000000","A",\n'
    '"2","\'004","Afghanistan","6600","Country area","5110","Area","2021","2021","1000 ha","65286.000000","I",\n'
    '"2","\'004","Afghanistan","6601","Land area","5110","Area","2019","2019","1000 ha","65223.000000","A",\n'
    '"2","\'004","Afghanistan","6601","Land area","5110","Area","2020","2020","1000 ha","65223.000000","A",\n'
    '"2","\'004","Afghanistan","6601","Land area","5110","Area","2021","2021","1000 ha","65223.000000","I",\n'
    '"351","\'159","China","6600","Country area","5110","Area","2019","2019","1000 ha","960001.290000","E",\n'
    '"351","\'159","China","6600","Country area","5110","Area","2020","2020","1000 ha","960001.290000","E",\n'
    '"351","\'159","China","6600","Country area","5110","Area","2021","2021","1000 ha","960001.300000","E",\n'
    '"79","\'276","Germany","6600","Country area","5110","Area","2019","2019","1000 ha","35758.000000","A",\n'
    '"79","\'276","Germany","6600","Country area","5110","Area","2020","2020","1000 ha","35759.000000","A",\n'
    '"79","\'276","Germany","6600","Country area","5110","Area","2021","2021","1000 ha","35759.000000","A",\n'
    '"79","\'276","Germany","6601","Land area","5110","Area","2019","2019","1000 ha","34939.000000","A",\n'
    '"79","\'276","Germany","6601","Land area","5110","Area","2020","2020","1000 ha","34939.000000","A",\n'
    '"79","\'276","Germany","6601","Land area","5110","Area","2021","2021","1000 ha","34939.000000","A",\n'
    '"5000","\'001","World","6600","Country area","5110","Area","2019","2019","1000 ha","14085308.210000","E",\n'
    '"5000","\'001","World","6600","Country area","5110","Area","2020","2020","1000 ha","14095333.800000","E",\n'
    '"5000","\'001","World","6600","Country area","5110","Area","2021","2021","1000 ha","14094732.140000","E",\n'
)
RL_CODE_LISTS = {
    "AreaCodes": "Area Code,M49 Code,Area\n2,'004,Afghanistan\n351,'159,China\n79,'276,Germany\n5000,'001,World\n",
    "Elements": "Element Code,Element\n5110,Area\n",
    "Flags": "Flag, Description\nA,Official value\nE,Estimated value\nI,Value imputed by a receiving agency\n",
    "ItemCodes": "Item Code,Item\n6600,Country area\n6601,Land area\n",
}

TM_DATA = (
    "Reporter Country Code,Reporter Country Code (M49),Reporter Countries,Partner Country Code,Partner Country Code (M49),"
    "Partner Countries,Item Code,Item Code (CPC),Item,Element Code,Element,Year Code,Year,Unit,Value,Flag\n"
    '"29","\'108","Burundi","9","\'032","Argentina","15","\'0111","Wheat","5610","Import quantity","2022","2022","t","27200.000000","A"\n'
    '"29","\'108","Burundi","9","\'032","Argentina","15","\'0111","Wheat","5622","Import value","2022","2022","1000 USD","10934.000000","A"\n'
    '"29","\'108","Burundi","10","\'036","Australia","15","\'0111","Wheat","5610","Import quantity","2022","2022","t","9200.000000","A"\n'
    '"29","\'108","Burundi","10","\'036","Australia","15","\'0111","Wheat","5622","Import value","2022","2022","1000 USD","3629.000000","A"\n'
)
TM_CODE_LISTS = {
    "Elements": "Element Code,Element\n5610,Import quantity\n5622,Import value\n",
    "Flags": "Flag, Description\nA,Official figure\nE,Estimated value\n",
    "ItemCodes": "Item Code,CPC Code,Item\n15,'0111,Wheat\n",
    "PartnerCountries": "Partner Country Code,M49 Code,Partner Countries\n9,'032,Argentina\n10,'036,Australia\n",
    "ReporterCountries": "Reporter Country Code,M49 Code,Reporter Countries\n29,'108,Burundi\n",
}


def land_use() -> FakeDomain:
    return FakeDomain("Land, Inputs and Sustainability: Land Use", "Inputs_LandUse", RL_DATA, dict(RL_CODE_LISTS))


def trade_matrix(size_kb: Optional[int] = None) -> FakeDomain:
    return FakeDomain("Trade: Detailed trade matrix", "Trade_DetailedTradeMatrix", TM_DATA, dict(TM_CODE_LISTS),
                      size_kb=size_kb)


def trade_matrix_excerpt(size_kb: Optional[int] = None) -> FakeDomain:
    """TM with FAO's real code lists and a cut of its real data (tests/bulk_samples/fao_tm, see bulk_archives.py).

    size_kb: the FileSize the catalogue gives, e.g. that of the real ZIP (410792), which is over
    api.MAX_DOWNLOAD_BYTES: the domain is then downloaded to a temporary file.
    """
    from bulk_archives import tm_code_lists, tm_data

    return FakeDomain("Trade: Detailed trade matrix", "Trade_DetailedTradeMatrix", tm_data(), tm_code_lists(),
                      size_kb=size_kb)
