from __future__ import annotations
from datetime import date
from pydantic import BaseModel
from typing import List, Optional


class Lizenzen_zo(BaseModel):
    """
    Diese Tabelle ordnet Datenpunkten ihre Lizenzen zu.
    """

    lizenzen_zo_id: Optional[int] = None

    daten: Daten  # Verweis auf den zugeordneten Datenpunkt.
    lizenzen: Lizenzen  # Verweis auf die zugeordnet Lizenz.


class Quellen(BaseModel):
    """
    Tabelle zur Verwaltung von Datenquellen.
    """

    quellen_id: Optional[int] = None

    name_de: str  # Vollständiger Name der Quelle auf Deutsch.
    name_en: str  # Vollständiger Name der Quelle auf Englisch.
    name_kurz_de: str  # Kurzer Name der Quelle auf Deutsch.
    name_kurz_en: str  # Kurzer Name der Quelle auf Englisch.
    url: str  # Link zu der Quelle.


class Metadaten(BaseModel):
    """
    Tabelle zur Verwaltung von Metadaten, die Datenpunkten zugeordnet werden können (z.B. methodische Hinweise, Fußnoten).
    """

    metadaten_id: Optional[int] = None

    kuerzel: str  # Kürzel für das Metadatum.
    bezeichnung: str  # Ausführliche Bezeichnung des Metadatums.


class Lizenzen(BaseModel):
    """
    Tabelle zur Verwaltung der Lizenzen, unter denen die statistischen Daten veröffentlicht werden.
    """

    lizenzen_id: Optional[int] = None

    name: str  # Name der Lizenz (z.B. CC BY 4.0).
    url: str  # URL zur vollständigen Lizenzbeschreibung.
    extra_bedingungen: bool  # Gibt an, ob zusätzliche Bedingungen für die Nutzung der Daten bestehen.


class Laendergruppen(BaseModel):
    """
    Tabelle zur Verwaltung von Ländergruppen (z.B. EU, OECD, G7).
    """

    laendergruppen_id: Optional[int] = None

    name_de: str  # Name der Ländergruppe auf Deutsch.
    name_en: str  # Name der Ländergruppe auf Englisch.


class Quellen_zo(BaseModel):
    """
    Diese Tabelle ordnet Datenpunkten ihre Quellen zu.
    """

    quellen_zo_id: Optional[int] = None

    daten: Daten  # Verweis auf den zugeordneten Datenpunkt.
    quellen: Quellen  # Verweis auf die zugeordnete Quelle.


class Metadaten_zo(BaseModel):
    """
    Diese Tabelle ordnet Datenpunkten ihre Metadaten zu.
    """

    metadaten_zo_id: Optional[int] = None

    daten: Daten  # Verweis auf den zugeordneten Datenpunkt.
    metadaten: Metadaten  # Verweis auf das zugeordnete Metadatum.


class Laendergruppen_zo(BaseModel):
    """
    Tabelle zur Zuordnung von Ländern zu Ländergruppen (z.B. Mitgliedschaft eines Landes in einer Gruppe).
    """

    laendergruppen_zo_id: Optional[int] = None

    laender: Laender  # Verweis auf das zugeordnete Land.
    laendergruppen: Laendergruppen  # Verweis auf die zugeordnete Ländergruppe.


class Daten(BaseModel):
    """
    Tabelle für die Speicherung von statistischen Einzelwerten (Zeitreihen) zu Ländern und Indikatoren.
    """

    daten_id: Optional[int] = None

    datum: date  # Datum, an dem der Wert erhoben oder veröffentlicht wurde.
    wert: float  # Erfasster numerischer Wert für das jeweilige Land und den Indikator am angegebenen Datum.
    berechnet: bool  # Gibt an, ob der Wert berechnet wurde.
    laender: Laender  # Verweis auf das Land, für das der Wert gilt.
    indikatoren: Indikatoren  # Verweis auf den Indikator, zu dem der Wert gehört.
    downloadquellen: List[Quellen] = []  # via tab_downloadquellen_zo
    lizenzen: List[Lizenzen] = []  # via tab_lizenzen_zo
    metadaten: List[Metadaten] = []  # via tab_metadaten_zo
    quellen: List[Quellen] = []  # via tab_quellen_zo
    ugl: List[Ugl_werte] = []  # via tab_ugl_zo


class Kontinente(BaseModel):
    """
    Tabelle zur Verwaltung der Kontinente, denen Länder zugeordnet werden können.
    """

    kontinente_id: Optional[int] = None

    name_de: str  # Name des Kontinents auf Deutsch.
    name_en: str  # Name des Kontinents auf Englisch.


class Themen(BaseModel):
    """
    Tabelle welche Themen verwaltet, denen Indikatoren zugeordnet sind.
    """

    themen_id: Optional[int] = None

    name_de: str  # Name des Themas auf Deutsch.
    name_en: str  # Name des Themas auf Englisch.
    farbe_r: int  # Rotwert der Farbzuordnung für das Thema (0-255).
    farbe_g: int  # Grünwert der Farbzuordnung für das Thema (0-255).
    farbe_b: int  # Blauwert der Farbzuordnung für das Thema (0-255).


class Ugl_zo(BaseModel):
    """
    Diese Tabelle ordnet Daten ihre Untergliederungswerte zu.
    """

    ugl_zo_id: Optional[int] = None

    untergliederungswerte: Ugl_werte  # Verweis auf den zugeordneten Untergliederungswert.
    daten: Daten  # Verweis auf den zugeordneten Datenpunkt.


class Ugl_werte(BaseModel):
    """
    Tabelle zur Verwaltung der Werte der Untergliederungen von Indikatoren.
    """

    ugl_werte_id: Optional[int] = None

    name: str  # Name des Untergliederungwertes.
    untergliederungen: Optional[Ugl] = None  # Optionalee Referenz auf die Untergliederung.
    laender: Optional[Laender] = None  # Referenz auf ein Land.


class Laender(BaseModel):
    """
    Tabelle zur Verwaltung der Länder mit ISO-Codes und Namensreferenzen.
    """

    laender_id: Optional[int] = None

    iso2: str  # ISO-2-Ländercode gemäß internationalem Standard (z.B. 'DE' für Deutschland).
    iso3: str  # ISO-3-Ländercode gemäß internationalem Standard (z.B. 'DEU' für Deutschland).
    kontinente: Kontinente  # Verweis auf den Kontinent, dem das Land zugeordnet ist.
    laendernamen_de: Laendernamen  # Verweis auf den deutschen Namen des Landes.
    laendernamen_en: Laendernamen  # Verweis auf den englischen Namen des Landes.
    laendergruppen: List[Laendergruppen] = []  # via tab_laendergruppen_zo


class Downloadquellen_zo(BaseModel):
    """
    Diese Tabelle ordnet Datenpunkten ihre Download-Quellen zu.
    """

    downloadquellen_zo_id: Optional[int] = None

    daten: Daten  # Verweis auf den zugeordneten Datenpunkt.
    quellen: Quellen  # Verweis auf die zugeordnete Download-Quelle.


class Indikatoren(BaseModel):
    """
    Tabelle zur Verwaltung der statistischen Indikatoren.
    """

    indikatoren_id: Optional[int] = None

    faktor: float  # Faktor zur Multiplikation mit dem Indikatorwerts, um den korrekten Wert zu erhalten.
    dezimalstellen: int  # Anzahl der Dezimalstellen, mit denen der Wert angezeigt wird.
    name_de: str  # Name des Indikators auf Deutsch.
    name_en: str  # Name des Indikators auf Englisch.
    beschreibung_de: str  # Ausführliche Beschreibung des Indikators auf Deutsch.
    beschreibung_en: str  # Ausführliche Beschreibung des Indikators auf Englisch.
    quellen_indikatoren_id: Optional[str] = None  # ID des Indikators bei der jeweiligen Quelle (optional).
    themen: Themen  # Verweis auf das Thema, dem der Indikator zugeordnet ist.
    einheiten: Einheiten  # Verweis auf die Einheit, in der der Indikator gemessen wird.


class Laendernamen(BaseModel):
    """
    Tabelle zuer Verwaltung von Ländernamen. Ein Land kann mehrere Ländernamen haben. Jedes Land hat einen deutschen und einen englischen Namen.
    """

    laendernamen_id: Optional[int] = None

    name: str  # Name eines Landes.
    laender: Optional[Laender] = None  # Verweis auf das Land, dem der Name zugeordnet ist. (optional)


class Nutzer(BaseModel):
    """
    Diese Tabelle speichert alle Nutzer.
    """

    nutzer_id: Optional[int] = None

    name: str  # Name des Nutzers.


class Einheiten(BaseModel):
    """
    Tabelle zur Verwaltung der Einheiten, in denen statistische Werte angegeben werden.
    """

    einheiten_id: Optional[int] = None

    faktor: float  # Faktor zur Umrechnung in die Basiseinheit.
    symbol_de: str  # Symbol der Einheit auf Deutsch.
    symbol_en: str  # Symbol der Einheit auf Englisch.
    basis_einheiten: Optional[Einheiten] = None  # Optionale Referenz auf eine Basiseinheit, falls die Einheit abgeleitet ist.


class Ugl(BaseModel):
    """
    Tabelle zur Verwaltung der möglichen Untergliederungen eines Indikators.
    """

    ugl_id: Optional[int] = None

    name: str  # Name der Untergliederung.


Lizenzen_zo.model_rebuild()
Quellen.model_rebuild()
Metadaten.model_rebuild()
Lizenzen.model_rebuild()
Laendergruppen.model_rebuild()
Quellen_zo.model_rebuild()
Metadaten_zo.model_rebuild()
Laendergruppen_zo.model_rebuild()
Daten.model_rebuild()
Kontinente.model_rebuild()
Themen.model_rebuild()
Ugl_zo.model_rebuild()
Ugl_werte.model_rebuild()
Laender.model_rebuild()
Downloadquellen_zo.model_rebuild()
Indikatoren.model_rebuild()
Laendernamen.model_rebuild()
Nutzer.model_rebuild()
Einheiten.model_rebuild()
Ugl.model_rebuild()
