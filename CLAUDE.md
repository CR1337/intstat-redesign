# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Intstat2: a redesign of the Destatis international statistics database (MySQL 8.0). The schema is declared in JSON, and `make.py` generates the full database (tables, views, triggers, stored procedures, users), Pydantic models and the German documentation from Jinja2 templates. Identifiers, comments, documentation and error messages are in German.

## Commands

The Python venv is `.venv`, and dependencies are in `requirements.txt`.

Five scripts in `bin/` (shared helpers in `bin/lib/common.sh`, `--help` prints a script's header comment); they use `.venv` by themselves. The user-facing guide to them is `README.md`:

- `bin/make [--no-dummy] [--yes]`: makes the whole system from scratch. Runs `make.py` (generates `container/init.sql`, `ui/models.py`, `doc/documentation.md`), copies the arch-specific compose file (`docker-compose.yml.amd64`/`.arm64` → `docker-compose.yml`), deletes an existing container with its data volume (asks first, `--yes` doesn't), creates the container (`mysql-test-container`, port 3306; MySQL runs `init.sql` on its first start), waits until it answers over TCP and loads the seed and invented test data (`fill_db.py --dummy`, about 12 minutes; `--no-dummy` only the seed data). The four generated files are not in git.
- `bin/start [--reload] [--no-browser]`: starts the database (runs `bin/make` first if there is no container) and the UI in the background on port 8000 (`INTSTAT_UI_PORT`), log `logs/ui.log`, PID `logs/ui.pid` (its own process group), and opens the browser. `--reload` for development. Log in with a database user from `users.json`. The UI's connection target comes from `INTSTAT_DB_HOST`, `INTSTAT_DB_PORT` and `INTSTAT_DB_NAME`.
- `bin/stop`: stops the UI and the database container; the data stay.
- `bin/test [--no-ui] [pytest args]`: starts the database if needed, runs `tests/` (database and UI helpers, about half a minute), then the browser tests `ui_tests/` (about 15 minutes; they need the test data and Playwright: `pip install -r requirements-ui-tests.txt`, `python3 -m playwright install chromium`). Further arguments go to pytest for both, e.g. `bin/test -k explorer`. Screenshots of every browser step: `ui_tests/screenshots/index.html`.
- `bin/remove [--yes]`: removes everything made: UI, container with data volume, network and MySQL image (`docker compose down -v --rmi all`), the generated files, logs, caches, `ui_tests/screenshots` and `tests/tmp/created_ids.json`. Keeps sources, `.env` and `.venv`.

Single parts, with `.venv` active:
- Single test file: `python3 -m pytest -v tests/test_procedure_insert.py`
- Single table: `python3 -m pytest -v tests/ -k kontinente`. Tests are parametrized over every table definition, and the table name is part of the test id.
- UI helper tests without a database: `python3 -m pytest -v tests/test_ui_helpers.py tests/test_providers.py`
- Browser tests alone: `INTSTAT_UI_TESTS=1 python3 -m pytest -v ui_tests/ -k explorer`
- `python3 fill_db.py`: loads the seed data from `database_definition/initial_data/*.csv` into an empty database; `--dummy` also adds the invented test data set from `dummy_data.py`, about 90,000 values (58,000 of them trade by partner country). It loads the seed data first if the database is empty, and does nothing if the dummy data is already there.
- `python3 make.py`: only the generated files, without touching the database.

`init.sql` is only run by MySQL's entrypoint on first container creation. After changing the schema or templates, make the system anew (`bin/make`), not just restart it. To replace the test data with real data, `bin/make --no-dummy` gives a database with only the seed data.

## Architecture

### Generation pipeline (`make.py`)
- **Schema source:** `database_definition/tables/<name>.json`. Each file has `table_name`, `description`, `columns` (name/type/not_null/default/description), `foreign_keys` (name/references/not_null/min_1/diagram_description), `unique_sets`, `attribute_lists` (m:n relations via a `*_zo` link table) and `is_zo`.
- **Users:** `database_definition/users/users.json` (privilege levels `read`, `write`, `super`). None of these roles can manage users, so the UI's user page needs an account with `CREATE USER` (root). The role grants in `ui/modules/users.py` (`ROLE_GRANTS`) mirror `users.sql.jinja2`, so keep the two in sync.
- **SQL templates:** `templates/sql/<statement_type>/<scope>/*.jinja2`.
  - Statement types are emitted in the fixed order of `ORDERED_CREATE_STATEMENT_TYPES` (database → users → functions → tables → foreign_keys → indices → views → triggers → procedures).
  - The scope decides how often a template is rendered:
    - `per_db`: once, with all tables and users
    - `per_table`: once per table
    - `per_fk`: once per foreign key
    - `per_column`: once per column and FK column
  - To add generated SQL, drop a template into the right directory; no code change is needed. Rendered statements containing `DO 1;` are dropped, so a template can opt out for a given table by rendering that.
- **Table order:** `ORDERED_TABLE_NAMES` in `make.py` sets the table order (FK dependency order). A new table JSON must also be added there.
- **Other outputs:** `templates/py/models.py.jinja2` produces `ui/models.py`. `templates/documentation/NN_*.md[.jinja2]` are concatenated in filename order into `doc/documentation.md`, and `diagram.mermaid.jinja2` produces the ER diagram.
- **Generated files:** do not hand-edit `container/init.sql`, `doc/documentation.md` or `ui/models.py`; change the JSON or templates instead.

### Database semantics (enforced by generated SQL)
- **Versioning (SCD type 2 style):**
  - Every `tab_<name>` has `gueltig_seit` (TIMESTAMP(6)), `ist_aktiv`, `ersteller_nutzer_id` and `<name>_id`. The PK is `(<name>_id, gueltig_seit)`.
  - Rows are never modified. An update inserts a new version, and a delete inserts a tombstone with `ist_aktiv = 0`.
- **Views:** `view_<name>_aktuell` gives the latest active version per id, and `view_<name>_historie` gives the full history.
- **Write path:** writes must go through the stored procedures `insert_into_<t>` (last OUT parameter is the new id), `update_<t>` (all fields at once, so one new version), `update_value_<t>_<col>` and `delete_from_<t>`. The bulk insert template is commented out.
  - BEFORE INSERT/UPDATE/DELETE triggers reject direct DML.
  - Inserts are only allowed while the procedure has set the session variable `@__insert_allowed__`. Each procedure runs in its own transaction, and an `EXIT HANDLER` resets the flag, rolls back and re-signals on any error. Don't use `TRUNCATE` or other DDL inside the procedures, because it implicitly commits.
  - The insert trigger enforces `unique_sets` against the current rows (`view_<t>_aktuell`) of other ids, so values from history and tombstones can be reused. It compares with `<=>`, so empty (NULL) columns count as equal.
- **Breakdowns:** an indicator with a breakdown (`indikatoren.untergliederungen_id`, e.g. "Partnerland") has one value per country, date and breakdown value. Each value carries its breakdown value in `daten.ugl_werte_id`, which is part of the unique set (land, indikator, datum, ugl_werte). For indicators without a breakdown it stays empty, so they keep exactly one value per country and date.
  - `update_*` and `delete_from_*` signal 45000 when the id doesn't exist or is already deleted.
  - Users are identified through `USER()`, not `CURRENT_USER()`, because procedures run as their definer (root).
- **User tracking:** procedures call `insert_current_nutzer()` to auto-register the current MySQL user in `tab_nutzer` and set `ersteller_nutzer_id`.
- **Server config:** `container/my.cnf` sets `log_bin_trust_function_creators = 1`, which the generated functions need.

### Tests (`tests/`)
- Run against the live DB at `127.0.0.1:3306`, database `intstat2`, user `super`.
- Test files run in a fixed order via `pytest-order` (`pytestmark = pytest.mark.order(n)`), and later tests depend on state from earlier ones.
- `conftest.py` generates random values per SQL type and deduplicates them across the session through `tests/tmp/used_random_values.json`, so they don't collide with `unique_sets`. VARCHARs are deduplicated in lower case, because MySQL compares strings case-insensitively. The session starts with every text value already in the database marked as used, so test rows can't collide with loaded data, e.g. ISO codes.
- `tests/test_ui_helpers.py` tests UI helpers without the database: number formatting and parsing, plain-language messages, and import file parsing. `tests/test_providers.py` tests reading Eurostat, OECD and World Bank files (`tests/test_provider_<key>.py` the IMF, ILOSTAT, FAO and WHO, with stand-ins `tests/fake_<key>.py`), from samples of real downloads, and the API modules against local stand-ins: `tests/fake_eurostat.py` for Eurostat, `tests/fake_providers.py` for the OECD and the World Bank. The UI tests point their server at the same stand-ins (`fake_eurostat`, `fake_others` and `fake_new` fixtures), so they stay offline.
- Every row created through `procedure_insert` is recorded in `tests/tmp/created_ids.json`. At the end of the session only those rows are deleted, so seed data survives.

### UI tests (`ui_tests/`)
- Playwright, run by `bin/test` (or `INTSTAT_UI_TESTS=1 python3 -m pytest ui_tests/`): without `INTSTAT_UI_TESTS=1` every test in the folder is skipped, so a plain `pytest` doesn't start them.
- `conftest.py` starts its own UI server on a free port (log in `ui_tests/screenshots/server.log`), blocks every request outside it (the UI must work offline), and fails a test on browser console errors or Shiny output errors.
- Each test clicks through one page (`test_01_…` login and navigation up to `test_07_…` administration), checks the result in the page and, for writes, in the database (`db` fixture as `super`, `root_db` for user management), and saves a screenshot per step with `ui.step(...)`. `ui.assert_drawn(...)` also checks that charts, maps and diagrams are not empty. The report `index.html` shows every step of every test with its outcome.
- The tests rely on names from the dummy data (Deutschland, Bevölkerung, Warenexporte …). Writing tests create their own entries (values for 2025, footnote `ui-tst`, user `ui-test-user`) and remove them in a `cleanup` fixture; the deletions stay in the history, so never run them against real data.
- Shiny details they depend on: data grids only draw the visible rows (read them with `ui.column`, filter before looking for a row); dates are set through the date picker (`ui.set_date`); selectize inputs through their API (`ui.pick`).

### Seed data (`fill_db.py`)
- Loads the CSV files in `ORDERED_TABLE_NAMES` order through the insert procedures.
- The CSVs are `;`-separated, and the first column is a pseudo id. Foreign-key columns hold pseudo ids, which are translated to the real ids.
- **Dummy data (`dummy_data.py`):**
  - Real countries, ISO codes and country groups, with invented but plausible time series generated from a few key figures per country (fixed random seed). It also creates sources, licences and footnotes.
  - Revisions made as `write-1`/`write-2` and a deleted country group give the history views something to show.
  - The only breakdown is "Partnerland", with one breakdown value per country (`ugl_werte.laender_id` = the partner). The indicators "Warenexporte" and "Warenimporte" use it: one value per reporting country, partner and year for `TRADE_FIRST_YEAR`–`LAST_YEAR`, from a small gravity model (`trade_flows`). Imports are about 8 % above the partner's exports, like real mirror statistics (CIF against FOB).

### GUI (`ui/`, Shiny for Python)
- **Navigation:** task-based navigation, with pages registered in `PAGES` in `app.py`:
  - Start
  - Auswerten: Land im Überblick, Indikatoren, Explorer, Zeitraffer, Datennavigator
  - Erfassen: Werte erfassen, Import, Massenbearbeitung (hidden without write rights)
  - Prüfen: Prüfliste, Abdeckung, Aktualität
  - Änderungen: Verlauf, Stände vergleichen
  - Export
  - Administration: Tabellen, Benutzer (Benutzer only for accounts with `CREATE USER`, i.e. root)

  Each page is a module in `ui/modules/` with `<name>_ui`/`<name>_server`.
- **Shared code, not tied to Shiny:**
  - `queries.py`: `daten`-centric reads and writes (`values`, `links_for`, `save_value`, `default_links`, `citation`). `values` returns only values without a breakdown value unless `breakdown` says otherwise (`ANY_BREAKDOWN` or one breakdown value id); `save_value`/`existing_value`/`default_links` take the breakdown value of the series;
  - `breakdowns.py`: the breakdown dropdown every page puts next to its indicator (`selector`, shown only for indicators with a breakdown) and `current`, which turns the choice into the `breakdown` argument. A series is an indicator plus, if it has a breakdown, one breakdown value; checks and jumps work per series, coverage and up-to-dateness can also take all breakdown values together;
  - `quality.py`: checks, coverage and status;
  - `activity.py`: the change feed, built from window functions over `tab_*`;
  - `importing.py`: CSV/XLSX parsing and country matching;
  - `providers/`: files and APIs of data providers. `eurostat.py` reads TSV, SDMX-CSV 1.0/2.0 and JSON-stat. `oecd.py` reads SDMX-CSV of an `OECD…` agency; the SDMX-CSV reader `sdmx.py` is shared, and the agency decides the provider. `worldbank.py` reads API JSON, the bulk CSV (also the ZIP it comes in, see `providers.unpack`) and DataBank exports. `providers.read` recognises a file and gives a `Dataset` (observations with their dimensions, labels and flags). `providers.to_long` cuts one series out of it as the import rows of `importing.to_long`, so the import page shares preview, checks and saving; flags become footnotes. A new provider is a module with the same functions and constants (`detect`, `read`, `country_code`, `NAME`, `SOURCE_NAMES`, `LICENCE`, `FLAGS`, …), registered in `PROVIDERS`. The API modules `eurostat_api.py`, `oecd_api.py` and `worldbank_api.py` share one interface, described in `providers/api.py` (`catalogue`, `structure`, `estimate`, `fetch`, plus errors, caching and search), and are registered in `providers/apis.py`. Each returns the same `Dataset` a downloaded file gives. Their addresses come from `INTSTAT_EUROSTAT_API`, `INTSTAT_OECD_API` and `INTSTAT_WORLDBANK_API`. The OECD and the World Bank deliver English labels only; downloads are capped at `api.MAX_DOWNLOAD_BYTES`, because the OECD streams even gigabytes. The import page switches between file and API with the tabs of its `origin` navset, and the API tab chooses the provider (`api_provider`). Without a file the main area lists the readable files per source (`overview`). In API mode it shows the provider's whole catalogue (`catalogue_browser`): its topics as a tree (`topics`, `category`, `subcategory` in every catalogue; Eurostat's theme folders, the OECD's category scheme OECDCS1, the World Bank's topics), filters, and a grid in which a click chooses the dataset (`chosen_code`).
    - **IMF, ILOSTAT, FAO, WHO** (`imf.py`, `ilo.py`, `fao.py`, `who.py` and their `*_api.py`): their dataset codes carry a prefix (`IMF:IMF.STA/CPI`, `ILO:UNE_DEAP_SEX_AGE_RT`, `FAO:QCL`, `WHO:WHOSIS_000001`), so each `owns` tells them apart from Eurostat (lower-case codes), the OECD (codes with a comma) and the World Bank (dotted codes). The IMF's IFS is split into topical dataflows (CPI, ER, IL …; `imf_api.IFS_SUCCESSORS` adds the topic "International Financial Statistics (IFS)"). ILOSTAT uses `rplumber.ilo.org` (its SDMX service blocks scripts). FAOSTAT's REST API needs a token, so `fao_api` uses the public bulk downloads (a domain's ZIP, code lists read through HTTP range requests; TCL and TM exceed the download cap); FAO countries are M49 codes. The WHO uses the GHO OData API, with topics from the WHO website (`INTSTAT_WHO_TOPICS_API`); data.who.int CSV files use M49 codes. Real samples of every format are in `provider_samples/<key>/` (not in git) with `SOURCES.md`; the import page's file table takes its rows from `PROVIDERS` and the texts `fmt_<key>_formats`/`fmt_<key>_where`. When the database lacks a provider's source or licence, the details step asks for it.
    - **Changes at the provider** are handled in the import, never by changing the database. `providers.resolve` fits a source identifier to the current dimensions and codes. It follows renamed dimensions and case changes, and reports codes and dimensions that are gone; `reference_drift` shows that in the sidebar or the file card. Indicators naming a dataset that is no longer in the catalogue are listed above the catalogue (`owns` decides which provider a code belongs to). Every answer that can't be read raises `api.FormatChanged` (through `read_answer`/`checked_catalogue`), so the page shows a clear message. Data whose dimensions differ from the structure get the note `structure_changed`. For the API, indicator, source, licence and footnotes are not chosen: the indicator is the one whose `quellen_indikatoren_id` names the fetched series (`providers.indicator_for`, or linked once on the page through `update_value_indikatoren_quellen_indikatoren_id`), the source is the one whose short name is in the provider's `SOURCE_NAMES`, the licence `LICENCE` (CC BY 4.0), the footnotes come from the flags. A series without an indicator can get one from the wizard `modules/indicator_wizard.py` (four steps in a dialog; suggestions, checks and saving in `new_indicator.py`, which also creates a new topic or unit through their insert procedures);
  - `charts.py`: all matplotlib figures, the world map from `ui/assets/countries.geojson` (Natural Earth 110m, public domain);
  - `formatting.py`: number and date formats per language;
  - `messages.py`: plain-language versions of procedure errors.
- **Import wizard (`modules/importer.py`):** five steps in a `navset_hidden` (`STEPS`: data, indicator, layout, details, check) with a step bar (`stepper`) and Back/Next (`step_nav`). It asks only what the data don't say: `needs(step)` decides per step (an own table always needs indicator, source and licence; provider data need the indicator only without a matching source identifier, the series for a dimension neither the indicator nor `PREFERRED_CODES` decides, for more or less than one breakdown dimension and for countries or breakdown values the database lacks (`providers.countries_in`, `breakdown_values_in`; aggregates are always skipped), the details for flags without a footnote; an own table's layout only for columns not recognised by name, `importing.guess_columns(strict=True)`, or unknown countries and breakdown values). Nothing is skipped silently: whatever the import would drop for lack of a match must make its step ask. Unknown countries and breakdown values are assigned by hand in plain selects keyed by the name (`mapping_input`), without a cap. New data jump to the first step that needs something (`next_needed`); answered steps show "erkannt" and stay clickable. Every output holding inputs is `@output(suspend_when_hidden=False)`, so skipped steps still have their inputs and the calcs don't stall; keep that for new step content. The indicator is never preselected for an own table; for provider files `_preselect` sets indicator (or empties it), source and licence.
- **Cross-page navigation:** `state.navigate(page, **params)` sets `state.goto`. A page reads its requests with `state.request_for(page)`. Outputs in tabs that haven't been opened aren't rendered yet, so pages also use pending request values when their controls first render.
- **Browser helpers:** `ui/www/app.js` remembers settings per user in `localStorage` (`stored_settings` input / `store-settings` message), hides menu entries per role (`set-nav-hidden`) and copies text (`copy-text`).
- **Startup:** `app.py` changes the working directory to the repo root and puts the root and `ui/` on `sys.path`. Its modules are imported as top-level names (`db`, `schema`, …), so `ui/` is not a package.
- **Runtime build:** screens are built at runtime from the table JSON (`schema.DEFINITIONS`, loaded through `make.get_all_table_definitions`). New tables and columns show up after a restart; nothing is generated. `ui/models.py` is generated by `make.py` but not used by the app.
- **Connections:** each browser session gets its own `db.Database` connection, logged in as the person using the app, so user tracking works. It uses `autocommit=True` because every procedure manages its own transaction. A user without `EXECUTE` gets a read-only interface (`Database.can_write`).
- **State:** `state.State` is shared by all modules: the connection, the language and `version`. Call `state.changed()` after every write so every view reloads.
- **Labels:** `schema.Labels` turns ids into readable names. Rules: a name-like column; otherwise a foreign key ending in the current language (`laender` → `laendernamen_de`); otherwise `iso3`; otherwise the joined labels of the required foreign keys.
- **Forms:** `forms.py` maps SQL types to inputs and parses them back into procedure arguments, in the order columns then foreign keys.
- **Database is off limits:** the UI works with the schema, procedures and grants as generated. UI features must not need changes to `database_definition/`, `templates/` or `make.py`.
- **Corporate design:** blue and red are the highlight colours on a light page; gray is for secondary marks, and green (not part of the design) only for "complete". The palette lives twice: `ui/colours.py` for matplotlib, grid styles and Excel, and `ui/www/style.css` as CSS variables that override Bootstrap and the Shiny widgets. Keep them in sync, and take colours from there instead of writing hex values into modules. In `style.css` the `.btn-default` rule must stay before the coloured button rules, because Shiny gives every button `btn-default`.
- **Layout:** alignment rules shared by all pages are at the end of `style.css`. Give a `layout_columns` row of inputs and buttons the class `filter-row` (bottom edges on one line, long labels wrap upwards) instead of `mt-4` offsets; an input with its button below goes in a `div` of class `stacked`; a section in a sidebar starts with `ui.hr()` and `ui.h6(...)`. Empty outputs take no extra gap in sidebars. Data grids get `summary=t("grid_summary", lang)`, so their footer is translated.
- **Offline:** the UI must run without internet access. Load no CDN scripts, web fonts or online tiles; ship assets in `ui/www` or `ui/assets`. The only online features are the API imports (Eurostat, OECD, World Bank), done by the server; without internet it reports an error and everything else keeps working.
- **Restoring:** there is no restore procedure. An older version is written again with `update_<t>` (`schema.restore_version`). A deleted id can't be revived, so `schema.restore_deleted` recreates the row and its links under a new id with `insert_into_<t>`.
- **Check thresholds:** `state.thresholds` (`quality.Thresholds`) holds the jump, outlier and provisional thresholds plus an own jump threshold per indicator (in % or, for rate indicators, percentage points; `jump_limit`). They are edited on the check list, kept in the browser with the other settings, and also used by the start page, entry and import.
- **Activity levels:** the Verlauf can show all changes, single values (`daten` and its `*_zo` links), values grouped per person, day and indicator, or only master data (`activity.LEVELS`, `level_tables`).
- **Saved views:** explorer views are stored in the browser with the other settings (`state.saved_views`), not in the database. "Link kopieren" puts the whole configuration into the URL (`?ansicht=<base64 JSON>`, `state.encode_view`/`decode_view`).
- **Zeitraffer:** an animated bubble chart (two indicators as axes, a third as bubble size, continents as colours). `bubbles.py` turns the values into one series per country and year; `www/bubbles.js` draws and animates it client-side, interpolating only between reported years, and reports the clicked countries back as an input.
- **Datennavigator:** the ER diagram as a map of the data. `erd.py` (no Shiny) builds the diagram from the table JSON (`nutzer` and self references left out, `*_zo` tables drawn as m:n lines), lays it out in layers and spreads filters: several filters are joined along the shortest paths between them, then the selection spreads outwards to all other tables. It works in memory on all current rows (`Snapshot`, reloaded per `state.version`). `www/navigator.js` only draws the boxes and lines the module sends and reports clicks back; box sizes in it must match `erd.py`.
- **Saving:** `modules/table_page.py` saves with `insert_into_<t>`/`update_<t>`. m:n `attribute_lists` are edited in the main record's form and saved as a diff on the `*_zo` table.
- **Deleting:** a delete is refused while other current rows reference the row (`schema.blocking_references`). The row's own links are deleted along with it.
- **"?" buttons:** `help.py` (`help_button`, `labelled` for a label or heading with a "?") opens an explanation in a Bootstrap popover. The texts are in `i18n.HELP` (title and body per language; blank line = paragraph, `- ` = list, `**…**` bold, `*…*` italic). The "?" itself is drawn by CSS, so label texts stay unchanged; `www/app.js` closes open explanations on Escape or a click elsewhere. `tests/test_ui_helpers.py` checks that every key used exists and every text has both languages.
- **Language:** all UI text lives in `i18n.py`, in German and English. Columns ending in `_de`/`_en` show only the active language. Inputs that are re-rendered on a language switch keep their value through `state.keep()`.
