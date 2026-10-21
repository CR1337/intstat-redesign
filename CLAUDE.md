# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Intstat2: a redesign of the Destatis international statistics database (MySQL 8.0). The schema is declared in JSON, and `make.py` generates the full database (tables, views, triggers, stored procedures, users), Pydantic models and the German documentation from Jinja2 templates. Identifiers, comments, documentation and error messages are in German.

## Commands

Run everything from the repo root (all paths are relative). The Python venv is `.venv`, and dependencies are in `requirements.txt`.

- `bin/make` (`python3 make.py`): regenerates `container/init.sql`, `ui/models.py` and `doc/documentation.md`.
- `bin/pipeline`: full cycle. It picks the arch-specific compose file (`docker-compose.yml.amd64`/`.arm64` → `docker-compose.yml`), stops and removes the old container, builds, regenerates the SQL and runs `docker compose up`.
- `bin/clear-data` (`--yes` skips the confirmation): empties every `tab_*` table completely, including history and tombstones, while the container runs. It uses `TRUNCATE` as root with foreign key checks off, because `TRUNCATE` doesn't fire the DELETE triggers. The schema, procedures and users are kept, so refill with `python3 fill_db.py [--dummy]`.
- `bin/stop`, `bin/remove`, `bin/run-interactive`, `bin/check-running`: container helpers (the container is named `mysql-test-container`, on port 3306).
- `bin/test` (`python3 -m pytest -v tests/`): needs the container running with a freshly loaded `init.sql`.
- Single test file: `python3 -m pytest -v tests/test_procedure_insert.py`
- Single table: `python3 -m pytest -v tests/ -k kontinente`. Tests are parametrized over every table definition, and the table name is part of the test id.
- `python3 fill_db.py`: loads the seed data from `database_definition/initial_data/*.csv` into a fresh database.
- `python3 fill_db.py --dummy`: also adds the large invented test data set from `dummy_data.py`, about 32,000 values in about 4 minutes. It loads the seed data first if the database is empty, and does nothing if the dummy data is already there. Reset with `bin/pipeline`.
- `bin/ui` (`python3 -m shiny run --reload --launch-browser ui/app.py`): starts the GUI. Log in with a database user from `users.json`. The connection target comes from the env vars `INTSTAT_DB_HOST`, `INTSTAT_DB_PORT` and `INTSTAT_DB_NAME`.
- `python3 -m pytest -v tests/test_ui_helpers.py`: UI helper tests; they need no database.

The `bin/` scripts call the system `python3`, so activate `.venv` first.

`init.sql` is only run by MySQL's entrypoint on first container creation. After changing the schema or templates, the container must be recreated (`bin/pipeline`), not just restarted.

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
  - The insert trigger enforces `unique_sets` against the current rows (`view_<t>_aktuell`) of other ids, so values from history and tombstones can be reused.
  - `update_*` and `delete_from_*` signal 45000 when the id doesn't exist or is already deleted.
  - Users are identified through `USER()`, not `CURRENT_USER()`, because procedures run as their definer (root).
- **User tracking:** procedures call `insert_current_nutzer()` to auto-register the current MySQL user in `tab_nutzer` and set `ersteller_nutzer_id`.
- **Server config:** `container/my.cnf` sets `log_bin_trust_function_creators = 1`, which the generated functions need.

### Tests (`tests/`)
- Run against the live DB at `127.0.0.1:3306`, database `intstat2`, user `super`.
- Test files run in a fixed order via `pytest-order` (`pytestmark = pytest.mark.order(n)`), and later tests depend on state from earlier ones.
- `conftest.py` generates random values per SQL type and deduplicates them across the session through `tests/tmp/used_random_values.json`, so they don't collide with `unique_sets`. VARCHARs are deduplicated in lower case, because MySQL compares strings case-insensitively. The session starts with every text value already in the database marked as used, so test rows can't collide with loaded data, e.g. ISO codes.
- `tests/test_ui_helpers.py` tests UI helpers without the database: number formatting and parsing, plain-language messages, and import file parsing.
- Every row created through `procedure_insert` is recorded in `tests/tmp/created_ids.json`. At the end of the session only those rows are deleted, so seed data survives.

### Seed data (`fill_db.py`)
- Loads the CSV files in `ORDERED_TABLE_NAMES` order through the insert procedures.
- The CSVs are `;`-separated, and the first column is a pseudo id. Foreign-key columns hold pseudo ids, which are translated to the real ids.
- **Dummy data (`dummy_data.py`):**
  - Real countries, ISO codes and country groups, with invented but plausible time series generated from a few key figures per country (fixed random seed). It also creates sources, licences, footnotes and breakdowns.
  - Revisions made as `write-1`/`write-2` and a deleted country group give the history views something to show.
  - Breakdowns are attached as attributes of single values: `daten` is unique on (land, indikator, datum), so one value per breakdown isn't possible.

### GUI (`ui/`, Shiny for Python)
- **Navigation:** task-based navigation, with pages registered in `PAGES` in `app.py`:
  - Start
  - Auswerten: Länderprofil, Indikatoren, Explorer
  - Erfassen: Werte erfassen, Import, Massenbearbeitung (hidden without write rights)
  - Prüfen: Prüfliste, Abdeckung, Aktualität
  - Änderungen: Verlauf, Stände vergleichen
  - Export
  - Administration: Tabellen, Benutzer (Benutzer only for accounts with `CREATE USER`, i.e. root)

  Each page is a module in `ui/modules/` with `<name>_ui`/`<name>_server`.
- **Shared code, not tied to Shiny:**
  - `queries.py`: `daten`-centric reads and writes (`values`, `links_for`, `save_value`, `default_links`, `citation`);
  - `quality.py`: checks, coverage and status;
  - `activity.py`: the change feed, built from window functions over `tab_*`;
  - `importing.py`: CSV/XLSX parsing and country matching;
  - `charts.py`: all matplotlib figures, the world map from `ui/assets/countries.geojson` (Natural Earth 110m, public domain), and the PDF factsheet;
  - `formatting.py`: number and date formats per language;
  - `messages.py`: plain-language versions of procedure errors.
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
- **Offline:** the UI must run without internet access. Load no CDN scripts, web fonts or online tiles; ship assets in `ui/www` or `ui/assets`.
- **Restoring:** there is no restore procedure. An older version is written again with `update_<t>` (`schema.restore_version`). A deleted id can't be revived, so `schema.restore_deleted` recreates the row and its links under a new id with `insert_into_<t>`.
- **Saved views:** explorer views are stored in the browser with the other settings (`state.saved_views`), not in the database. "Link kopieren" puts the whole configuration into the URL (`?ansicht=<base64 JSON>`, `state.encode_view`/`decode_view`).
- **Saving:** `modules/table_page.py` saves with `insert_into_<t>`/`update_<t>`. m:n `attribute_lists` are edited in the main record's form and saved as a diff on the `*_zo` table.
- **Deleting:** a delete is refused while other current rows reference the row (`schema.blocking_references`). The row's own links are deleted along with it.
- **Language:** all UI text lives in `i18n.py`, in German and English. Columns ending in `_de`/`_en` show only the active language. Inputs that are re-rendered on a language switch keep their value through `state.keep()`.
