"""Browser tests for the UI (ui/), with Playwright.

They click through every page, check in the page (and where it matters in the database) that each element does
what it should, and keep a screenshot of every step in ui_tests/screenshots/ (overview: index.html).

They take several minutes and change data (test entries that are removed again, but stay in the history), so
they don't run with the other tests: start them with bin/test. Without INTSTAT_UI_TESTS=1 they are skipped.
They need the running database with the test data from `python3 fill_db.py --dummy`; never run them against a
database with real data.
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

import mysql.connector
import pytest
from PIL import Image, ImageStat
from playwright.sync_api import Browser, Locator, Page, expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
SCREENSHOTS = HERE / "screenshots"
ENABLED = os.environ.get("INTSTAT_UI_TESTS") == "1"
DB_HOST = os.environ.get("INTSTAT_DB_HOST", "127.0.0.1")
DB_PORT = int(os.environ.get("INTSTAT_DB_PORT", "3306"))
DB_NAME = os.environ.get("INTSTAT_DB_NAME", "intstat2")
# the UI server opens files from this size lazily if they are bulk archives (tests/bulk_archives.py builds ~20 KB ones)
BULK_TEST_BYTES = 10_000
TIMEOUT_MS = 60_000

# accounts from database_definition/users/users.json; root comes from .env
USERS = {u["name"]: u["password"] for u in json.loads((ROOT / "database_definition/users/users.json").read_text())}


def root_password() -> str:
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("MYSQL_ROOT_PASSWORD"):
            return line.split("=", 1)[1].strip().strip("'\"")
    raise RuntimeError("MYSQL_ROOT_PASSWORD missing in .env")


# --- only with bin/test -----------------------------------------------------------------------------


def pytest_collection_modifyitems(config, items):
    if ENABLED:
        return
    skip = pytest.mark.skip(reason="UI tests only run with bin/test (INTSTAT_UI_TESTS=1)")
    for item in items:
        if HERE in Path(str(item.path)).resolve().parents:
            item.add_marker(skip)


# --- report: every screenshot step, per test, with its outcome ---------------------------------------


@dataclass
class Step:
    name: str
    file: str
    note: str = ""


@dataclass
class TestRecord:
    nodeid: str
    steps: List[Step] = field(default_factory=list)
    outcome: str = "running"
    message: str = ""


RECORDS: Dict[str, TestRecord] = {}


def pytest_sessionstart(session):
    if ENABLED and SCREENSHOTS.exists():
        shutil.rmtree(SCREENSHOTS)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    record = RECORDS.get(item.nodeid)
    if record is None:
        return
    if report.when == "call" or report.failed:
        if report.failed:
            record.outcome = "failed"
            record.message = str(report.longrepr)[-3000:]
        elif report.when == "call":
            record.outcome = "passed"


def pytest_sessionfinish(session, exitstatus):
    if not ENABLED or not RECORDS:
        return
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    parts = []
    for record in RECORDS.values():
        colour = {"passed": "#006298", "failed": "#EC4E60"}.get(record.outcome, "#999999")
        steps = "".join(
            f'<figure><figcaption>{i}. {html.escape(s.name)}'
            f'{" – " + html.escape(s.note) if s.note else ""}</figcaption>'
            f'<a href="{html.escape(s.file)}"><img src="{html.escape(s.file)}" loading="lazy"></a></figure>'
            for i, s in enumerate(record.steps, start=1)
        )
        message = f"<pre>{html.escape(record.message)}</pre>" if record.message else ""
        parts.append(
            f'<section><h2 style="border-color:{colour}">{html.escape(record.nodeid)} '
            f'<span style="color:{colour}">{record.outcome}</span></h2>{message}<div class="steps">{steps}</div></section>'
        )
    (SCREENSHOTS / "index.html").write_text(
        "<!doctype html><html lang='de'><head><meta charset='utf-8'><title>UI-Tests</title><style>"
        "body{font-family:sans-serif;margin:24px;color:#1E1E1E}h1{color:#006298}"
        "h2{font-size:15px;border-left:6px solid;padding-left:8px;margin-top:32px}"
        ".steps{display:flex;flex-wrap:wrap;gap:12px}figure{margin:0;width:340px}"
        "figcaption{font-size:12px;margin-bottom:4px}img{width:340px;border:1px solid #ccc}"
        "pre{background:#FBDCDF;padding:8px;white-space:pre-wrap;font-size:11px}</style></head><body>"
        f"<h1>UI-Tests – {time.strftime('%d.%m.%Y %H:%M')}</h1>{''.join(parts)}</body></html>",
        encoding="utf-8",
    )


# --- database --------------------------------------------------------------------------------------


class Database:
    """A connection for preparing, checking and cleaning up test data (through the procedures)."""

    def __init__(self, user: str, password: str):
        self.connection = mysql.connector.connect(
            host=DB_HOST, port=DB_PORT, database=DB_NAME, user=user, password=password, autocommit=True,
        )

    def rows(self, sql: str, params: Sequence[Any] = ()) -> List[tuple]:
        cursor = self.connection.cursor()
        try:
            cursor.execute(sql, list(params))
            return cursor.fetchall()
        finally:
            cursor.close()

    def value(self, sql: str, params: Sequence[Any] = ()) -> Any:
        rows = self.rows(sql, params)
        return rows[0][0] if rows else None

    def call(self, procedure: str, args: Sequence[Any]) -> tuple:
        cursor = self.connection.cursor()
        try:
            return cursor.callproc(procedure, list(args))
        finally:
            cursor.close()

    def execute(self, sql: str) -> None:
        cursor = self.connection.cursor()
        try:
            cursor.execute(sql)
        finally:
            cursor.close()

    def delete_value(self, daten_id: int) -> None:
        """Delete a value with all its links, like the UI does."""
        for zo, column in (("quellen_zo", "quellen_zo_id"), ("downloadquellen_zo", "downloadquellen_zo_id"),
                           ("lizenzen_zo", "lizenzen_zo_id"), ("metadaten_zo", "metadaten_zo_id")):
            for (link_id,) in self.rows(f"SELECT {column} FROM view_{zo}_aktuell WHERE daten_id = %s", [daten_id]):
                self.call(f"delete_from_{zo}", [link_id])
        if self.value("SELECT COUNT(*) FROM view_daten_aktuell WHERE daten_id = %s", [daten_id]):
            self.call("delete_from_daten", [daten_id])

    def close(self) -> None:
        self.connection.close()


@pytest.fixture(scope="session")
def db():
    database = Database("super", USERS["super"])
    if not database.value("SELECT COUNT(*) FROM view_indikatoren_aktuell WHERE name_de = 'Warenexporte'"):
        pytest.skip("The UI tests need the test data: python3 fill_db.py --dummy")
    yield database
    database.close()


@pytest.fixture(scope="session")
def root_db():
    database = Database("root", root_password())
    yield database
    database.close()


@pytest.fixture
def cleanup():
    """Register callables that undo what a test created; they run even when the test fails."""
    actions: List[Callable[[], None]] = []
    yield actions.append
    for action in reversed(actions):
        try:
            action()
        except Exception as e:  # cleanup must not hide the test's own result
            print(f"cleanup failed: {e}")


# --- server and browser ----------------------------------------------------------------------------


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def fake_eurostat():
    """A local stand-in for the Eurostat API (tests/fake_eurostat.py); the UI server fetches from it, not the internet.

    Tests can replace the data of these datasets in `fake_eurostat.datasets`. New codes must be listed here: the UI
    server keeps Eurostat's catalogue for a day, so a dataset added later would not be found by the search.
    """
    sys.path.insert(0, str(ROOT / "tests"))
    from fake_eurostat import FakeEurostat, huge, inhabitants, population

    fake = FakeEurostat({"demo_pjan": population(2025), "demo_wizard": inhabitants(2025), "big_set": huge()}).start()
    yield fake
    fake.stop()


@pytest.fixture(scope="session")
def fake_others():
    """Local stand-ins for the OECD and World Bank APIs (tests/fake_providers.py), as (oecd, worldbank).

    Tests can replace the data in `oecd.flows` and `worldbank.indicators`; like at Eurostat, new codes must be
    listed here because the UI server keeps the catalogues for a day.
    """
    sys.path.insert(0, str(ROOT / "tests"))
    from fake_providers import FakeIndicator, FakeOecd, FakeWorldBank, oecd_population, worldbank_forest, worldbank_population

    oecd = FakeOecd({"OECD.ELS.SAE,DSD_POP@DF_POP": oecd_population()}).start()
    changed = FakeIndicator("Changed format", {}, ("Health",), changed_format=True)
    worldbank = FakeWorldBank({"SP.POP.TOTL": worldbank_population(), "AG.LND.FRST.ZS": worldbank_forest(),
                               "XX.CHANGED": changed}).start()
    yield oecd, worldbank
    oecd.stop()
    worldbank.stop()


@pytest.fixture(scope="session")
def fake_new():
    """Local stand-ins for the IMF, ILOSTAT, FAO and WHO APIs (tests/fake_<key>.py), by provider key."""
    sys.path.insert(0, str(ROOT / "tests"))
    from fake_fao import FakeFao, land_use
    from fake_ilo import FakeIlo, unemployment
    from fake_imf import FakeImf, international_liquidity
    from fake_who import FakeWho, life_expectancy

    fakes = {
        "imf": FakeImf({"IMF.STA/IL": international_liquidity()}).start(),
        "ilo": FakeIlo({"UNE_DEAP_SEX_AGE_RT": unemployment()}).start(),
        "fao": FakeFao({"RL": land_use()}).start(),
        "who": FakeWho({"WHOSIS_000001": life_expectancy()}).start(),
    }
    yield fakes
    for fake in fakes.values():
        fake.stop()


@pytest.fixture(scope="session")
def base_url(fake_eurostat, fake_others, fake_new):
    """Its own UI server on a free port, so a running server for people is not disturbed."""
    port = _free_port()
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    log = open(SCREENSHOTS / "server.log", "w")
    process = subprocess.Popen(
        [sys.executable, "-m", "shiny", "run", "--port", str(port), "ui/app.py"],
        cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, env={**os.environ, "INTSTAT_EUROSTAT_API": fake_eurostat.url,
                                                   "INTSTAT_OECD_API": fake_others[0].url, "INTSTAT_WORLDBANK_API": fake_others[1].url,
                                                   "INTSTAT_IMF_API": fake_new["imf"].url, "INTSTAT_ILO_API": fake_new["ilo"].url,
                                                   "INTSTAT_FAO_API": fake_new["fao"].url,
                                                   "INTSTAT_WHO_API": fake_new["who"].url + "/api",
                                                   "INTSTAT_WHO_TOPICS_API": fake_new["who"].url + "/news",
                                                   # small cut-down bulk archives are opened lazily like the real ones
                                                   "INTSTAT_BULK_BYTES": str(BULK_TEST_BYTES)},
    )
    url = f"http://127.0.0.1:{port}/"
    for _ in range(120):
        try:
            urllib.request.urlopen(url, timeout=1)
            break
        except Exception:
            time.sleep(0.5)
    else:
        process.terminate()
        raise RuntimeError("UI server did not start, see ui_tests/screenshots/server.log")
    yield url
    process.terminate()
    process.wait(timeout=15)
    log.close()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


class UI:
    """One browser tab with the helpers the tests share."""

    def __init__(self, page: Page, base_url: str, record: TestRecord, folder: Path):
        self.page = page
        self.base_url = base_url
        self.record = record
        self.folder = folder
        self.errors: List[str] = []
        self.external: List[str] = []

    # waiting

    def idle(self, extra: int = 400) -> None:
        """Until Shiny has finished all calculations, plus a moment for drawing."""
        self.page.wait_for_function(
            "() => window.Shiny && !document.documentElement.classList.contains('shiny-busy')", timeout=TIMEOUT_MS,
        )
        self.page.wait_for_timeout(extra)

    # screenshots

    def step(self, name: str, target: Optional[Locator] = None, note: str = "", full_page: bool = False) -> Path:
        """A screenshot of the page (or of one element) for the report."""
        self.page.mouse.move(2, 2)
        number = len(self.record.steps) + 1
        file = self.folder / f"{number:02d}_{re.sub(r'[^a-z0-9]+', '_', name.lower()).strip('_')}.png"
        if target is not None:
            target.screenshot(path=str(file))
        else:
            self.page.screenshot(path=str(file), full_page=full_page)
        self.record.steps.append(Step(name, str(file.relative_to(SCREENSHOTS)), note))
        return file

    def assert_drawn(self, target: Locator, name: str, min_colours: int = 3, min_spread: float = 6.0) -> None:
        """The element shows a real picture (chart, map, diagram): not empty, not a single colour."""
        expect(target).to_be_visible(timeout=TIMEOUT_MS)
        file = self.step(name, target)
        image = Image.open(file).convert("RGB")
        colours = len(image.getcolors(maxcolors=1_000_000) or [])
        spread = max(ImageStat.Stat(image).stddev)
        assert image.width > 50 and image.height > 50, f"{name}: picture too small ({image.size})"
        assert colours >= min_colours and spread >= min_spread, f"{name}: looks empty ({colours} colours, spread {spread:.1f})"

    # login and navigation

    def open(self, query: str = "") -> None:
        self.page.goto(self.base_url + query)
        self.page.wait_for_selector("#login-user", timeout=TIMEOUT_MS)
        self.page.wait_for_timeout(500)

    def login(self, user: str, password: Optional[str] = None, query: str = "") -> None:
        self.open(query)
        self.page.fill("#login-user", user)
        self.page.fill("#login-password", password if password is not None else USERS[user])
        self.page.press("#login-password", "Enter")
        expect(self.page.locator("#login-login")).to_have_count(0, timeout=TIMEOUT_MS)
        self.idle(800)

    def logout(self) -> None:
        self.page.click("#logout")
        self.page.wait_for_selector("#login-user", timeout=TIMEOUT_MS)
        self.page.wait_for_timeout(400)

    def nav_values(self) -> List[str]:
        """Menus and pages visible in the navigation bar."""
        return self.page.evaluate(
            "() => [...document.querySelectorAll('.navbar [data-value]')]"
            ".filter(a => !(a.closest('li') || a).classList.contains('d-none')).map(a => a.dataset.value)"
        )

    def active_page(self) -> str:
        return self.page.evaluate("() => $('#nav').find('.active[data-value]').map((i, e) => e.dataset.value).get().pop()")

    def go(self, value: str) -> None:
        """Open a page by clicking it in the navigation bar (opening its menu first)."""
        link = self.page.locator(f".navbar a[data-value='{value}']")
        toggle = self.page.locator(f".navbar .dropdown:has(a[data-value='{value}']) > .dropdown-toggle")
        if toggle.count():
            toggle.first.click()
        link.first.click()
        self.idle(900)

    # inputs

    def pick(self, input_id: str, labels: Sequence[str]) -> None:
        """Choose options of a selectize input by their labels."""
        missing = self.page.evaluate(
            """([id, labels]) => { const s = $('#' + id)[0].selectize;
                const keys = labels.map(l => Object.keys(s.options).find(k => s.options[k].label === l));
                if (keys.some(k => k === undefined)) return labels.filter((l, i) => keys[i] === undefined);
                s.setValue(s.settings.maxItems === 1 ? keys[0] : keys); return []; }""",
            [input_id, list(labels)],
        )
        assert not missing, f"{input_id}: no option {missing}"
        self.idle()

    def pick_value(self, input_id: str, value: str) -> None:
        """Choose a selectize option by its value (e.g. "" for 'all')."""
        self.page.evaluate("([id, v]) => $('#' + id)[0].selectize.setValue(v)", [input_id, value])
        self.idle()

    def options(self, input_id: str) -> List[str]:
        return self.page.evaluate(
            "(id) => { const s = $('#' + id)[0]; return s && s.selectize ? Object.values(s.selectize.options).map(o => o.label) "
            ": [...(s ? s.options : [])].map(o => o.text); }",
            input_id,
        )

    def selected(self, input_id: str) -> Any:
        return self.page.evaluate("(id) => $('#' + id).val()", input_id)

    def set_number(self, input_id: str, value: Any) -> None:
        self.page.fill(f"#{input_id}", str(value))
        self.page.press(f"#{input_id}", "Tab")
        self.idle()

    def set_date(self, input_id: str, iso: str, index: int = 0) -> None:
        """Set a date input (or one side of a date range) through its date picker, as a click in the calendar does."""
        year, month, day = (int(p) for p in iso.split("-"))
        self.page.evaluate(
            "([id, i, y, m, d]) => $(`#${id} input`).eq(i).bsDatepicker('setDate', new Date(y, m - 1, d))",
            [input_id, index, year, month, day],
        )
        self.idle(800)

    def column(self, output_id: str, index: int) -> List[str]:
        """The texts of one column of the rows currently drawn in a data grid."""
        return self.page.evaluate(
            "([g, i]) => [...document.querySelectorAll(`#${g} tbody tr`)].filter(r => r.cells.length > i)"
            ".map(r => r.cells[i].innerText.trim())",
            [output_id, index],
        )

    def click(self, input_id: str) -> None:
        self.page.click(f"#{input_id}")
        self.idle()

    def set_lang(self, lang: str) -> None:
        self.page.click(f"input[name=lang][value={lang}]")
        self.idle(900)

    # output

    def text(self, selector: str) -> str:
        return self.page.locator(selector).first.inner_text()

    def notes(self) -> List[str]:
        return self.page.locator(".shiny-notification-content-text").all_inner_texts()

    def wait_note(self, part: str) -> str:
        notification = self.page.locator(".shiny-notification-content-text", has_text=part)
        expect(notification.first).to_be_visible(timeout=TIMEOUT_MS)
        return notification.first.inner_text()

    def clear_notes(self) -> None:
        self.page.evaluate("() => document.querySelectorAll('.shiny-notification').forEach(n => n.remove())")

    def grid_total(self, output_id: str) -> int:
        """Number of rows of a data grid (all rows, not only the visible ones)."""
        grid = self.page.locator(f"#{output_id}")
        expect(grid.locator("table")).to_be_visible(timeout=TIMEOUT_MS)
        summary = grid.locator(".shiny-data-grid-summary")
        if summary.count() and summary.inner_text().strip():
            numbers = re.findall(r"\d+", summary.inner_text().replace(".", "").replace(",", ""))
            return int(numbers[-1])
        return grid.locator("tbody tr").count()

    def grid_cells(self, output_id: str, row: int = 0) -> List[str]:
        return self.page.locator(f"#{output_id} tbody tr").nth(row).locator("td").all_inner_texts()

    def grid_header(self, output_id: str) -> List[str]:
        return [t.strip() for t in self.page.locator(f"#{output_id} thead tr").first.locator("th").all_inner_texts()]

    def grid_click(self, output_id: str, row: int = 0, column: int = 0) -> None:
        self.page.locator(f"#{output_id} tbody tr").nth(row).locator("td").nth(column).click()
        self.idle()

    def shiny_errors(self) -> List[str]:
        return [e for e in self.page.locator(".shiny-output-error:visible").all_inner_texts() if e.strip()]


@pytest.fixture
def ui(browser: Browser, base_url: str, request) -> UI:
    record = TestRecord(request.node.nodeid)
    RECORDS[request.node.nodeid] = record
    folder = SCREENSHOTS / re.sub(r"[^A-Za-z0-9_.-]+", "_", request.node.nodeid.split("::", 1)[-1])
    folder.mkdir(parents=True, exist_ok=True)
    context = browser.new_context(viewport={"width": 1400, "height": 1000}, accept_downloads=True)
    context.set_default_timeout(TIMEOUT_MS)
    page = context.new_page()
    helper = UI(page, base_url, record, folder)

    # the UI must work offline: every request outside the test server is blocked and reported
    def route(r):
        if r.request.url.startswith(base_url) or r.request.url.startswith("data:"):
            r.continue_()
        else:
            helper.external.append(r.request.url)
            r.abort()

    page.route("**/*", route)
    page.on("console", lambda m: helper.errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: helper.errors.append(str(e)))
    yield helper
    try:
        if record.outcome != "passed":
            helper.step("Stand am Ende des Tests")
    finally:
        problems = {"console": helper.errors, "external requests": helper.external, "output errors": helper.shiny_errors()}
        context.close()
    problems = {k: v for k, v in problems.items() if v}
    assert not problems, f"problems in the page: {problems}"
