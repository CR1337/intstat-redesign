# Intstat2 – Handbuch für den direkten Datenbankzugriff

**Für technische Anwenderinnen und Anwender, die per SQL oder aus eigenen Programmen mit der Datenbank arbeiten**

Stand: November 2026 · MySQL 8.0 · Datenbank `intstat2`

---

> **Hinweis zu den Daten**
>
> Die Datenbank enthält derzeit **ausschließlich erfundene Testdaten**. Sie dienen nur zum Ausprobieren und sind **keine Statistik**.
>
> Wo dieses Handbuch konkrete Inhalte nennt, sind das **Beispiele aus diesen Testdaten**: Ländernamen, Indikatoren wie „Warenexporte“, Quellen wie „Weltbank“, Fußnotenkürzel wie „v“, Mengenangaben, Ergebnisse von Beispielabfragen. Im Echtbetrieb wird die Datenbank andere, reale Daten enthalten, mit anderen Indikatoren, Untergliederungen, Kürzeln und Mengen.
>
> Verbindlich ist nur der **Aufbau**: Tabellen, Spalten, Regeln und Prozeduren. Verlassen Sie sich in Abfragen und Programmen nie auf bestimmte Inhalte oder Kennungen (IDs) der Testdaten. Ermitteln Sie IDs immer über Namen oder Codes.

---

## Inhalt

1. [Für wen dieses Handbuch ist](#1-für-wen-dieses-handbuch-ist)
2. [Zugang zur Datenbank](#2-zugang-zur-datenbank)
3. [Wie die Datenbank funktioniert](#3-wie-die-datenbank-funktioniert)
4. [Datenmodell](#4-datenmodell)
5. [Daten lesen](#5-daten-lesen)
6. [Daten schreiben](#6-daten-schreiben)
7. [Fehlermeldungen](#7-fehlermeldungen)
8. [Rezepte für typische Aufgaben](#8-rezepte-für-typische-aufgaben)
9. [Selbstauskunft: die Datenbank selbst befragen](#9-selbstauskunft-die-datenbank-selbst-befragen)
10. [Fallstricke und Grenzen](#10-fallstricke-und-grenzen)
11. [Tabellenreferenz](#11-tabellenreferenz)
12. [Glossar](#12-glossar)

---

## 1. Für wen dieses Handbuch ist

Dieses Handbuch richtet sich an Personen, die **direkt auf die Datenbank** zugreifen:

- mit einem SQL-Client wie der MySQL-Kommandozeile, DBeaver oder MySQL Workbench,
- aus eigenen Programmen und Auswertungen, z. B. Python, R, Statistiksoftware, oder über ODBC.

Vorausgesetzt werden Grundkenntnisse in SQL. Kenntnisse über die Programme, mit denen die Datenbank erzeugt und gepflegt wird, sind **nicht** nötig. Alles, was Sie für die Arbeit brauchen, steht hier oder lässt sich in der Datenbank selbst nachsehen (Kapitel [9](#9-selbstauskunft-die-datenbank-selbst-befragen)).

**Ansprechpartner** ist der Betrieb bzw. die Datenbankadministration, für:

- ein Konto oder andere Rechte,
- die Verbindungsdaten,
- Änderungen am Aufbau, z. B. neue Tabellen oder Spalten,
- Fragen zu Inhalten und Fachregeln.

---

## 2. Zugang zur Datenbank

### 2.1 Verbindungsdaten

| Angabe | Wert |
|---|---|
| Datenbanksystem | MySQL 8.0 |
| Datenbank (Schema) | `intstat2` |
| Rechner und Port | erhalten Sie vom Betrieb (Standardport von MySQL: 3306) |
| Benutzername und Passwort | Ihr persönliches Konto, eingerichtet vom Betrieb |
| Zeichensatz | `utf8mb4`; stellen Sie Ihren Client ebenfalls auf UTF-8 bzw. `utf8mb4` |

> Arbeiten Sie immer mit Ihrem **eigenen** Konto. Jede Änderung wird dem angemeldeten Konto zugeordnet (siehe [3.6](#36-wer-hat-was-geändert)).

### 2.2 Kontoarten

| Kontoart | Darf | Darf nicht |
|---|---|---|
| **Lesen** | alle Tabellen und Views abfragen (`SELECT`) | Prozeduren aufrufen, also nichts ändern |
| **Schreiben** | zusätzlich Daten über die Prozeduren anlegen, ändern und löschen (`EXECUTE`) | Tabellen direkt mit `INSERT`, `UPDATE` oder `DELETE` ändern |
| **Administration** | alles, inklusive Kontenverwaltung | – (nur für den Betrieb) |

Welche Rechte Ihr Konto hat, zeigt:

```sql
SHOW GRANTS;
```

Beispiel eines Lesekontos: `GRANT SELECT, SHOW VIEW ON intstat2.* TO …`. Bei einem Schreibkonto steht zusätzlich `EXECUTE`.

### 2.3 Verbinden

**Kommandozeile:**

```bash
mysql --host=<rechner> --port=3306 --user=<konto> -p --default-character-set=utf8mb4 intstat2
```

**Grafische Clients** (DBeaver, MySQL Workbench, HeidiSQL …): neue MySQL-Verbindung mit den Angaben aus [2.1](#21-verbindungsdaten) anlegen, Standarddatenbank `intstat2`.

**Python** (Paket `mysql-connector-python`):

```python
import mysql.connector

connection = mysql.connector.connect(
    host="<rechner>", port=3306, database="intstat2",
    user="<konto>", password="<passwort>",
    autocommit=True,        # empfohlen, siehe Hinweis
)
```

**R** (Pakete `DBI` und `RMariaDB`, funktioniert auch mit MySQL):

```r
library(DBI)
con <- dbConnect(RMariaDB::MariaDB(), host = "<rechner>", port = 3306,
                 dbname = "intstat2", user = "<konto>", password = "<passwort>")
werte <- dbGetQuery(con, "SELECT * FROM view_indikatoren_aktuell")
```

> **Autocommit einschalten.** Jede Prozedur verwaltet ihre Transaktion selbst. Ohne Autocommit sieht eine Verbindung außerdem in der Isolationsebene `REPEATABLE READ` einen veralteten Stand, bis sie selbst ein `COMMIT` ausführt. Lange laufende Auswertungen würden dann neuere Änderungen nicht sehen.

### 2.4 Servereinstellungen, die Sie kennen sollten

| Einstellung | Wert | Bedeutung für Sie |
|---|---|---|
| Zeitzone | UTC | Alle Zeitstempel (`gueltig_seit`) sind in **UTC** gespeichert. Für deutsche Ortszeit sind im Winter 1 Stunde, im Sommer 2 Stunden hinzuzurechnen. |
| Sortierfolge | `utf8mb4_0900_ai_ci` | Textvergleiche ignorieren **Groß-/Kleinschreibung und Akzente**: `WHERE name = 'agypten'` findet „Ägypten“. Das gilt auch für die Eindeutigkeitsprüfungen. |
| Isolationsebene | `REPEATABLE READ` | siehe Hinweis zu Autocommit |

---

## 3. Wie die Datenbank funktioniert

### 3.1 Namensschema der Objekte

Zu jeder fachlichen Tabelle, z. B. `laender`, gibt es eine feste Gruppe von Objekten:

| Objekt | Name | Zweck |
|---|---|---|
| Tabelle | `tab_laender` | alle Versionen aller Einträge (Historie) |
| View | `view_laender_aktuell` | nur der **aktuelle** Stand, so wie man eine Tabelle ohne Historie erwartet |
| View | `view_laender_historie` | alle Versionen, sortiert nach ID und Zeit |
| View | `view_laender_neue_id` | die nächste freie ID (intern) |
| Prozeduren | `insert_into_laender`, `update_laender`, `update_value_laender_<spalte>`, `delete_from_laender` | die einzigen Wege, Daten zu ändern |
| Trigger | `trg_laender_insert`, `…_update`, `…_delete` | verhindern direkte Änderungen, prüfen die Eindeutigkeit |

Tabellen mit der Endung `_zo` sind **Zuordnungstabellen** für m:n-Beziehungen, z. B. `tab_quellen_zo`: welcher Wert hat welche Quellen.

### 3.2 Nichts wird überschrieben: Versionen

Jede Tabelle hat neben ihren Fachspalten vier feste Spalten:

| Spalte | Bedeutung |
|---|---|
| `<name>_id` | Kennung des Eintrags; bleibt über alle Versionen gleich |
| `gueltig_seit` | Zeitpunkt (UTC, Mikrosekunden), ab dem diese Version gilt |
| `ist_aktiv` | `1` = gültig, `0` = **Löschmarke** |
| `ersteller_nutzer_id` | wer diese Version angelegt hat (→ `tab_nutzer`) |

Eine Änderung legt eine **neue Zeile** mit gleicher ID und neuem Zeitstempel an; eine Löschung legt eine Zeile mit `ist_aktiv = 0` an. Die **aktuelle Version** eines Eintrags ist die Zeile mit dem neuesten `gueltig_seit`; ist sie eine Löschmarke, gilt der Eintrag als gelöscht.

Beispiel (Werte zur Veranschaulichung):

| gueltig_seit | ist_aktiv | kontinente_id | name_de | name_en |
|---|---|---|---|---|
| 2026-01-01 10:00:00 | 1 | 3 | Europa | Europa |
| 2026-02-02 09:30:00 | 1 | 3 | Europa | Europe |
| 2026-03-03 14:00:00 | 0 | 3 | Europa | Europe |

- Zeile 1: angelegt.
- Zeile 2: englischer Name korrigiert.
- Zeile 3: gelöscht; die Löschmarke trägt den letzten Inhalt.

Daraus folgt:

- Für **aktuelle Daten** fragen Sie immer die Views `view_<name>_aktuell` ab.
- Für **Historie und frühere Stände** fragen Sie die Tabellen `tab_<name>` oder die Views `view_<name>_historie` ab.
- Jeder frühere Stand lässt sich rekonstruieren (siehe [5.3](#53-stand-zu-einem-stichtag)).

### 3.3 Ändern nur über Prozeduren

Direkte `INSERT`-, `UPDATE`- und `DELETE`-Anweisungen auf `tab_*` werden von Triggern abgelehnt, auch bei Konten mit entsprechenden Rechten. Geschrieben wird ausschließlich über die Prozeduren (siehe [6](#6-daten-schreiben)). Sie legen Versionen und Löschmarken korrekt an, setzen den Zeitstempel und vermerken, wer geändert hat.

### 3.4 Eindeutigkeit

Für einige Spaltengruppen gilt: Unter den **aktuellen** Einträgen darf es keine zwei mit gleichen Werten geben. Ein Beispiel ist der ISO-Code eines Landes. Welche Gruppen das sind, steht in der [Tabellenreferenz](#11-tabellenreferenz) unter „Eindeutig“.

- Werte gelöschter Einträge und älterer Versionen zählen nicht und dürfen wiederverwendet werden.
- Zwei leere Werte (`NULL`) gelten als **gleich**. Bei den Werten heißt das: Ein Indikator ohne Untergliederung hat genau einen Wert je Land und Datum (siehe [3.7](#37-untergliederungen)).
- Wegen der Sortierfolge gelten „Ägypten“ und „agypten“ als gleich.

### 3.5 Verweise auf andere Tabellen

Spalten mit der Endung `_id` verweisen auf den Eintrag einer anderen Tabelle, z. B. `tab_daten.laender_id` → `tab_laender.laender_id`. Die Datenbank prüft dabei nur, **ob die ID jemals vergeben wurde**, nicht ob der Eintrag noch aktuell ist:

- Ein Verweis auf eine nie vergebene ID wird abgelehnt.
- Ein Verweis auf einen **gelöschten** Eintrag wird **nicht** abgelehnt.
- Beim Löschen eines Eintrags prüft die Datenbank **nicht**, ob er noch verwendet wird. Seine Zuordnungen werden **nicht** mitgelöscht.

Für Sie heißt das:

- Verbinden Sie Tabellen in Abfragen immer über die `_aktuell`-Views, dann fallen Verweise auf gelöschte Einträge heraus.
- Prüfen Sie vor dem Löschen selbst, ob ein Eintrag noch verwendet wird (siehe [6.3](#63-löschen)).

### 3.6 Wer hat was geändert

`tab_nutzer` enthält jedes Konto, das jemals über eine Prozedur geschrieben hat. Es wird beim ersten Schreiben automatisch eingetragen. Jede Version jeder Tabelle verweist über `ersteller_nutzer_id` darauf. Rein lesender Zugriff hinterlässt keine Spuren.

### 3.7 Untergliederungen

Die meisten Indikatoren haben **einen Wert je Land und Datum**. Ein Indikator mit **Untergliederung** hat **einen Wert je Land, Datum und Untergliederungswert**. Ein Beispiel aus den Testdaten sind Warenexporte je **Partnerland**.

| Tabelle / Spalte | Bedeutung |
|---|---|
| `tab_ugl` | die Untergliederungen, z. B. „Partnerland“ |
| `tab_ugl_werte` | ihre Werte, z. B. die einzelnen Partnerländer. `laender_id` ist gesetzt, wenn der Wert für ein Land steht. |
| `tab_indikatoren.untergliederungen_id` | Untergliederung des Indikators; `NULL` = keine |
| `tab_daten.ugl_werte_id` | Untergliederungswert eines Wertes; `NULL` bei Indikatoren ohne Untergliederung |

> Ein Wert trägt höchstens **einen** Untergliederungswert. Die Datenbank prüft nicht, ob `ugl_werte_id` zur Untergliederung des Indikators passt; das liegt bei dem, der schreibt (Prüfabfrage in [8.6](#86-konsistenz-prüfen)).

---

## 4. Datenmodell

### 4.1 ER-Diagramm

![ER-Diagramm](datenbank_bilder/er_diagramm.png)

Nicht gezeigt sind `tab_nutzer`, auf die jede Tabelle über `ersteller_nutzer_id` verweist, und die Versionsspalten. Graue Linien sind Verweise; „FK?“ bedeutet optional. Rote, gestrichelte Linien sind m:n-Zuordnungen über eine `*_zo`-Tabelle.

### 4.2 Bereiche

| Bereich | Tabellen | Inhalt |
|---|---|---|
| **Werte** | `tab_daten` | statistische Einzelwerte: Land, Indikator, Datum, Wert, berechnet ja/nein, optional Untergliederungswert |
| **Indikatoren** | `tab_indikatoren`, `tab_themen`, `tab_einheiten` | was gemessen wird, Thema, Einheit (mit Basiseinheit und Faktor), Dezimalstellen, Kennung bei der Quelle, optional Untergliederung |
| **Länder** | `tab_laender`, `tab_laendernamen`, `tab_kontinente`, `tab_laendergruppen`, `tab_laendergruppen_zo` | Länder mit ISO-Codes; deutsche und englische Namen als eigene Einträge in `tab_laendernamen`; Kontinent; Ländergruppen |
| **Herkunft und Rechte** | `tab_quellen`, `tab_lizenzen`, `tab_quellen_zo`, `tab_downloadquellen_zo`, `tab_lizenzen_zo` | Quellen, Downloadquellen und Lizenzen je Wert |
| **Fußnoten** | `tab_metadaten`, `tab_metadaten_zo` | Kennzeichnungen je Wert (Kürzel und Bezeichnung) |
| **Untergliederungen** | `tab_ugl`, `tab_ugl_werte` | siehe [3.7](#37-untergliederungen) |
| **Konten** | `tab_nutzer` | automatisch gepflegt |

### 4.3 Konventionen

Diese Regeln erzwingt die Datenbank nicht; alle, die Daten schreiben, halten sie ein.

- **Jahreswerte** stehen auf dem **31. Dezember** (`datum = 'JJJJ-12-31'`). Für Jahresauswertungen genügt `YEAR(datum)`.
- **Dezimalstellen:** `indikatoren.dezimalstellen` gibt an, wie genau die Werte eines Indikators gespeichert und angezeigt werden sollen.
- **Einheiten:** Die Einheit eines Wertes ist die seines Indikators (`indikatoren.einheiten_id`). `einheiten.faktor` und `basis_einheiten_id` beschreiben Umrechnungen, z. B. „Mio. Personen“ = 10⁶ × „Personen“.
- **Ländernamen:** Ein Land verweist auf genau einen deutschen (`laendernamen_de_id`) und einen englischen Namen (`laendernamen_en_id`).
- **Quelle und Downloadquelle:** `quellen_zo` nennt die Originalquelle, `downloadquellen_zo` die Stelle, von der ein Wert tatsächlich bezogen wurde, falls abweichend.
- **Fußnoten:** `metadaten.kuerzel` ist ein kurzes, eindeutiges Kürzel. Welche Kürzel es gibt, legen die Fachbereiche fest; die Kürzel der Testdaten sind nur Beispiele.

---

## 5. Daten lesen

> Für aktuelle Daten immer `view_<name>_aktuell` verwenden, auch für alle verbundenen Tabellen. Die Ergebnisse in diesem Kapitel stammen aus den **Testdaten** und dienen nur der Veranschaulichung.

### 5.1 Eine Zeitreihe mit Namen statt IDs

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

| land | indikator | jahr | wert | einheit |
|---|---|---|---|---|
| Deutschland | Bevölkerung | 2000 | 65.31 | Mio. Personen |
| Deutschland | Bevölkerung | 2001 | 66.11 | Mio. Personen |
| … | | | | |

Für englische Namen verbinden Sie über `l.laendernamen_en_id` bzw. verwenden `i.name_en` und `e.symbol_en`.

### 5.2 Werte mit Untergliederung

```sql
-- welche Indikatoren eine Untergliederung haben
SELECT i.indikatoren_id, i.name_de, u.name AS untergliederung
FROM view_indikatoren_aktuell i
JOIN view_ugl_aktuell u ON u.ugl_id = i.untergliederungen_id;

-- Werte eines Landes je Untergliederungswert (z. B. je Partnerland), größte zuerst
SELECT w.name AS partnerland, d.wert
FROM view_daten_aktuell d
JOIN view_laender_aktuell l     ON l.laender_id = d.laender_id
JOIN view_indikatoren_aktuell i ON i.indikatoren_id = d.indikatoren_id
JOIN view_ugl_werte_aktuell w   ON w.ugl_werte_id = d.ugl_werte_id
WHERE l.iso3 = 'DEU' AND i.name_de = 'Warenexporte' AND d.datum = '2023-12-31'
ORDER BY d.wert DESC;
```

> Fassen Sie Werte eines untergliederten Indikators nur dann über die Untergliederung zusammen (`SUM`, `AVG`), wenn das fachlich Sinn ergibt. Bei Mengen wie Exporten ist das der Fall, bei Quoten nicht.

### 5.3 Stand zu einem Stichtag

Wie sah eine Tabelle zu einem Zeitpunkt aus? Ersetzen Sie die View durch diese Konstruktion. Die Zeit ist in **UTC** anzugeben.

```sql
SELECT t.*
FROM tab_daten t
JOIN (
    SELECT daten_id, MAX(gueltig_seit) AS max_gueltig_seit
    FROM tab_daten
    WHERE gueltig_seit <= '2026-10-26 15:00:00'
    GROUP BY daten_id
) latest
  ON t.daten_id = latest.daten_id AND t.gueltig_seit = latest.max_gueltig_seit
WHERE t.ist_aktiv;
```

Für verbundene Tabellen, z. B. Ländernamen zum Stichtag, wenden Sie dieselbe Konstruktion auf jede Tabelle an.

### 5.4 Historie: wer hat wann was geändert

```sql
-- alle Versionen eines Wertes
SELECT h.gueltig_seit, h.ist_aktiv, n.name AS konto, h.wert
FROM view_daten_historie h
LEFT JOIN tab_nutzer n ON n.nutzer_id = h.ersteller_nutzer_id
WHERE h.daten_id = 4711
ORDER BY h.gueltig_seit;

-- vorher/nachher für alle geänderten Werte
SELECT daten_id, gueltig_seit, ist_aktiv,
       LAG(wert) OVER (PARTITION BY daten_id ORDER BY gueltig_seit) AS wert_vorher,
       wert AS wert_nachher
FROM tab_daten
WHERE daten_id IN (SELECT daten_id FROM tab_daten GROUP BY daten_id HAVING COUNT(*) > 1);

-- Änderungen seit einem Zeitpunkt, je Konto
SELECT n.name AS konto, COUNT(*) AS versionen
FROM tab_daten t
JOIN tab_nutzer n ON n.nutzer_id = t.ersteller_nutzer_id
WHERE t.gueltig_seit >= '2026-10-26 00:00:00'
GROUP BY n.name;

-- gelöschte Einträge (neueste Version ist eine Löschmarke)
SELECT t.*
FROM tab_laendergruppen t
JOIN (SELECT laendergruppen_id, MAX(gueltig_seit) AS g FROM tab_laendergruppen GROUP BY laendergruppen_id) latest
  ON t.laendergruppen_id = latest.laendergruppen_id AND t.gueltig_seit = latest.g
WHERE NOT t.ist_aktiv;
```

### 5.5 Quellen, Lizenzen, Fußnoten und Ländergruppen

```sql
-- Herkunft und Kennzeichnung eines Wertes
SELECT 'Quelle' AS art, q.name_de AS eintrag
FROM view_quellen_zo_aktuell z JOIN view_quellen_aktuell q ON q.quellen_id = z.quellen_id WHERE z.daten_id = 4711
UNION ALL
SELECT 'Downloadquelle', q.name_de
FROM view_downloadquellen_zo_aktuell z JOIN view_quellen_aktuell q ON q.quellen_id = z.quellen_id WHERE z.daten_id = 4711
UNION ALL
SELECT 'Lizenz', li.name
FROM view_lizenzen_zo_aktuell z JOIN view_lizenzen_aktuell li ON li.lizenzen_id = z.lizenzen_id WHERE z.daten_id = 4711
UNION ALL
SELECT 'Fußnote', CONCAT(m.kuerzel, ' – ', m.bezeichnung)
FROM view_metadaten_zo_aktuell z JOIN view_metadaten_aktuell m ON m.metadaten_id = z.metadaten_id WHERE z.daten_id = 4711;

-- Mitglieder einer Ländergruppe
SELECT l.iso3, ln.name
FROM view_laendergruppen_zo_aktuell z
JOIN view_laendergruppen_aktuell g ON g.laendergruppen_id = z.laendergruppen_id
JOIN view_laender_aktuell l        ON l.laender_id = z.laender_id
JOIN view_laendernamen_aktuell ln  ON ln.laendernamen_id = l.laendernamen_de_id
WHERE g.name_de = 'Gruppe der Sieben (G7)';
```

### 5.6 Auswertungen

```sql
-- neuestes Jahr und Zahl der meldenden Länder je Indikator
SELECT i.name_de, MAX(YEAR(d.datum)) AS neuestes_jahr, COUNT(DISTINCT d.laender_id) AS laender
FROM view_daten_aktuell d
JOIN view_indikatoren_aktuell i ON i.indikatoren_id = d.indikatoren_id
GROUP BY i.name_de;

-- neuester Wert je Land für einen Indikator (ohne Untergliederung)
SELECT laender_id, datum, wert
FROM (
    SELECT d.*, ROW_NUMBER() OVER (PARTITION BY d.laender_id ORDER BY d.datum DESC) AS rn
    FROM view_daten_aktuell d
    JOIN view_indikatoren_aktuell i ON i.indikatoren_id = d.indikatoren_id
    WHERE i.name_de = 'Bevölkerung' AND d.ugl_werte_id IS NULL
) x
WHERE rn = 1;

-- Werte als Tabelle Land × Jahr
SELECT ln.name AS land,
       MAX(CASE WHEN YEAR(d.datum) = 2022 THEN d.wert END) AS j2022,
       MAX(CASE WHEN YEAR(d.datum) = 2023 THEN d.wert END) AS j2023,
       MAX(CASE WHEN YEAR(d.datum) = 2024 THEN d.wert END) AS j2024
FROM view_daten_aktuell d
JOIN view_indikatoren_aktuell i   ON i.indikatoren_id = d.indikatoren_id
JOIN view_laender_aktuell l       ON l.laender_id = d.laender_id
JOIN view_laendernamen_aktuell ln ON ln.laendernamen_id = l.laendernamen_de_id
WHERE i.name_de = 'Bevölkerung' AND d.ugl_werte_id IS NULL
GROUP BY ln.name
ORDER BY ln.name;
```

### 5.7 Aus Programmen lesen

Python mit pandas:

```python
import pandas as pd

def abfrage(connection, sql, parameter=None) -> pd.DataFrame:
    cursor = connection.cursor()
    try:
        cursor.execute(sql, parameter)
        return pd.DataFrame(cursor.fetchall(), columns=[c[0] for c in cursor.description])
    finally:
        cursor.close()

werte = abfrage(connection, """
    SELECT d.laender_id, YEAR(d.datum) AS jahr, d.wert
    FROM view_daten_aktuell d
    JOIN view_indikatoren_aktuell i ON i.indikatoren_id = d.indikatoren_id
    WHERE i.name_de = %s AND d.ugl_werte_id IS NULL
""", ["Bevölkerung"])
```

R:

```r
werte <- dbGetQuery(con, "
  SELECT d.laender_id, YEAR(d.datum) AS jahr, d.wert
  FROM view_daten_aktuell d
  JOIN view_indikatoren_aktuell i ON i.indikatoren_id = d.indikatoren_id
  WHERE i.name_de = ? AND d.ugl_werte_id IS NULL", params = list("Bevölkerung"))
```

Verwenden Sie immer **Platzhalter** (`%s` bzw. `?`) statt zusammengesetzter SQL-Texte.

### 5.8 Leistung

- `view_<name>_aktuell` wertet die ganze Tabelle aus. Für Auswertungen über viele Einträge ist das richtig.
- Für das Nachschlagen **einzelner** Einträge in großen Tabellen wie `tab_daten` ist die direkte Abfrage deutlich schneller:

```sql
SELECT * FROM tab_daten
WHERE daten_id = 4711
ORDER BY gueltig_seit DESC
LIMIT 1;          -- aktuelle Version; ist_aktiv = 0 bedeutet gelöscht
```

- Viele Zuordnungen liest man am besten mit **einer** Abfrage je `*_zo`-Tabelle (`WHERE daten_id IN (…)`) statt einzeln je Wert.

---

## 6. Daten schreiben

> Nur mit einem **Schreibkonto**, und **ausschließlich über die Prozeduren**.

### 6.1 Einfügen

Die Parameter der Prozedur `insert_into_<name>` sind:

1. alle Fachspalten in der Reihenfolge der [Tabellenreferenz](#11-tabellenreferenz),
2. alle Verweise (`…_in`),
3. zuletzt ein **OUT-Parameter**, der die neue ID liefert.

```sql
SET @neue_id = 0;
CALL insert_into_kontinente('Atlantis', 'Atlantis', @neue_id);   -- name_de, name_en, OUT
SELECT @neue_id;
```

Ein Wert für einen Indikator ohne Untergliederung, mit IDs über Namen ermittelt:

```sql
SET @land = (SELECT laender_id FROM view_laender_aktuell WHERE iso3 = 'DEU');
SET @ind  = (SELECT indikatoren_id FROM view_indikatoren_aktuell WHERE name_de = 'Bevölkerung');
SET @id = 0;
CALL insert_into_daten('2025-12-31', 84.6, 0, @land, @ind, NULL, @id);
--                     datum         wert  ber. land   ind.  ugl_werte  OUT
SELECT @id;
```

In Python liefert `callproc` die Argumente mit befülltem OUT-Parameter zurück:

```python
cursor = connection.cursor()
neue_id = cursor.callproc("insert_into_daten", ["2025-12-31", 84.6, 0, land_id, indikator_id, None, 0])[-1]
cursor.close()
```

### 6.2 Ändern

```sql
-- eine Spalte (für Verweise der Name ohne _id)
CALL update_value_daten_wert(4711, 84.7);
CALL update_value_daten_laender(4711, 12);

-- mehrere Spalten in einer neuen Version: ALLE Werte angeben, auch unveränderte
CALL update_daten(4711, '2025-12-31', 84.7, 0, 12, 1, NULL);
--               id    datum         wert  ber. land ind. ugl_werte
```

> `update_<name>` übernimmt **genau** die übergebenen Werte. Ein vergessener oder `NULL`-Parameter wird als leer gespeichert. Lesen Sie vorher die aktuelle Version und übergeben Sie alle Felder. Mehrere `update_value_*`-Aufrufe hintereinander erzeugen mehrere Versionen.

### 6.3 Löschen

```sql
CALL delete_from_daten(4711);
```

Vorher selbst erledigen, weil die Datenbank es nicht tut (siehe [3.5](#35-verweise-auf-andere-tabellen)).

**Erstens: prüfen, ob der Eintrag noch verwendet wird.**

```sql
SELECT COUNT(*) FROM view_daten_aktuell WHERE indikatoren_id = 17;         -- vor dem Löschen eines Indikators
SELECT COUNT(*) FROM view_quellen_zo_aktuell WHERE quellen_id = 3;         -- vor dem Löschen einer Quelle
SELECT COUNT(*) FROM view_downloadquellen_zo_aktuell WHERE quellen_id = 3;
```

**Zweitens: Zuordnungen mitlöschen.** Vor dem Löschen eines Wertes z. B. dessen Zeilen in `quellen_zo`, `downloadquellen_zo`, `lizenzen_zo` und `metadaten_zo`, jeweils mit `delete_from_<zo>(<zo_id>)`.

### 6.4 Zuordnungen

Jede Zuordnung ist ein eigener Eintrag mit eigener ID in der `*_zo`-Tabelle:

```sql
SET @id = 0;
CALL insert_into_quellen_zo(4711, 3, @id);        -- daten, quellen, OUT
CALL insert_into_lizenzen_zo(4711, 2, @id);       -- daten, lizenzen, OUT
CALL insert_into_metadaten_zo(4711, 5, @id);      -- daten, metadaten, OUT
CALL insert_into_laendergruppen_zo(12, 2, @id);   -- laender, laendergruppen, OUT

-- eine Zuordnung entfernen
SELECT quellen_zo_id FROM view_quellen_zo_aktuell WHERE daten_id = 4711 AND quellen_id = 3;
CALL delete_from_quellen_zo(<quellen_zo_id>);
```

### 6.5 Rückgängig machen

- **Ältere Version zurückholen:** die gewünschte Version aus `tab_<name>` lesen und mit `update_<name>` als neueste Version speichern.
- **Gelöschten Eintrag zurückholen:** Eine gelöschte ID lässt sich nicht wiederbeleben. Legen Sie den letzten Inhalt mit `insert_into_<name>` als **neuen Eintrag** an und legen Sie seine Zuordnungen neu an. Die Historie der alten ID bleibt erhalten.

### 6.6 Transaktionen

Jede Prozedur ist für sich vollständig oder gar nicht ausgeführt und schreibt sofort fest (`COMMIT`). **Mehrere Aufrufe bilden keine gemeinsame Transaktion.** Ein äußeres `START TRANSACTION` hilft nicht.

Wenn beim Anlegen eines Wertes mit Quelle und Lizenz der dritte Aufruf scheitert, bleiben Wert und Quelle gespeichert. Prüfen Sie deshalb das Ergebnis jedes Aufrufs, und löschen Sie bei Bedarf das bereits Angelegte wieder.

### 6.7 Viele Werte laden

Es gibt keine Massenlade-Prozedur. Größere Mengen laden Sie mit vielen Prozeduraufrufen über **eine** Verbindung:

- je Wert `insert_into_daten` (bzw. `update_value_daten_wert` für bestehende Werte),
- danach die Zuordnungen für Quelle, Lizenz und gegebenenfalls Fußnote.

Prüfen Sie vorher, ob es einen Wert schon gibt:

```sql
SELECT daten_id, wert FROM view_daten_aktuell
WHERE indikatoren_id = %s AND laender_id = %s AND datum = %s AND ugl_werte_id <=> %s;
```

`<=>` vergleicht auch leere Werte richtig.

> Führen Sie **keine** parallelen Ladevorgänge in dieselbe Tabelle aus (siehe [10](#10-fallstricke-und-grenzen)).

---

## 7. Fehlermeldungen

Prozeduren und Trigger melden Fehler mit SQLSTATE `45000` und einem deutschen Text; andere Fehler kommen mit MySQL-Fehlernummer.

| Meldung / Fehler | Ursache | Abhilfe |
|---|---|---|
| `Einfuegen (INSERT) ist nur von der entsprechenden PROCEDURE aus erlaubt!` | direktes `INSERT` | `insert_into_<name>` verwenden |
| `Aktualisieren (UPDATE) von Eintraegen ist nicht erlaubt!` | direktes `UPDATE` | `update_<name>` bzw. `update_value_<name>_<spalte>` |
| `Loeschen (DELETE) von Eintraegen ist nicht erlaubt!` | direktes `DELETE` | `delete_from_<name>` |
| `Einfuegen (INSERT) von Duplikaten ( spalten … ) in <name> ist nicht erlaubt!` | Eindeutigkeit verletzt (auch beim Ändern) | bestehenden Eintrag ändern statt neu anlegen; Groß-/Kleinschreibung und Akzente beachten |
| `Eintrag existiert nicht (mehr) in <name>!` | Ändern oder Löschen einer unbekannten oder gelöschten ID | ID prüfen; gelöschte Einträge siehe [6.5](#65-rückgängig-machen) |
| 1452 *Cannot add or update a child row* | Verweis auf eine nie vergebene ID | Verweis prüfen |
| 1048 *Column … cannot be null* | Pflichtangabe fehlt | Wert angeben |
| 1406 *Data too long* | Text zu lang | kürzen; Längen in der Tabellenreferenz |
| 1370 *execute command denied* | Lesekonto ruft Prozedur auf | Schreibkonto verwenden |
| 1142 *command denied* | fehlendes Recht, z. B. direktes `INSERT` | Prozeduren verwenden bzw. Rechte beim Betrieb anfragen |
| 1045 / 3118 | falsches Passwort / Konto gesperrt | Betrieb ansprechen |

In Python:

```python
from mysql.connector import Error

try:
    cursor.callproc("insert_into_daten", argumente)
except Error as e:
    if e.sqlstate == "45000":
        print("Abgelehnt:", e.msg)
    else:
        print(f"MySQL-Fehler {e.errno}: {e.msg}")
```

---

## 8. Rezepte für typische Aufgaben

Die verwendeten IDs (`4711` …) sind Platzhalter. Ermitteln Sie die tatsächlichen IDs immer per Name oder Code aus den `_aktuell`-Views. Die Namen in den Beispielen stammen aus den Testdaten.

### 8.1 Neuen Indikator anlegen

```sql
SET @thema   = (SELECT themen_id FROM view_themen_aktuell WHERE name_de = 'Bevölkerung und Migration');
SET @einheit = (SELECT einheiten_id FROM view_einheiten_aktuell WHERE symbol_de = '%');
SET @id = 0;
CALL insert_into_indikatoren(
    1,                                      -- faktor
    1,                                      -- dezimalstellen
    'Urbanisierungsgrad',                   -- name_de
    'Urbanisation rate',                    -- name_en
    'Anteil der städtischen Bevölkerung.',  -- beschreibung_de
    'Share of urban population.',           -- beschreibung_en
    'SP.URB.TOTL.IN.ZS',                    -- quellen_indikatoren_id (Kennung bei der Quelle)
    @thema,                                 -- themen
    @einheit,                               -- einheiten
    NULL,                                   -- untergliederungen (keine)
    @id);
```

### 8.2 Indikator mit Untergliederung anlegen

```sql
SET @ugl = 0;
CALL insert_into_ugl('Partnerland', @ugl);                          -- einmalig je Untergliederung
SET @w = 0;
CALL insert_into_ugl_werte('Frankreich', @ugl,
     (SELECT laender_id FROM view_laender_aktuell WHERE iso3 = 'FRA'), @w);   -- name, untergliederungen, laender, OUT
CALL insert_into_indikatoren(1, 1, 'Warenexporte', 'Exports of goods', '…', '…', 'TX.VAL',
     @thema, @einheit, @ugl, @id);                                  -- mit Untergliederung
CALL insert_into_daten('2025-12-31', 120000.5, 0,
     (SELECT laender_id FROM view_laender_aktuell WHERE iso3 = 'DEU'), @id, @w, @neue_id);
```

### 8.3 Einen Wert korrigieren und kennzeichnen

```sql
CALL update_value_daten_wert(4711, 84.52);
SET @r = (SELECT metadaten_id FROM view_metadaten_aktuell WHERE kuerzel = 'r');   -- Kürzel aus den Testdaten
SET @id = 0;
CALL insert_into_metadaten_zo(4711, @r, @id);
```

### 8.4 Land umbenennen

Der Name hängt am Eintrag in `tab_laendernamen`:

```sql
SET @name_id = (SELECT laendernamen_de_id FROM view_laender_aktuell WHERE iso3 = 'CZE');
CALL update_value_laendernamen_name(@name_id, 'Tschechien');
```

### 8.5 Was hat sich seit der letzten Veröffentlichung geändert?

```sql
-- neue, geänderte und gelöschte Werte seit einem Zeitpunkt (UTC)
SELECT t.daten_id,
       CASE WHEN NOT t.ist_aktiv THEN 'gelöscht'
            WHEN EXISTS (SELECT 1 FROM tab_daten a WHERE a.daten_id = t.daten_id AND a.gueltig_seit < '2026-10-01')
                 THEN 'geändert' ELSE 'neu' END AS art,
       t.wert, t.gueltig_seit
FROM tab_daten t
JOIN (SELECT daten_id, MAX(gueltig_seit) AS g FROM tab_daten GROUP BY daten_id) latest
  ON latest.daten_id = t.daten_id AND latest.g = t.gueltig_seit
WHERE t.gueltig_seit >= '2026-10-01';
```

### 8.6 Konsistenz prüfen

```sql
-- Untergliederung passt nicht zum Indikator oder fehlt
SELECT d.daten_id, i.name_de, d.ugl_werte_id
FROM view_daten_aktuell d
JOIN view_indikatoren_aktuell i ON i.indikatoren_id = d.indikatoren_id
LEFT JOIN view_ugl_werte_aktuell w ON w.ugl_werte_id = d.ugl_werte_id
WHERE (i.untergliederungen_id IS NULL AND d.ugl_werte_id IS NOT NULL)
   OR (i.untergliederungen_id IS NOT NULL AND d.ugl_werte_id IS NULL)
   OR (w.untergliederungen_id <> i.untergliederungen_id);

-- Werte ohne Quelle
SELECT d.daten_id FROM view_daten_aktuell d
LEFT JOIN view_quellen_zo_aktuell z ON z.daten_id = d.daten_id
WHERE z.quellen_zo_id IS NULL;

-- Zuordnungen zu gelöschten Werten
SELECT z.* FROM view_quellen_zo_aktuell z
LEFT JOIN view_daten_aktuell d ON d.daten_id = z.daten_id
WHERE d.daten_id IS NULL;
```

---

## 9. Selbstauskunft: die Datenbank selbst befragen

Der Aufbau kann sich in Zukunft ändern. Mit diesen Abfragen sehen Sie den tatsächlichen Stand und können dieses Handbuch damit abgleichen. Sie funktionieren mit jedem Konto, soweit nicht anders vermerkt.

```sql
-- alle Tabellen und Views
SELECT TABLE_NAME, TABLE_TYPE
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'intstat2'
ORDER BY TABLE_TYPE, TABLE_NAME;

-- Spalten einer Tabelle mit Typ, Pflicht und Standardwert
SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'intstat2' AND TABLE_NAME = 'tab_daten'
ORDER BY ORDINAL_POSITION;

-- Verweise einer Tabelle
SELECT COLUMN_NAME, REFERENCED_TABLE_NAME
FROM information_schema.KEY_COLUMN_USAGE
WHERE TABLE_SCHEMA = 'intstat2' AND TABLE_NAME = 'tab_daten' AND REFERENCED_TABLE_NAME IS NOT NULL;

-- Prozeduren und ihre Parameter in der richtigen Reihenfolge (nur für Schreibkonten sichtbar)
SELECT ROUTINE_NAME
FROM information_schema.ROUTINES
WHERE ROUTINE_SCHEMA = 'intstat2' AND ROUTINE_TYPE = 'PROCEDURE'
ORDER BY ROUTINE_NAME;

SELECT ORDINAL_POSITION, PARAMETER_MODE, PARAMETER_NAME, DTD_IDENTIFIER
FROM information_schema.PARAMETERS
WHERE SPECIFIC_SCHEMA = 'intstat2' AND SPECIFIC_NAME = 'insert_into_daten'
ORDER BY ORDINAL_POSITION;

-- eigene Rechte und Anmeldung
SHOW GRANTS;
SELECT USER(), CURRENT_USER();
```

Beispielergebnis der Parameterabfrage für `insert_into_daten`:

| ORDINAL_POSITION | PARAMETER_MODE | PARAMETER_NAME | DTD_IDENTIFIER |
|---|---|---|---|
| 1 | IN | datum_in | date |
| 2 | IN | wert_in | double |
| 3 | IN | berechnet_in | tinyint(1) |
| 4 | IN | laender_in | int |
| 5 | IN | indikatoren_in | int |
| 6 | IN | ugl_werte_in | int |
| 7 | OUT | new_daten_id_out | int |

> **Was Sie so nicht sehen:**
>
> - **Eindeutigkeitsregeln:** Sie werden in Triggern geprüft, nicht über Indizes, und Trigger sind für normale Konten nicht einsehbar. Sie stehen nur in der [Tabellenreferenz](#11-tabellenreferenz).
> - **Beschreibungen der Spalten:** Sie stehen ebenfalls nur dort.
> - **`BOOLEAN`:** Spalten dieses Typs erscheinen in `information_schema` als `tinyint(1)`.

---

## 10. Fallstricke und Grenzen

| Thema | Was passiert | Empfehlung |
|---|---|---|
| **Gleichzeitiges Schreiben** | Neue IDs entstehen als „größte ID + 1“; die Eindeutigkeit prüft nur ein Trigger. Zwei gleichzeitige Schreibvorgänge in dieselbe Tabelle können dieselbe ID oder Duplikate erzeugen. | Ladevorgänge je Tabelle nacheinander ausführen; mit anderen Schreibenden abstimmen |
| **Gelöschte Verweisziele** | Verweise auf gelöschte Einträge werden nicht abgelehnt | immer über `_aktuell`-Views verbinden |
| **Löschen ohne Mitlöschen** | Zuordnungen bleiben stehen, Verwendung wird nicht geprüft | siehe [6.3](#63-löschen) |
| **Keine Transaktion über mehrere Aufrufe** | jede Prozedur schreibt sofort fest | siehe [6.6](#66-transaktionen) |
| **`update_<name>` setzt alle Felder** | fehlende Werte werden leer | vorher aktuelle Version lesen |
| **Groß-/Kleinschreibung, Akzente** | „Ägypten“ = „agypten“ | bei Suche und Eindeutigkeit beachten |
| **Zeitzone** | Zeitstempel in UTC | bei Stichtagen UTC verwenden |
| **Jahreswerte** | 31.12. ist Konvention, keine Regel der Datenbank | beim Schreiben einhalten |
| **Wachsende Tabellen** | jede Änderung erzeugt eine Zeile | Hinweise zur Leistung in [5.8](#58-leistung) |
| **Keine Aufbauänderungen** | neue Tabellen oder Spalten legt nur der Betrieb an | Wünsche an den Betrieb |
| **Testdaten** | der derzeitige Inhalt ist erfunden | keine Ergebnisse weitergeben oder veröffentlichen |

---

## 11. Tabellenreferenz

Für jede Tabelle sind ihre Fachspalten, Verweise, Eindeutigkeitsregeln, Zuordnungen und Prozeduren aufgeführt. Zu jeder Tabelle kommen die Spalten `gueltig_seit`, `ist_aktiv` und `ersteller_nutzer_id` (siehe [3.2](#32-nichts-wird-überschrieben-versionen)) und die Views `view_<name>_aktuell`, `view_<name>_historie` und `view_<name>_neue_id` hinzu. Die Parameter jeder Prozedur stehen in der angegebenen Reihenfolge.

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

## 12. Glossar

| Begriff | Erklärung |
|---|---|
| **aktuell** | neueste Version eines Eintrags, sofern nicht gelöscht |
| **Eintrag** | alle Versionen mit derselben ID |
| **Historie** | alle Versionen eines Eintrags bzw. einer Tabelle |
| **Löschmarke** | Version mit `ist_aktiv = 0`; der Eintrag gilt als gelöscht |
| **OUT-Parameter** | Parameter, über den eine Prozedur ein Ergebnis zurückgibt (die neue ID) |
| **Stichtag** | Zeitpunkt, für den ein früherer Stand abgefragt wird |
| **ugl** | Untergliederung, z. B. Partnerland |
| **ugl_werte** | die einzelnen Werte einer Untergliederung, z. B. die Partnerländer |
| **UTC** | koordinierte Weltzeit; in Deutschland im Winter 1, im Sommer 2 Stunden früher als die Ortszeit |
| **Version** | eine Zeile in `tab_<name>`; jede Änderung erzeugt eine neue |
| **zo** | Zuordnung: m:n-Beziehung über eine eigene Tabelle `*_zo` |

