# Intstat2 – Dokumentation der Benutzeroberfläche

**Datenbank für internationale Statistik – Handbuch für Anwenderinnen, Anwender und Betrieb**

Stand: Oktober 2026

---

## Inhalt

1. [Einleitung](#1-einleitung)
2. [Grundlagen der Bedienung](#2-grundlagen-der-bedienung)
3. [Start](#3-start)
4. [Auswerten](#4-auswerten)
5. [Erfassen](#5-erfassen)
6. [Prüfen](#6-prüfen)
7. [Änderungen](#7-änderungen)
8. [Export](#8-export)
9. [Administration](#9-administration)
10. [Typische Arbeitsabläufe](#10-typische-arbeitsabläufe)
11. [Betrieb und Technik](#11-betrieb-und-technik)
12. [Fehlerbehebung und häufige Fragen](#12-fehlerbehebung-und-häufige-fragen)
13. [Glossar](#13-glossar)

---

## 1. Einleitung

### 1.1 Wozu dient die Oberfläche?

Intstat2 speichert statistische Werte zu Ländern: Bevölkerung, Bruttoinlandsprodukt, Lebenserwartung, Außenhandel und viele mehr. Die Oberfläche macht diese Daten ohne Datenbankkenntnisse zugänglich. Sie ist nach **Aufgaben** gegliedert, nicht nach Datenbanktabellen:

| Menü | Wofür |
|---|---|
| **Start** | Überblick: Kennzahlen, eigene letzte Änderungen, offene Prüfhinweise, fällige Aktualisierungen |
| **Auswerten** | Daten ansehen, vergleichen, darstellen: Land im Überblick, Indikatoren, Daten-Explorer, Zeitraffer, Datennavigator |
| **Erfassen** | Werte eintragen, Dateien importieren, viele Werte auf einmal bearbeiten |
| **Prüfen** | Auffällige Werte finden, Lücken sehen, Aktualität überwachen |
| **Änderungen** | Wer hat wann was geändert? Wie unterscheiden sich zwei Stände? |
| **Export** | Veröffentlichungstabellen als Excel-Datei |
| **Administration** | Alle Tabellen direkt bearbeiten, Benutzer verwalten |

### 1.2 Für wen ist dieses Handbuch?

- **Fachanwenderinnen und -anwender**, die Daten auswerten, erfassen und prüfen (Kapitel 2 bis 10),
- **Administratorinnen und Administratoren**, die Stammdaten und Benutzer pflegen (Kapitel 9),
- **Betrieb und Entwicklung**, die die Oberfläche installieren und betreiben (Kapitel 11).

### 1.3 Wichtige Begriffe in Kürze

- **Wert:** eine Zahl für ein Land, einen Indikator und ein Datum, z. B. „Bevölkerung von Deutschland 2023: 84,48 Mio. Personen“. Jahreswerte stehen auf dem 31. Dezember und werden als Jahr angezeigt.
- **Indikator:** was gemessen wird, mit Einheit, Thema und Anzahl der Nachkommastellen.
- **Untergliederung:** Manche Indikatoren haben je Land und Jahr mehrere Werte, z. B. *Warenexporte* je **Partnerland**. Die Untergliederung heißt dann „Partnerland“, ihre Werte sind die einzelnen Partnerländer (siehe [2.8](#28-untergliederungen)).
- **Reihe:** ein Indikator für ein Land, bei untergliederten Indikatoren zusätzlich für einen Untergliederungswert, z. B. „Warenexporte Deutschlands nach Frankreich“.
- **Quelle, Lizenz, Fußnote:** Angaben, die an jedem Wert hängen. Fußnoten sind Kürzel wie „v – Vorläufiger Wert“.
- **Version:** Nichts wird überschrieben. Jede Änderung legt eine neue Version an, Löschen setzt nur eine Löschmarke. Ältere Stände bleiben abrufbar und wiederherstellbar.

---

## 2. Grundlagen der Bedienung

### 2.1 Anmelden

![Anmeldung](ui_bilder/01_anmeldung.png)

Nach dem Öffnen der Oberfläche im Browser erscheint das Anmeldefenster. Melden Sie sich mit Ihrem **Datenbank-Benutzernamen** und Ihrem **Passwort** an. Die **Eingabetaste** löst die Anmeldung aus, im Feld „Benutzername“ wie im Feld „Passwort“.

Mögliche Meldungen:

| Meldung | Bedeutung |
|---|---|
| „Benutzername oder Passwort ist falsch.“ | Tippfehler oder unbekanntes Konto |
| „Dieses Konto ist gesperrt.“ | Eine Administratorin oder ein Administrator hat das Konto gesperrt (siehe [9.2](#92-benutzer)) |
| „Anmeldung fehlgeschlagen: …“ | Technische Ursache, z. B. Datenbank nicht erreichbar (siehe [Kapitel 12](#12-fehlerbehebung-und-häufige-fragen)) |

Jede Sitzung arbeitet mit Ihrem eigenen Datenbankkonto. Deshalb steht bei jeder Änderung, wer sie gemacht hat. Über **Abmelden** rechts oben beenden Sie die Sitzung.

### 2.2 Rollen und Rechte

Ihre Rolle steht neben Ihrem Namen in der Kopfzeile, z. B. „write-1 (schreiben)“.

| Rolle | Anzeige | Darf |
|---|---|---|
| Lesen | nur lesen | alles ansehen, auswerten, prüfen, exportieren. Das Menü **Erfassen** ist ausgeblendet; die Tabellen-Seite zeigt keine Schaltflächen zum Ändern. |
| Schreiben | schreiben | zusätzlich Werte erfassen, importieren, bearbeiten, löschen und wiederherstellen |
| Vollzugriff | Vollzugriff | alle Rechte auf die Datenbank intstat2 |
| Benutzerverwaltung | Benutzerverwaltung | Konten mit dem Recht CREATE USER (z. B. root): zusätzlich die Seite **Administration › Benutzer** |

Die Oberfläche richtet sich nach den Rechten der Datenbank. Was die Datenbank nicht erlaubt, bietet sie gar nicht erst an.

### 2.3 Aufbau der Seite

![Startseite mit Kopfzeile](ui_bilder/02_start.png)

**Kopfzeile** (von links nach rechts):

- **Intstat2** und die Menüs. Die aktive Seite ist blau mit roter Unterstreichung.
- **Suchen …**: Suche über Länder, Indikatoren, Ländergruppen und Quellen. Eine Auswahl öffnet direkt die passende Seite:
  - Land → *Land im Überblick*
  - Indikator → *Indikatoren*
  - Ländergruppe → *Daten-Explorer* mit allen Mitgliedsländern
  - Quelle → *Administration › Tabellen* mit dieser Quelle
- **DE / EN**: Sprache der Oberfläche. Auch Länder- und Indikatornamen erscheinen dann in der gewählten Sprache.
- **Ihr Name, Ihre Rolle** und **Abmelden**.

**Seiteninhalt:** Die meisten Seiten haben links eine **Seitenleiste** mit den Einstellungen (Indikator, Länder, Jahre …). Rechts stehen Ergebnisse, Diagramme und Tabellen. Mit dem Pfeil „‹“ oben in der Seitenleiste lässt sie sich einklappen.

### 2.4 Tabellen bedienen

Fast alle Tabellen der Oberfläche funktionieren gleich:

- **Sortieren:** Klick auf eine Spaltenüberschrift; ein zweiter Klick kehrt die Reihenfolge um.
- **Filtern:** In den Feldern unter den Überschriften Text eintippen. Bei Zahlen gibt es ein Feld für „von“ und eines für „bis“.
- **Auswählen:** Klick auf eine Zeile. Wo mehrere Zeilen auswählbar sind (Massenbearbeitung), funktionieren Strg-Klick und Umschalt-Klick.
- **Bearbeiten** (nur bei *Werte erfassen*): Doppelklick auf eine Zelle, Wert eintippen, Eingabetaste.
- Unter der Tabelle steht, welche Zeilen gerade sichtbar sind, z. B. „Viewing rows 1 through 9 of 952“.

### 2.5 Was sich die Oberfläche merkt

Die Oberfläche merkt sich **je Benutzer in diesem Browser**:

- die Sprache,
- die Einstellungen im Daten-Explorer,
- die gespeicherten Ansichten des Daten-Explorers.

Nach jeder Anmeldung öffnet sich die **Startseite**; der Daten-Explorer zeigt dort, wo Sie aufgehört haben, wieder Ihre letzte Auswahl. Ein Link auf eine Explorer-Ansicht („Link kopieren“) öffnet nach der Anmeldung direkt diese Ansicht. Diese Angaben liegen nur im Browser, nicht in der Datenbank. Auf einem anderen Rechner oder nach dem Löschen der Browserdaten sind sie nicht vorhanden.

### 2.6 Zahlen- und Datumsformate

- **Deutsch:** 1.234.567,8 – **Englisch:** 1,234,567.8
- Werte erscheinen mit der Anzahl Nachkommastellen ihres Indikators und mit Einheit, z. B. „84,48 Mio. Personen“.
- Jahreswerte (31.12.) werden als Jahr gezeigt, andere Daten vollständig.
- Beim Eintippen akzeptiert *Werte erfassen* Zahlen im Format der eingestellten Sprache. Der Import erkennt Dezimalkomma oder Dezimalpunkt selbst.

### 2.7 Meldungen in Klartext

Fehlermeldungen der Datenbank werden übersetzt. Statt `Einfuegen (INSERT) von Duplikaten (…)` steht zum Beispiel:

> In „Daten“ gibt es bereits einen Eintrag für Deutschland · Bevölkerung · 2023 (gleiche Angaben: Land, Indikator, Datum, Untergliederungswert).

Weitere Beispiele:

- „Der Eintrag existiert nicht mehr. Vielleicht wurde er gerade von jemand anderem gelöscht.“
- „Dafür fehlt Ihnen die Berechtigung.“
- „Bitte „Name (de)“ angeben.“

Meldungen erscheinen unten rechts: blau umrandet für Hinweise, rot für Warnungen und Fehler.

### 2.8 Untergliederungen

Die meisten Indikatoren haben **einen Wert je Land und Jahr**. Ein Indikator mit **Untergliederung** hat **einen Wert je Land, Jahr und Untergliederungswert**.

Beispiel *Warenexporte*, untergliedert nach *Partnerland*:

| Land | Jahr | Partnerland | Wert |
|---|---|---|---|
| Deutschland | 2023 | Frankreich | 115.285,9 Mio. US-$ |
| Deutschland | 2023 | China | 183.086,1 Mio. US-$ |
| Frankreich | 2023 | Deutschland | 174.510,0 Mio. US-$ |

In der Oberfläche gilt überall dieselbe Regel: **Sobald Sie einen Indikator mit Untergliederung wählen, erscheint darunter ein zusätzliches Auswahlfeld „Untergliederung: Partnerland“** mit allen Werten der Untergliederung. Bei Indikatoren ohne Untergliederung bleibt das Feld unsichtbar.

Wo es sinnvoll ist, gibt es zusätzlich besondere Möglichkeiten:

- **Abdeckung:** „alle Werte zusammen“
- **Export, Massenbearbeitung:** mehrere Partner auswählen; leer bedeutet „alle“
- **Import:** eine Spalte der Datei mit dem Partnerland

Ein Land ist nie sein eigenes Partnerland. Bei „Warenexporte nach Frankreich“ erscheint Frankreich deshalb nicht als berichtendes Land.

### 2.9 Versionen und Historie

Jede Änderung legt eine neue Version an; Löschen setzt nur eine Löschmarke. Daraus folgt:

- Unter **Administration › Tabellen** lässt sich der Stand jedes beliebigen Tages anzeigen.
- Jede ältere Version kann wiederhergestellt werden.
- Gelöschte Einträge lassen sich zurückholen. Sie erhalten dabei eine **neue Nummer**, ihre Verknüpfungen werden mit übernommen.
- **Änderungen › Verlauf** und **Stände vergleichen** werten diese Versionen aus.

---

## 3. Start

![Startseite](ui_bilder/02_start.png)

Die Startseite zeigt auf einen Blick:

- **Kennzahlen:** Anzahl der aktuellen Werte, Länder und Indikatoren sowie den Zeitpunkt der letzten Änderung.
- **Meine letzten Änderungen:** Ihre jüngsten Änderungen als Sätze, z. B. „write-1 hat Wert „Rumänien · Warenimporte · Kenia · 2021“ geändert: Wert: 272,0 → 275,7“.
- **Offene Prüfhinweise:** wie viele Befunde die Prüfliste mit den Standard-Schwellen findet, je Art der Prüfung.
- **Fällige Aktualisierungen:** Indikatoren, bei denen für das erwartete Jahr noch zu wenige Länder gemeldet haben, mit Ampelpunkt (siehe [6.3](#63-aktualität)).

„Alle anzeigen“ unter jeder Karte öffnet die zugehörige Seite: Verlauf, Prüfliste oder Aktualität.

---

## 4. Auswerten

### 4.1 Land im Überblick

![Land im Überblick](ui_bilder/03_land_im_ueberblick.png)

Die Seite zeigt **alle Indikatoren eines Landes** auf einer Seite. Wählen Sie links das Land, z. B. „Deutschland (DEU)“. Der Kopf zeigt die ISO-Codes, den Kontinent und die Ländergruppen.

Die Tabelle ist nach **Themen** gegliedert und enthält je Indikator:

| Spalte | Inhalt |
|---|---|
| Indikator | Name |
| Jahr | Jahr des neuesten Wertes |
| Wert | neuester Wert mit Einheit |
| zum Vorjahr | Veränderung in % |
| Fußnoten | Kürzel, z. B. „v“ für vorläufig |
| Verlauf | kleine Linie über die letzten 15 Jahre, der neueste Wert als roter Punkt |

![Untergliederte Indikatoren im Länderüberblick](ui_bilder/04_land_untergliederungen.png)

Darunter folgt der Block **Untergliederte Indikatoren**: je Indikator mit Untergliederung eine Karte für das neueste Jahr, z. B. „Warenexporte 2024“. Sie enthält:

- die Anzahl der Werte,
- die Summe (bei Prozentangaben entfällt sie, weil eine Summe dort keinen Sinn ergibt),
- die **fünf größten Werte**, etwa die fünf wichtigsten Abnehmerländer.

Ganz unten steht die **Quellenangabe** für alle gezeigten Werte, mit Quellen, Lizenzen und Stand.

### 4.2 Indikatoren

![Indikatoren](ui_bilder/05_indikatoren.png)

Die Seite zeigt **einen Indikator für alle Länder in einem Jahr**.

**Seitenleiste:**

- **Indikator**
- **Untergliederung** (nur bei untergliederten Indikatoren)
- **Jahr:** Voreingestellt ist das neueste Jahr, für das schon fast alle Länder gemeldet haben (mindestens 90 % des besten Jahres).

**Inhalt:**

- **Kopf:** Name, Beschreibung, Einheit und Kennung bei der Quelle.
- **Kennzahlen:**
  - höchster Wert (mit Land),
  - niedrigster Wert (mit Land),
  - Median,
  - „Gemeldet“: wie viele Länder einen Wert haben, z. B. 78 / 79. Bei Partnerländern zählt das Partnerland selbst nicht mit.
- **Weltkarte:** Länder eingefärbt von hellblau (niedrig) bis dunkelblau (hoch), grau ohne Wert. Darunter steht die Quellenangabe.
- **Rangliste:** alle Länder nach Wert; sortier- und filterbar.
- **Durchschnitt der Ländergruppen:** ungewichteter Mittelwert je Gruppe (EU, G7, G20 …) und wie viele Mitglieder gemeldet haben.

### 4.3 Daten-Explorer

![Daten-Explorer, Zeitverlauf](ui_bilder/06_explorer.png)

Der Daten-Explorer ist das zentrale Werkzeug für **Zeitreihen und Vergleiche**.

**Seitenleiste:**

| Feld | Bedeutung |
|---|---|
| Indikator | nach Themen gruppiert |
| Untergliederung | nur bei untergliederten Indikatoren, z. B. das Partnerland |
| Länder | beliebig viele Länder |
| Ländergruppe hinzufügen | Gruppe wählen und **Hinzufügen** klicken: alle Mitglieder werden zu den Ländern hinzugefügt |
| Zeitraum | von – bis (Datum) |
| Darstellung | **Werte**; **Index** (Basisjahr = 100); **Veränderung zum Vorjahr** in % |
| Basisjahr (Index = 100) | nur für die Darstellung „Index“ |
| Durchschnitt von Ländergruppen einblenden | zusätzliche gestrichelte Linien mit dem ungewichteten Gruppenmittel |

**Reiter „Zeitverlauf“:** eine Linie je Land. Ab acht Ländern wiederholen sich die Farben; die Linien unterscheiden sich dann durch Markierungen und gepunktete Linien.

**Reiter „Zusammenhang“:**

![Daten-Explorer, Zusammenhang](ui_bilder/07_explorer_zusammenhang.png)

Der Reiter stellt zwei Indikatoren in einem Jahr gegeneinander dar: einen Punkt je Land, beschriftet mit dem Ländernamen. Wählen Sie den **Indikator auf der x-Achse**, bei Bedarf dessen Untergliederung, und das **Jahr**. Die y-Achse ist der Indikator aus der Seitenleiste. Ohne gewählte Länder werden alle Länder gezeigt.

**Werkzeuge unter dem Diagramm:**

- **PNG** und **SVG:** das Diagramm als Bilddatei, mit Titel, Einheit und Quellenzeile, fertig für Präsentationen und Berichte.
- **Quellenangabe kopieren:** legt die Quellenangabe in die Zwischenablage, z. B. „Quelle: Weltbank (WB). Lizenz: CC BY 4.0. Stand: 27.10.2026.“

**Wertetabelle und Details:** Unter dem Diagramm stehen alle Werte. Ein Klick auf eine Zeile zeigt rechts in **Details zum ausgewählten Wert** dessen Quellen, Downloadquellen, Lizenzen und Fußnoten. **CSV herunterladen** speichert die Tabelle.

**Untergliederte Indikatoren:**

![Daten-Explorer mit Untergliederung](ui_bilder/08_explorer_untergliederung.png)

Bei *Warenexporte* erscheint das Feld „Untergliederung: Partnerland“. Gezeigt wird die Reihe für das gewählte Partnerland; der Titel lautet dann z. B. „Warenexporte (Frankreich)“.

**Gespeicherte Ansichten:**

- **Ansicht speichern:** Namen eingeben und speichern. Gespeichert wird die komplette Einstellung: Indikator, Untergliederung, Länder, Zeitraum, Darstellung, Reiter. Die Ansicht erscheint danach in der Auswahlliste.
- **Laden:** die Ansicht in der Liste auswählen.
- **Löschen:** entfernt die ausgewählte Ansicht.
- **Link kopieren:** erzeugt einen Link, der die komplette Einstellung enthält. Wer ihn öffnet und sich anmeldet, sieht genau dieselbe Ansicht. So lassen sich Ansichten weitergeben, obwohl sie nur im eigenen Browser gespeichert sind.

### 4.4 Zeitraffer

![Zeitraffer](ui_bilder/09_zeitraffer.png)

Der Zeitraffer ist ein **bewegtes Blasendiagramm**. Jedes Land ist eine Blase:

- **waagerechte Achse:** ein Indikator; voreingestellt *Bruttoinlandsprodukt je Einwohner*, logarithmisch,
- **senkrechte Achse:** ein zweiter Indikator; voreingestellt *Lebenserwartung bei Geburt*,
- **Blasengröße:** ein dritter Indikator, voreingestellt *Bevölkerung*, oder „alle gleich groß“,
- **Farbe:** der Kontinent (Legende unter dem Diagramm).

Jede Achse kann einen untergliederten Indikator mit eigenem Untergliederungswert haben; dann erscheint unter ihr das Feld „Untergliederung“. Beide Achsen lassen sich logarithmisch stellen.

**Bedienung:**

- **▶ Abspielen / ❚❚ Anhalten:** lässt die Jahre ablaufen; die Blasen gleiten von Jahr zu Jahr. Die Jahreszahl steht groß im Hintergrund.
- **Schieberegler:** springt zu einem beliebigen Jahr. Zu Beginn steht er auf dem neuesten Jahr, für das fast alle Länder gemeldet haben.
- **Maus über einer Blase:** zeigt Land, Jahr und alle drei Werte mit Einheit. Zwischen zwei gemeldeten Jahren steht „zwischen zwei Jahren geschätzt“. Werte werden nur zwischen gemeldeten Jahren geschätzt, nie vor dem ersten oder nach dem letzten Jahr.
- **Klick auf eine Blase** oder **Land suchen …:** wählt Länder aus. Sie bekommen eine Beschriftung und eine **Spur** durch die bisherigen Jahre; alle anderen werden blasser. **Auswahl aufheben** setzt das zurück.
- **Klick auf einen Kontinent in der Legende:** blendet ihn aus oder wieder ein.
- **Ländergruppe hervorheben:** Länder außerhalb der gewählten Gruppe werden sehr blass.
- **Ausgewählte Länder im Explorer zeigen:** öffnet den Daten-Explorer mit den ausgewählten Ländern und dem Indikator der senkrechten Achse.

### 4.5 Datennavigator

Der Datennavigator zeigt das **Datenmodell als Diagramm, gefüllt mit den aktuellen Daten**. Mit ihm lassen sich Fragen wie „Welche Indikatoren liefert die Weltbank für Afrika?“ per Mausklick beantworten.

**Übersicht:**

![Datennavigator, Übersicht mit Filter](ui_bilder/10_datennavigator.png)

- Jeder **Kasten** ist eine Tabelle, z. B. Länder, Indikatoren, Daten, Quellen. Er zeigt, wie viele Einträge zur Auswahl passen („33 von 79“), und die ersten Einträge mit Namen.
- **Linien** zeigen, wie die Tabellen zusammenhängen. Gestrichelte Linien sind Zuordnungen (m:n), z. B. Daten ↔ Quellen; sie zeigen die Anzahl der Verknüpfungen in der Auswahl. Fährt man mit der Maus über eine Linie, erklärt ein Satz die Beziehung, z. B. „Jeder Eintrag in „Daten“ verweist auf genau einen Eintrag in „Länder“ (Land).“
- **Klick auf die Kopfzeile eines Kastens** wählt die Tabelle aus (blau umrandet). Links erscheinen dann:
  - die Anzahl der passenden Einträge,
  - das Feld **Nur diese Einträge** zum Filtern,
  - eine Liste der passenden Einträge (höchstens 1.000).
- **Filter wirken über die Linien auf alle anderen Tabellen.** Wählen Sie z. B. bei Kontinente „Europa“: Länder zeigt dann nur europäische Länder, Daten nur deren Werte, Quellen nur die dafür verwendeten Quellen. Gefilterte Tabellen haben eine **rote** Kopfzeile.
- **Mehrere Filter** werden kombiniert. „Europa“ und die Quelle „Weltbank“ ergeben die Werte europäischer Länder aus der Weltbank.
- Für Werte gibt es zusätzlich den Schieberegler **Jahre der Werte**.
- Die gesetzten Filter stehen als Kärtchen in der Seitenleiste; „✕“ entfernt einen Filter, **Alle Filter entfernen** alle.
- **Im Explorer zeigen** und **Als Excel exportieren** übernehmen die Auswahl (Indikatoren, Länder, Jahre) in den Daten-Explorer bzw. den Export.
- **Bedienung des Diagramms:** Ziehen verschiebt das Diagramm, das Mausrad zoomt, **Ansicht einpassen** zeigt wieder alles. Blasse Kästen und Linien bedeuten: nichts passt zur Auswahl.

**Einzelansicht eines Eintrags:**

![Datennavigator, Einzelansicht](ui_bilder/11_datennavigator_eintrag.png)

Ein Klick auf einen Eintrag in einem Kasten oder in der Liste öffnet die **Einzelansicht**:

- In der Mitte (rot) steht der Eintrag mit allen Angaben.
- **Oben** steht, worauf er verweist, bei einem Land z. B. Kontinent und Ländernamen.
- **Unten** steht, was auf ihn verweist und womit er verknüpft ist: Werte, Ländergruppen, Untergliederungswerte …
- Ein Klick auf einen verknüpften Eintrag **wandert weiter** zu diesem Eintrag. Oben in der Seitenleiste zeigt eine Brotkrumenspur den Weg; jeder Schritt darin ist anklickbar.
- „+ … weitere …“ bzw. ein Klick auf die Kopfzeile einer Gruppe öffnet die Übersicht, gefiltert auf diesen Eintrag.

Schaltflächen in der Seitenleiste:

- **Als Filter verwenden:** zurück zur Übersicht, mit diesem Eintrag als Filter.
- **Land im Überblick**, **Indikator-Seite**, **Im Explorer zeigen:** je nach Art des Eintrags.
- **In Tabelle öffnen:** öffnet den Eintrag unter *Administration › Tabellen*.
- **Historie:** alle Versionen des Eintrags; wer schreiben darf, kann eine ältere Version wiederherstellen.

**← Zur Übersicht** kehrt zum Diagramm aller Tabellen zurück.

---

## 5. Erfassen

Das Menü **Erfassen** ist nur für Konten mit Schreibrecht sichtbar.

### 5.1 Werte erfassen

![Werte erfassen](ui_bilder/12_werte_erfassen.png)

Die Seite dient zum **schnellen Eintragen der Werte eines Jahres für viele Länder**, etwa bei der jährlichen Aktualisierung.

1. Wählen Sie links den **Indikator**, bei untergliederten Indikatoren den **Untergliederungswert** (z. B. das Partnerland), das **Jahr** und bei Bedarf **Nur Ländergruppe**.
2. Unter **Für neue Werte** legen Sie **Quelle** und **Lizenz** fest. Voreingestellt ist „wie im Vorjahr“: Ein neuer Wert übernimmt Quellen und Lizenzen vom Vorjahreswert desselben Landes. Fehlt dieser, gelten die häufigsten Angaben des Indikators.
3. Die Tabelle hat eine Zeile je Land:

    | Spalte | Inhalt |
    |---|---|
    | Land | |
    | Vorjahr | der Vergleichswert (nicht bearbeitbar) |
    | Jahr | der Wert des gewählten Jahres (**bearbeitbar**) |
    | zum Vorjahr | Veränderung; große Sprünge sind mit ⚠ markiert und rot hinterlegt |
    | Fußnoten | Kürzel, mehrere mit Leerzeichen getrennt (**bearbeitbar**) |

4. **Doppelklick** auf eine Zelle, Wert eintippen, Eingabetaste. Zahlen im Format der eingestellten Sprache, z. B. 1.234,5 im Deutschen. Die Veränderung zum Vorjahr wird sofort neu berechnet.
5. **Speichern** übernimmt alle neuen und geänderten Werte. Eine Meldung fasst zusammen, z. B. „12 neue und 3 geänderte Werte gespeichert.“

Ein Sprung gilt als groß bei mehr als **25 %** zum Vorjahr. Bei Indikatoren, die selbst Quoten sind (Einheit beginnt mit „%“), zählen mehr als **10 Prozentpunkte**.

Unbekannte Fußnotenkürzel und Texte, die keine Zahl sind, werden abgelehnt und gemeldet. Die gültigen Kürzel stehen in der Seitenleiste.

Aus der *Prüfliste* („Wert korrigieren“) und der *Aktualität* („Werte für … erfassen“) gelangt man direkt mit passendem Indikator, Jahr und Untergliederungswert hierher.

### 5.2 Importieren

![Import](ui_bilder/13_import.png)

Die Seite übernimmt Werte aus einer **CSV- oder Excel-Datei** (.csv, .txt, .xlsx, .xls).

**Ablauf:**

1. **Datei** wählen.
2. **Indikator** wählen. Bei untergliederten Indikatoren erscheint ein weiteres Feld mit zwei Möglichkeiten:
    - **aus einer Spalte der Datei:** jede Zeile hat ihren eigenen Untergliederungswert, z. B. eine Spalte „Partnerland“,
    - **ein fester Wert** für die ganze Datei, z. B. „Frankreich“.
3. **Quelle**, **Lizenz** und optional eine **Fußnote für alle importierten Werte** wählen. „wie im Vorjahr“ übernimmt die Angaben des Vorjahreswertes.
4. **Zuordnung der Spalten** prüfen. Der Aufbau wird erkannt und die passenden Spalten werden vorgeschlagen:
    - **eine Spalte je Jahr** („breit“, wie bei Weltbank oder Eurostat): eine Länderspalte und Jahresspalten 2019, 2020, …
    - **Spalten Land, Jahr, Wert** („lang“): je Zeile ein Wert.
    - Bei untergliederten Indikatoren gibt es zusätzlich die **Spalte mit dem Untergliederungswert**.
5. **Länder** werden über ISO-Codes (DE, DEU), deutsche und englische Namen erkannt, unabhängig von Groß-/Kleinschreibung, Umlauten und Sonderzeichen. „Österreich“, „Oesterreich“ und „AUT“ sind gleichwertig.
    - Nicht erkannte Länder erscheinen unter „… Länder wurden nicht erkannt. Bitte zuordnen:“ und können von Hand zugeordnet oder übersprungen werden.
    - Partnerländer werden genauso erkannt, z. B. „FRA“, „France“, „Frankreich“.
6. **Vorschau prüfen.** Jede Zeile der Datei erhält einen Status:

    | Status | Bedeutung |
    |---|---|
    | neu | gibt es noch nicht |
    | geändert | weicht vom gespeicherten Wert ab (Spalten „Bisher“ und „Neu“) |
    | unverändert | gleicher Wert |
    | übersprungen | leere Zelle oder Fehlkennzeichen wie „..“, „-“, „n/a“, „:“ |
    | Fehler | unbekanntes Land, unbekannter Untergliederungswert, unbekanntes Jahr, keine Zahl |

    Große Sprünge zum Vorjahr werden als **Hinweis** (⚠) markiert, aber nicht abgelehnt. Fehler und Änderungen stehen oben. Über der Tabelle steht die Zählung je Status.
7. **„… Werte übernehmen“** speichert alle neuen und geänderten Werte, mit Fortschrittsanzeige.
    - Neue Werte erhalten Quelle und Lizenz wie gewählt.
    - Geänderte Werte behalten ihre bisherigen Angaben und bekommen die gewählte Quelle und Lizenz zusätzlich.

Dezimalkomma oder Dezimalpunkt erkennt der Import selbst.

**Beispiel einer Außenhandelsdatei** („lang“, mit Partnerspalte):

```
Land;Partnerland;Jahr;Wert
Deutschland;FRA;2023;115285,9
Deutschland;Italy;2023;60000,0
Deutschland;China;2023;183086,1
```

### 5.3 Massenbearbeitung

![Massenbearbeitung](ui_bilder/14_massenbearbeitung.png)

Mit der Massenbearbeitung bekommen viele Werte auf einmal eine Quelle, Lizenz, Downloadquelle oder Fußnote, oder sie verlieren sie.

1. **Werte eingrenzen:**
    - Indikatoren, bei untergliederten Indikatoren auch bestimmte Untergliederungswerte (leer: alle),
    - Länder oder **Nur Ländergruppe**,
    - **Von Jahr / Bis Jahr**,
    - optional **Nur Werte ohne Quelle**.

    Höchstens 5.000 Werte werden gelistet.
2. **Zeilen auswählen:** Klick, Strg-Klick, Umschalt-Klick oder **Alle auswählen**. Unter der Tabelle steht z. B. „35 von 150 Werten ausgewählt.“
3. **Aktion**: „zu den ausgewählten Werten hinzufügen“ oder „bei den ausgewählten Werten entfernen“.
4. **Was:** Downloadquellen, Lizenzen, Metadaten (Fußnoten) oder Quellen, dazu den **Eintrag**, z. B. „v – Vorläufiger Wert“.
5. **Anwenden** und die Sicherheitsabfrage bestätigen, z. B. „„v – Vorläufiger Wert“ (Metadaten) zu 35 Werten hinzufügen?“. Werte, die den Eintrag schon haben, werden übersprungen und in der Meldung genannt.

---

## 6. Prüfen

### 6.1 Prüfliste

![Prüfliste](ui_bilder/15_pruefliste.png)

Die Prüfliste sucht **auffällige Werte**. Oben steht die Anzahl der Befunde je Prüfung, darunter eine Zeile je Befund.

| Prüfung | Was gefunden wird | Einstellbare Schwelle (Standard) |
|---|---|---|
| Sprung zum Vorjahr | Veränderung zum direkt vorangehenden Jahr derselben Reihe | ab 25 % |
| Sprung zum Vorjahr (Prozentpunkte) | dasselbe für Quoten (Einheit „%“, „% des BIP“ …) | ab 10 Prozentpunkten |
| Ausreißer im Ländervergleich | Wert weit entfernt von den anderen Ländern im selben Jahr (z-Wert auf logarithmischer Skala; erst ab 8 Werten) | ab z = 3 |
| Ohne Quelle | Wert ohne Quellenangabe | – |
| Ohne Lizenz | Wert ohne Lizenzangabe | – |
| Lange vorläufig | Fußnote „v“ älter als … | 12 Monate |
| Zu viele Nachkommastellen | mehr Nachkommastellen als beim Indikator vorgesehen | – |

**Untergliederte Indikatoren:**

- **Sprünge** werden nur innerhalb derselben Reihe verglichen: Exporte nach Frankreich mit Exporten nach Frankreich.
- **Ausreißer** vergleichen alle Länder für denselben Untergliederungswert, z. B. alle Exporte nach Frankreich.
- Die Spalte **Untergliederungswert** nennt den Partner.

In der Seitenleiste lassen sich die **Indikatoren** eingrenzen (leer: alle), **Prüfungen** an- und abwählen und die **Schwellenwerte** ändern.

Nach Auswahl eines Befundes:

- **Im Daten-Explorer ansehen:** die Zeitreihe des Landes, bei Partnerländern mit dem richtigen Partner.
- **Wert korrigieren** (mit Schreibrecht): öffnet *Werte erfassen* mit Indikator, Jahr und Untergliederungswert.

### 6.2 Abdeckung

![Abdeckung](ui_bilder/16_abdeckung.png)

Die Abdeckung zeigt **Lücken**: eine Matrix aus Ländern (Zeilen) und Jahren (Spalten), blau „vorhanden“, hellrot „fehlt“.

**Einstellungen:**

- **Indikator**
- bei untergliederten Indikatoren die **Untergliederung**: ein bestimmter Wert oder **alle Werte zusammen** (Standard; ein Land zählt dann als vorhanden, sobald es für irgendeinen Partner gemeldet hat)
- **Von Jahr / Bis Jahr**
- **Sortierung** nach Name oder nach Anzahl Lücken
- **Kontinent**

Über der Matrix steht eine Zusammenfassung, z. B. „Fehlend: 3,4 % · vollständig: 61 von 79 Ländern“.

### 6.3 Aktualität

![Aktualität](ui_bilder/17_aktualitaet.png)

Die Seite zeigt **je Indikator**, wie aktuell die Daten sind:

| Spalte | Inhalt |
|---|---|
| Stand | Ampel mit Wort |
| Indikator, Thema | |
| Neuestes Jahr | jüngstes Jahr mit mindestens einem Wert |
| gemeldet (neuestes Jahr) | Anteil der Länder mit Wert im neuesten Jahr |
| Erwartetes Jahr | das Jahr, das inzwischen vorliegen sollte: aktuelles Jahr minus 2, weil internationale Zahlen verzögert kommen |
| gemeldet (erwartetes Jahr) | Anteil der Länder mit Wert im erwarteten Jahr |

**Ampel:**

- ● **vollständig** (grün): mindestens 90 % der Länder haben das erwartete Jahr gemeldet.
- ● **teilweise** (grau): mindestens 60 %, oder das neueste Jahr ist höchstens ein Jahr älter als erwartet.
- ● **im Rückstand** (rot): deutlich zu wenige.

Bei untergliederten Indikatoren gilt ein Land als gemeldet, sobald es für irgendeinen Untergliederungswert einen Wert hat. Mit Schreibrecht öffnet nach Auswahl einer Zeile **Werte für … erfassen** die Erfassung für das erwartete Jahr.

---

## 7. Änderungen

### 7.1 Verlauf

![Verlauf](ui_bilder/18_verlauf.png)

Der Verlauf zeigt **alle Änderungen als Sätze**, die neuesten zuerst, z. B.:

- „write-1 hat Indikator „Internetnutzung“ geändert: Name (en): Internet users (share) → Individuals using the internet“
- „write-2 hat Wert „Dänemark · Warenexporte · Äthiopien · 2022“ geändert: Wert: 119,0 → 116,3“
- „super hat 1.886 Einträge in „Daten“ angelegt (Bevölkerung).“

Mehr als 20 neue Einträge derselben Person in derselben Tabelle am selben Tag werden zu einer Zeile zusammengefasst. Gezeigt werden höchstens 300 Ereignisse.

**Filter:**

- **Von / Bis** (Datum)
- **Person**
- **Bereiche**: welche Tabellen
- **Indikator**

### 7.2 Stände vergleichen

![Stände vergleichen](ui_bilder/19_staende_vergleichen.png)

Die Seite vergleicht die Werte an **zwei Tagen**: **Stand 1** und **Stand 2**, jeweils zum Ende des Tages. Optional lässt sich auf Indikatoren und eine Ländergruppe eingrenzen.

Ergebnis:

- eine Zusammenfassung („… neue, … geänderte und … entfernte Werte“),
- eine Tabelle mit Status (neu / geändert / entfernt), Land, Indikator, gegebenenfalls Untergliederungswert, Jahr, beiden Werten und Differenz.

**Als Excel herunterladen** speichert die Tabelle. So lässt sich etwa für eine Revision dokumentieren, was sich seit der letzten Veröffentlichung geändert hat.

---

## 8. Export

![Export](ui_bilder/20_export.png)

Der Export erzeugt **Veröffentlichungstabellen als Excel-Datei** (.xlsx).

**Einstellungen:**

- **Indikatoren:** jeder Indikator wird ein eigenes Tabellenblatt.
- **Untergliederung** (bei untergliederten Indikatoren): welche Werte, z. B. welche Partnerländer; leer bedeutet alle. Jede Zeile steht dann für Land und Partner, z. B. „Deutschland · Frankreich“.
- **Länder** (leer: alle) und **Nur Ländergruppe**
- **Von Jahr / Bis Jahr**
- **Aufbau:** Länder in Zeilen und Jahre in Spalten, oder umgekehrt.

Die Seite zeigt eine **Vorschau** des ersten Tabellenblatts. **Als Excel herunterladen** erzeugt die Datei mit:

- dem Indikatornamen als Titel, der Einheit und der Beschreibung,
- einer hinterlegten Kopfzeile und fixierten ersten Zeilen und Spalten,
- Zahlen als echte Zahlen mit der richtigen Anzahl Nachkommastellen, so dass Excel sie im Format des Lesers anzeigt,
- **Fußnoten als Zellkommentare** und einer Fußnotenliste unter der Tabelle,
- der **Quellenangabe** mit Quellen, Lizenzen und Stand.

---

## 9. Administration

### 9.1 Tabellen

![Tabellen](ui_bilder/21_tabellen.png)

Unter **Tabellen** lassen sich **alle Tabellen der Datenbank direkt** ansehen und bearbeiten: Daten, Indikatoren, Länder, Stammdaten wie Quellen, Lizenzen, Einheiten und Themen, sowie Zuordnungen.

**Seitenleiste:**

- **Tabelle**, gegliedert in Hauptdaten, Stammdaten und Zuordnungen,
- **Ansicht:**
  - **Aktuell:** der heutige Stand,
  - **Stand zum** + Datum: die Tabelle, wie sie am Ende dieses Tages aussah,
  - **Gelöscht:** gelöschte Einträge mit ihrem letzten Inhalt.

In der Tabelle stehen Namen statt Nummern. Zuordnungen wie Quellen eines Wertes erscheinen als zusätzliche Spalten, dazu „Geändert am“ und „Geändert von“.

**Schaltflächen** (mit Schreibrecht):

- **Neu:** Formular für einen neuen Eintrag. Pflichtfelder, Längen und Wertebereiche werden vor dem Speichern geprüft. Verweise auf andere Tabellen wählen Sie aus Listen, Zuordnungen (z. B. Quellen eines Wertes) als Mehrfachauswahl.
- **Bearbeiten:** dasselbe Formular für den ausgewählten Eintrag.
- **Löschen:** nach Sicherheitsabfrage.
  - Ein Eintrag, der noch verwendet wird, kann nicht gelöscht werden; die Meldung nennt, wo er verwendet wird, z. B. „… wird noch verwendet von: daten (1.886)“.
  - Die eigenen Zuordnungen des Eintrags werden mit gelöscht.
- **Wiederherstellen** (Ansicht „Gelöscht“): legt den Eintrag mit seinem letzten Inhalt und seinen Zuordnungen **unter neuer Nummer** neu an. Der Verlauf des gelöschten Eintrags bleibt erhalten.

Die Tabelle „Nutzer“ wird automatisch gepflegt und kann nicht bearbeitet werden.

**Historie:** Unter der Tabelle zeigt die Karte „Historie“ alle Versionen des ausgewählten Eintrags. Jede Version hat Zeitpunkt, Person, Status (erstellt / geändert / gelöscht) und die geänderten Felder (hervorgehoben). Wählen Sie eine ältere Version und klicken Sie **Diese Version wiederherstellen**: Ihr Inhalt wird als neueste Version gespeichert.

### 9.2 Benutzer

![Benutzer](ui_bilder/22_benutzer.png)

Die Seite steht nur Konten mit dem Recht CREATE USER zur Verfügung, z. B. root. Sie verwaltet die **Datenbank-Benutzer**.

Die Tabelle zeigt alle Benutzer mit Rolle, Sperrstatus und letzter Änderung.

**Neuer Benutzer** (Seitenleiste):

- **Benutzername:** bis zu 32 Zeichen, nur Buchstaben, Ziffern, Punkt, Binde- und Unterstrich,
- **Passwort:** mindestens 8 Zeichen,
- **Rolle:** nur lesen, schreiben oder Vollzugriff,
- dann **Benutzer anlegen**.

**Nach Auswahl eines Benutzers:**

- **Rolle ändern**
- **Neues Passwort** eingeben und **Passwort setzen**
- **Sperren / Entsperren:** Ein gesperrtes Konto kann sich nicht mehr anmelden; seine Änderungen bleiben erhalten.

Das eigene Konto kann hier weder gesperrt noch herabgestuft werden.

---

## 10. Typische Arbeitsabläufe

### 10.1 Jährliche Aktualisierung eines Indikators

1. **Prüfen › Aktualität:** Welche Indikatoren sind „im Rückstand“?
2. Zeile auswählen, **Werte für … erfassen**.
3. Werte eintippen oder über **Erfassen › Importieren** aus der Datei der Quelle übernehmen.
4. **Prüfen › Prüfliste**, auf den Indikator eingegrenzt: Sprünge und Ausreißer ansehen, gegebenenfalls **Wert korrigieren**.
5. Neue Werte bei Bedarf über **Massenbearbeitung** mit „v – Vorläufiger Wert“ kennzeichnen.

### 10.2 Außenhandelsdaten nach Partnerland importieren

1. **Erfassen › Importieren**, Datei wählen.
2. Indikator **Warenexporte** wählen. Bei „Untergliederung: Partnerland“ **aus einer Spalte der Datei** wählen.
3. Spalten prüfen: Land, **Spalte mit dem Untergliederungswert**, Jahr, Wert.
4. Unbekannte Länder oder Partner zuordnen; Zeilen mit Fehlern prüfen.
5. **Werte übernehmen**.
6. Kontrolle:
    - im **Daten-Explorer** mit Warenexporte und einem Partnerland,
    - in **Land im Überblick** unter „Untergliederte Indikatoren“.

### 10.3 Einen falschen Wert finden und korrigieren

1. **Prüfliste** oder **Daten-Explorer:** Wert finden.
2. **Wert korrigieren** (aus der Prüfliste) oder in **Werte erfassen** ändern.
3. Kontrolle über **Änderungen › Verlauf**.
4. Bei einem Versehen unter **Administration › Tabellen** den Wert auswählen und in der Historie **Diese Version wiederherstellen**.

### 10.4 Zahlen für eine Veröffentlichung zusammenstellen

1. **Daten-Explorer:** Indikator und Länder wählen, Darstellung prüfen.
2. Diagramm als **PNG/SVG** speichern und **Quellenangabe kopieren**.
3. Ansicht speichern bzw. **Link kopieren**, damit die Zahlen später nachvollziehbar bleiben.
4. Tabellen über **Export** als Excel-Datei mit Fußnoten und Quellenangabe erstellen.
5. Nach einer späteren Revision zeigt **Stände vergleichen**, was sich seit dem Veröffentlichungstag geändert hat.

### 10.5 Zusammenhänge im Datenbestand erkunden

1. **Datennavigator** öffnen.
2. Auf „Kontinente“ klicken und „Afrika“ wählen, dann auf „Quellen“ klicken und „Weltbank“ wählen.
3. Der Kasten „Indikatoren“ zeigt, welche Indikatoren die Weltbank für Afrika liefert. **Im Explorer zeigen** stellt sie dar.

---

## 11. Betrieb und Technik

### 11.1 Voraussetzungen

- Python 3 mit den Paketen aus `requirements.txt` (u. a. Shiny für Python, pandas, matplotlib, openpyxl, mysql-connector), in der virtuellen Umgebung `.venv`.
- Die laufende MySQL-8.0-Datenbank intstat2 (Docker-Container `mysql-test-container`, Port 3306).
- Ein aktueller Browser (Firefox, Chrome, Edge).

### 11.2 Starten

Im Hauptverzeichnis des Projekts:

```bash
source .venv/bin/activate
bin/ui
```

`bin/ui` startet `python3 -m shiny run --reload --launch-browser ui/app.py` und öffnet den Browser. Für den Betrieb auf einem Server, ohne automatisches Neuladen und erreichbar im Netz:

```bash
python3 -m shiny run --host 0.0.0.0 --port 8000 ui/app.py
```

### 11.3 Verbindung zur Datenbank

Die Oberfläche verbindet sich mit den Zugangsdaten der angemeldeten Person. Das Ziel wird über Umgebungsvariablen festgelegt:

| Variable | Standard | Bedeutung |
|---|---|---|
| `INTSTAT_DB_HOST` | 127.0.0.1 | Rechner der Datenbank |
| `INTSTAT_DB_PORT` | 3306 | Port |
| `INTSTAT_DB_NAME` | intstat2 | Datenbankname |

Die Benutzer und ihre Rechte werden in der Datenbank angelegt, entweder über `database_definition/users/users.json` beim Erzeugen der Datenbank oder später über **Administration › Benutzer**.

### 11.4 Betrieb ohne Internet

Nach der Einrichtung arbeitet die Oberfläche **vollständig ohne Internetzugang**:

- Alle Skripte, Stile und Schriften werden vom Server selbst ausgeliefert.
- Die Weltkarte stammt aus einer mitgelieferten Datei (`ui/assets/countries.geojson`, Natural Earth, gemeinfrei).
- Es werden keine Kartendienste oder externen Schriften geladen.
- Die Zwischenablage-Funktionen („Link kopieren“, „Quellenangabe kopieren“) funktionieren auch über einfaches HTTP im Intranet.

### 11.5 Aufbau der Oberfläche (für Entwicklung)

| Datei / Ordner | Inhalt |
|---|---|
| `ui/app.py` | Seitenstruktur (Menüs, Seitenliste `PAGES`), Anmeldung, Suche, gespeicherte Einstellungen |
| `ui/modules/*.py` | je Seite ein Modul (`start`, `profile`, `indicator`, `explorer`, `timelapse`, `navigator`, `entry`, `importer`, `bulk`, `quality_pages`, `changes`, `export`, `table_page`, `users`, `history`, `login`) |
| `ui/queries.py` | gemeinsame Lese- und Schreibzugriffe auf Werte |
| `ui/breakdowns.py` | das Auswahlfeld für Untergliederungen, das alle Seiten verwenden |
| `ui/quality.py` | Prüfungen, Abdeckung, Aktualität |
| `ui/activity.py` | Änderungsverlauf |
| `ui/importing.py` | Lesen und Deuten von Importdateien |
| `ui/charts.py` | alle Diagramme (matplotlib) und die Weltkarte |
| `ui/erd.py`, `ui/www/navigator.js` | Datennavigator |
| `ui/bubbles.py`, `ui/www/bubbles.js` | Zeitraffer |
| `ui/schema.py`, `ui/forms.py`, `ui/display.py` | Tabellen-Seite: Namen statt Nummern, Formulare, Anzeige |
| `ui/i18n.py` | alle Texte auf Deutsch und Englisch |
| `ui/colours.py`, `ui/www/style.css` | Corporate Design (Blau und Rot auf hellem Grund) |
| `ui/www/app.js` | Browser-Helfer: gespeicherte Einstellungen, Menüs je Rolle, Zwischenablage, Eingabetaste bei der Anmeldung |

Grundsätze:

- **Aus dem Schema gebaut:** Die Tabellen-Seite, Formulare und der Datennavigator entstehen zur Laufzeit aus den Tabellendefinitionen in `database_definition/tables/*.json`. Neue Tabellen oder Spalten erscheinen nach einem Neustart ohne Programmänderung.
- **Schreiben nur über Prozeduren:** Alle Änderungen laufen über die gespeicherten Prozeduren der Datenbank (`insert_into_…`, `update_…`, `delete_from_…`). Direkte Änderungen verhindert die Datenbank.
- **Zweisprachig:** Neue Texte gehören in `ui/i18n.py`, jeweils auf Deutsch und Englisch.
- **Tests:** `python3 -m pytest -v tests/test_ui_helpers.py` prüft die Hilfsfunktionen der Oberfläche ohne Datenbank.

### 11.6 Testdaten

`python3 fill_db.py --dummy` lädt einen großen, erfundenen Testdatenbestand (Dauer etwa 10–12 Minuten):

- 79 Länder und 19 Indikatoren,
- rund 90.000 Werte, davon etwa 58.000 Außenhandelswerte nach Partnerland (2020–2024),
- Revisionen und eine gelöschte Ländergruppe, damit Verlauf und Historie etwas zeigen.

`bin/clear-data --yes` leert alle Tabellen wieder. **Die Testdaten sind erfunden und dürfen nicht als Statistik verwendet werden.**

---

## 12. Fehlerbehebung und häufige Fragen

**Die Anmeldung schlägt mit „Anmeldung fehlgeschlagen: … Can't connect …“ fehl.**
Die Datenbank läuft nicht oder ist nicht erreichbar. Prüfen Sie den Container (`bin/check-running`) und die Umgebungsvariablen aus [11.3](#113-verbindung-zur-datenbank).

**Ich sehe das Menü „Erfassen“ nicht.**
Ihr Konto hat nur Leserechte. Eine Administratorin oder ein Administrator kann unter *Administration › Benutzer* die Rolle ändern.

**Ich sehe die Seite „Benutzer“ nicht.**
Sie ist nur für Konten mit dem Recht CREATE USER sichtbar, z. B. root.

**Ein Diagramm bleibt leer, es erscheint „Keine Werte für diese Auswahl.“**
Für die Kombination aus Indikator, Ländern, Zeitraum und gegebenenfalls Untergliederungswert gibt es keine Werte. Prüfen Sie den Zeitraum und wählen Sie bei untergliederten Indikatoren einen anderen Partner.

**Beim Speichern erscheint „… gibt es bereits einen Eintrag mit denselben Angaben …“.**
Für dieses Land, diesen Indikator, dieses Jahr und gegebenenfalls diesen Untergliederungswert gibt es schon einen Wert. Ändern Sie den vorhandenen Wert, statt einen neuen anzulegen.

**Ein Eintrag lässt sich nicht löschen.**
Er wird noch verwendet; die Meldung nennt wo. Entfernen oder ändern Sie zuerst die verweisenden Einträge.

**Ich habe versehentlich etwas geändert oder gelöscht.**
Nichts geht verloren:

- Ältere Version: unter *Administration › Tabellen* den Eintrag wählen und in der Historie **Diese Version wiederherstellen**.
- Gelöschter Eintrag: in der Ansicht **Gelöscht** auf **Wiederherstellen** klicken.

**Nach einem Update der Oberfläche sieht etwas „alt“ aus.**
Laden Sie die Seite neu (F5). Skripte und Stile werden mit einer Versionskennung ausgeliefert, so dass der Browser nach dem Neuladen immer die aktuelle Fassung verwendet.

**Meine gespeicherten Ansichten sind weg.**
Sie liegen im Browser. Auf einem anderen Rechner, in einem privaten Fenster oder nach dem Löschen der Browserdaten sind sie nicht vorhanden. Geben Sie wichtige Ansichten als **Link** weiter oder speichern Sie den Link.

---

## 13. Glossar

| Begriff | Erklärung |
|---|---|
| **Abdeckung** | Anteil der Länder und Jahre, für die Werte vorliegen |
| **Ausreißer** | Wert, der weit von den Werten der anderen Länder im selben Jahr abweicht (z-Wert) |
| **Downloadquelle** | Stelle, von der ein Wert tatsächlich bezogen wurde, wenn sie von der Originalquelle abweicht |
| **Fußnote (Metadaten)** | Kennzeichnung eines Wertes, z. B. „v – Vorläufiger Wert“, „s – Geschätzter Wert“, „b – Bruch in der Zeitreihe“ |
| **Historie** | alle Versionen eines Eintrags |
| **Index (Basisjahr = 100)** | Darstellung relativ zu einem Basisjahr |
| **Indikator** | gemessene Größe mit Einheit, Thema und Nachkommastellen |
| **Ländergruppe** | z. B. EU, G7, G20, OECD; Länder können mehreren Gruppen angehören |
| **Lizenz** | Nutzungsbedingungen eines Wertes, z. B. CC BY 4.0 |
| **Partnerland** | Untergliederung der Außenhandelsindikatoren: das Land, mit dem gehandelt wird |
| **Quelle** | Organisation, die den Wert veröffentlicht, z. B. Weltbank |
| **Quote** | Indikator mit einer Einheit in %; Sprünge werden in Prozentpunkten gemessen |
| **Reihe** | Werte eines Landes für einen Indikator (und einen Untergliederungswert) über die Jahre |
| **Stand** | der Datenbestand zu einem bestimmten Zeitpunkt |
| **Untergliederung** | Aufteilung eines Indikators in mehrere Werte je Land und Jahr, z. B. nach Partnerland |
| **Untergliederungswert** | ein einzelner Wert einer Untergliederung, z. B. „Frankreich“ |
| **Version** | ein gespeicherter Zustand eines Eintrags; jede Änderung erzeugt eine neue |
| **Wert** | Zahl für Land, Indikator, Datum und gegebenenfalls Untergliederungswert |
