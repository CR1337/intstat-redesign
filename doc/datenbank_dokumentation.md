# Intstat2 – Technische Dokumentation der Datenbank

**Schema, Funktionsweise und Nutzung im Backend – für Entwicklung, Betrieb und technische Anwenderinnen und Anwender**

Stand: November 2026 · MySQL 8.0

---

> **Hinweis zu den Daten**
>
> Die Datenbank enthält derzeit **ausschließlich erfundene Testdaten** (`fill_db.py --dummy`): 79 Länder, 19 Indikatoren und rund 90.000 Werte, davon etwa 58.000 Außenhandelswerte nach Partnerland. Sie dienen nur zum Ausprobieren und Testen und sind **keine Statistik**.
>
> Wo diese Dokumentation konkrete Inhalte nennt (Ländernamen, Indikatoren wie „Warenexporte“, Quellen wie „Weltbank“, Fußnotenkürzel wie „v“, Mengen, Ergebnisse von Beispielabfragen), handelt es sich um **Beispiele aus diesen Testdaten**. Im Echtbetrieb werden andere, reale Daten enthalten sein: andere Indikatoren, andere Untergliederungen, andere Kürzel und andere Mengen.
>
> Verbindlich ist nur das **Schema**: Tabellen, Spalten, Regeln und Prozeduren. Programme dürfen sich nicht auf bestimmte Inhalte oder Kennungen (IDs) der Testdaten verlassen.

---

## Inhalt

1. [Überblick](#1-überblick)
2. [Betrieb der Datenbank](#2-betrieb-der-datenbank)
3. [Schema als Code: Definition und Generierung](#3-schema-als-code-definition-und-generierung)
4. [Funktionsweise zur Laufzeit](#4-funktionsweise-zur-laufzeit)
5. [Datenmodell](#5-datenmodell)
6. [Benutzer, Rollen und Rechte](#6-benutzer-rollen-und-rechte)
7. [Daten lesen](#7-daten-lesen)
8. [Daten schreiben](#8-daten-schreiben)
9. [Fehlerbehandlung](#9-fehlerbehandlung)
10. [Rezepte für typische Aufgaben](#10-rezepte-für-typische-aufgaben)
11. [Fallstricke und Grenzen](#11-fallstricke-und-grenzen)
12. [Tests, Seed- und Testdaten](#12-tests-seed--und-testdaten)
13. [Tabellenreferenz](#13-tabellenreferenz)
14. [Glossar und Abkürzungen](#14-glossar-und-abkürzungen)

---

## 1. Überblick

### 1.1 Zweck

Intstat2 ist die Neugestaltung der Datenbank für internationale Statistik. Sie speichert statistische Werte zu Ländern, z. B. Bevölkerung, Wirtschaftsleistung oder Außenhandel. Zu jedem Wert gehören Herkunft (Quellen, Downloadquellen), Nutzungsbedingungen (Lizenzen), Kennzeichnungen (Fußnoten) und gegebenenfalls eine Untergliederung (z. B. Partnerland).

### 1.2 Grundprinzipien

| Prinzip | Bedeutung |
|---|---|
| **Schema als Code** | Das Schema steht in JSON-Dateien (`database_definition/tables/*.json`). Ein Generator (`make.py`) erzeugt daraus die gesamte Datenbank: Tabellen, Fremdschlüssel, Indizes, Views, Trigger, Prozeduren und Benutzer. Dazu kommen Python-Modelle und die Schema-Dokumentation. |
| **Vollständige Historie** | Zeilen werden nie geändert oder gelöscht. Jede Änderung legt eine neue Version an; eine Löschung legt eine Löschmarke (*Tombstone*) an. Jeder frühere Stand lässt sich rekonstruieren. |
| **Schreiben nur über Prozeduren** | Direkte `INSERT`-, `UPDATE`- und `DELETE`-Anweisungen auf die Tabellen werden von Triggern abgelehnt. Geschrieben wird ausschließlich über generierte *Stored Procedures*. |
| **Nachvollziehbarkeit** | Jede Version speichert, welche Datenbankbenutzerin bzw. welcher Datenbankbenutzer sie angelegt hat (`ersteller_nutzer_id`). |
| **Deutsche Bezeichner** | Tabellen, Spalten, Kommentare und Fehlermeldungen sind deutsch. |

### 1.3 Bestandteile im Repository

| Pfad | Inhalt |
|---|---|
| `database_definition/tables/*.json` | Tabellendefinitionen (Quelle der Wahrheit) |
| `database_definition/users/users.json` | Datenbank-Benutzer mit Rechtestufe |
| `database_definition/initial_data/*.csv` | Seed-Daten (Grunddaten) |
| `templates/sql/…` | Jinja2-Vorlagen für alle SQL-Anweisungen |
| `templates/documentation/…`, `templates/py/…` | Vorlagen für Schema-Dokumentation und Python-Modelle |
| `make.py` | Generator |
| `container/init.sql` | **generiert:** komplettes SQL zum Anlegen der Datenbank |
| `container/my.cnf` | MySQL-Konfiguration |
| `doc/documentation.md` | **generiert:** Schema-Dokumentation mit ER-Diagramm (Mermaid) |
| `ui/models.py` | **generiert:** Pydantic-Modelle je Tabelle |
| `fill_db.py`, `dummy_data.py` | Laden der Seed- und Testdaten |
| `tests/` | Testsuite gegen die laufende Datenbank |
| `bin/` | Skripte: make, start, stop, test, remove |

---

## 2. Betrieb der Datenbank

### 2.1 Container

Die Datenbank läuft als Docker-Container auf Basis von `mysql:8.0`:

| Eigenschaft | Wert |
|---|---|
| Containername | `mysql-test-container` |
| Port | 3306 (auf dem Host freigegeben) |
| Datenbank | `intstat2` |
| Root-Passwort | Umgebungsvariable `MYSQL_ROOT_PASSWORD` aus `.env` |
| Initialisierung | `container/init.sql` wird nach `/docker-entrypoint-initdb.d/` eingebunden |
| Konfiguration | `container/my.cnf` mit `log_bin_trust_function_creators = 1` (nötig für die generierte Funktion) |
| Compose-Datei | `docker-compose.yml`, aus `docker-compose.yml.amd64`/`.arm64` passend zur Architektur ausgewählt |

> **Wichtig:** `init.sql` wird nur **beim ersten Anlegen** des Containers ausgeführt. Nach Änderungen am Schema oder an den Vorlagen muss das System neu gemacht werden (`bin/make`). Dabei gehen alle Daten verloren. Es gibt bisher **keine Migrationen**; siehe [3.6](#36-schemaänderungen-und-migration).

### 2.2 Hilfsskripte

Fünf Skripte, aus jedem Verzeichnis aufrufbar; sie nutzen die virtuelle Umgebung `.venv` selbst:

| Skript | Wirkung |
|---|---|
| `bin/make [--no-dummy] [--yes]` | macht das ganze System neu: erzeugt `container/init.sql`, `ui/models.py`, `doc/documentation.md` (`python3 make.py`) und die passende `docker-compose.yml`, löscht eine vorhandene Datenbank samt Daten (fragt vorher, außer mit `--yes`), legt den Container an und lädt Seed- und Testdaten (etwa 12 Minuten; mit `--no-dummy` nur die Seed-Daten). Die erzeugten Dateien stehen nicht in Git. |
| `bin/start [--reload] [--no-browser]` | startet Datenbank und Oberfläche (im Hintergrund, Port 8000, Protokoll `logs/ui.log`) und öffnet den Browser; ohne Container ruft es zuerst `bin/make` auf |
| `bin/stop` | beendet Oberfläche und Datenbank; die Daten bleiben erhalten |
| `bin/test [--no-ui] [pytest-Argumente]` | testet alles: `tests/` (Datenbank und Hilfsfunktionen), danach die Browsertests `ui_tests/` (etwa 15 Minuten, brauchen die Testdaten) |
| `bin/remove [--yes]` | entfernt alles Gemachte: Oberfläche, Container mit Daten, Netzwerk und MySQL-Image, die erzeugten Dateien, Protokolle, Caches und Testausgaben |

`python3 fill_db.py [--dummy]` lädt Seed-Daten bzw. zusätzlich die Testdaten in eine leere Datenbank (siehe [12](#12-tests-seed--und-testdaten)).

### 2.3 Verbindung

```text
Host: 127.0.0.1   Port: 3306   Datenbank: intstat2
Benutzer/Passwort: siehe database_definition/users/users.json (bzw. eigene Konten)
```

Kommandozeile:

```bash
docker exec -it mysql-test-container \
    mysql --default-character-set=utf8mb4 -u write-1 -p intstat2
```

Python (`mysql-connector-python`, wie in der Oberfläche und den Tests):

```python
import mysql.connector

connection = mysql.connector.connect(
    host="127.0.0.1", port=3306, database="intstat2",
    user="write-1", password="…",
    autocommit=True,   # jede Prozedur verwaltet ihre eigene Transaktion
)
```

> `autocommit=True` wird empfohlen. Jede Prozedur führt `START TRANSACTION … COMMIT` selbst aus. Ohne Autocommit sieht eine lesende Verbindung unter `REPEATABLE READ` außerdem einen veralteten Schnappschuss, bis sie selbst ein `COMMIT` ausführt.

### 2.4 Servereinstellungen, die Programme kennen müssen

Die folgenden Werte wurden am laufenden Container ermittelt:

| Einstellung | Wert | Folge |
|---|---|---|
| Version | MySQL 8.0 | |
| Zeitzone | `SYSTEM` = UTC | `gueltig_seit` wird in **UTC** gespeichert; für die Anzeige gegebenenfalls umrechnen |
| Zeichensatz | `utf8mb4` | alle Unicode-Zeichen möglich; Clients sollten ebenfalls `utf8mb4` verwenden |
| Sortierfolge | `utf8mb4_0900_ai_ci` | Vergleiche ignorieren **Groß-/Kleinschreibung und Akzente**: `'agypten' = 'Ägypten'`. Das gilt auch für die Eindeutigkeitsprüfungen. |
| Isolationsebene | `REPEATABLE READ` | siehe Hinweis zu Autocommit in [2.3](#23-verbindung) |

---

## 3. Schema als Code: Definition und Generierung

### 3.1 Tabellendefinition (JSON)

Jede Tabelle ist eine Datei `database_definition/tables/<name>.json`. Beispiel (gekürzt):

```json
{
    "table_name": "daten",
    "description": "Tabelle für die Speicherung von statistischen Einzelwerten …",
    "columns": [
        {"name": "datum", "type": "DATE", "not_null": true, "default": "'2000-01-01'",
         "description": "Datum, an dem der Wert erhoben oder veröffentlicht wurde."},
        {"name": "wert", "type": "DOUBLE", "not_null": true, "default": 0, "description": "…"}
    ],
    "foreign_keys": [
        {"name": "laender", "references": "laender", "not_null": true, "min_1": false,
         "description": "Verweis auf das Land, für das der Wert gilt.",
         "diagram_description": "für Land"},
        {"name": "ugl_werte", "references": "ugl_werte", "not_null": false, "min_1": false,
         "description": "Optionaler Untergliederungswert …", "diagram_description": "untergliedert nach"}
    ],
    "unique_sets": [["laender_id", "indikatoren_id", "datum", "ugl_werte_id"]],
    "attribute_lists": [
        {"name": "quellen", "zo_table": "quellen_zo", "references": "quellen"}
    ],
    "is_zo": false
}
```

| Feld | Bedeutung |
|---|---|
| `table_name` | Tabellenname ohne Präfix; erzeugt `tab_<name>`, `view_<name>_…`, `insert_into_<name>` usw. |
| `description` | Beschreibung (Kommentar im SQL, Dokumentation) |
| `columns[]` | Fachspalten: `name`, `type` (MySQL-Typ, z. B. `VARCHAR(64)`, `DOUBLE`, `DATE`, `BOOLEAN`, `TINYINT UNSIGNED`), `not_null`, `default` (SQL-Literal, Texte mit Hochkommas), `description` |
| `foreign_keys[]` | Verweise: `name` (Spalte wird `<name>_id`), `references` (Zieltabelle), `not_null` (Pflicht), `min_1` (nur für das Diagramm: Kardinalität), `description`, `diagram_description` |
| `unique_sets[]` | Listen von Spaltennamen, die unter den **aktuellen** Einträgen gemeinsam eindeutig sein müssen; Fremdschlüssel mit Suffix `_id` |
| `attribute_lists[]` | m:n-Beziehungen der Tabelle: `name`, `zo_table` (Zuordnungstabelle), `references` (Zieltabelle). Die Zuordnungstabelle ist eine eigene JSON-Definition mit `is_zo: true` und zwei Fremdschlüsseln. Die Liste dient Dokumentation und Oberfläche; das SQL ergibt sich aus der Zuordnungstabelle. |
| `is_zo` | `true` für Zuordnungstabellen (`*_zo`) |

Die Versionsspalten (`gueltig_seit`, `ist_aktiv`, `ersteller_nutzer_id`) und die ID-Spalte `<name>_id` werden **nicht** definiert, sondern vom Generator für jede Tabelle ergänzt.

### 3.2 Benutzerdefinition

`database_definition/users/users.json` ist eine Liste von Objekten `{"name", "password", "privilege_level"}` mit `privilege_level` ∈ `read`, `write`, `super` (siehe [6](#6-benutzer-rollen-und-rechte)).

> Die Datei enthält Passwörter im Klartext; sie ist nur für Entwicklung und Test gedacht. Für den Echtbetrieb müssen eigene Konten mit sicheren Passwörtern angelegt werden.

### 3.3 Der Generator `make.py`

`make.py` (Aufruf über `bin/make`) liest alle Tabellendefinitionen und die Benutzer und rendert die Jinja2-Vorlagen unter `templates/sql/<Anweisungsart>/<Geltungsbereich>/*.jinja2`.

**Anweisungsarten** werden in fester Reihenfolge erzeugt (`ORDERED_CREATE_STATEMENT_TYPES`):

`database` → `users` → `functions` → `tables` → `foreign_keys` → `indices` → `views` → `triggers` → `procedures`

**Geltungsbereich** – wie oft eine Vorlage gerendert wird:

| Verzeichnis | Gerendert | Parameter |
|---|---|---|
| `per_db` | einmal | `users`, `tables` |
| `per_table` | einmal je Tabelle, in der Reihenfolge `ORDERED_TABLE_NAMES` | die Tabellendefinition |
| `per_fk` | einmal je Fremdschlüssel | Tabellendefinition und `fk` |
| `per_column` | einmal je Spalte **und** je Fremdschlüsselspalte | Tabellendefinition und `column` (`name`, `type`; Fremdschlüssel als `INTEGER`) |

Weitere Regeln:

- Eine neue Vorlage im passenden Verzeichnis genügt, um zusätzliches SQL zu erzeugen; eine Codeänderung ist nicht nötig.
- Gerenderte Anweisungen, die `DO 1;` enthalten, werden verworfen. So kann eine Vorlage einzelne Tabellen auslassen.
- Das Ergebnis wird mit `sqlfmt` formatiert und nach `container/init.sql` geschrieben.
- Fremdschlüssel-Constraints erhalten einen zufälligen Namensteil (`fk_<tabelle>_<ziel>_<uuid>`). `init.sql` ändert sich daher bei jedem Lauf, auch ohne inhaltliche Änderung.

Vorhandene SQL-Vorlagen:

| Vorlage | Erzeugt |
|---|---|
| `database/per_db/database.sql` | `CREATE DATABASE IF NOT EXISTS intstat2` |
| `users/per_db/users.sql` | Benutzer und Rechte |
| `functions/per_db/get_username.sql` | Funktion `get_aktuellen_nutzer_namen()` |
| `tables/per_table/table.sql` | Tabelle `tab_<name>` mit Versionsspalten und Primärschlüssel |
| `foreign_keys/per_fk/foreign_keys.sql` | Fremdschlüssel-Constraints (`ON UPDATE/DELETE RESTRICT`) |
| `indices/per_table/latest.sql` | Index `idx_<name>_latest (<name>_id, gueltig_seit DESC)` |
| `views/per_table/aktuell.sql`, `historie.sql`, `neue_id.sql` | Views `view_<name>_aktuell`, `_historie`, `_neue_id` |
| `triggers/per_table/before_insert/update/delete.sql` | Schutz-Trigger und Eindeutigkeitsprüfung |
| `procedures/per_db/insert_current_nutzer.sql` | Prozedur `insert_current_nutzer()` |
| `procedures/per_table/insert/update/delete.sql` | `insert_into_<t>`, `update_<t>`, `delete_from_<t>` |
| `procedures/per_column/update_value.sql` | `update_value_<t>_<spalte>` |
| `procedures/per_table/bulk_insert.sql` | auskommentiert, wird nicht erzeugt |

Zusätzlich erzeugt `make.py`:

- `ui/models.py`: Pydantic-Modelle (Vorlage `templates/py/models.py.jinja2`),
- `doc/documentation.md`: die Schema-Dokumentation; aus `templates/documentation/NN_*.md[.jinja2]` in Dateinamensreihenfolge zusammengesetzt, mit Mermaid-ER-Diagramm aus `diagram.mermaid.jinja2`.

> **Generierte Dateien nie von Hand ändern** (`container/init.sql`, `doc/documentation.md`, `ui/models.py`). Änderungen gehören in die JSON-Definitionen oder die Vorlagen.

### 3.4 Tabellenreihenfolge

`ORDERED_TABLE_NAMES` in `make.py` legt fest, in welcher Reihenfolge Tabellen angelegt und Seed-Daten geladen werden. Eine Tabelle muss **nach** allen Tabellen stehen, auf die sie verweist. Aktuelle Reihenfolge:

`nutzer`, `quellen`, `themen`, `einheiten`, `laendernamen`, `kontinente`, `laendergruppen`, `lizenzen`, `metadaten`, `ugl`, `indikatoren`, `laender`, `ugl_werte`, `daten`, `laendergruppen_zo`, `metadaten_zo`, `quellen_zo`, `downloadquellen_zo`, `lizenzen_zo`

`laendernamen.laender_id` verweist auf eine später stehende Tabelle. Das funktioniert, weil alle Fremdschlüssel erst nach allen Tabellen angelegt werden (Anweisungsart `foreign_keys`).

### 3.5 Neue Tabelle oder neue Spalte

1. JSON-Definition anlegen oder ändern; bei m:n-Beziehungen zusätzlich die `*_zo`-Tabelle mit `is_zo: true` und den Eintrag in `attribute_lists`.
2. Neue Tabelle in `ORDERED_TABLE_NAMES` an passender Stelle eintragen.
3. `python3 make.py`; `init.sql` prüfen.
4. `bin/make` (Datenbank neu erzeugen), danach `bin/test`.
5. Seed-Daten gegebenenfalls als `database_definition/initial_data/<tabelle>.csv` ergänzen (siehe [12.2](#122-seed-daten)).

Die Oberfläche baut Tabellenansichten und Formulare zur Laufzeit aus denselben JSON-Dateien; neue Tabellen und Spalten erscheinen dort nach einem Neustart.

### 3.6 Schemaänderungen und Migration

Eine Migrationsunterstützung gibt es derzeit nicht. Eine Schemaänderung bedeutet: neu erzeugen und neu laden. Bevor **reale Daten** in der Datenbank stehen, muss ein Verfahren festgelegt werden, etwa:

- ein Export aller Versionen aus `tab_*` und ein Re-Import, oder
- handgeschriebene `ALTER TABLE`-Skripte. Diese müssen generierte Prozeduren und Trigger mit anpassen, z. B. durch Neuanlegen aus dem neuen `init.sql`.

---

## 4. Funktionsweise zur Laufzeit

### 4.1 Versionierung (ähnlich SCD Typ 2)

Jede Tabelle `tab_<name>` hat zusätzlich zu ihren Fachspalten:

| Spalte | Typ | Bedeutung |
|---|---|---|
| `gueltig_seit` | `TIMESTAMP(6)`, Standard `CURRENT_TIMESTAMP(6)` | Zeitpunkt, ab dem diese Version gilt (UTC, Mikrosekunden) |
| `ist_aktiv` | `BOOL` | `1` = gültige Version, `0` = Löschmarke |
| `ersteller_nutzer_id` | `INTEGER`, → `tab_nutzer` | wer die Version angelegt hat |
| `<name>_id` | `INTEGER` | Kennung des Eintrags; gleich für alle seine Versionen |

**Primärschlüssel:** (`<name>_id`, `gueltig_seit`).

Die **aktuelle Version** eines Eintrags ist die Zeile mit dem größten `gueltig_seit`. Ist ihr `ist_aktiv = 0`, gilt der Eintrag als gelöscht.

Beispiel (Tabelle `tab_kontinente`, Werte zur Veranschaulichung):

| gueltig_seit | ist_aktiv | ersteller_nutzer_id | kontinente_id | name_de | name_en |
|---|---|---|---|---|---|
| 2026-01-01 10:00:00.000000 | 1 | 42 | 3 | Europa | Europa |
| 2026-02-02 09:30:00.000000 | 1 | 42 | 3 | Europa | Europe |
| 2026-03-03 14:00:00.000000 | 0 | 42 | 3 | Europa | Europe |

- Zeile 1 entsteht durch `insert_into_kontinente`.
- Zeile 2 entsteht durch `update_value_kontinente_name_en(3, 'Europe')`.
- Zeile 3 entsteht durch `delete_from_kontinente(3)`: Die Löschmarke trägt den letzten Inhalt.

### 4.2 Views je Tabelle

| View | Inhalt |
|---|---|
| `view_<name>_aktuell` | je ID die neueste Version, sofern sie aktiv ist. Sieht aus wie eine Tabelle ohne Historie. **Standard für alle lesenden Abfragen.** |
| `view_<name>_historie` | alle Versionen, sortiert nach ID und `gueltig_seit` absteigend |
| `view_<name>_neue_id` | `MAX(<name>_id) + 1` über alle Versionen: die nächste freie ID, intern von `insert_into_<name>` verwendet |

Definition von `view_<name>_aktuell`:

```sql
SELECT t.*
FROM tab_<name> t
INNER JOIN (
    SELECT <name>_id, MAX(gueltig_seit) AS max_gueltig_seit
    FROM tab_<name>
    GROUP BY <name>_id
) latest
ON t.<name>_id = latest.<name>_id AND t.gueltig_seit = latest.max_gueltig_seit
WHERE t.ist_aktiv;
```

Der Index `idx_<name>_latest (<name>_id, gueltig_seit DESC)` unterstützt das Finden der neuesten Version.

### 4.3 Schreibschutz durch Trigger

| Trigger | Wirkung |
|---|---|
| `trg_<name>_insert` (BEFORE INSERT) | lehnt jedes `INSERT` ab, wenn die Sitzungsvariable `@__insert_allowed__` nicht gesetzt ist; prüft die `unique_sets` |
| `trg_<name>_update` (BEFORE UPDATE) | lehnt jedes `UPDATE` ab |
| `trg_<name>_delete` (BEFORE DELETE) | lehnt jedes `DELETE` ab |

Nur die Prozeduren setzen `@__insert_allowed__ = TRUE` unmittelbar vor ihrem `INSERT` und danach wieder auf `NULL`. Ein `EXIT HANDLER` setzt die Variable auch im Fehlerfall zurück, rollt zurück und reicht den Fehler weiter (`RESIGNAL`).

> Programme sollen `@__insert_allowed__` nie selbst setzen. Das ist kein Sicherheitsmechanismus gegen Absicht, sondern ein Schutz vor versehentlichem Umgehen der Historie: Wer `INSERT`-Recht hat und die Variable setzt, kann die Prozeduren umgehen. Deshalb haben Lese- und Schreibkonten kein direktes `INSERT`-Recht (siehe [6](#6-benutzer-rollen-und-rechte)).

### 4.4 Eindeutigkeit

Der Insert-Trigger prüft jede Spaltengruppe aus `unique_sets` gegen die **aktuellen** Einträge (`view_<name>_aktuell`) **anderer** IDs:

```sql
IF EXISTS (
    SELECT 1 FROM view_<name>_aktuell
    WHERE spalte_1 <=> NEW.spalte_1 AND … AND <name>_id <> NEW.<name>_id
) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Einfuegen (INSERT) von Duplikaten ( … ) in <name> ist nicht erlaubt!';
```

Folgen:

- Werte aus der Historie und von gelöschten Einträgen dürfen wiederverwendet werden.
- Eine neue Version **desselben** Eintrags (Update) kollidiert nicht mit sich selbst.
- Verglichen wird mit `<=>` (NULL-sicher): **Zwei leere (NULL) Werte gelten als gleich.** Das ist für `daten.ugl_werte_id` gewollt; siehe [4.8](#48-untergliederungen).
- Wegen der Sortierfolge `utf8mb4_0900_ai_ci` gelten Texte, die sich nur in Groß-/Kleinschreibung oder Akzenten unterscheiden, als gleich.
- Es gibt **keinen** Unique-Index auf Datenbankebene. Die Prüfung findet nur im Trigger statt (siehe [11](#11-fallstricke-und-grenzen) zu Parallelität).

### 4.5 Prozeduren

Für jede Tabelle `<t>` werden erzeugt:

| Prozedur | Parameter | Wirkung |
|---|---|---|
| `insert_into_<t>` | alle Fachspalten in Definitionsreihenfolge, dann alle Fremdschlüssel (`IN`), zuletzt `OUT new_<t>_id_out` | legt einen neuen Eintrag mit neuer ID an |
| `update_<t>` | `<t>_id_in`, dann **alle** Fachspalten und Fremdschlüssel | legt eine neue Version mit allen übergebenen Werten an |
| `update_value_<t>_<spalte>` | `<t>_id_in`, `value_in` | neue Version, in der nur diese Spalte geändert ist; die übrigen Werte werden aus der aktuellen Version übernommen. Auch für Fremdschlüssel vorhanden, z. B. `update_value_daten_laender`. |
| `delete_from_<t>` | `<t>_id_to_delete` | legt eine Löschmarke (`ist_aktiv = 0`) mit dem letzten Inhalt an |

Für alle Prozeduren gilt:

- **Reihenfolge der Parameter:** zuerst die Spalten aus `columns` in Definitionsreihenfolge, dann die Fremdschlüssel aus `foreign_keys` in Definitionsreihenfolge. Die genauen Signaturen stehen in der [Tabellenreferenz](#13-tabellenreferenz).
- **Eigene Transaktion:** Jede Prozedur arbeitet in ihrer eigenen Transaktion (`START TRANSACTION … COMMIT`). Mehrere Prozeduraufrufe bilden also **keine** gemeinsame Transaktion (siehe [8.6](#86-transaktionen-und-atomarität)).
- **Existenzprüfung:** `update_*`, `update_value_*` und `delete_from_*` brechen mit SQLSTATE `45000` „Eintrag existiert nicht (mehr) in <t>!“ ab, wenn die ID nicht existiert oder bereits gelöscht ist.
- **Benutzererfassung:** Alle Prozeduren rufen `insert_current_nutzer()` auf und setzen `ersteller_nutzer_id` (siehe [4.6](#46-benutzererfassung)).
- **Neue IDs:** Sie stammen aus `view_<t>_neue_id`, also `MAX(id)+1`. Eine gelöschte ID wird dabei nie wiederverwendet.
- **Rechte:** Die Prozeduren laufen mit den Rechten ihres Erstellers (root, `SQL SECURITY DEFINER`). Aufrufende Konten brauchen nur das Recht `EXECUTE`.

Zusätzlich gibt es:

- `insert_current_nutzer()`: legt den aktuellen Benutzer in `tab_nutzer` an, falls er dort noch fehlt,
- Funktion `get_aktuellen_nutzer_namen()`: `SUBSTRING_INDEX(USER(), '@', 1)`, also der angemeldete Benutzername ohne Host.

### 4.6 Benutzererfassung

`tab_nutzer` enthält jeden Datenbankbenutzer, der jemals über eine Prozedur geschrieben hat. Beim ersten schreibenden Aufruf legt `insert_current_nutzer()` ihn automatisch an. Jede Version jeder Tabelle verweist über `ersteller_nutzer_id` auf ihn.

- Die Identität stammt aus `USER()` (der angemeldete Benutzer), **nicht** aus `CURRENT_USER()`. Innerhalb einer Definer-Prozedur wäre `CURRENT_USER()` immer der Ersteller (root).
- Rein lesender Zugriff legt keine Benutzer an.
- Wer die Historie auswertet, findet den Namen über `tab_nutzer.name`; siehe [7.4](#74-historie-und-nachvollziehbarkeit).

### 4.7 Fremdschlüssel und ihre Grenzen

Fremdschlüssel verweisen auf `tab_<ziel>(<ziel>_id)` mit `ON UPDATE RESTRICT ON DELETE RESTRICT`. Da `<ziel>_id` nicht eindeutig ist (eine Zeile je Version), prüft MySQL dabei nur, **ob die ID überhaupt in irgendeiner Version existiert**. Das bedeutet:

- Ein Verweis auf eine nie vergebene ID wird abgelehnt (MySQL-Fehler 1452).
- Ein Verweis auf einen **gelöschten** Eintrag wird **nicht** abgelehnt, weil dessen ID in der Historie weiter existiert.
- `delete_from_<t>` prüft **nicht**, ob der Eintrag noch von aktuellen Einträgen anderer Tabellen verwendet wird, und löscht **keine** Zuordnungen mit.

Anwendungen müssen das selbst sicherstellen. Die Oberfläche lehnt das Löschen verwendeter Einträge ab und löscht eigene Zuordnungen mit. Abfragen sollten verweisende Tabellen immer über die `_aktuell`-Views verbinden, damit gelöschte Ziele herausfallen (siehe [11](#11-fallstricke-und-grenzen)).

### 4.8 Untergliederungen

Die meisten Indikatoren haben **einen Wert je Land und Datum**. Ein Indikator mit Untergliederung hat **einen Wert je Land, Datum und Untergliederungswert**. Typischer Fall sind Außenhandelsdaten je Partnerland.

| Tabelle / Spalte | Rolle |
|---|---|
| `tab_ugl` | die Untergliederungen, z. B. „Partnerland“ |
| `tab_ugl_werte` | ihre Werte (`untergliederungen_id` → `tab_ugl`); optional mit `laender_id`, wenn der Wert für ein Land steht (Partnerland) |
| `tab_indikatoren.untergliederungen_id` | Untergliederung des Indikators; `NULL` = keine |
| `tab_daten.ugl_werte_id` | Untergliederungswert des Wertes; `NULL` bei Indikatoren ohne Untergliederung |

Eindeutigkeit von `tab_daten`: (`laender_id`, `indikatoren_id`, `datum`, `ugl_werte_id`), verglichen mit `<=>`:

- Indikator ohne Untergliederung: alle Werte haben `ugl_werte_id = NULL`. Zwei NULL gelten als gleich, also **genau ein Wert je Land und Datum**.
- Indikator mit Untergliederung: **ein Wert je Land, Datum und Untergliederungswert**.

> Die Datenbank erzwingt **nicht**, dass `daten.ugl_werte_id` zur Untergliederung des Indikators passt oder bei Indikatoren mit Untergliederung gesetzt ist. Diese Konsistenz liegt bei der schreibenden Anwendung; eine Prüfabfrage steht in [10.6](#106-konsistenz-prüfen).
>
> Ein Wert kann höchstens **einen** Untergliederungswert tragen. Mehrdimensionale Gliederungen (z. B. Partnerland × Warengruppe) erfordern eine Schemaerweiterung.

In den derzeitigen **Testdaten** gibt es nur die Untergliederung „Partnerland“, verwendet von den Indikatoren „Warenexporte“ und „Warenimporte“. Reale Daten können weitere Untergliederungen haben.

---

## 5. Datenmodell

### 5.1 ER-Diagramm

![ER-Diagramm](datenbank_bilder/er_diagramm.png)

Im Diagramm nicht gezeigt:

- `tab_nutzer`, auf die **jede** Tabelle über `ersteller_nutzer_id` verweist,
- die Versionsspalten.

Graue Linien sind Fremdschlüssel; „FK?“ bedeutet optional. Rote, gestrichelte Linien sind m:n-Zuordnungen über eine `*_zo`-Tabelle.

### 5.2 Fachliche Übersicht

| Bereich | Tabellen | Inhalt |
|---|---|---|
| **Werte** | `tab_daten` | die statistischen Einzelwerte: Land, Indikator, Datum, Wert, berechnet ja/nein, optional ein Untergliederungswert |
| **Indikatoren** | `tab_indikatoren`, `tab_themen`, `tab_einheiten` | was gemessen wird, Thema, Einheit (mit Basiseinheit und Faktor), Anzahl Dezimalstellen, Kennung bei der Quelle, optional Untergliederung |
| **Länder** | `tab_laender`, `tab_laendernamen`, `tab_kontinente`, `tab_laendergruppen`, `tab_laendergruppen_zo` | Länder mit ISO-Codes; Namen je Sprache als eigene Einträge in `tab_laendernamen` (`laendernamen_de_id`, `laendernamen_en_id`); Kontinent; Ländergruppen (m:n) |
| **Herkunft und Rechte** | `tab_quellen`, `tab_lizenzen`, `tab_quellen_zo`, `tab_downloadquellen_zo`, `tab_lizenzen_zo` | Quelle(n), Downloadquelle(n) und Lizenz(en) je Wert (m:n) |
| **Kennzeichnungen** | `tab_metadaten`, `tab_metadaten_zo` | Fußnoten (Kürzel und Bezeichnung) je Wert (m:n) |
| **Untergliederungen** | `tab_ugl`, `tab_ugl_werte` | siehe [4.8](#48-untergliederungen) |
| **Benutzer** | `tab_nutzer` | automatisch gepflegt (siehe [4.6](#46-benutzererfassung)) |

### 5.3 Fachliche Konventionen

Diese Regeln werden **nicht** von der Datenbank erzwungen. Oberfläche und Ladeprogramme halten sie ein; andere Anwendungen sollten das ebenfalls tun:

- **Jahreswerte** stehen auf dem **31. Dezember** des Jahres (`datum = 'JJJJ-12-31'`). Die Oberfläche zeigt sie als Jahr und erwartet das so; andere Daten werden vollständig angezeigt.
- **Dezimalstellen:** `indikatoren.dezimalstellen` gibt an, mit wie vielen Nachkommastellen Werte gespeichert und angezeigt werden sollen. Die Prüfliste meldet Werte mit mehr Stellen.
- **Einheiten:** `einheiten.faktor` und `basis_einheiten_id` beschreiben Umrechnungen, z. B. „Mio. Personen“ = 10⁶ × „Personen“. `indikatoren.faktor` ist ein zusätzlicher Faktor je Indikator.
- **Ländernamen:** Ein Land hat genau einen deutschen und einen englischen Namen (Pflichtverweise). Ist der Name in beiden Sprachen gleich, dürfen beide Verweise auf denselben Eintrag zeigen, weil `laendernamen.name` eindeutig ist. `laendernamen.laender_id` ist ein optionaler Rückverweis.
- **Quellen:** `quellen_zo` nennt die Originalquelle, `downloadquellen_zo` die Stelle, von der der Wert tatsächlich bezogen wurde, falls abweichend.
- **Fußnoten:** `metadaten.kuerzel` ist ein kurzes Kürzel (z. B. „v“ für vorläufig) und eindeutig. Welche Kürzel es gibt, legen die Fachbereiche fest; die Kürzel der Testdaten sind nur Beispiele.
- **Partnerländer:** Ein Untergliederungswert, der für ein Land steht, verweist per `ugl_werte.laender_id` darauf. Für ein Land und ein Datum gibt es keinen Wert mit sich selbst als Partner.

### 5.4 Python-Modelle

`ui/models.py` enthält zu jeder Tabelle ein generiertes Pydantic-Modell mit allen Spalten (Typen: `VARCHAR` → `str`, `TINYINT`/`INTEGER` → `int`, `BOOL` → `bool`, `DOUBLE` → `float`, `DATE` → `date`). Die Oberfläche verwendet sie derzeit nicht. Sie eignen sich als typisierte Schnittstelle für Backend-Code.

---

## 6. Benutzer, Rollen und Rechte

| Stufe (`users.json`) | Rechte | Kann |
|---|---|---|
| `read` | `SELECT, SHOW VIEW ON intstat2.*` | lesen (Tabellen und Views) |
| `write` | `SELECT, EXECUTE, LOCK TABLES, SHOW VIEW ON intstat2.*` | lesen und über Prozeduren schreiben; **kein** direktes `INSERT`/`UPDATE`/`DELETE` |
| `super` | `ALL PRIVILEGES ON intstat2.*` und `SUPER ON *.*` | alles in intstat2 |
| root | alle Rechte, inkl. `CREATE USER` | zusätzlich Benutzerverwaltung |

- Benutzer werden mit `'name'@'%'` angelegt, sind also von jedem Rechner aus erreichbar.
- In den Testdaten gibt es die Konten `read-1`, `read-2`, `write-1`, `write-2` und `super` mit dem Passwort `password`. **Diese sind ausschließlich für Entwicklung und Test bestimmt.**
- Für Anwendungen gilt das Prinzip der geringsten Rechte: Lesende Dienste erhalten ein `read`-Konto, schreibende ein `write`-Konto. `super` ist für Administration und Tests gedacht.
- Jede Person bzw. jeder Dienst sollte ein **eigenes** Konto haben, weil die Benutzererfassung über den Kontonamen läuft.

Neues Konto anlegen (als root), entsprechend der Vorlage `users.sql.jinja2`:

```sql
CREATE USER 'statistik-import'@'%' IDENTIFIED BY '…';
GRANT SELECT, EXECUTE, LOCK TABLES, SHOW VIEW ON intstat2.* TO 'statistik-import'@'%';
```

Alternativ legt man das Konto über die Benutzerseite der Oberfläche an. Sperren eines Kontos: `ALTER USER 'name'@'%' ACCOUNT LOCK;`.

---

## 7. Daten lesen

> Grundregel: **Für aktuelle Daten immer die Views `view_<t>_aktuell` verwenden**, auch für verknüpfte Tabellen. Direkt auf `tab_<t>` nur für Historie und Stichtagsabfragen zugreifen.

Die Ergebnisse in diesem Kapitel stammen aus den **Testdaten** und dienen nur der Veranschaulichung.

### 7.1 Eine Zeitreihe mit Klartext

```sql
SELECT ln.name AS land, i.name_de AS indikator, YEAR(d.datum) AS jahr, d.wert, e.symbol_de AS einheit
FROM view_daten_aktuell d
JOIN view_laender_aktuell l       ON l.laender_id = d.laender_id
JOIN view_laendernamen_aktuell ln ON ln.laendernamen_id = l.laendernamen_de_id
JOIN view_indikatoren_aktuell i   ON i.indikatoren_id = d.indikatoren_id
JOIN view_einheiten_aktuell e     ON e.einheiten_id = i.einheiten_id
WHERE l.iso3 = 'DEU'
  AND i.name_de = 'Bevölkerung'
  AND d.ugl_werte_id IS NULL
ORDER BY d.datum;
```

Beispielergebnis aus den Testdaten:

| land | indikator | jahr | wert | einheit |
|---|---|---|---|---|
| Deutschland | Bevölkerung | 2000 | 65.31 | Mio. Personen |
| Deutschland | Bevölkerung | 2001 | 66.11 | Mio. Personen |
| … | | | | |

> Bei Indikatoren **ohne** Untergliederung ist `d.ugl_werte_id IS NULL` nicht nötig, macht die Abfrage aber robust.

### 7.2 Werte nach Untergliederung

```sql
SELECT w.name AS partnerland, d.wert
FROM view_daten_aktuell d
JOIN view_laender_aktuell l     ON l.laender_id = d.laender_id
JOIN view_indikatoren_aktuell i ON i.indikatoren_id = d.indikatoren_id
JOIN view_ugl_werte_aktuell w   ON w.ugl_werte_id = d.ugl_werte_id
WHERE l.iso3 = 'DEU' AND i.name_de = 'Warenexporte' AND d.datum = '2023-12-31'
ORDER BY d.wert DESC;
```

Welche Indikatoren eine Untergliederung haben:

```sql
SELECT i.indikatoren_id, i.name_de, u.name AS untergliederung
FROM view_indikatoren_aktuell i
JOIN view_ugl_aktuell u ON u.ugl_id = i.untergliederungen_id;
```

### 7.3 Stand zu einem Zeitpunkt

Für einen Stichtag ersetzt man die View durch dieselbe Konstruktion mit Zeitgrenze:

```sql
SELECT t.*
FROM tab_daten t
JOIN (
    SELECT daten_id, MAX(gueltig_seit) AS max_gueltig_seit
    FROM tab_daten
    WHERE gueltig_seit <= '2026-10-26 15:00:00'   -- UTC
    GROUP BY daten_id
) latest
  ON t.daten_id = latest.daten_id AND t.gueltig_seit = latest.max_gueltig_seit
WHERE t.ist_aktiv;
```

Sollen auch verknüpfte Tabellen (z. B. Ländernamen) zum Stichtag gelten, wendet man dieselbe Konstruktion auf jede Tabelle an. Die Seite „Stände vergleichen“ der Oberfläche nutzt das Verfahren für zwei Stichtage.

### 7.4 Historie und Nachvollziehbarkeit

Alle Versionen eines Wertes mit Benutzernamen:

```sql
SELECT h.gueltig_seit, h.ist_aktiv, n.name AS nutzer, h.wert, h.datum, h.ugl_werte_id
FROM view_daten_historie h
LEFT JOIN tab_nutzer n ON n.nutzer_id = h.ersteller_nutzer_id
WHERE h.daten_id = 4711
ORDER BY h.gueltig_seit;
```

Änderungen seit einem Zeitpunkt, je Benutzer:

```sql
SELECT n.name AS nutzer, COUNT(*) AS versionen
FROM tab_daten t
JOIN tab_nutzer n ON n.nutzer_id = t.ersteller_nutzer_id
WHERE t.gueltig_seit >= '2026-10-26 00:00:00'
GROUP BY n.name;
```

Für Benutzernamen `tab_nutzer` statt `view_nutzer_aktuell` verwenden, damit auch Namen von nicht mehr aktiven Einträgen gefunden werden.

Änderungen mit Vorher-/Nachher-Werten (MySQL-8-Fensterfunktionen):

```sql
SELECT daten_id, gueltig_seit, ist_aktiv,
       LAG(wert) OVER (PARTITION BY daten_id ORDER BY gueltig_seit) AS wert_vorher,
       wert AS wert_nachher
FROM tab_daten
WHERE daten_id IN (SELECT daten_id FROM tab_daten GROUP BY daten_id HAVING COUNT(*) > 1);
```

Gelöschte Einträge (neueste Version ist eine Löschmarke):

```sql
SELECT t.*
FROM tab_laendergruppen t
JOIN (SELECT laendergruppen_id, MAX(gueltig_seit) AS g
      FROM tab_laendergruppen GROUP BY laendergruppen_id) latest
  ON t.laendergruppen_id = latest.laendergruppen_id AND t.gueltig_seit = latest.g
WHERE NOT t.ist_aktiv;
```

### 7.5 Zuordnungen (m:n)

Quellen, Lizenzen und Fußnoten eines Wertes:

```sql
SELECT 'Quelle' AS art, q.name_de AS eintrag
FROM view_quellen_zo_aktuell z JOIN view_quellen_aktuell q ON q.quellen_id = z.quellen_id
WHERE z.daten_id = 4711
UNION ALL
SELECT 'Downloadquelle', q.name_de
FROM view_downloadquellen_zo_aktuell z JOIN view_quellen_aktuell q ON q.quellen_id = z.quellen_id
WHERE z.daten_id = 4711
UNION ALL
SELECT 'Lizenz', li.name
FROM view_lizenzen_zo_aktuell z JOIN view_lizenzen_aktuell li ON li.lizenzen_id = z.lizenzen_id
WHERE z.daten_id = 4711
UNION ALL
SELECT 'Fußnote', CONCAT(m.kuerzel, ' – ', m.bezeichnung)
FROM view_metadaten_zo_aktuell z JOIN view_metadaten_aktuell m ON m.metadaten_id = z.metadaten_id
WHERE z.daten_id = 4711;
```

Mitglieder einer Ländergruppe:

```sql
SELECT l.laender_id, l.iso3, ln.name
FROM view_laendergruppen_zo_aktuell z
JOIN view_laendergruppen_aktuell g ON g.laendergruppen_id = z.laendergruppen_id
JOIN view_laender_aktuell l        ON l.laender_id = z.laender_id
JOIN view_laendernamen_aktuell ln  ON ln.laendernamen_id = l.laendernamen_de_id
WHERE g.name_de = 'Gruppe der Sieben (G7)';
```

### 7.6 Auswertungen

Neuestes Jahr und Anzahl meldender Länder je Indikator:

```sql
SELECT i.name_de, MAX(YEAR(d.datum)) AS neuestes_jahr, COUNT(DISTINCT d.laender_id) AS laender
FROM view_daten_aktuell d
JOIN view_indikatoren_aktuell i ON i.indikatoren_id = d.indikatoren_id
GROUP BY i.name_de;
```

Neuester Wert je Land für einen Indikator ohne Untergliederung:

```sql
SELECT d.laender_id, d.datum, d.wert
FROM (
    SELECT d.*, ROW_NUMBER() OVER (PARTITION BY d.laender_id ORDER BY d.datum DESC) AS rn
    FROM view_daten_aktuell d
    WHERE d.indikatoren_id = 1 AND d.ugl_werte_id IS NULL
) d
WHERE rn = 1;
```

### 7.7 Lesen in Python

```python
import pandas as pd

def fetch_df(connection, sql, params=None) -> pd.DataFrame:
    cursor = connection.cursor()
    try:
        cursor.execute(sql, params)
        columns = [c[0] for c in cursor.description]
        return pd.DataFrame(cursor.fetchall(), columns=columns)
    finally:
        cursor.close()

werte = fetch_df(connection, """
    SELECT d.daten_id, d.laender_id, YEAR(d.datum) AS jahr, d.wert
    FROM view_daten_aktuell d
    WHERE d.indikatoren_id = %s AND d.ugl_werte_id IS NULL
""", [indikator_id])
```

Immer **Platzhalter** (`%s`) statt String-Verkettung verwenden, um SQL-Injection zu vermeiden.

Gemeinsam genutzte Abfragen der Oberfläche liegen in `ui/queries.py` (`values`, `links_for`, `citation` …) und können als Vorlage dienen.

### 7.8 Leistung

`view_<t>_aktuell` gruppiert die **ganze** Tabelle. Für Auswertungen über viele Einträge ist das richtig.

Für das Nachschlagen **einzelner** IDs in großen Tabellen (`tab_daten`) ist die direkte Abfrage auf den Index deutlich günstiger:

```sql
SELECT * FROM tab_daten
WHERE daten_id = 4711
ORDER BY gueltig_seit DESC
LIMIT 1;          -- aktuelle Version; ist_aktiv = 0 bedeutet gelöscht
```

`EXPLAIN` zeigt bei `view_daten_aktuell … WHERE daten_id = …` einen Durchlauf über den gesamten Primärschlüsselindex in der abgeleiteten Tabelle; bei der direkten Abfrage nur wenige Zeilen.

Weitere Hinweise:

- Viele Zuordnungen auf einmal liest man besser mit **einer** Abfrage je `*_zo`-Tabelle (`WHERE daten_id IN (…)`) als je Wert.
- Die Tabellen wachsen mit jeder Änderung (Historie). Bei großen Datenmengen sollte die Ausführungszeit der `_aktuell`-Views beobachtet werden. Möglich sind ein zusätzlicher Index, eine materialisierte Tabelle des aktuellen Stands oder eine Partitionierung.

---

## 8. Daten schreiben

> Grundregel: **Ausschließlich über die Prozeduren schreiben.** Direkte DML-Anweisungen werden abgelehnt (siehe [4.3](#43-schreibschutz-durch-trigger)).

### 8.1 Einfügen

In SQL wird der OUT-Parameter über eine Sitzungsvariable gelesen:

```sql
SET @neue_id = 0;
CALL insert_into_kontinente('Atlantis', 'Atlantis', @neue_id);   -- name_de, name_en, OUT
SELECT @neue_id;
```

In Python gibt `callproc` die Argumente mit befülltem OUT-Parameter zurück:

```python
cursor = connection.cursor()
result = cursor.callproc("insert_into_daten", [
    "2023-12-31",   # datum
    84.48,          # wert
    0,              # berechnet
    laender_id,     # laender
    indikator_id,   # indikatoren
    None,           # ugl_werte (keine Untergliederung)
    0,              # OUT new_daten_id_out
])
neue_daten_id = result[-1]
cursor.close()
```

Die Reihenfolge der Parameter steht in der [Tabellenreferenz](#13-tabellenreferenz). Sie folgt der JSON-Definition: erst Spalten, dann Fremdschlüssel.

### 8.2 Ändern

Eine einzelne Spalte:

```sql
CALL update_value_daten_wert(4711, 84.52);
CALL update_value_indikatoren_name_en(17, 'Internet users');
CALL update_value_daten_laender(4711, 12);     -- Fremdschlüssel: Name ohne _id
```

Mehrere Spalten in **einer** neuen Version: `update_<t>` mit **allen** Werten, auch den unveränderten.

```sql
CALL update_daten(4711, '2023-12-31', 84.52, 0, 1, 1, NULL);
--               id    datum         wert   ber. land ind. ugl_werte
```

> Bei `update_<t>` werden fehlende bzw. `NULL`-Parameter **als NULL gespeichert** und nicht durch den bisherigen Wert ersetzt. Vorher die aktuelle Version lesen, Felder ersetzen, dann alle übergeben. `ui/forms.py` (`row_values`) zeigt das Muster.

Mehrere `update_value_*`-Aufrufe hintereinander erzeugen **mehrere** Versionen. Für zusammengehörige Änderungen ist `update_<t>` sauberer.

### 8.3 Löschen

```sql
CALL delete_from_daten(4711);
```

Vorher selbst prüfen und erledigen:

1. **Wird der Eintrag noch verwendet?** Gibt es aktuelle Einträge anderer Tabellen, deren Fremdschlüssel auf die ID zeigen? Die Datenbank lehnt das nicht ab (siehe [4.7](#47-fremdschlüssel-und-ihre-grenzen)).
2. **Zuordnungen mitlöschen:** z. B. vor dem Löschen eines Wertes dessen Zeilen in `quellen_zo`, `downloadquellen_zo`, `lizenzen_zo` und `metadaten_zo` mit `delete_from_<zo>(…)` löschen.

Beispiel: aktuelle Verweise auf einen Eintrag finden.

```sql
SELECT COUNT(*) FROM view_daten_aktuell WHERE indikatoren_id = 17;
SELECT COUNT(*) FROM view_quellen_zo_aktuell WHERE quellen_id = 3;
SELECT COUNT(*) FROM view_downloadquellen_zo_aktuell WHERE quellen_id = 3;
```

### 8.4 Zuordnungen pflegen

Eine Zuordnung ist ein eigener Eintrag in der `*_zo`-Tabelle mit eigener ID:

```sql
SET @id = 0;
CALL insert_into_quellen_zo(4711, 3, @id);        -- daten, quellen, OUT
CALL insert_into_metadaten_zo(4711, 5, @id);      -- daten, metadaten, OUT
CALL insert_into_laendergruppen_zo(12, 2, @id);   -- laender, laendergruppen, OUT
```

Doppelte Zuordnungen verhindert der `unique_set` der Zuordnungstabelle. Entfernen einer Zuordnung:

```sql
SELECT quellen_zo_id FROM view_quellen_zo_aktuell WHERE daten_id = 4711 AND quellen_id = 3;
CALL delete_from_quellen_zo(<quellen_zo_id>);
```

Eine Liste ändern, z. B. „die Quellen dieses Wertes sind jetzt {3, 8}“: aktuelle Zuordnungen lesen, die fehlenden einfügen, die überzähligen löschen. `ui/modules/table_page.py` (`save_links`) setzt das so um.

### 8.5 Wiederherstellen

**Ältere Version zurückholen:** Die alte Version lesen und mit `update_<t>` als neueste Version speichern.

```sql
SELECT * FROM tab_daten WHERE daten_id = 4711 ORDER BY gueltig_seit;   -- gewünschte Version wählen
CALL update_daten(4711, '2023-12-31', 84.48, 0, 1, 1, NULL);          -- deren Werte übergeben
```

**Gelöschten Eintrag zurückholen:** Eine gelöschte ID lässt sich nicht wiederbeleben, denn `update_*` meldet „Eintrag existiert nicht (mehr)“. Den letzten aktiven Inhalt mit `insert_into_<t>` als **neuen Eintrag mit neuer ID** anlegen und die Zuordnungen neu anlegen. Die Historie der alten ID bleibt erhalten. So arbeitet auch die Oberfläche (`ui/schema.py`, `restore_deleted`).

### 8.6 Transaktionen und Atomarität

Jede Prozedur ist für sich atomar und schreibt mit `COMMIT` fest. Eine Folge von Aufrufen ist **nicht** atomar: Schlägt beim Speichern eines Wertes mit drei Zuordnungen der dritte Aufruf fehl, bleiben Wert und zwei Zuordnungen gespeichert.

Empfehlungen:

- Fehler je Aufruf auswerten und gegebenenfalls ausgleichen, z. B. die angelegten Einträge mit `delete_from_*` wieder löschen. Die Historie bleibt dabei erhalten.
- Vor dem Schreiben prüfen, was sich prüfen lässt: Existenz der Verweise, Eindeutigkeit, Zahlenformat.
- Ein äußeres `START TRANSACTION` um mehrere Aufrufe hilft nicht, weil jede Prozedur selbst `COMMIT` ausführt.

### 8.7 Massenladen

Es gibt keine Bulk-Prozedur; die Vorlage dafür ist auskommentiert. Massenladen heißt: viele Prozeduraufrufe über **eine** Verbindung.

- Werte und ihre Zuordnungen nacheinander anlegen. Je Wert sind das mehrere Aufrufe: Wert, Quelle, Lizenz, gegebenenfalls Fußnote.
- Als grober Anhaltspunkt aus den Testdaten: das Laden von rund 90.000 Werten mit rund 300.000 Prozeduraufrufen dauerte etwa 10–12 Minuten (lokaler Container). Reale Laufzeiten hängen von Hardware und Netz ab.
- `fill_db.py` und `dummy_data.py` (Klasse `Loader`) zeigen das Muster.
- Vor dem Laden bestehende Werte lesen, um zwischen Neuanlage (`insert_into_daten`) und Änderung (`update_daten` bzw. `update_value_daten_wert`) zu unterscheiden. `ui/queries.py` (`save_value`) zeigt das.

### 8.8 Werte mit Untergliederung schreiben

```python
# Indikator mit Untergliederung "Partnerland": ein Wert je Land, Jahr und Partner
for partner_ugl_id, wert in exporte_nach_partner.items():
    cursor.callproc("insert_into_daten",
                    ["2023-12-31", wert, 0, deutschland_id, warenexporte_id, partner_ugl_id, 0])
```

- `ugl_werte_id` muss zu `indikatoren.untergliederungen_id` passen; prüfen Sie das in der Anwendung.
- Einen bestehenden Wert finden Sie über `laender_id`, `indikatoren_id`, `datum` **und** `ugl_werte_id <=> %s`.

---

## 9. Fehlerbehandlung

Fehler der Prozeduren und Trigger kommen als SQLSTATE `45000` mit deutscher Meldung; andere Fehler als MySQL-Fehlernummer.

| Meldung / Fehler | Ursache | Abhilfe |
|---|---|---|
| `Einfuegen (INSERT) ist nur von der entsprechenden PROCEDURE aus erlaubt!` | direktes `INSERT` | Prozedur `insert_into_<t>` verwenden |
| `Aktualisieren (UPDATE) von Eintraegen ist nicht erlaubt!` | direktes `UPDATE` | `update_<t>` bzw. `update_value_<t>_<spalte>` |
| `Loeschen (DELETE) von Eintraegen ist nicht erlaubt!` | direktes `DELETE` | `delete_from_<t>` |
| `Einfuegen (INSERT) von Duplikaten ( spalten … ) in <t> ist nicht erlaubt!` | `unique_set` verletzt (auch bei Update) | bestehenden Eintrag ändern statt neu anlegen; Groß-/Kleinschreibung und Akzente beachten |
| `Eintrag existiert nicht (mehr) in <t>!` | Update oder Löschen einer unbekannten oder bereits gelöschten ID | ID prüfen; bei gelöschten Einträgen siehe [8.5](#85-wiederherstellen) |
| MySQL 1452 *Cannot add or update a child row* | Fremdschlüssel auf nie vergebene ID | Verweis prüfen |
| MySQL 1048 *Column … cannot be null* | Pflichtspalte bzw. Pflichtverweis ist NULL | Wert angeben |
| MySQL 1406 *Data too long* | Text länger als der VARCHAR | kürzen |
| MySQL 1370 / 1142 *command denied* | fehlendes Recht (z. B. `read`-Konto ruft Prozedur auf) | passendes Konto |
| MySQL 1045 / 3118 | falsches Passwort / Konto gesperrt | Zugangsdaten bzw. Administration |

Behandlung in Python:

```python
from mysql.connector import Error

try:
    cursor.callproc("insert_into_daten", args)
except Error as e:
    if e.sqlstate == "45000":
        meldung = e.msg            # z. B. "Einfuegen (INSERT) von Duplikaten (…) in daten ist nicht erlaubt!"
    else:
        meldung = f"MySQL-Fehler {e.errno}: {e.msg}"
```

`ui/messages.py` übersetzt diese Meldungen in Klartext und kann als Vorlage dienen.

---

## 10. Rezepte für typische Aufgaben

Die verwendeten IDs sind Platzhalter. Ermitteln Sie die tatsächlichen IDs immer über die `_aktuell`-Views, z. B. per Name oder ISO-Code, und verlassen Sie sich nie auf IDs aus den Testdaten.

### 10.1 Neuen Indikator anlegen

```sql
SET @thema = (SELECT themen_id FROM view_themen_aktuell WHERE name_de = 'Bevölkerung und Migration');
SET @einheit = (SELECT einheiten_id FROM view_einheiten_aktuell WHERE symbol_de = '%');
SET @id = 0;
CALL insert_into_indikatoren(
    1,                      -- faktor
    1,                      -- dezimalstellen
    'Urbanisierungsgrad',   -- name_de
    'Urbanisation rate',    -- name_en
    'Anteil der städtischen Bevölkerung.',   -- beschreibung_de
    'Share of urban population.',            -- beschreibung_en
    'SP.URB.TOTL.IN.ZS',    -- quellen_indikatoren_id (Kennung bei der Quelle)
    @thema,                 -- themen
    @einheit,               -- einheiten
    NULL,                   -- untergliederungen (keine)
    @id);
```

### 10.2 Indikator mit Untergliederung anlegen

```sql
-- Untergliederung (einmalig)
SET @ugl = 0;
CALL insert_into_ugl('Partnerland', @ugl);
-- je Partnerland ein Untergliederungswert, verknüpft mit dem Land
SET @w = 0;
CALL insert_into_ugl_werte('Frankreich', @ugl,
     (SELECT laender_id FROM view_laender_aktuell WHERE iso3 = 'FRA'), @w);   -- name, untergliederungen, laender, OUT
-- Indikator mit Verweis auf die Untergliederung
CALL insert_into_indikatoren(1, 1, 'Warenexporte', 'Exports of goods', '…', '…', 'TX.VAL',
     @thema, @einheit, @ugl, @id);
```

### 10.3 Jahreswerte eines Indikators laden

```python
def save_value(cursor, indikator_id, land_id, jahr, wert, ugl_werte_id=None):
    cursor.execute(
        "SELECT daten_id, wert FROM view_daten_aktuell "
        "WHERE indikatoren_id = %s AND laender_id = %s AND datum = %s AND ugl_werte_id <=> %s",
        [indikator_id, land_id, f"{jahr}-12-31", ugl_werte_id],
    )
    row = cursor.fetchone()
    if row is None:
        return cursor.callproc("insert_into_daten",
                               [f"{jahr}-12-31", wert, 0, land_id, indikator_id, ugl_werte_id, 0])[-1]
    if float(row[1]) != float(wert):
        cursor.callproc("update_value_daten_wert", [row[0], wert])
    return row[0]
```

Danach Quellen, Lizenzen und Fußnoten zuordnen (siehe [8.4](#84-zuordnungen-pflegen)).

### 10.4 Fußnote „vorläufig“ vergeben und wieder entfernen

```sql
SET @v = (SELECT metadaten_id FROM view_metadaten_aktuell WHERE kuerzel = 'v');
SET @id = 0;
CALL insert_into_metadaten_zo(4711, @v, @id);       -- vergeben
CALL delete_from_metadaten_zo(@id);                 -- später entfernen
```

Das Kürzel „v“ stammt aus den Testdaten; die realen Kürzel legen die Fachbereiche fest.

### 10.5 Land umbenennen

Der Name hängt am Eintrag in `tab_laendernamen`:

```sql
SET @name_id = (SELECT laendernamen_de_id FROM view_laender_aktuell WHERE iso3 = 'CZE');
CALL update_value_laendernamen_name(@name_id, 'Tschechien');
```

### 10.6 Konsistenz prüfen

Werte, deren Untergliederung nicht zum Indikator passt oder fehlt:

```sql
SELECT d.daten_id, i.name_de, d.ugl_werte_id, w.untergliederungen_id, i.untergliederungen_id
FROM view_daten_aktuell d
JOIN view_indikatoren_aktuell i ON i.indikatoren_id = d.indikatoren_id
LEFT JOIN view_ugl_werte_aktuell w ON w.ugl_werte_id = d.ugl_werte_id
WHERE (i.untergliederungen_id IS NULL AND d.ugl_werte_id IS NOT NULL)
   OR (i.untergliederungen_id IS NOT NULL AND d.ugl_werte_id IS NULL)
   OR (w.untergliederungen_id <> i.untergliederungen_id);
```

Zuordnungen, deren Wert gelöscht ist (verwaiste Zuordnungen):

```sql
SELECT z.* FROM view_quellen_zo_aktuell z
LEFT JOIN view_daten_aktuell d ON d.daten_id = z.daten_id
WHERE d.daten_id IS NULL;
```

Werte ohne Quelle:

```sql
SELECT d.daten_id FROM view_daten_aktuell d
LEFT JOIN view_quellen_zo_aktuell z ON z.daten_id = d.daten_id
WHERE z.quellen_zo_id IS NULL;
```

---

## 11. Fallstricke und Grenzen

| Thema | Erklärung | Empfehlung |
|---|---|---|
| **Gleichzeitiges Schreiben** | Neue IDs entstehen als `MAX(id)+1` (`view_<t>_neue_id`), die Eindeutigkeit prüft nur ein Trigger. Zwei gleichzeitige Transaktionen können dieselbe ID oder Duplikate erzeugen; der Primärschlüssel (`id`, `gueltig_seit`) verhindert das nicht. | Schreibvorgänge je Tabelle nicht parallel ausführen, z. B. ein Ladeprozess zur Zeit. |
| **Gelöschte Verweisziele** | Fremdschlüssel prüfen nur, ob eine ID je existierte (siehe [4.7](#47-fremdschlüssel-und-ihre-grenzen)) | verknüpfte Tabellen über `_aktuell`-Views verbinden; vor dem Löschen Verweise prüfen |
| **Keine Kaskaden** | `delete_from_*` löscht keine Zuordnungen | Zuordnungen selbst löschen (siehe [8.3](#83-löschen)) |
| **Keine Atomarität über Aufrufe** | jede Prozedur schreibt fest | siehe [8.6](#86-transaktionen-und-atomarität) |
| **`update_<t>` setzt alle Felder** | NULL-Parameter werden zu NULL | vorher aktuelle Version lesen |
| **Groß-/Kleinschreibung, Akzente** | `utf8mb4_0900_ai_ci`: „Ägypten“ = „agypten“ | bei Eindeutigkeit und Suche berücksichtigen |
| **Zeitzone** | `gueltig_seit` in UTC | bei Stichtagsabfragen UTC verwenden |
| **Gleicher Zeitstempel** | zwei Versionen einer ID in derselben Mikrosekunde würden den Primärschlüssel verletzen | in der Praxis unkritisch; Schleifen nicht künstlich parallelisieren |
| **`TRUNCATE` und DDL** | lösen keine DELETE-Trigger aus und führen implizit `COMMIT` aus | nur administrativ; nie in Prozeduren |
| **Jahreskonvention** | Jahreswerte auf dem 31.12. sind Konvention, keine Regel der Datenbank | in Ladeprogrammen einhalten |
| **Untergliederung** | Passung von `ugl_werte_id` zum Indikator wird nicht erzwungen | in der Anwendung prüfen; Prüfabfrage in [10.6](#106-konsistenz-prüfen) |
| **Wachsende Tabellen** | jede Änderung erzeugt eine Zeile | siehe [7.8](#78-leistung) |
| **`init.sql` nur beim ersten Start** | Schemaänderungen erfordern einen Neuaufbau | siehe [3.6](#36-schemaänderungen-und-migration) |
| **Testkonten** | Passwörter aus `users.json` stehen im Klartext im Repository | im Echtbetrieb eigene Konten |

---

## 12. Tests, Seed- und Testdaten

### 12.1 Testsuite

`bin/test` (erster Teil) bzw. `python3 -m pytest -v tests/` läuft gegen die **laufende** Datenbank (`127.0.0.1:3306`, Benutzer `super`).

- Die Testdateien laufen in fester Reihenfolge (`pytest-order`); spätere Tests bauen auf früheren auf. Geprüft werden:
    - Einfügen, Benutzererfassung, Ändern aller Felder und einzelner Werte, Löschen,
    - Ablehnung direkter DML-Anweisungen,
    - Ablehnung fehlender IDs,
    - Eindeutigkeit, Wiederverwendung eindeutiger Werte nach dem Löschen,
    - eine Untergliederung je Wert (`test_breakdown_values.py`).
- Die meisten Tests sind **über alle Tabellendefinitionen parametrisiert**; der Tabellenname ist Teil der Test-ID: `python3 -m pytest tests/ -k kontinente`.
- `conftest.py` erzeugt Zufallswerte je SQL-Typ und vermeidet Kollisionen mit `unique_sets`. Es merkt sich verwendete Werte in `tests/tmp/used_random_values.json`; Texte werden dabei in Kleinschreibung verglichen.
- Angelegte Zeilen werden in `tests/tmp/created_ids.json` notiert und am Ende per `delete_from_*` gelöscht.
- `tests/test_ui_helpers.py` prüft Hilfsfunktionen der Oberfläche ohne Datenbank.

> Weil gelöscht wird, bleiben die Testzeilen als **Historie mit Löschmarken** in der Datenbank (Einträge mit zufälligen Texten). Die Tests deshalb nur gegen eine Entwicklungs- oder Testdatenbank laufen lassen, **niemals gegen eine Datenbank mit realen Daten**.

### 12.2 Seed-Daten

`python3 fill_db.py` lädt `database_definition/initial_data/<tabelle>.csv` in der Reihenfolge `ORDERED_TABLE_NAMES` über die Insert-Prozeduren. Das Format:

- Trennzeichen `;`, erste Zeile mit Spaltennamen,
- erste Spalte eine **Pseudo-ID**,
- Fremdschlüsselspalten (`<name>_id`) enthalten Pseudo-IDs der Zieltabelle; das Skript übersetzt sie in die echten IDs,
- leere Felder werden als NULL übergeben.

Derzeit gibt es Seed-Daten für Einheiten, Kontinente und Themen.

### 12.3 Testdaten (`--dummy`)

`python3 fill_db.py --dummy` lädt zusätzlich einen großen, **erfundenen** Datenbestand aus `dummy_data.py`:

- reale Länder, ISO-Codes und Ländergruppen,
- erfundene, aber plausible Zeitreihen aus wenigen Kennzahlen je Land, mit festem Zufallsstartwert,
- Außenhandel nach Partnerland (Untergliederung „Partnerland“) für die letzten Jahre,
- Revisionen durch `write-1`/`write-2` sowie eine gelöschte Ländergruppe, damit Historie vorhanden ist.

**Diese Daten sind keine Statistik** und dürfen nicht weiterverwendet werden. Sie werden vor dem Echtbetrieb vollständig ersetzt: `bin/make --no-dummy` macht die Datenbank neu, nur mit den Seed-Daten; danach die realen Daten laden.

---

## 13. Tabellenreferenz

Die folgende Referenz ist **aus den JSON-Definitionen erzeugt** und gibt das aktuelle Schema wieder. Zu jeder Tabelle kommen die Versionsspalten `gueltig_seit`, `ist_aktiv` und `ersteller_nutzer_id` hinzu (siehe [4.1](#41-versionierung-ähnlich-scd-typ-2)). Primärschlüssel ist (`<name>_id`, `gueltig_seit`), dazu die Views `view_<name>_aktuell`, `_historie` und `_neue_id`.

#### Kerntabellen


##### `tab_nutzer`

Diese Tabelle speichert alle Nutzer.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `nutzer_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `name` | VARCHAR(256) | ja | `''` | Name des Nutzers. |

**Eindeutig unter den aktuellen Einträgen:** (`name`)

**Prozeduren:**

```sql
insert_into_nutzer(IN name_in VARCHAR(256), OUT new_nutzer_id_out INTEGER)
update_nutzer(IN nutzer_id_in INTEGER, IN name_in VARCHAR(256))
delete_from_nutzer(IN nutzer_id_to_delete INTEGER)
update_value_nutzer_name(IN nutzer_id_in INTEGER, IN value_in VARCHAR(256))
```


##### `tab_daten`

Tabelle für die Speicherung von statistischen Einzelwerten (Zeitreihen) zu Ländern und Indikatoren.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `daten_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `laender_id` | INTEGER | ja | – | → `tab_laender`. Verweis auf das Land, für das der Wert gilt. |
| `indikatoren_id` | INTEGER | ja | – | → `tab_indikatoren`. Verweis auf den Indikator, zu dem der Wert gehört. |
| `ugl_werte_id` | INTEGER | nein | – | → `tab_ugl_werte`. Optionaler Untergliederungswert, z. B. das Partnerland bei Außenhandelsdaten. Bei Indikatoren ohne Untergliederung leer. |
| `datum` | DATE | ja | `'2000-01-01'` | Datum, an dem der Wert erhoben oder veröffentlicht wurde. |
| `wert` | DOUBLE | ja | `0` | Erfasster numerischer Wert für das jeweilige Land und den Indikator am angegebenen Datum. |
| `berechnet` | BOOLEAN | ja | `0` | Gibt an, ob der Wert berechnet wurde. |

**Eindeutig unter den aktuellen Einträgen:** (`laender_id`, `indikatoren_id`, `datum`, `ugl_werte_id`)

**m:n-Zuordnungen:** `downloadquellen` → `tab_quellen` über `tab_downloadquellen_zo`; `lizenzen` → `tab_lizenzen` über `tab_lizenzen_zo`; `metadaten` → `tab_metadaten` über `tab_metadaten_zo`; `quellen` → `tab_quellen` über `tab_quellen_zo`

**Wird referenziert von:** `tab_metadaten_zo.daten_id`, `tab_quellen_zo.daten_id`, `tab_downloadquellen_zo.daten_id`, `tab_lizenzen_zo.daten_id`

**Prozeduren:**

```sql
insert_into_daten(IN datum_in DATE, IN wert_in DOUBLE, IN berechnet_in BOOLEAN, IN laender_in INTEGER, IN indikatoren_in INTEGER, IN ugl_werte_in INTEGER, OUT new_daten_id_out INTEGER)
update_daten(IN daten_id_in INTEGER, IN datum_in DATE, IN wert_in DOUBLE, IN berechnet_in BOOLEAN, IN laender_in INTEGER, IN indikatoren_in INTEGER, IN ugl_werte_in INTEGER)
delete_from_daten(IN daten_id_to_delete INTEGER)
update_value_daten_datum(IN daten_id_in INTEGER, IN value_in DATE)
update_value_daten_wert(IN daten_id_in INTEGER, IN value_in DOUBLE)
update_value_daten_berechnet(IN daten_id_in INTEGER, IN value_in BOOLEAN)
update_value_daten_laender(IN daten_id_in INTEGER, IN value_in INTEGER)
update_value_daten_indikatoren(IN daten_id_in INTEGER, IN value_in INTEGER)
update_value_daten_ugl_werte(IN daten_id_in INTEGER, IN value_in INTEGER)
```


##### `tab_indikatoren`

Tabelle zur Verwaltung der statistischen Indikatoren.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `indikatoren_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `themen_id` | INTEGER | ja | – | → `tab_themen`. Verweis auf das Thema, dem der Indikator zugeordnet ist. |
| `einheiten_id` | INTEGER | ja | – | → `tab_einheiten`. Verweis auf die Einheit, in der der Indikator gemessen wird. |
| `untergliederungen_id` | INTEGER | nein | – | → `tab_ugl`. Untergliederung, nach der die Werte dieses Indikators aufgeteilt sind, z. B. Partnerland. Leer, wenn es je Land und Datum nur einen Wert gibt. |
| `faktor` | DOUBLE | ja | `0` | Faktor zur Multiplikation mit dem Indikatorwerts, um den korrekten Wert zu erhalten. |
| `dezimalstellen` | TINYINT UNSIGNED | ja | `0` | Anzahl der Dezimalstellen, mit denen der Wert angezeigt wird. |
| `name_de` | VARCHAR(256) | ja | `''` | Name des Indikators auf Deutsch. |
| `name_en` | VARCHAR(256) | ja | `''` | Name des Indikators auf Englisch. |
| `beschreibung_de` | VARCHAR(4096) | ja | `''` | Ausführliche Beschreibung des Indikators auf Deutsch. |
| `beschreibung_en` | VARCHAR(4096) | ja | `''` | Ausführliche Beschreibung des Indikators auf Englisch. |
| `quellen_indikatoren_id` | VARCHAR(128) | nein | `''` | ID des Indikators bei der jeweiligen Quelle (optional). |

**Eindeutig unter den aktuellen Einträgen:** (`name_de`); (`name_en`)

**Wird referenziert von:** `tab_daten.indikatoren_id`

**Prozeduren:**

```sql
insert_into_indikatoren(IN faktor_in DOUBLE, IN dezimalstellen_in TINYINT UNSIGNED, IN name_de_in VARCHAR(256), IN name_en_in VARCHAR(256), IN beschreibung_de_in VARCHAR(4096), IN beschreibung_en_in VARCHAR(4096), IN quellen_indikatoren_id_in VARCHAR(128), IN themen_in INTEGER, IN einheiten_in INTEGER, IN untergliederungen_in INTEGER, OUT new_indikatoren_id_out INTEGER)
update_indikatoren(IN indikatoren_id_in INTEGER, IN faktor_in DOUBLE, IN dezimalstellen_in TINYINT UNSIGNED, IN name_de_in VARCHAR(256), IN name_en_in VARCHAR(256), IN beschreibung_de_in VARCHAR(4096), IN beschreibung_en_in VARCHAR(4096), IN quellen_indikatoren_id_in VARCHAR(128), IN themen_in INTEGER, IN einheiten_in INTEGER, IN untergliederungen_in INTEGER)
delete_from_indikatoren(IN indikatoren_id_to_delete INTEGER)
update_value_indikatoren_faktor(IN indikatoren_id_in INTEGER, IN value_in DOUBLE)
update_value_indikatoren_dezimalstellen(IN indikatoren_id_in INTEGER, IN value_in TINYINT UNSIGNED)
update_value_indikatoren_name_de(IN indikatoren_id_in INTEGER, IN value_in VARCHAR(256))
update_value_indikatoren_name_en(IN indikatoren_id_in INTEGER, IN value_in VARCHAR(256))
update_value_indikatoren_beschreibung_de(IN indikatoren_id_in INTEGER, IN value_in VARCHAR(4096))
update_value_indikatoren_beschreibung_en(IN indikatoren_id_in INTEGER, IN value_in VARCHAR(4096))
update_value_indikatoren_quellen_indikatoren_id(IN indikatoren_id_in INTEGER, IN value_in VARCHAR(128))
update_value_indikatoren_themen(IN indikatoren_id_in INTEGER, IN value_in INTEGER)
update_value_indikatoren_einheiten(IN indikatoren_id_in INTEGER, IN value_in INTEGER)
update_value_indikatoren_untergliederungen(IN indikatoren_id_in INTEGER, IN value_in INTEGER)
```


##### `tab_laender`

Tabelle zur Verwaltung der Länder mit ISO-Codes und Namensreferenzen.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `laender_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `kontinente_id` | INTEGER | ja | – | → `tab_kontinente`. Verweis auf den Kontinent, dem das Land zugeordnet ist. |
| `laendernamen_de_id` | INTEGER | ja | – | → `tab_laendernamen`. Verweis auf den deutschen Namen des Landes. |
| `laendernamen_en_id` | INTEGER | ja | – | → `tab_laendernamen`. Verweis auf den englischen Namen des Landes. |
| `iso2` | VARCHAR(2) | ja | `''` | ISO-2-Ländercode gemäß internationalem Standard (z.B. 'DE' für Deutschland). |
| `iso3` | VARCHAR(3) | ja | `''` | ISO-3-Ländercode gemäß internationalem Standard (z.B. 'DEU' für Deutschland). |

**Eindeutig unter den aktuellen Einträgen:** (`laendernamen_de_id`); (`laendernamen_en_id`); (`iso2`); (`iso3`)

**m:n-Zuordnungen:** `laendergruppen` → `tab_laendergruppen` über `tab_laendergruppen_zo`

**Wird referenziert von:** `tab_laendernamen.laender_id`, `tab_ugl_werte.laender_id`, `tab_daten.laender_id`, `tab_laendergruppen_zo.laender_id`

**Prozeduren:**

```sql
insert_into_laender(IN iso2_in VARCHAR(2), IN iso3_in VARCHAR(3), IN kontinente_in INTEGER, IN laendernamen_de_in INTEGER, IN laendernamen_en_in INTEGER, OUT new_laender_id_out INTEGER)
update_laender(IN laender_id_in INTEGER, IN iso2_in VARCHAR(2), IN iso3_in VARCHAR(3), IN kontinente_in INTEGER, IN laendernamen_de_in INTEGER, IN laendernamen_en_in INTEGER)
delete_from_laender(IN laender_id_to_delete INTEGER)
update_value_laender_iso2(IN laender_id_in INTEGER, IN value_in VARCHAR(2))
update_value_laender_iso3(IN laender_id_in INTEGER, IN value_in VARCHAR(3))
update_value_laender_kontinente(IN laender_id_in INTEGER, IN value_in INTEGER)
update_value_laender_laendernamen_de(IN laender_id_in INTEGER, IN value_in INTEGER)
update_value_laender_laendernamen_en(IN laender_id_in INTEGER, IN value_in INTEGER)
```


#### Stammdaten


##### `tab_quellen`

Tabelle zur Verwaltung von Datenquellen.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `quellen_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `name_de` | VARCHAR(256) | ja | `''` | Vollständiger Name der Quelle auf Deutsch. |
| `name_en` | VARCHAR(256) | ja | `''` | Vollständiger Name der Quelle auf Englisch. |
| `name_kurz_de` | VARCHAR(16) | ja | `''` | Kurzer Name der Quelle auf Deutsch. |
| `name_kurz_en` | VARCHAR(16) | ja | `''` | Kurzer Name der Quelle auf Englisch. |
| `url` | VARCHAR(512) | ja | `''` | Link zu der Quelle. |

**Eindeutig unter den aktuellen Einträgen:** (`name_de`); (`name_en`); (`name_kurz_de`); (`name_kurz_en`)

**Wird referenziert von:** `tab_quellen_zo.quellen_id`, `tab_downloadquellen_zo.quellen_id`

**Prozeduren:**

```sql
insert_into_quellen(IN name_de_in VARCHAR(256), IN name_en_in VARCHAR(256), IN name_kurz_de_in VARCHAR(16), IN name_kurz_en_in VARCHAR(16), IN url_in VARCHAR(512), OUT new_quellen_id_out INTEGER)
update_quellen(IN quellen_id_in INTEGER, IN name_de_in VARCHAR(256), IN name_en_in VARCHAR(256), IN name_kurz_de_in VARCHAR(16), IN name_kurz_en_in VARCHAR(16), IN url_in VARCHAR(512))
delete_from_quellen(IN quellen_id_to_delete INTEGER)
update_value_quellen_name_de(IN quellen_id_in INTEGER, IN value_in VARCHAR(256))
update_value_quellen_name_en(IN quellen_id_in INTEGER, IN value_in VARCHAR(256))
update_value_quellen_name_kurz_de(IN quellen_id_in INTEGER, IN value_in VARCHAR(16))
update_value_quellen_name_kurz_en(IN quellen_id_in INTEGER, IN value_in VARCHAR(16))
update_value_quellen_url(IN quellen_id_in INTEGER, IN value_in VARCHAR(512))
```


##### `tab_themen`

Tabelle welche Themen verwaltet, denen Indikatoren zugeordnet sind.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `themen_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `name_de` | VARCHAR(64) | ja | `''` | Name des Themas auf Deutsch. |
| `name_en` | VARCHAR(64) | ja | `''` | Name des Themas auf Englisch. |
| `farbe_r` | TINYINT UNSIGNED | ja | `0` | Rotwert der Farbzuordnung für das Thema (0-255). |
| `farbe_g` | TINYINT UNSIGNED | ja | `0` | Grünwert der Farbzuordnung für das Thema (0-255). |
| `farbe_b` | TINYINT UNSIGNED | ja | `0` | Blauwert der Farbzuordnung für das Thema (0-255). |

**Eindeutig unter den aktuellen Einträgen:** (`name_de`); (`name_en`)

**Wird referenziert von:** `tab_indikatoren.themen_id`

**Prozeduren:**

```sql
insert_into_themen(IN name_de_in VARCHAR(64), IN name_en_in VARCHAR(64), IN farbe_r_in TINYINT UNSIGNED, IN farbe_g_in TINYINT UNSIGNED, IN farbe_b_in TINYINT UNSIGNED, OUT new_themen_id_out INTEGER)
update_themen(IN themen_id_in INTEGER, IN name_de_in VARCHAR(64), IN name_en_in VARCHAR(64), IN farbe_r_in TINYINT UNSIGNED, IN farbe_g_in TINYINT UNSIGNED, IN farbe_b_in TINYINT UNSIGNED)
delete_from_themen(IN themen_id_to_delete INTEGER)
update_value_themen_name_de(IN themen_id_in INTEGER, IN value_in VARCHAR(64))
update_value_themen_name_en(IN themen_id_in INTEGER, IN value_in VARCHAR(64))
update_value_themen_farbe_r(IN themen_id_in INTEGER, IN value_in TINYINT UNSIGNED)
update_value_themen_farbe_g(IN themen_id_in INTEGER, IN value_in TINYINT UNSIGNED)
update_value_themen_farbe_b(IN themen_id_in INTEGER, IN value_in TINYINT UNSIGNED)
```


##### `tab_einheiten`

Tabelle zur Verwaltung der Einheiten, in denen statistische Werte angegeben werden.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `einheiten_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `basis_einheiten_id` | INTEGER | nein | – | → `tab_einheiten`. Optionale Referenz auf eine Basiseinheit, falls die Einheit abgeleitet ist. |
| `faktor` | DOUBLE | ja | `0` | Faktor zur Umrechnung in die Basiseinheit. |
| `symbol_de` | VARCHAR(64) | ja | `''` | Symbol der Einheit auf Deutsch. |
| `symbol_en` | VARCHAR(64) | ja | `''` | Symbol der Einheit auf Englisch. |

**Eindeutig unter den aktuellen Einträgen:** (`symbol_de`); (`symbol_en`)

**Wird referenziert von:** `tab_indikatoren.einheiten_id`

**Prozeduren:**

```sql
insert_into_einheiten(IN faktor_in DOUBLE, IN symbol_de_in VARCHAR(64), IN symbol_en_in VARCHAR(64), IN basis_einheiten_in INTEGER, OUT new_einheiten_id_out INTEGER)
update_einheiten(IN einheiten_id_in INTEGER, IN faktor_in DOUBLE, IN symbol_de_in VARCHAR(64), IN symbol_en_in VARCHAR(64), IN basis_einheiten_in INTEGER)
delete_from_einheiten(IN einheiten_id_to_delete INTEGER)
update_value_einheiten_faktor(IN einheiten_id_in INTEGER, IN value_in DOUBLE)
update_value_einheiten_symbol_de(IN einheiten_id_in INTEGER, IN value_in VARCHAR(64))
update_value_einheiten_symbol_en(IN einheiten_id_in INTEGER, IN value_in VARCHAR(64))
update_value_einheiten_basis_einheiten(IN einheiten_id_in INTEGER, IN value_in INTEGER)
```


##### `tab_laendernamen`

Tabelle zuer Verwaltung von Ländernamen. Ein Land kann mehrere Ländernamen haben. Jedes Land hat einen deutschen und einen englischen Namen.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `laendernamen_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `laender_id` | INTEGER | nein | – | → `tab_laender`. Verweis auf das Land, dem der Name zugeordnet ist. (optional) |
| `name` | VARCHAR(256) | ja | `''` | Name eines Landes. |

**Eindeutig unter den aktuellen Einträgen:** (`name`)

**Wird referenziert von:** `tab_laender.laendernamen_de_id`, `tab_laender.laendernamen_en_id`

**Prozeduren:**

```sql
insert_into_laendernamen(IN name_in VARCHAR(256), IN laender_in INTEGER, OUT new_laendernamen_id_out INTEGER)
update_laendernamen(IN laendernamen_id_in INTEGER, IN name_in VARCHAR(256), IN laender_in INTEGER)
delete_from_laendernamen(IN laendernamen_id_to_delete INTEGER)
update_value_laendernamen_name(IN laendernamen_id_in INTEGER, IN value_in VARCHAR(256))
update_value_laendernamen_laender(IN laendernamen_id_in INTEGER, IN value_in INTEGER)
```


##### `tab_kontinente`

Tabelle zur Verwaltung der Kontinente, denen Länder zugeordnet werden können.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `kontinente_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `name_de` | VARCHAR(64) | ja | `''` | Name des Kontinents auf Deutsch. |
| `name_en` | VARCHAR(64) | ja | `''` | Name des Kontinents auf Englisch. |

**Eindeutig unter den aktuellen Einträgen:** (`name_de`); (`name_en`)

**Wird referenziert von:** `tab_laender.kontinente_id`

**Prozeduren:**

```sql
insert_into_kontinente(IN name_de_in VARCHAR(64), IN name_en_in VARCHAR(64), OUT new_kontinente_id_out INTEGER)
update_kontinente(IN kontinente_id_in INTEGER, IN name_de_in VARCHAR(64), IN name_en_in VARCHAR(64))
delete_from_kontinente(IN kontinente_id_to_delete INTEGER)
update_value_kontinente_name_de(IN kontinente_id_in INTEGER, IN value_in VARCHAR(64))
update_value_kontinente_name_en(IN kontinente_id_in INTEGER, IN value_in VARCHAR(64))
```


##### `tab_laendergruppen`

Tabelle zur Verwaltung von Ländergruppen (z.B. EU, OECD, G7).

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `laendergruppen_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `name_de` | VARCHAR(256) | ja | `''` | Name der Ländergruppe auf Deutsch. |
| `name_en` | VARCHAR(256) | ja | `''` | Name der Ländergruppe auf Englisch. |

**Eindeutig unter den aktuellen Einträgen:** (`name_de`); (`name_en`)

**Wird referenziert von:** `tab_laendergruppen_zo.laendergruppen_id`

**Prozeduren:**

```sql
insert_into_laendergruppen(IN name_de_in VARCHAR(256), IN name_en_in VARCHAR(256), OUT new_laendergruppen_id_out INTEGER)
update_laendergruppen(IN laendergruppen_id_in INTEGER, IN name_de_in VARCHAR(256), IN name_en_in VARCHAR(256))
delete_from_laendergruppen(IN laendergruppen_id_to_delete INTEGER)
update_value_laendergruppen_name_de(IN laendergruppen_id_in INTEGER, IN value_in VARCHAR(256))
update_value_laendergruppen_name_en(IN laendergruppen_id_in INTEGER, IN value_in VARCHAR(256))
```


##### `tab_lizenzen`

Tabelle zur Verwaltung der Lizenzen, unter denen die statistischen Daten veröffentlicht werden.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `lizenzen_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `name` | VARCHAR(64) | ja | `''` | Name der Lizenz (z.B. CC BY 4.0). |
| `url` | VARCHAR(512) | ja | `''` | URL zur vollständigen Lizenzbeschreibung. |
| `extra_bedingungen` | BOOLEAN | ja | `0` | Gibt an, ob zusätzliche Bedingungen für die Nutzung der Daten bestehen. |

**Eindeutig unter den aktuellen Einträgen:** (`name`)

**Wird referenziert von:** `tab_lizenzen_zo.lizenzen_id`

**Prozeduren:**

```sql
insert_into_lizenzen(IN name_in VARCHAR(64), IN url_in VARCHAR(512), IN extra_bedingungen_in BOOLEAN, OUT new_lizenzen_id_out INTEGER)
update_lizenzen(IN lizenzen_id_in INTEGER, IN name_in VARCHAR(64), IN url_in VARCHAR(512), IN extra_bedingungen_in BOOLEAN)
delete_from_lizenzen(IN lizenzen_id_to_delete INTEGER)
update_value_lizenzen_name(IN lizenzen_id_in INTEGER, IN value_in VARCHAR(64))
update_value_lizenzen_url(IN lizenzen_id_in INTEGER, IN value_in VARCHAR(512))
update_value_lizenzen_extra_bedingungen(IN lizenzen_id_in INTEGER, IN value_in BOOLEAN)
```


##### `tab_metadaten`

Tabelle zur Verwaltung von Metadaten, die Datenpunkten zugeordnet werden können (z.B. methodische Hinweise, Fußnoten).

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `metadaten_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `kuerzel` | VARCHAR(8) | ja | `''` | Kürzel für das Metadatum. |
| `bezeichnung` | VARCHAR(256) | ja | `''` | Ausführliche Bezeichnung des Metadatums. |

**Eindeutig unter den aktuellen Einträgen:** (`kuerzel`)

**Wird referenziert von:** `tab_metadaten_zo.metadaten_id`

**Prozeduren:**

```sql
insert_into_metadaten(IN kuerzel_in VARCHAR(8), IN bezeichnung_in VARCHAR(256), OUT new_metadaten_id_out INTEGER)
update_metadaten(IN metadaten_id_in INTEGER, IN kuerzel_in VARCHAR(8), IN bezeichnung_in VARCHAR(256))
delete_from_metadaten(IN metadaten_id_to_delete INTEGER)
update_value_metadaten_kuerzel(IN metadaten_id_in INTEGER, IN value_in VARCHAR(8))
update_value_metadaten_bezeichnung(IN metadaten_id_in INTEGER, IN value_in VARCHAR(256))
```


##### `tab_ugl`

Tabelle zur Verwaltung der möglichen Untergliederungen eines Indikators.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `ugl_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `name` | VARCHAR(64) | ja | `''` | Name der Untergliederung. |

**Eindeutig unter den aktuellen Einträgen:** (`name`)

**Wird referenziert von:** `tab_indikatoren.untergliederungen_id`, `tab_ugl_werte.untergliederungen_id`

**Prozeduren:**

```sql
insert_into_ugl(IN name_in VARCHAR(64), OUT new_ugl_id_out INTEGER)
update_ugl(IN ugl_id_in INTEGER, IN name_in VARCHAR(64))
delete_from_ugl(IN ugl_id_to_delete INTEGER)
update_value_ugl_name(IN ugl_id_in INTEGER, IN value_in VARCHAR(64))
```


##### `tab_ugl_werte`

Tabelle zur Verwaltung der Werte der Untergliederungen von Indikatoren.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `ugl_werte_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `untergliederungen_id` | INTEGER | nein | – | → `tab_ugl`. Optionalee Referenz auf die Untergliederung. |
| `laender_id` | INTEGER | nein | – | → `tab_laender`. Referenz auf ein Land. |
| `name` | VARCHAR(64) | ja | `''` | Name des Untergliederungwertes. |

**Wird referenziert von:** `tab_daten.ugl_werte_id`

**Prozeduren:**

```sql
insert_into_ugl_werte(IN name_in VARCHAR(64), IN untergliederungen_in INTEGER, IN laender_in INTEGER, OUT new_ugl_werte_id_out INTEGER)
update_ugl_werte(IN ugl_werte_id_in INTEGER, IN name_in VARCHAR(64), IN untergliederungen_in INTEGER, IN laender_in INTEGER)
delete_from_ugl_werte(IN ugl_werte_id_to_delete INTEGER)
update_value_ugl_werte_name(IN ugl_werte_id_in INTEGER, IN value_in VARCHAR(64))
update_value_ugl_werte_untergliederungen(IN ugl_werte_id_in INTEGER, IN value_in INTEGER)
update_value_ugl_werte_laender(IN ugl_werte_id_in INTEGER, IN value_in INTEGER)
```


#### Zuordnungstabellen (m:n)


##### `tab_laendergruppen_zo`

Tabelle zur Zuordnung von Ländern zu Ländergruppen (z.B. Mitgliedschaft eines Landes in einer Gruppe).

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `laendergruppen_zo_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `laender_id` | INTEGER | ja | – | → `tab_laender`. Verweis auf das zugeordnete Land. |
| `laendergruppen_id` | INTEGER | ja | – | → `tab_laendergruppen`. Verweis auf die zugeordnete Ländergruppe. |

**Eindeutig unter den aktuellen Einträgen:** (`laender_id`, `laendergruppen_id`)

**Prozeduren:**

```sql
insert_into_laendergruppen_zo(IN laender_in INTEGER, IN laendergruppen_in INTEGER, OUT new_laendergruppen_zo_id_out INTEGER)
update_laendergruppen_zo(IN laendergruppen_zo_id_in INTEGER, IN laender_in INTEGER, IN laendergruppen_in INTEGER)
delete_from_laendergruppen_zo(IN laendergruppen_zo_id_to_delete INTEGER)
update_value_laendergruppen_zo_laender(IN laendergruppen_zo_id_in INTEGER, IN value_in INTEGER)
update_value_laendergruppen_zo_laendergruppen(IN laendergruppen_zo_id_in INTEGER, IN value_in INTEGER)
```


##### `tab_metadaten_zo`

Diese Tabelle ordnet Datenpunkten ihre Metadaten zu.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `metadaten_zo_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `daten_id` | INTEGER | ja | – | → `tab_daten`. Verweis auf den zugeordneten Datenpunkt. |
| `metadaten_id` | INTEGER | ja | – | → `tab_metadaten`. Verweis auf das zugeordnete Metadatum. |

**Eindeutig unter den aktuellen Einträgen:** (`daten_id`, `metadaten_id`)

**Prozeduren:**

```sql
insert_into_metadaten_zo(IN daten_in INTEGER, IN metadaten_in INTEGER, OUT new_metadaten_zo_id_out INTEGER)
update_metadaten_zo(IN metadaten_zo_id_in INTEGER, IN daten_in INTEGER, IN metadaten_in INTEGER)
delete_from_metadaten_zo(IN metadaten_zo_id_to_delete INTEGER)
update_value_metadaten_zo_daten(IN metadaten_zo_id_in INTEGER, IN value_in INTEGER)
update_value_metadaten_zo_metadaten(IN metadaten_zo_id_in INTEGER, IN value_in INTEGER)
```


##### `tab_quellen_zo`

Diese Tabelle ordnet Datenpunkten ihre Quellen zu.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `quellen_zo_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `daten_id` | INTEGER | ja | – | → `tab_daten`. Verweis auf den zugeordneten Datenpunkt. |
| `quellen_id` | INTEGER | ja | – | → `tab_quellen`. Verweis auf die zugeordnete Quelle. |

**Eindeutig unter den aktuellen Einträgen:** (`daten_id`, `quellen_id`)

**Prozeduren:**

```sql
insert_into_quellen_zo(IN daten_in INTEGER, IN quellen_in INTEGER, OUT new_quellen_zo_id_out INTEGER)
update_quellen_zo(IN quellen_zo_id_in INTEGER, IN daten_in INTEGER, IN quellen_in INTEGER)
delete_from_quellen_zo(IN quellen_zo_id_to_delete INTEGER)
update_value_quellen_zo_daten(IN quellen_zo_id_in INTEGER, IN value_in INTEGER)
update_value_quellen_zo_quellen(IN quellen_zo_id_in INTEGER, IN value_in INTEGER)
```


##### `tab_downloadquellen_zo`

Diese Tabelle ordnet Datenpunkten ihre Download-Quellen zu.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `downloadquellen_zo_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `daten_id` | INTEGER | ja | – | → `tab_daten`. Verweis auf den zugeordneten Datenpunkt. |
| `quellen_id` | INTEGER | ja | – | → `tab_quellen`. Verweis auf die zugeordnete Download-Quelle. |

**Eindeutig unter den aktuellen Einträgen:** (`daten_id`, `quellen_id`)

**Prozeduren:**

```sql
insert_into_downloadquellen_zo(IN daten_in INTEGER, IN quellen_in INTEGER, OUT new_downloadquellen_zo_id_out INTEGER)
update_downloadquellen_zo(IN downloadquellen_zo_id_in INTEGER, IN daten_in INTEGER, IN quellen_in INTEGER)
delete_from_downloadquellen_zo(IN downloadquellen_zo_id_to_delete INTEGER)
update_value_downloadquellen_zo_daten(IN downloadquellen_zo_id_in INTEGER, IN value_in INTEGER)
update_value_downloadquellen_zo_quellen(IN downloadquellen_zo_id_in INTEGER, IN value_in INTEGER)
```


##### `tab_lizenzen_zo`

Diese Tabelle ordnet Datenpunkten ihre Lizenzen zu.

| Spalte | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `lizenzen_zo_id` | INTEGER | ja | – | Kennung des Eintrags (über alle Versionen gleich); Teil des Primärschlüssels |
| `daten_id` | INTEGER | ja | – | → `tab_daten`. Verweis auf den zugeordneten Datenpunkt. |
| `lizenzen_id` | INTEGER | ja | – | → `tab_lizenzen`. Verweis auf die zugeordnet Lizenz. |

**Eindeutig unter den aktuellen Einträgen:** (`daten_id`, `lizenzen_id`)

**Prozeduren:**

```sql
insert_into_lizenzen_zo(IN daten_in INTEGER, IN lizenzen_in INTEGER, OUT new_lizenzen_zo_id_out INTEGER)
update_lizenzen_zo(IN lizenzen_zo_id_in INTEGER, IN daten_in INTEGER, IN lizenzen_in INTEGER)
delete_from_lizenzen_zo(IN lizenzen_zo_id_to_delete INTEGER)
update_value_lizenzen_zo_daten(IN lizenzen_zo_id_in INTEGER, IN value_in INTEGER)
update_value_lizenzen_zo_lizenzen(IN lizenzen_zo_id_in INTEGER, IN value_in INTEGER)
```

---

## 14. Glossar und Abkürzungen

| Begriff | Erklärung |
|---|---|
| **aktuell** | neueste Version eines Eintrags, sofern nicht gelöscht |
| **Definer-Prozedur** | Prozedur, die mit den Rechten ihres Erstellers läuft (`SQL SECURITY DEFINER`) |
| **Eintrag** | alle Versionen mit derselben `<name>_id` |
| **Historie** | alle Versionen eines Eintrags bzw. einer Tabelle |
| **Löschmarke (Tombstone)** | Version mit `ist_aktiv = 0`; markiert einen Eintrag als gelöscht |
| **SCD Typ 2** | *Slowly Changing Dimension*, Typ 2: Änderungen als neue Zeilen statt Überschreiben |
| **Stichtag** | Zeitpunkt, für den ein früherer Stand rekonstruiert wird |
| **ugl** | Untergliederung |
| **ugl_werte** | Werte einer Untergliederung, z. B. die einzelnen Partnerländer |
| **unique set** | Spaltengruppe, die unter den aktuellen Einträgen eindeutig sein muss |
| **Version** | eine Zeile in `tab_<name>`; jede Änderung erzeugt eine neue |
| **zo** | Zuordnung (m:n-Beziehung über eine eigene Tabelle `*_zo`) |

