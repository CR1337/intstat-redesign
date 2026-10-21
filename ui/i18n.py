from typing import Dict, Tuple

LANGUAGES: Dict[str, str] = {"de": "DE", "en": "EN"}

# key -> (German, English)
TEXTS: Dict[str, Tuple[str, str]] = {
    "app_title": ("Intstat2", "Intstat2"),
    "nav_tables": ("Tabellen", "Tables"),
    "nav_explorer": ("Daten-Explorer", "Data explorer"),
    # login
    "login_title": ("Anmeldung", "Login"),
    "login_user": ("Benutzername", "User name"),
    "login_password": ("Passwort", "Password"),
    "login_button": ("Anmelden", "Log in"),
    "login_failed": ("Anmeldung fehlgeschlagen: {}", "Login failed: {}"),
    "logout": ("Abmelden", "Log out"),
    "role_read": ("nur lesen", "read only"),
    "role_write": ("schreiben", "write"),
    # table groups
    "group_main": ("Hauptdaten", "Main data"),
    "group_reference": ("Stammdaten", "Reference data"),
    "group_links": ("Zuordnungen", "Links"),
    "table": ("Tabelle", "Table"),
    # view modes
    "mode": ("Ansicht", "View"),
    "mode_current": ("Aktuell", "Current"),
    "mode_as_of": ("Stand zum", "As of"),
    "mode_deleted": ("Gelöscht", "Deleted"),
    "as_of_date": ("Datum", "Date"),
    # actions
    "add": ("Neu", "New"),
    "edit": ("Bearbeiten", "Edit"),
    "delete": ("Löschen", "Delete"),
    "save": ("Speichern", "Save"),
    "cancel": ("Abbrechen", "Cancel"),
    "download_csv": ("CSV herunterladen", "Download CSV"),
    "select_row_first": ("Bitte zuerst eine Zeile auswählen.", "Please select a row first."),
    "read_only_table": ("Diese Tabelle wird automatisch gepflegt.", "This table is maintained automatically."),
    # dialogs
    "dialog_add": ("Neuer Eintrag in {}", "New entry in {}"),
    "dialog_edit": ("Eintrag #{} in {} bearbeiten", "Edit entry #{} in {}"),
    "dialog_delete": ("Eintrag löschen", "Delete entry"),
    "confirm_delete": (
        "Soll „{}“ wirklich gelöscht werden? Der Eintrag bleibt in der Historie erhalten.",
        "Really delete “{}”? The entry is kept in the history.",
    ),
    "empty_option": ("— keine Angabe —", "— none —"),
    # messages
    "saved": ("Gespeichert.", "Saved."),
    "deleted": ("Gelöscht.", "Deleted."),
    "no_changes": ("Keine Änderungen.", "No changes."),
    "error": ("Fehler: {}", "Error: {}"),
    "required": ("„{}“ darf nicht leer sein.", "“{}” must not be empty."),
    "too_long": ("„{}“ ist länger als {} Zeichen.", "“{}” is longer than {} characters."),
    "out_of_range": ("„{}“ muss zwischen {} und {} liegen.", "“{}” must be between {} and {}."),
    "still_used": (
        "Kann nicht gelöscht werden, der Eintrag wird noch verwendet von: {}",
        "Cannot be deleted, the entry is still used by: {}",
    ),
    # columns
    "col_id": ("ID", "ID"),
    "col_changed_at": ("Geändert am", "Changed at"),
    "col_changed_by": ("Geändert von", "Changed by"),
    "col_status": ("Status", "Status"),
    "col_changes": ("Geänderte Felder", "Changed fields"),
    # history
    "history": ("Historie", "History"),
    "history_hint": (
        "Eine Zeile auswählen, um alle Versionen zu sehen.",
        "Select a row to see all of its versions.",
    ),
    "status_created": ("erstellt", "created"),
    "status_changed": ("geändert", "changed"),
    "status_deleted": ("gelöscht", "deleted"),
    # explorer
    "indicator": ("Indikator", "Indicator"),
    "countries": ("Länder", "Countries"),
    "country_group": ("Ländergruppe hinzufügen", "Add country group"),
    "add_group": ("Hinzufügen", "Add"),
    "date_range": ("Zeitraum", "Period"),
    "date_separator": ("bis", "to"),
    "breakdown": ("Untergliederung", "Breakdown"),
    "all": ("alle", "all"),
    "country": ("Land", "Country"),
    "date": ("Datum", "Date"),
    "value": ("Wert", "Value"),
    "calculated": ("berechnet", "calculated"),
    "details": ("Details zum ausgewählten Wert", "Details of the selected value"),
    "details_hint": (
        "Einen Wert in der Tabelle auswählen, um Quellen, Lizenzen und Metadaten zu sehen.",
        "Select a value in the table to see its sources, licences and metadata.",
    ),
    "no_data": ("Keine Werte für diese Auswahl.", "No values for this selection."),
    "choose_indicator": ("Bitte einen Indikator und Länder wählen.", "Please choose an indicator and countries."),
}

TABLE_NAMES: Dict[str, Tuple[str, str]] = {
    "daten": ("Daten", "Data"),
    "indikatoren": ("Indikatoren", "Indicators"),
    "laender": ("Länder", "Countries"),
    "laendernamen": ("Ländernamen", "Country names"),
    "laendergruppen": ("Ländergruppen", "Country groups"),
    "kontinente": ("Kontinente", "Continents"),
    "themen": ("Themen", "Topics"),
    "einheiten": ("Einheiten", "Units"),
    "quellen": ("Quellen", "Sources"),
    "lizenzen": ("Lizenzen", "Licences"),
    "metadaten": ("Metadaten", "Metadata"),
    "ugl": ("Untergliederungen", "Breakdowns"),
    "ugl_werte": ("Untergliederungswerte", "Breakdown values"),
    "nutzer": ("Nutzer", "Users"),
    "laendergruppen_zo": ("Länder ↔ Ländergruppen", "Countries ↔ country groups"),
    "quellen_zo": ("Daten ↔ Quellen", "Data ↔ sources"),
    "downloadquellen_zo": ("Daten ↔ Downloadquellen", "Data ↔ download sources"),
    "lizenzen_zo": ("Daten ↔ Lizenzen", "Data ↔ licences"),
    "metadaten_zo": ("Daten ↔ Metadaten", "Data ↔ metadata"),
    "ugl_zo": ("Daten ↔ Untergliederungswerte", "Data ↔ breakdown values"),
    "downloadquellen": ("Downloadquellen", "Download sources"),
}


def _index(lang: str) -> int:
    return 1 if lang == "en" else 0


def t(key: str, lang: str, *args: object) -> str:
    text = TEXTS[key][_index(lang)]
    return text.format(*args) if args else text


def table_title(table_name: str, lang: str) -> str:
    if table_name in TABLE_NAMES:
        return TABLE_NAMES[table_name][_index(lang)]
    return table_name


def field_title(name: str, lang: str) -> str:
    """Readable title for a column or foreign key name.

    'name_kurz_de' -> 'Name kurz (de)', and names of tables use their translated title,
    e.g. 'laendernamen_en' -> 'Country names (en)' in English.
    """
    for suffix in ("_de", "_en"):
        if name.endswith(suffix):
            return f"{field_title(name[: -len(suffix)], lang)} ({suffix[1:]})"
    if name in TABLE_NAMES:
        return table_title(name, lang)
    return name.replace("_", " ").capitalize()
