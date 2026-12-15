# intstat-redesign

Intstat2: Neuentwurf der Datenbank für internationale Statistik (MySQL 8.0) mit einer Oberfläche zum Auswerten, Erfassen, Importieren und Prüfen der Daten.

## Voraussetzungen

- Docker mit `docker compose`
- Python 3 mit einer virtuellen Umgebung `.venv`:

  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -r requirements.txt
  ```

- für die Browsertests zusätzlich Playwright:

  ```bash
  pip install -r requirements-ui-tests.txt
  python3 -m playwright install chromium
  ```

- eine Datei `.env` mit dem Root-Passwort der Datenbank: `MYSQL_ROOT_PASSWORD=…`

Die Skripte nutzen `.venv` von selbst; sie lassen sich aus jedem Verzeichnis aufrufen.

## Bedienung

| Aufgabe | Befehl |
|---|---|
| System starten | `bin/start` |
| System beenden | `bin/stop` |
| alles testen | `bin/test` |
| System neu machen | `bin/make` |
| alles Gemachte entfernen | `bin/remove` |

Jedes Skript zeigt mit `--help` seine Optionen.

### Starten: `bin/start`

Startet die Datenbank und die Oberfläche und öffnet sie im Browser: <http://127.0.0.1:8000/>. Angemeldet wird mit einem Datenbankbenutzer aus `database_definition/users/users.json` (z. B. `read-1`, `write-1`, `super`); die Benutzerverwaltung braucht `root`.

Beim allerersten Start gibt es noch keine Datenbank; dann ruft `bin/start` zuerst `bin/make` auf (etwa 13 Minuten).

- `--reload`: die Oberfläche lädt sich bei Änderungen am Code selbst neu (für die Entwicklung)
- `--no-browser`: ohne den Browser zu öffnen
- anderer Port: `INTSTAT_UI_PORT=8080 bin/start`

Die Oberfläche läuft im Hintergrund weiter; ihre Ausgaben stehen in `logs/ui.log`.

### Beenden: `bin/stop`

Beendet Oberfläche und Datenbank. Die Daten bleiben erhalten; `bin/start` macht dort weiter.

### Testen: `bin/test`

1. `tests/`: Datenbank (Prozeduren, Trigger, Historie) und Hilfsfunktionen der Oberfläche, etwa eine halbe Minute,
2. `ui_tests/`: die Oberfläche im Browser, Seite für Seite, etwa 15 Minuten. Bilder jedes Schritts: `ui_tests/screenshots/index.html`.

- `--no-ui`: nur der erste Teil
- weitere Argumente gehen an pytest, z. B. `bin/test -k explorer`

Die Browsertests brauchen die erfundenen Testdaten, die `bin/make` lädt. **Nie gegen echte Daten testen:** Die Tests schreiben und löschen Einträge, und die Löschungen bleiben in der Historie.

### Neu machen: `bin/make`

Macht das ganze System von Grund auf:

1. erzeugt aus den JSON-Definitionen in `database_definition/` das SQL (`container/init.sql`), die Modelle (`ui/models.py`) und die Schema-Dokumentation (`doc/documentation.md`), dazu die `docker-compose.yml` für diesen Rechner,
2. löscht eine vorhandene Datenbank mit allen Daten (fragt vorher) und legt sie neu an,
3. lädt die Seed-Daten und die erfundenen Testdaten (etwa 12 Minuten).

- `--no-dummy`: nur die Seed-Daten, ohne Testdaten, z. B. bevor echte Daten geladen werden
- `--yes`: ohne Rückfrage

Nach Änderungen an Tabellendefinitionen oder Vorlagen ist `bin/make` nötig; ein Neustart reicht nicht, weil MySQL `init.sql` nur beim ersten Anlegen ausführt.

### Entfernen: `bin/remove`

Entfernt alles, was `bin/make` und der Betrieb gemacht haben: Oberfläche, Datenbank-Container mit allen Daten, Netzwerk und MySQL-Image, die erzeugten Dateien, Protokolle, Caches und Testausgaben. Quellen, `.env` und `.venv` bleiben. Fragt vorher; `--yes` ohne Rückfrage.

## Dokumentation

- `doc/ui_dokumentation.md`: Handbuch der Oberfläche
- `doc/datenbank_dokumentation.md`: Aufbau der Datenbank
- `doc/datenbankzugriff_handbuch.md`: Zugriff auf die Datenbank aus eigenen Programmen
- `doc/documentation.md`: Schema-Dokumentation mit ER-Diagramm (von `bin/make` erzeugt)
