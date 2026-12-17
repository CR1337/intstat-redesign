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
    "login_wrong": ("Benutzername oder Passwort ist falsch.", "Wrong user name or password."),
    "login_locked": ("Dieses Konto ist gesperrt.", "This account is locked."),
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
    "breakdown_any": ("alle Werte zusammen", "all values together"),
    "profile_breakdowns": ("Untergliederte Indikatoren", "Indicators with a breakdown"),
    "profile_breakdown_count": ("{} Werte nach {}. Die größten:", "{} values by {}. The largest:"),
    "profile_breakdown_summary": (
        "{} Werte nach {}, zusammen {}. Die größten:",
        "{} values by {}, together {}. The largest:",
    ),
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
    # navigation
    "nav_start": ("Start", "Home"),
    "nav_analyse": ("Auswerten", "Analyse"),
    "nav_profile": ("Land im Überblick", "Country at a glance"),
    "nav_indicator": ("Indikatoren", "Indicators"),
    "nav_capture": ("Erfassen", "Enter data"),
    "nav_entry": ("Werte erfassen", "Enter values"),
    "nav_import": ("Importieren", "Import"),
    "nav_bulk": ("Massenbearbeitung", "Bulk editing"),
    "nav_check": ("Prüfen", "Check"),
    "nav_checks": ("Prüfliste", "Check list"),
    "nav_coverage": ("Abdeckung", "Coverage"),
    "nav_status": ("Aktualität", "Up-to-dateness"),
    "nav_changes": ("Änderungen", "Changes"),
    "nav_feed": ("Verlauf", "Activity"),
    "nav_compare": ("Stände vergleichen", "Compare dates"),
    "nav_export": ("Export", "Export"),
    "nav_admin": ("Administration", "Administration"),
    "nav_users": ("Benutzer", "Users"),
    "search": ("Suchen …", "Search …"),
    "role_super": ("Vollzugriff", "full access"),
    "role_admin": ("Benutzerverwaltung", "user management"),
    # plain-language messages
    "msg_duplicate": (
        "In „{}“ gibt es bereits einen Eintrag mit denselben Angaben ({}).",
        "“{}” already contains an entry with the same details ({}).",
    ),
    "msg_duplicate_context": (
        "In „{}“ gibt es bereits einen Eintrag für {} (gleiche Angaben: {}).",
        "“{}” already contains an entry for {} (same details: {}).",
    ),
    "msg_missing_row": (
        "Der Eintrag in „{}“ existiert nicht mehr. Vielleicht wurde er gerade von jemand anderem gelöscht.",
        "The entry in “{}” no longer exists. Someone else may have just deleted it.",
    ),
    "msg_procedure_only": (
        "Änderungen sind nur über die Oberfläche möglich.",
        "Changes are only possible through the interface.",
    ),
    "msg_no_permission": (
        "Dafür fehlt Ihnen die Berechtigung.",
        "You do not have permission for this.",
    ),
    "msg_required": ("Bitte „{}“ angeben.", "Please fill in “{}”."),
    # start page
    "start_welcome": ("Willkommen, {}", "Welcome, {}"),
    "start_values": ("Werte", "Values"),
    "start_countries": ("Länder", "Countries"),
    "start_indicators": ("Indikatoren", "Indicators"),
    "start_last_change": ("Letzte Änderung", "Last change"),
    "start_my_changes": ("Meine letzten Änderungen", "My recent changes"),
    "start_no_changes": ("Noch keine Änderungen.", "No changes yet."),
    "start_checks": ("Offene Prüfhinweise", "Open check findings"),
    "start_due": ("Fällige Aktualisierungen", "Updates due"),
    "start_all_current": ("Alle Indikatoren sind aktuell.", "All indicators are up to date."),
    "show_all": ("Alle anzeigen", "Show all"),
    "since": ("seit {}", "since {}"),
    "yes": ("ja", "yes"),
    "no": ("nein", "no"),
    # activity
    "col_change": ("Änderung", "Change"),
    "ev_created": ("{} hat {} „{}“ angelegt.", "{} created {} “{}”."),
    "ev_changed": ("{} hat {} „{}“ geändert: {}", "{} changed {} “{}”: {}"),
    "ev_deleted": ("{} hat {} „{}“ gelöscht.", "{} deleted {} “{}”."),
    "ev_restored": ("{} hat {} „{}“ wiederhergestellt.", "{} restored {} “{}”."),
    "ev_summary": ("{} hat {} Einträge in „{}“ angelegt{}.", "{} created {} entries in “{}”{}."),
    # check kinds
    "check_jump": ("Sprung zum Vorjahr", "Jump on previous year"),
    "check_jump_points": ("Sprung zum Vorjahr (Prozentpunkte)", "Jump on previous year (percentage points)"),
    "check_outlier": ("Ausreißer im Ländervergleich", "Outlier compared with other countries"),
    "check_no_source": ("Ohne Quelle", "Without source"),
    "check_no_licence": ("Ohne Lizenz", "Without licence"),
    "check_provisional": ("Lange vorläufig", "Provisional for a long time"),
    "check_decimals": ("Zu viele Nachkommastellen", "Too many decimal places"),
    "start_due_line": ("{}: {} der Länder haben {} gemeldet", "{}: {} of countries have reported {}"),
    # citation
    "citation_sources": ("Quelle: {}", "Source: {}"),
    "citation_licences": ("Lizenz: {}", "Licence: {}"),
    "citation_date": ("Stand: {}", "As of: {}"),
    "copy_citation": ("Quellenangabe kopieren", "Copy citation"),
    "copied": ("In die Zwischenablage kopiert.", "Copied to the clipboard."),
    # profile
    "col_iso": ("ISO-Codes", "ISO codes"),
    "continent": ("Kontinent", "Continent"),
    "year": ("Jahr", "Year"),
    "change_previous": ("zum Vorjahr", "on previous year"),
    "footnotes": ("Fußnoten", "Footnotes"),
    "trend": ("Verlauf", "Trend"),
    # indicator page
    "highest": ("Höchster Wert", "Highest value"),
    "lowest": ("Niedrigster Wert", "Lowest value"),
    "median": ("Median", "Median"),
    "reported": ("Gemeldet", "Reported"),
    "unit": ("Einheit", "Unit"),
    "source_code": ("Kennung", "Code"),
    "ranking": ("Rangliste {}", "Ranking {}"),
    "rank": ("Rang", "Rank"),
    "group_averages": ("Durchschnitt der Ländergruppen (ungewichtet)", "Country group averages (unweighted)"),
    "country_group_title": ("Ländergruppe", "Country group"),
    "average": ("Durchschnitt", "Average"),
    # explorer
    "tab_time": ("Zeitverlauf", "Over time"),
    "tab_scatter": ("Zusammenhang", "Relationship"),
    "display": ("Darstellung", "Display"),
    "mode_absolute": ("Werte", "Values"),
    "mode_index": ("Index", "Index"),
    "mode_change": ("Veränderung zum Vorjahr", "Change on previous year"),
    "base_year": ("Basisjahr (Index = 100)", "Base year (index = 100)"),
    "group_lines": ("Durchschnitt von Ländergruppen einblenden", "Show country group averages"),
    "index_label": ("Index ({} = 100)", "Index ({} = 100)"),
    "change_label": ("% zum Vorjahr", "% on previous year"),
    "x_indicator": ("Indikator auf der x-Achse", "Indicator on the x axis"),
    "saved_views": ("Gespeicherte Ansichten", "Saved views"),
    "copy_link": ("Link kopieren", "Copy link"),
    "view_name": ("Name der Ansicht", "Name of the view"),
    "views_local_hint": (
        "Ansichten werden in diesem Browser gespeichert. Über „Link kopieren“ lassen sie sich weitergeben.",
        "Views are stored in this browser. Use “Copy link” to share them.",
    ),
    "save_view": ("Ansicht speichern", "Save view"),
    "view_saved": ("Ansicht „{}“ gespeichert.", "View “{}” saved."),
    "choose_view_first": ("Bitte zuerst eine Ansicht auswählen.", "Please choose a view first."),
    "link_copied": ("Link kopiert: {}", "Link copied: {}"),
    # entering values
    "as_previous_year": ("wie im Vorjahr", "as in the previous year"),
    "only_group": ("Nur Ländergruppe", "Only country group"),
    "all_countries": ("alle Länder", "all countries"),
    "for_new_values": ("Für neue Werte", "For new values"),
    "source": ("Quelle", "Source"),
    "licence": ("Lizenz", "Licence"),
    "footnote_codes_hint": ("Fußnoten als Kürzel eintragen, mehrere mit Leerzeichen: {}", "Enter footnotes as codes, several separated by spaces: {}"),
    "points": ("Pkt.", "pts"),
    "entry_hint": (
        "Werte direkt in die Tabelle eintippen (Doppelklick auf eine Zelle) und dann speichern. Große Sprünge zum Vorjahr sind markiert.",
        "Type values straight into the table (double-click a cell), then save. Large jumps on the previous year are marked.",
    ),
    "not_a_number": ("„{}“ ist keine Zahl.", "“{}” is not a number."),
    "unknown_footnotes": ("Unbekannte Fußnote: {}", "Unknown footnote: {}"),
    "entry_save_hint": ("Neue Werte übernehmen Quellen und Lizenzen aus dem Vorjahr.", "New values take over sources and licences from the previous year."),
    "saving": ("Wird gespeichert …", "Saving …"),
    "entry_summary": ("{} neue und {} geänderte Werte gespeichert.", "{} new and {} changed values saved."),
    # import
    "import_file": ("Datei (CSV, Excel oder Datei eines Anbieters)", "File (CSV, Excel or a provider's file)"),
    "footnote_for_all": ("Fußnote für alle importierten Werte", "Footnote for all imported values"),
    "import_unreadable": ("Die Datei kann nicht gelesen werden: {}", "The file cannot be read: {}"),
    # the import wizard
    "wiz_step_data": ("Daten", "Data"),
    "wiz_step_indicator": ("Indikator", "Indicator"),
    "wiz_step_layout": ("Aufbau der Tabelle", "Table layout"),
    "wiz_step_series": ("Reihe", "Series"),
    "wiz_step_details": ("Angaben", "Details"),
    "wiz_step_check": ("Prüfen und übernehmen", "Check and save"),
    "wiz_recognised": ("erkannt", "recognised"),
    "wiz_needed": ("Angabe fehlt", "input needed"),
    "wiz_back": ("Zurück", "Back"),
    "wiz_next": ("Weiter: {}", "Next: {}"),
    "wiz_restart": ("Weitere Daten importieren", "Import more data"),
    "wiz_choose": ("— bitte wählen —", "— please choose —"),
    "wiz_missing_data": ("Bitte eine Datei wählen oder Daten abrufen.", "Please choose a file or fetch data."),
    "wiz_missing_data_bulk": ("Bitte links wählen, was aus der Datei gelesen werden soll, und „Auswahl lesen“.",
                              "Please choose on the left what to read from the file, and “Read selection”."),
    "wiz_missing_indicator": ("Bitte den Indikator wählen.", "Please choose the indicator."),
    "wiz_missing_layout": ("Bitte die Spalten zuordnen bzw. die Reihe wählen.", "Please assign the columns or choose the series."),
    "wiz_missing_details": ("Bitte die Angaben vervollständigen.", "Please complete the details."),
    "wiz_loaded_table": ("Tabelle mit {} Zeilen und {} Spalten", "Table with {} rows and {} columns"),
    "wiz_indicator_own": (
        "Eine eigene Tabelle nennt ihren Indikator nicht. Für welchen Indikator sind die Werte?",
        "An own table does not name its indicator. Which indicator are the values for?",
    ),
    "wiz_indicator_found": (
        "Aus den Daten erkannt: {} (Kennung bei der Quelle „{}“).",
        "Recognised from the data: {} (code at the source “{}”).",
    ),
    "wiz_indicator_missing": (
        "Kein Indikator nennt den Datensatz „{1}“ von {0} in seiner Kennung bei der Quelle. Bitte den Indikator wählen "
        "oder neu anlegen.",
        "No indicator names the dataset “{1}” of {0} in its code at the source. Please choose the indicator or create "
        "a new one.",
    ),
    "wiz_details_own": (
        "Quelle und Lizenz stehen nicht in der Datei. „wie im Vorjahr“ übernimmt die Angaben des Vorjahreswertes.",
        "Source and licence are not in the file. “as previous year” takes those of the previous year's value.",
    ),
    "wiz_details_provider": (
        "Quelle und Lizenz sind nach {} vorgewählt; die Kennzeichen der Werte werden zu Fußnoten.",
        "Source and licence are preselected for {}; the values' flags become footnotes.",
    ),
    "wiz_check_hint": (
        "Was aus den Daten erkannt wurde, lässt sich über die Schritte oben ändern.",
        "Anything recognised from the data can be changed through the steps above.",
    ),
    "import_unreadable_fields": (
        "Die Datei kann nicht gelesen werden: Zeile {} hat {} Felder, die Kopfzeile aber {}. Vermutlich stehen "
        "mehrere Tabellen in der Datei, etwa Metadaten. Bitte die Datendatei wählen.",
        "The file cannot be read: line {} has {} fields, but the header has {}. The file probably holds several "
        "tables, such as metadata. Please choose the data file.",
    ),
    "import_unreadable_encoding": (
        "Die Datei kann nicht gelesen werden: Die Zeichenkodierung wurde nicht erkannt. Bitte als CSV (UTF-8) oder "
        "Excel speichern.",
        "The file cannot be read: its character encoding was not recognised. Please save it as CSV (UTF-8) or Excel.",
    ),
    "import_unreadable_format": (
        "Die Datei kann nicht gelesen werden: Ihr Aufbau passt zu keinem der lesbaren Formate.",
        "The file cannot be read: its layout matches none of the readable formats.",
    ),
    "layout": ("Aufbau", "Layout"),
    "layout_wide": ("eine Spalte je Jahr", "one column per year"),
    "layout_long": ("Spalten Land, Jahr, Wert", "columns country, year, value"),
    "country_column": ("Spalte mit dem Land", "Column with the country"),
    "year_column": ("Spalte mit dem Jahr", "Column with the year"),
    "value_column": ("Spalte mit dem Wert", "Column with the value"),
    "year_columns_found": ("{} Jahresspalten gefunden ({} bis {}).", "{} year columns found ({} to {})."),
    "import_columns": ("Zuordnung der Spalten ({} Zeilen)", "Column mapping ({} rows)"),
    "skip_rows": ("— Zeilen überspringen —", "— skip these rows —"),
    "unmatched_countries": ("{} Länder wurden nicht erkannt. Bitte zuordnen:", "{} countries were not recognised. Please assign them:"),
    "unknown_country": ("Land „{}“ unbekannt", "Unknown country “{}”"),
    "unmatched_breakdown": (
        "{} Werte der Untergliederung „{}“ gibt es nicht in der Datenbank; ihre Zeilen werden übersprungen. Bei Bedarf zuordnen:",
        "{} values of the breakdown “{}” are not in the database; their rows are skipped. Assign them if needed:",
    ),
    "unknown_breakdown_value": ("Untergliederungswert „{}“ unbekannt", "Unknown breakdown value “{}”"),
    "breakdown_from_column": ("aus einer Spalte der Datei", "from a column of the file"),
    "breakdown_column": ("Spalte mit dem Untergliederungswert", "Column with the breakdown value"),
    "unknown_year": ("Jahr „{}“ unbekannt", "Unknown year “{}”"),
    "import_origin": ("Herkunft der Daten", "Source of the data"),
    "origin_file": ("Datei", "File"),
    "origin_api": ("Schnittstelle", "API"),
    "api_provider": ("Anbieter", "Provider"),
    "api_search": ("Datensatz suchen", "Search dataset"),
    "api_search_placeholder": ("Stichwort oder Code, z. B. Bevölkerung", "Keyword or code, e.g. population"),
    "api_no_hits": ("Kein Datensatz gefunden.", "No dataset found."),
    "api_all": ("alle {}", "all {}"),
    "api_catalogue_title": ("Katalog: {} ({} Einträge)", "Catalogue: {} ({} entries)"),
    "api_topic": ("Thema", "Topic"),
    "api_topic_all": ("Alle Themen", "All topics"),
    "api_no_topic": ("Ohne Thema", "Without topic"),
    "api_topics": ("Themen des Anbieters", "The provider's topics"),
    "api_linked_filter": ("Indikator in der Datenbank", "Indicator in the database"),
    "api_linked_all": ("egal", "any"),
    "api_linked_yes": ("★ schon verknüpft", "★ already linked"),
    "api_linked_no": ("noch nicht verknüpft", "not linked yet"),
    "api_kind": ("Art", "Kind"),
    "api_kind_all": ("alle", "all"),
    "api_kind_dataset": ("Datensatz", "Dataset"),
    "api_kind_table": ("Tabelle", "Table"),
    "api_until": ("Daten bis mind.", "Data up to at least"),
    "api_hits": ("{} Treffer.", "{} hits."),
    "api_choose_hint": ("Zum Abrufen eine Zeile anklicken.", "Click a row to fetch it."),
    "api_choose_in_catalogue": (
        "Datensatz im Katalog rechts suchen und anklicken; hier lässt er sich dann eingrenzen und abrufen.",
        "Search the catalogue on the right and click a dataset; it can then be narrowed down and fetched here.",
    ),
    "api_chosen": ("Gewählter Datensatz", "Chosen dataset"),
    "api_col_code": ("Code", "Code"),
    "api_col_title": ("Titel", "Title"),
    "api_col_topic": ("Thema", "Topic"),
    "api_col_indicator": ("Unser Indikator", "Our indicator"),
    "api_col_period": ("Zeitraum", "Period"),
    "api_col_values": ("Werte", "Values"),
    "api_col_updated": ("Stand", "Updated"),
    # the readable files, shown before a file is chosen
    "fmt_title": ("Welche Dateien lassen sich importieren?", "Which files can be imported?"),
    "fmt_intro": (
        "Die Art der Datei wird beim Hochladen erkannt. Dateien der Anbieter bringen ihre Datenreihen mit Bezeichnungen und Kennzeichen mit.",
        "The kind of file is recognised on upload. Files from the providers bring their series with labels and flags.",
    ),
    "fmt_source": ("Herkunft", "Source"),
    "fmt_formats": ("Formate", "Formats"),
    "fmt_where": ("So bekommen Sie die Datei", "How to get the file"),
    "fmt_own": ("Eigene Tabellen", "Own tables"),
    "fmt_own_formats": (
        "CSV (Trennzeichen ; , oder Tab, .csv/.txt), Excel (.xlsx, .xls); eine Spalte je Jahr oder eine Zeile je Wert",
        "CSV (separator ; , or tab, .csv/.txt), Excel (.xlsx, .xls); one column per year or one row per value",
    ),
    "fmt_own_where": (
        "Eine Länderspalte (ISO-Code oder Name) und Jahre mit Werten; Indikator, Quelle und Lizenz wählen Sie links.",
        "A country column (ISO code or name) and years with values; choose indicator, source and licence on the left.",
    ),
    "fmt_eurostat_formats": (
        "TSV (auch .tsv.gz), SDMX-CSV 1.0 und 2.0, JSON-stat, SDMX-ML 2.1 und 3.0, Excel (.xlsx) mit Codes",
        "TSV (also .tsv.gz), SDMX-CSV 1.0 and 2.0, JSON-stat, SDMX-ML 2.1 and 3.0, Excel (.xlsx) with codes",
    ),
    "fmt_eurostat_where": (
        "Data Browser (ec.europa.eu/eurostat/databrowser): Download; für Excel vorher unter Anzeigeeinstellungen die Codes einschalten",
        "Data Browser (ec.europa.eu/eurostat/databrowser): Download; for Excel turn on the codes under Display settings first",
    ),
    "fmt_oecd_formats": (
        "SDMX-CSV, mit oder ohne Bezeichnungen; Table in Excel mit Labels „Both“ oder „Identifier“; SDMX-ML 2.1 und 3.0, "
        "SDMX-JSON 1.0 und 2.0 der Schnittstelle",
        "SDMX-CSV, with or without labels; Table in Excel with Labels \"Both\" or \"Identifier\"; SDMX-ML 2.1 and 3.0, "
        "SDMX-JSON 1.0 and 2.0 from the API",
    ),
    "fmt_oecd_where": (
        "Data Explorer (data-explorer.oecd.org): Download → Table in CSV, Full data in CSV oder Table in Excel",
        "Data Explorer (data-explorer.oecd.org): Download → Table in CSV, Full data in CSV or Table in Excel",
    ),
    "fmt_worldbank_formats": (
        "CSV, ZIP oder Excel (.xls) einer Indikatorseite, DataBank-CSV oder -Excel, JSON der Schnittstelle, "
        "Massendownload der WDI (WDI_CSV.zip)",
        "CSV, ZIP or Excel (.xls) of an indicator page, DataBank CSV or Excel, API JSON, WDI bulk download (WDI_CSV.zip)",
    ),
    "fmt_worldbank_where": (
        "data.worldbank.org: Indikatorseite → Download → CSV; databank.worldbank.org: Download options → CSV; "
        "datacatalog.worldbank.org: World Development Indicators → CSV",
        "data.worldbank.org: indicator page → Download → CSV; databank.worldbank.org: Download options → CSV; "
        "datacatalog.worldbank.org: World Development Indicators → CSV",
    ),
    "fmt_imf_formats": (
        "CSV (eine Zeitreihe je Zeile), SDMX-CSV 1.0 und 2.0, SDMX-ML 2.1 und 3.0, SDMX-JSON",
        "CSV (one time series per row), SDMX-CSV 1.0 and 2.0, SDMX-ML 2.1 and 3.0, SDMX-JSON",
    ),
    "fmt_imf_where": (
        "data.imf.org: Datensatz → Download → CSV (Timeseries per row) oder SDMX 2.1/3.0 → SDMX-CSV, SDMX-ML oder SDMX-JSON",
        "data.imf.org: dataset → Download → CSV (Timeseries per row) or SDMX 2.1/3.0 → SDMX-CSV, SDMX-ML or SDMX-JSON",
    ),
    "fmt_ilo_formats": (
        "CSV des Bulk-Downloads (auch .csv.gz, TSV, CSV mit ;, mit Codes, gern mit Bezeichnungen), JSON, Excel (.xlsx), SDMX-CSV 1.0 und 2.0, SDMX-ML, SDMX-JSON",
        "CSV of the bulk download (also .csv.gz, TSV, CSV with ;, with codes, optionally with labels), JSON, Excel (.xlsx), SDMX-CSV 1.0 and 2.0, SDMX-ML, SDMX-JSON",
    ),
    "fmt_ilo_where": (
        "ilostat.ilo.org: Daten → Bulk-Download oder Datenkatalog (Download mit Codes); data.ilo.org: Download → CSV",
        "ilostat.ilo.org: Data → Bulk download or data catalogue (download with codes); data.ilo.org: Download → CSV",
    ),
    "fmt_fao_formats": (
        "CSV oder XLS der Website, Massendownload als ZIP oder CSV (normalisiert oder breit), auch die Handelsmatrizen",
        "website CSV or XLS, bulk download as ZIP or CSV (normalized or wide), the trade matrices too",
    ),
    "fmt_fao_where": (
        "FAOSTAT (www.fao.org/faostat): Daten → Bereich → Download data → CSV oder XLS; Bulk Downloads → All Data (Normalized)",
        "FAOSTAT (www.fao.org/faostat): Data → domain → Download data → CSV or XLS; Bulk Downloads → All Data (Normalized)",
    ),
    "fmt_who_formats": (
        "CSV einer Indikatorseite von data.who.int, JSON der GHO-Schnittstelle (OData)",
        "CSV of a data.who.int indicator page, GHO API JSON (OData)",
    ),
    "fmt_who_where": (
        "data.who.int: Indikatorseite → Download; ghoapi.azureedge.net/api/<Code>: Antwort speichern",
        "data.who.int: indicator page → Download; ghoapi.azureedge.net/api/<code>: save the answer",
    ),
    "fmt_after": (
        "Ohne Datei geht es auch: Im Reiter „Schnittstelle“ werden die Daten direkt bei Eurostat, der OECD, der Weltbank, dem IWF, der ILO, der FAO oder der WHO abgerufen.",
        "It also works without a file: the “API” tab fetches the data directly from Eurostat, the OECD, the World Bank, the IMF, the ILO, the FAO or the WHO.",
    ),
    "api_missing_source": ("Die Datenbank kennt {} nicht als Quelle.", "The database doesn't have {} as a source."),
    "api_missing_licence": ("Die Datenbank kennt die Lizenz „{}“ nicht.", "The database doesn't have the licence “{}”."),
    "api_missing_choose": ("Bitte wählen; leer heißt: wie im Vorjahr.", "Please choose; empty means: as the previous year."),
    "api_since": ("Ab Jahr (leer = alle)", "From year (empty = all)"),
    "api_estimate": ("Höchstens etwa {} Werte.", "At most about {} values."),
    "api_estimate_series": ("{} Zeitreihen, also höchstens so viele Werte je Jahr.", "{} series, so at most that many values per year."),
    "api_estimate_large": (
        "Höchstens etwa {} Werte – so große Abfragen beantworten die Anbieter oft nicht direkt. Bitte weiter eingrenzen.",
        "At most about {} values – providers often don't answer such large requests directly. Please narrow it down.",
    ),
    "api_fetch": ("Daten abrufen", "Fetch data"),
    "api_fetching": ("Rufe {} von {} ab …", "Fetching {} from {} …"),
    "api_error": ("{} hat die Anfrage nicht beantwortet: {}", "{} did not answer the request: {}"),
    "api_format_changed": (
        "Die Antwort von {} lässt sich nicht lesen – vermutlich hat der Anbieter seine Schnittstelle geändert. "
        "Diese Daten kann der Import erst nach einer Anpassung wieder übernehmen; alles andere funktioniert weiter. ({})",
        "The answer from {} can't be read – the provider has probably changed its API. The import can only take these "
        "data again after an adjustment; everything else keeps working. ({})",
    ),
    "api_missing_refs": (
        "{} Indikatoren verweisen auf Datensätze, die es im Katalog von {} nicht (mehr) gibt",
        "{} indicators refer to datasets that are not (or no longer) in the catalogue of {}",
    ),
    "api_missing_refs_hint": (
        "Der Anbieter hat sie umbenannt oder eingestellt. Suchen Sie den Nachfolger im Katalog und verknüpfen Sie den Indikator nach dem Abruf neu.",
        "The provider has renamed or withdrawn them. Look for the successor in the catalogue and link the indicator again after fetching.",
    ),
    "drift_title": ("Der Anbieter hat den Datensatz geändert:", "The provider has changed the dataset:"),
    "drift_renamed_dimension": (
        "{0}: Die Dimension „{1}“ heißt jetzt „{3}“ – beim Import angepasst.",
        "{0}: the dimension “{1}” is now called “{3}” – adjusted in the import.",
    ),
    "drift_renamed_code": (
        "{0}: Der Code „{2}“ in „{1}“ heißt jetzt „{3}“ – beim Import angepasst.",
        "{0}: the code “{2}” in “{1}” is now “{3}” – adjusted in the import.",
    ),
    "drift_gone_dimension": (
        "{0}: Die Dimension „{1}“ gibt es nicht mehr; „{1}={2}“ bleibt beim Import unberücksichtigt.",
        "{0}: the dimension “{1}” no longer exists; “{1}={2}” is left out in the import.",
    ),
    "drift_gone_code": (
        "{0}: Den Code „{2}“ in „{1}“ gibt es nicht mehr – die Reihe des Indikators wird nicht gefunden.",
        "{0}: the code “{2}” in “{1}” no longer exists – the indicator's series is not found.",
    ),
    "drift_adjusted_hint": (
        "Die Kennung bei der Quelle in der Datenbank bleibt, wie sie ist; der Import übersetzt sie.",
        "The code at the source in the database stays as it is; the import translates it.",
    ),
    "drift_broken_hint": (
        "Bitte die passende Reihe wählen und den Indikator nach dem Abruf neu verknüpfen.",
        "Please choose the matching series and link the indicator again after fetching.",
    ),
    "provider_structure_changed_note": (
        "Die Daten haben andere Dimensionen als die Beschreibung des Datensatzes – der Anbieter ändert ihn vermutlich gerade. Auswahl und Vorschau bitte besonders prüfen.",
        "The data have other dimensions than the dataset's description – the provider is probably changing it. Please check the selection and preview carefully.",
    ),
    "api_too_large": (
        "Die Auswahl ist zu groß für {}. Bitte weitere Dimensionen oder die Jahre eingrenzen. ({})",
        "The selection is too large for {}. Please narrow down more dimensions or the years. ({})",
    ),
    "api_no_indicator": (
        "Kein Indikator verweist auf diese Reihe. Wählen Sie den Indikator, für den {1} sie liefert: "
        "Seine Kennung bei der Quelle wird auf „{0}“ gesetzt, danach wird er bei jedem Abruf erkannt. "
        "Oder legen Sie einen neuen Indikator an.",
        "No indicator refers to this series. Choose the indicator {1} delivers it for: "
        "its code at the source is set to “{0}”, so it is recognised in every later fetch. "
        "Or create a new indicator.",
    ),
    "api_link": ("Indikator verknüpfen", "Link indicator"),
    "wizard_offer": ("Gibt es den Indikator noch nicht?", "The indicator doesn't exist yet?"),
    "wizard_offer_file": ("Kein passender Indikator für diese Reihe?", "No indicator fits this series?"),
    "wizard_open": ("Neuen Indikator anlegen …", "Create new indicator …"),
    "wizard_title": ("Neuen Indikator anlegen", "Create new indicator"),
    "wizard_step_names": ("Bezeichnung", "Names"),
    "wizard_step_placement": ("Thema und Untergliederung", "Topic and breakdown"),
    "wizard_step_unit": ("Einheit und Darstellung", "Unit and display"),
    "wizard_step_reference": ("Kennung und Überblick", "Code and overview"),
    "wizard_optional": ("(optional)", "(optional)"),
    "wizard_legend": (
        "* Pflichtangabe. Felder mit „(optional)“ dürfen leer bleiben. Vorschläge stammen aus den Daten von {}.",
        "* Required. Fields marked “(optional)” may stay empty. Suggestions come from the data of {}.",
    ),
    "wizard_name_de": ("Name (Deutsch)", "Name (German)"),
    "wizard_name_en": ("Name (Englisch)", "Name (English)"),
    "wizard_beschreibung_de": ("Beschreibung (Deutsch)", "Description (German)"),
    "wizard_beschreibung_en": ("Beschreibung (Englisch)", "Description (English)"),
    "wizard_theme": ("Thema", "Topic"),
    "wizard_new_theme": ("＋ Neues Thema …", "＋ New topic …"),
    "wizard_theme_de": ("Name des neuen Themas (Deutsch)", "Name of the new topic (German)"),
    "wizard_theme_en": ("Name des neuen Themas (Englisch)", "Name of the new topic (English)"),
    "wizard_theme_colour": ("Farbe des Themas", "Colour of the topic"),
    "wizard_colour_hint": ("Als #rrggbb, z. B. #3366cc; leer = grau.", "As #rrggbb, e.g. #3366cc; empty = grey."),
    "wizard_breakdown": ("Untergliederung", "Breakdown"),
    "wizard_no_breakdown": ("keine", "none"),
    "wizard_breakdown_hint": (
        "{} liefert die Werte je „{}“: Mit einer Untergliederung wird jeder davon ein eigener Wert, z. B. je Partnerland.",
        "{} delivers the values per “{}”: with a breakdown each of them becomes a value of its own, e.g. per partner country.",
    ),
    "wizard_unit": ("Einheit", "Unit"),
    "wizard_new_unit": ("＋ Neue Einheit …", "＋ New unit …"),
    "wizard_unit_hint": ("Einheit bei {}: {}", "Unit at {}: {}"),
    "wizard_unit_de": ("Symbol der neuen Einheit (Deutsch)", "Symbol of the new unit (German)"),
    "wizard_unit_en": ("Symbol der neuen Einheit (Englisch)", "Symbol of the new unit (English)"),
    "wizard_unit_factor": ("Faktor zur Basiseinheit", "Factor to the base unit"),
    "wizard_unit_factor_hint": ("z. B. 1000000 für Mio. Personen zu Personen; leer = 1.", "e.g. 1000000 for million persons to persons; empty = 1."),
    "wizard_unit_base": ("Basiseinheit", "Base unit"),
    "wizard_no_base": ("keine", "none"),
    "wizard_decimals": ("Nachkommastellen", "Decimal places"),
    "wizard_decimals_hint": ("Vorschlag nach den Werten der Reihe.", "Suggested from the series' values."),
    "wizard_factor": ("Faktor des Indikators", "Factor of the indicator"),
    "wizard_factor_hint": (
        "Damit wird jeder gespeicherte Wert multipliziert, meist 1. Nicht zu verwechseln mit dem Umrechnungsfaktor des Imports.",
        "Every stored value is multiplied by it, usually 1. Not the same as the import's conversion factor.",
    ),
    "wizard_reference": ("Kennung bei der Quelle", "Code at the source"),
    "wizard_reference_hint": (
        "Daran wird der Indikator bei jedem Abruf von {} erkannt. Leer lassen nur, wenn er nicht automatisch gefunden werden soll.",
        "The indicator is recognised by it in every fetch from {}. Leave empty only if it should not be found automatically.",
    ),
    "wizard_summary": ("Überblick", "Overview"),
    "wizard_new_marker": ("neu", "new"),
    "wizard_back": ("Zurück", "Back"),
    "wizard_next": ("Weiter", "Next"),
    "wizard_create": ("Indikator anlegen", "Create indicator"),
    "wizard_created": ("Indikator „{}“ angelegt.", "Indicator “{}” created."),
    "wizard_required": ("Pflichtangabe, bitte ausfüllen.", "Required, please fill in."),
    "wizard_taken": ("Diesen Namen gibt es schon.", "This name exists already."),
    "wizard_bad_colour": ("Farbe als #rrggbb angeben, z. B. #3366cc.", "Give the colour as #rrggbb, e.g. #3366cc."),
    "wizard_bad_number": ("Bitte eine Zahl eingeben.", "Please enter a number."),
    "wizard_bad_decimals": ("Eine ganze Zahl von 0 bis 255.", "A whole number from 0 to 255."),
    "wizard_too_long": ("Höchstens 128 Zeichen.", "At most 128 characters."),
    "api_link_replaces": ("Ersetzt die bisherige Kennung „{}“.", "Replaces the previous code “{}”."),
    "api_linked": ("„{}“ ist jetzt mit {} verknüpft.", "“{}” is now linked to {}."),
    "api_footnotes_from_flags": ("Fußnoten aus den Kennzeichen", "footnotes from the flags"),
    "api_empty": ("Für diese Auswahl hat {} keine Werte.", "{} has no values for this selection."),
    # a bulk archive too large to read whole (WDI_CSV.zip, FAOSTAT's trade matrices)
    "bulk_title": ("Große Datei: Auswahl", "Large file: selection"),
    "bulk_intro": (
        "Dieser Massendownload von {0} ist zu groß, um ihn ganz zu lesen ({1} MB Daten). Wählen Sie, was gelesen "
        "werden soll; dafür wird die Datei einmal durchgelesen (etwa {2} s).",
        "This bulk download from {0} is too large to be read whole ({1} MB of data). Choose what to read; for that the "
        "file is read through once (about {2} s).",
    ),
    "bulk_file": (
        "{0}: Massendownload {1} ({2}) mit {3}. Zu groß, um ihn ganz zu lesen: Wählen Sie links, was gelesen werden soll.",
        "{0}: bulk download {1} ({2}) with {3}. Too large to read whole: choose on the left what to read.",
    ),
    "bulk_choose": ("{} wählen …", "Choose {} …"),
    "bulk_choose_first": ("Bitte zuerst wählen: {}.", "Please choose first: {}."),
    "bulk_estimate": ("Höchstens etwa {} Werte.", "At most about {} values."),
    "bulk_estimate_large": (
        "Etwa {} Werte – mehr als {} werden nicht übernommen. Bitte weiter eingrenzen.",
        "About {} values – more than {} are not taken. Please narrow it down.",
    ),
    "bulk_read": ("Auswahl lesen", "Read selection"),
    "bulk_reading": ("Lese die Auswahl aus {} …", "Reading the selection from {} …"),
    "bulk_empty": ("Für diese Auswahl hat die Datei keine Werte.", "The file has no values for this selection."),
    "bulk_too_large": (
        "Die Auswahl hat mehr als {} Werte. Bitte weitere Dimensionen oder die Jahre eingrenzen.",
        "The selection has more than {} values. Please narrow down more dimensions or the years.",
    ),
    "progress_download": ("{0} MB heruntergeladen ({1} %)", "{0} MB downloaded ({1} %)"),
    "progress_read": ("{1} % der Datei durchgesehen", "{1} % of the file looked through"),
    "provider_fetched": ("abgerufen über die Schnittstelle", "fetched through the API"),
    "provider_file": ("{0}: Datensatz {1} ({2}), {3} Werte", "{0}: dataset {1} ({2}), {3} values"),
    "provider_updated": ("Stand der Daten: {}", "Last data update: {}"),
    "provider_fixed": ("Nur ein Wert in der Datei: {}", "Only one value in the file: {}"),
    "provider_not_annual_note": (
        "Die Datei enthält auch unterjährige Werte; übernommen werden nur Jahreswerte.",
        "The file also holds sub-annual values; only annual values are taken over.",
    ),
    "provider_breakdown_dimension": ("Dimension für die Untergliederung", "Dimension for the breakdown"),
    "provider_factor": ("Umrechnungsfaktor", "Conversion factor"),
    "provider_flags": ("Kennzeichen als Fußnote", "Flags as footnotes"),
    "provider_no_footnote": ("keine Fußnote", "no footnote"),
    "provider_flag": ("Kennzeichen", "Flag"),
    "provider_aggregate": ("Ländergruppe oder Region, nicht übernommen", "country group or region, not taken over"),
    "provider_unknown_country": ("Land nicht in der Datenbank, nicht übernommen", "country not in the database, not taken over"),
    "provider_unmatched": (
        "{} Länder der Datei gibt es nicht in der Datenbank; sie werden übersprungen. Bei Bedarf zuordnen:",
        "{} countries of the file are not in the database; they are skipped. Assign them if needed:",
    ),
    "provider_unknown_breakdown": (
        "„{}“ ist kein Wert der Untergliederung, nicht übernommen", "“{}” is not a value of the breakdown, not taken over",
    ),
    "provider_not_annual": ("kein Jahreswert, nicht übernommen", "not an annual value, not taken over"),
    "provider_reference": (
        "Tipp: Mit „{}“ als Kennung bei der Quelle des Indikators ist diese Auswahl beim nächsten Import voreingestellt.",
        "Tip: with “{}” as the indicator's code at the source, this choice is preset in the next import.",
    ),
    "provider_factor_hint": (
        "Die Werte in der Datenbank sind etwa das {}-Fache der Werte in der Datei – wohl eine andere Einheit.",
        "The values in the database are about {} times those in the file – probably a different unit.",
    ),
    "provider_factor_apply": ("Faktor {} übernehmen", "Use factor {}"),
    "import_jump": ("⚠ großer Sprung zum Vorjahr ({})", "⚠ large jump on previous year ({})"),
    "status_new": ("neu", "new"),
    "status_unchanged": ("unverändert", "unchanged"),
    "status_skipped": ("übersprungen", "skipped"),
    "status_error": ("Fehler", "error"),
    "import_warnings": ("Hinweise", "Warnings"),
    "file_row": ("Zeile", "Row"),
    "in_file": ("In der Datei", "In the file"),
    "old_value": ("Bisher", "Before"),
    "new_value": ("Neu", "New"),
    "note": ("Hinweis", "Note"),
    "import_apply": ("{} Werte übernehmen", "Apply {} values"),
    # bulk editing
    "from_year": ("Von Jahr", "From year"),
    "to_year": ("Bis Jahr", "To year"),
    "only_without_source": ("Nur Werte ohne Quelle", "Only values without source"),
    "select_all": ("Alle auswählen", "Select all"),
    "grid_summary": ("Zeilen {start} bis {end} von {total}", "Rows {start} to {end} of {total}"),
    "file_browse": ("Datei wählen …", "Choose file …"),
    "file_none": ("Keine Datei", "No file"),
    "action": ("Aktion", "Action"),
    "add_to_selected": ("zu den ausgewählten Werten hinzufügen", "add to the selected values"),
    "remove_from_selected": ("bei den ausgewählten Werten entfernen", "remove from the selected values"),
    "what": ("Was", "What"),
    "entry": ("Eintrag", "Entry"),
    "apply": ("Anwenden", "Apply"),
    "selected_count": ("{} von {} Werten ausgewählt.", "{} of {} values selected."),
    "select_rows_and_entry": ("Bitte Werte und einen Eintrag auswählen.", "Please select values and an entry."),
    "confirm_bulk_add": ("„{}“ ({}) zu {} Werten hinzufügen?", "Add “{}” ({}) to {} values?"),
    "confirm_bulk_remove": ("„{}“ ({}) bei {} Werten entfernen?", "Remove “{}” ({}) from {} values?"),
    "bulk_added": ("Bei {} Werten hinzugefügt, {} hatten es schon.", "Added to {} values, {} already had it."),
    "bulk_removed": ("Bei {} Werten entfernt.", "Removed from {} values."),
    # checks
    "check_kinds": ("Prüfungen", "Checks"),
    "thresholds": ("Schwellenwerte", "Thresholds"),
    "th_jump_percent": ("Sprung ab … % zum Vorjahr", "Jump from … % on previous year"),
    "th_jump_points": ("Bei Quoten: Sprung ab … Prozentpunkten", "For rates: jump from … percentage points"),
    "th_outlier_z": ("Ausreißer ab z-Wert", "Outlier from z-score"),
    "th_provisional": ("Vorläufig seit mehr als … Monaten", "Provisional for more than … months"),
    "th_own_none": ("Alle Indikatoren nutzen diese Schwellen.", "All indicators use these thresholds."),
    "th_own_edit": ("Schwellen je Indikator …", "Thresholds per indicator …"),
    "th_own_title": ("Schwellen je Indikator", "Thresholds per indicator"),
    "th_own_hint": (
        "Ab welcher Abweichung zum Vorjahr ein Wert geprüft werden muss. Leere Felder nutzen die allgemeine Schwelle. "
        "Gilt für Prüfliste, Startseite, Werte erfassen und Import und wird in diesem Browser für Ihr Konto gespeichert.",
        "From which deviation on the previous year a value needs checking. Empty fields use the general threshold. "
        "Applies to the check list, start page, value entry and import and is remembered in this browser for your account.",
    ),
    "th_measured": ("Abweichung in", "Deviation in"),
    "th_unit_percent": ("%", "%"),
    "th_unit_points": ("Prozentpunkten", "percentage points"),
    "th_general": ("Allgemein", "General"),
    "th_own": ("Eigene Schwelle", "Own threshold"),
    "th_own_reset": ("Alle zurücksetzen", "Reset all"),
    "days_provisional": ("seit {} Tagen vorläufig", "provisional for {} days"),
    "allowed_decimals": ("erlaubt: {} Nachkommastellen", "allowed: {} decimal places"),
    "check": ("Prüfung", "Check"),
    "detail": ("Befund", "Finding"),
    "checks_hint": ("Einen Befund auswählen, um ihn anzusehen oder zu korrigieren.", "Select a finding to look at it or correct it."),
    "show_in_explorer": ("Im Daten-Explorer ansehen", "Show in the data explorer"),
    "correct_value": ("Wert korrigieren", "Correct the value"),
    "sort": ("Sortierung", "Sort order"),
    "sort_name": ("nach Name", "by name"),
    "sort_gaps": ("nach Anzahl Lücken", "by number of gaps"),
    "coverage_summary": ("Fehlend: {} · vollständig: {} von {} Ländern", "Missing: {} · complete: {} of {} countries"),
    "available": ("vorhanden", "available"),
    "missing": ("fehlt", "missing"),
    "reported_share": ("Anteil\ngemeldet", "share\nreported"),
    "status_hint": (
        "Vollständig: mindestens {} % der Länder haben das Jahr {} gemeldet. Teilweise: einige fehlen noch. Im Rückstand: deutlich zu wenige.",
        "Complete: at least {} % of countries have reported the year {}. Partly: some are still missing. Behind: far too few.",
    ),
    "light_green": ("vollständig", "complete"),
    "light_yellow": ("teilweise", "partly"),
    "light_red": ("im Rückstand", "behind"),
    "topic": ("Thema", "Topic"),
    "latest_year": ("Neuestes Jahr", "Latest year"),
    "reported_latest": ("gemeldet (neuestes Jahr)", "reported (latest year)"),
    "expected_year": ("Erwartetes Jahr", "Expected year"),
    "reported_expected": ("gemeldet (erwartetes Jahr)", "reported (expected year)"),
    "enter_year": ("Werte für {} erfassen", "Enter values for {}"),
    "light": ("Stand", "Status"),
    # changes
    "from_date": ("Von", "From"),
    "to_date": ("Bis", "To"),
    "person": ("Person", "Person"),
    "everyone": ("alle", "everyone"),
    "areas": ("Bereiche", "Areas"),
    "help_open": ("Erklärung: {}", "Explanation: {}"),
    "help_close": ("Schließen", "Close"),
    "feed_level": ("Ebene", "Level"),
    "level_all": ("Alle Änderungen", "All changes"),
    "level_values": ("Einzelne Werte", "Single values"),
    "level_indicators": ("Je Indikator zusammengefasst", "Summarised per indicator"),
    "level_master": ("Stammdaten (Länder, Indikatoren, Quellen …)", "Master data (countries, indicators, sources …)"),
    "level_values_hint": (
        "Jede Änderung an einem Wert und an seinen Quellen, Lizenzen und Fußnoten einzeln.",
        "Every change of a value and of its sources, licences and footnotes on its own.",
    ),
    "level_indicators_hint": (
        "Änderungen an Werten je Person, Tag und Indikator in einer Zeile, dazu Änderungen an den Indikatoren selbst.",
        "Changes of values per person, day and indicator in one line, plus changes of the indicators themselves.",
    ),
    "ev_grouped_values": ("{0} hat {1} Werte von „{2}“ {3}{4}.", "{0} {3} {1} values of “{2}”{4}."),
    "ev_grouped_links": ("{0} hat {1} Verknüpfungen „{2}“ bei „{3}“ {4}.", "{0} {4} {1} links “{2}” for “{3}”."),
    "grouped_extent": (" ({} Länder, {})", " ({} countries, {})"),
    "grouped_extent_one": (" (1 Land, {})", " (1 country, {})"),
    "grouped_created": ("angelegt", "created"),
    "grouped_changed": ("geändert", "changed"),
    "grouped_deleted": ("gelöscht", "deleted"),
    "grouped_restored": ("wiederhergestellt", "restored"),
    "feed_count": ("{} Änderungen vom {} bis {}.", "{} changes from {} to {}."),
    "state_1": ("Stand 1", "State 1"),
    "state_2": ("Stand 2", "State 2"),
    "compare_hint": ("Verglichen wird der Stand am Ende des jeweiligen Tages.", "Compares the state at the end of each day."),
    "diff_new": ("neu", "new"),
    "diff_changed": ("geändert", "changed"),
    "diff_removed": ("entfernt", "removed"),
    "difference": ("Differenz", "Difference"),
    "compare_summary": (
        "Zwischen {} und {}: {} neue, {} geänderte und {} entfernte Werte.",
        "Between {} and {}: {} new, {} changed and {} removed values.",
    ),
    "download_excel": ("Als Excel herunterladen", "Download as Excel"),
    # restore
    "restore": ("Wiederherstellen", "Restore"),
    "restore_version": ("Diese Version wiederherstellen", "Restore this version"),
    "restore_hint": ("Eine ältere Version auswählen, um sie wiederherzustellen.", "Select an older version to restore it."),
    "restored": ("Wiederhergestellt.", "Restored."),
    "restored_as_new": (
        "Als neuer Eintrag #{} wiederhergestellt, mit {} Verknüpfungen. Der Verlauf des gelöschten Eintrags bleibt erhalten.",
        "Restored as new entry #{}, with {} links. The history of the deleted entry is kept.",
    ),
    # export
    "layout_countries_years": ("Länder in Zeilen, Jahre in Spalten", "Countries in rows, years in columns"),
    "layout_years_countries": ("Jahre in Zeilen, Länder in Spalten", "Years in rows, countries in columns"),
    "export_hint": ("Indikatoren auswählen; jeder Indikator wird ein eigenes Tabellenblatt.", "Choose indicators; each indicator becomes its own sheet."),
    "export_preview": ("Vorschau des ersten von {} Tabellenblättern.", "Preview of the first of {} sheets."),
    # users
    "users_hint": (
        "Datenbank-Benutzer anlegen, sperren und ihre Rolle ändern. Nur lesen: ansehen; schreiben: auch erfassen; Vollzugriff: alle Rechte auf intstat2. Diese Seite steht nur Konten mit dem Recht CREATE USER (z. B. root) zur Verfügung.",
        "Create and lock database users and change their role. Read only: view; write: also enter data; full access: all rights on intstat2. This page is only available to accounts with the CREATE USER right (e.g. root).",
    ),
    "users_select": ("Einen Benutzer auswählen, um ihn zu bearbeiten.", "Select a user to edit them."),
    "users_self": ("Das eigene Konto kann hier nicht gesperrt oder herabgestuft werden.", "Your own account cannot be locked or demoted here."),
    "role": ("Rolle", "Role"),
    "locked": ("Gesperrt", "Locked"),
    "change_role": ("Rolle ändern", "Change role"),
    "new_password": ("Neues Passwort", "New password"),
    "reset_password": ("Passwort setzen", "Set password"),
    "lock": ("Sperren", "Lock"),
    "unlock": ("Entsperren", "Unlock"),
    "new_user": ("Neuer Benutzer", "New user"),
    "create_user": ("Benutzer anlegen", "Create user"),
    "password_too_short": ("Das Passwort muss mindestens {} Zeichen lang sein.", "The password must be at least {} characters long."),
    "invalid_user_name": ("Benutzernamen dürfen nur Buchstaben, Ziffern, Punkt, Binde- und Unterstrich enthalten.", "User names may only contain letters, digits, dot, hyphen and underscore."),
    "user_exists": ("Den Benutzer „{}“ gibt es schon.", "The user “{}” already exists."),
    "user_created": ("Benutzer „{}“ angelegt.", "User “{}” created."),
    "role_changed": ("Rolle von „{}“ geändert.", "Role of “{}” changed."),
    "password_reset": ("Passwort von „{}“ gesetzt.", "Password of “{}” set."),
    "locked_now": ("„{}“ ist jetzt gesperrt.", "“{}” is now locked."),
    "unlocked": ("„{}“ ist wieder entsperrt.", "“{}” is unlocked again."),
    # time-lapse
    "nav_timelapse": ("Zeitraffer", "Time-lapse"),
    "tl_hint": (
        "Jedes Land ist eine Blase. Mit ▶ laufen die Jahre ab. Ein Klick auf eine Blase zeigt den Weg des Landes "
        "durch die Jahre; die Kontinente in der Legende lassen sich ein- und ausblenden.",
        "Every country is a bubble. ▶ plays through the years. Click a bubble to see the country's path through "
        "the years; click a continent in the legend to hide or show it.",
    ),
    "tl_x": ("Waagerechte Achse", "Horizontal axis"),
    "tl_y": ("Senkrechte Achse", "Vertical axis"),
    "tl_size": ("Blasengröße", "Bubble size"),
    "tl_same_size": ("alle gleich groß", "all the same size"),
    "tl_log": ("logarithmisch", "logarithmic"),
    "tl_group": ("Ländergruppe hervorheben", "Highlight country group"),
    "tl_to_explorer": ("Ausgewählte Länder im Explorer zeigen", "Show selected countries in the explorer"),
    "tl_choose_first": (
        "Klicken Sie zuerst auf eine oder mehrere Blasen oder wählen Sie eine Ländergruppe.",
        "First click one or more bubbles or choose a country group.",
    ),
    "tl_empty": ("Für diese Indikatoren gibt es keine gemeinsamen Werte.", "These indicators have no values in common."),
    "tl_versus": ("im Verhältnis zu", "against"),
    "tl_subtitle": ("{} Länder, {} bis {}", "{} countries, {} to {}"),
    "tl_play": ("Abspielen", "Play"),
    "tl_pause": ("Anhalten", "Pause"),
    "tl_clear": ("Auswahl aufheben", "Clear selection"),
    "tl_search": ("Land suchen …", "Find a country …"),
    "tl_between": ("zwischen zwei Jahren geschätzt", "estimated between two years"),
    # data navigator
    "nav_navigator": ("Datennavigator", "Data navigator"),
    "nav_hint": (
        "Das Diagramm zeigt alle Tabellen und wie sie zusammenhängen. Klicken Sie auf eine Tabelle, um ihre Einträge "
        "zu sehen und nach ihnen zu filtern. Ein Filter wirkt über die Linien auf alle anderen Tabellen.",
        "The diagram shows every table and how they are connected. Click a table to see its entries and filter by "
        "them. A filter reaches all other tables along the lines.",
    ),
    "nav_filters": ("Filter", "Filters"),
    "nav_no_filters": ("Noch kein Filter gesetzt.", "No filter set yet."),
    "nav_clear_filters": ("Alle Filter entfernen", "Remove all filters"),
    "nav_remove_filter": ("Filter entfernen", "Remove filter"),
    "nav_years": ("Jahre der Werte", "Years of the values"),
    "nav_entries": ("Einträge: {}", "Entries: {}"),
    "nav_count": ("{} von {}", "{} of {}"),
    "nav_rows": ("Passend zur Auswahl: {}", "Matching the selection: {}"),
    "nav_rows_capped": ("Die ersten {} werden aufgelistet.", "The first {} are listed."),
    "nav_only": ("Nur diese Einträge", "Only these entries"),
    "nav_only_placeholder": ("alle", "all"),
    "nav_daten_hint": (
        "Werte filtern Sie über die Jahre oder über die anderen Tabellen.",
        "Filter values by year or through the other tables.",
    ),
    "nav_row_hint": (
        "Klicken Sie auf eine Zeile, um den Eintrag mit allem Verknüpften zu sehen.",
        "Click a row to see the entry with everything linked to it.",
    ),
    "nav_label": ("Bezeichnung", "Label"),
    "nav_to_explorer": ("Im Explorer zeigen", "Show in explorer"),
    "nav_to_export": ("Als Excel exportieren", "Export to Excel"),
    "nav_need_indicator": ("Zur Auswahl gehören keine Indikatoren.", "The selection contains no indicators."),
    "nav_back": ("← Zur Übersicht", "← Overview"),
    "nav_use_filter": ("Als Filter verwenden", "Use as filter"),
    "nav_open_table": ("In Tabelle öffnen", "Open in table"),
    "nav_open_profile": ("Land im Überblick", "Country at a glance"),
    "nav_open_indicator": ("Indikator-Seite", "Indicator page"),
    "nav_record_hint": (
        "Im Diagramm stehen um den Eintrag herum alle verknüpften Einträge. Ein Klick auf einen davon geht dort weiter.",
        "The diagram shows every linked entry around this one. Click one of them to continue there.",
    ),
    "nav_more": ("+ {} weitere …", "+ {} more …"),
    "nav_none": ("keine", "none"),
    "nav_not_found": ("Dieser Eintrag ist nicht mehr vorhanden.", "This entry no longer exists."),
    "nav_fit": ("Ansicht einpassen", "Fit to view"),
    "nav_legend": (
        "Rot: gefiltert · blau umrandet: ausgewählt · blass: nichts passt · gestrichelt: Zuordnung (m:n). "
        "Ziehen verschiebt, das Mausrad zoomt.",
        "Red: filtered · blue outline: selected · faded: nothing matches · dashed: link table (m:n). "
        "Drag to move, use the mouse wheel to zoom.",
    ),
    "nav_legend_record": (
        "Oben: worauf der Eintrag verweist · unten: was auf ihn verweist und womit er verknüpft ist.",
        "Above: what the entry refers to · below: what refers to it and what it is linked with.",
    ),
    "nav_edge_fk": ("Jeder Eintrag in „{}“ verweist auf {} Eintrag in „{}“ ({}).", "Every entry in “{}” refers to {} entry in “{}” ({})."),
    "nav_exactly_one": ("genau einen", "exactly one"),
    "nav_at_most_one": ("höchstens einen", "at most one"),
    "nav_edge_mn": (
        "Einträge in „{}“ und „{}“ können beliebig verknüpft sein ({}).",
        "Entries in “{}” and “{}” can be linked freely ({}).",
    ),
    "nav_links": ("Verknüpfungen in der Auswahl: {}.", "Links in the selection: {}."),
}

# singular, readable names of columns and foreign keys (key without _de/_en)
COLUMN_NAMES: Dict[str, Tuple[str, str]] = {
    "name": ("Name", "Name"),
    "name_kurz": ("Kurzname", "Short name"),
    "symbol": ("Symbol", "Symbol"),
    "iso2": ("ISO-2-Code", "ISO 2 code"),
    "iso3": ("ISO-3-Code", "ISO 3 code"),
    "faktor": ("Faktor", "Factor"),
    "dezimalstellen": ("Dezimalstellen", "Decimal places"),
    "beschreibung": ("Beschreibung", "Description"),
    "quellen_indikatoren_id": ("Kennung bei der Quelle", "Code at the source"),
    "datum": ("Datum", "Date"),
    "wert": ("Wert", "Value"),
    "berechnet": ("Berechnet", "Calculated"),
    "url": ("Internetadresse", "Web address"),
    "extra_bedingungen": ("Zusätzliche Bedingungen", "Additional conditions"),
    "kuerzel": ("Kürzel", "Code"),
    "bezeichnung": ("Bezeichnung", "Description"),
    "farbe_r": ("Farbe Rot", "Colour red"),
    "farbe_g": ("Farbe Grün", "Colour green"),
    "farbe_b": ("Farbe Blau", "Colour blue"),
    "konfiguration": ("Konfiguration", "Configuration"),
    "oeffentlich": ("Öffentlich", "Public"),
    # foreign keys
    "basis_einheiten": ("Basiseinheit", "Base unit"),
    "laendernamen": ("Ländername", "Country name"),
    "laender": ("Land", "Country"),
    "indikatoren": ("Indikator", "Indicator"),
    "kontinente": ("Kontinent", "Continent"),
    "themen": ("Thema", "Topic"),
    "einheiten": ("Einheit", "Unit"),
    "daten": ("Wert", "Value"),
    "quellen": ("Quelle", "Source"),
    "lizenzen": ("Lizenz", "Licence"),
    "metadaten": ("Fußnote", "Footnote"),
    "laendergruppen": ("Ländergruppe", "Country group"),
    "untergliederungen": ("Untergliederung", "Breakdown"),
    "untergliederungswerte": ("Untergliederungswert", "Breakdown value"),
    "nutzer": ("Nutzer", "User"),
    "ugl": ("Untergliederung", "Breakdown"),
    "ugl_werte": ("Untergliederungswert", "Breakdown value"),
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
    "downloadquellen": ("Downloadquellen", "Download sources"),
}


# explanations behind the "?" buttons: title and body per language. The body is plain text with a few rules:
# a blank line starts a new paragraph, lines starting with "- " form a list, **…** is bold, *…* italic (see help.py).
HELP: Dict[str, Tuple[Tuple[str, str], Tuple[str, str]]] = {
    "checks": (
        ("Prüfliste", "Check list"),
        (
            """Die Prüfliste sucht auffällige Werte in allen gespeicherten Daten. Oben steht die Anzahl der Befunde je Prüfung, darunter eine Zeile je Befund.

- Ein Befund ist ein **Hinweis, kein Fehler**: Bitte den Wert mit der Quelle vergleichen.
- **Zeile anklicken:** „Im Daten-Explorer ansehen“ zeigt die Zeitreihe, „Wert korrigieren“ öffnet die Erfassung.
- Die Felder unter den Spaltenüberschriften filtern die Liste, z. B. nach einem Land.
- Höhere Schwellen in der Seitenleiste ergeben weniger Befunde.""",
            """The check list looks for conspicuous values in all stored data. At the top is the number of findings per check, below one row per finding.

- A finding is a **hint, not an error**: please compare the value with its source.
- **Click a row:** “Show in data explorer” shows the time series, “Correct value” opens the value entry.
- The fields below the column headers filter the list, e.g. by country.
- Higher thresholds in the sidebar give fewer findings.""",
        ),
    ),
    "check_kinds": (
        ("Die Prüfungen", "The checks"),
        (
            """- **Sprung zum Vorjahr:** Veränderung zum direkt vorangehenden Jahr derselben Reihe über der Schwelle.
- **Sprung zum Vorjahr (Prozentpunkte):** dasselbe für Quoten (Einheit beginnt mit „%“), gemessen in Prozentpunkten.
- **Ausreißer im Ländervergleich:** Wert weit entfernt von den anderen Ländern im selben Jahr (z-Wert).
- **Ohne Quelle / Ohne Lizenz:** die Angabe fehlt; nachtragen z. B. mit der Massenbearbeitung.
- **Lange vorläufig:** Fußnote „v“ länger als eingestellt.
- **Zu viele Nachkommastellen:** mehr Nachkommastellen, als der Indikator vorsieht.

Abgewählte Prüfungen erscheinen weder in der Liste noch in der Zählung.""",
            """- **Jump on previous year:** change on the directly preceding year of the same series above the threshold.
- **Jump on previous year (percentage points):** the same for rates (unit starting with “%”), measured in percentage points.
- **Outlier among countries:** value far away from the other countries in the same year (z-score).
- **No source / No licence:** the information is missing; add it e.g. with bulk editing.
- **Provisional for long:** footnote “v” older than set.
- **Too many decimals:** more decimal places than the indicator allows.

Unticked checks appear neither in the list nor in the counts.""",
        ),
    ),
    "jump": (
        ("Sprung zum Vorjahr", "Jump on previous year"),
        (
            """Ab welcher Veränderung zum Vorjahr ein Wert geprüft werden soll. Verglichen werden nur direkt aufeinanderfolgende Jahre derselben Reihe: gleiches Land, gleicher Indikator, gleicher Untergliederungswert.

- **Normale Indikatoren:** Veränderung in %, z. B. 100 → 130 = 30 %.
- **Quoten** (Einheit „%“, „% des BIP“ …): Differenz in **Prozentpunkten**, z. B. 5,0 % → 8,0 % = 3 Punkte. Prozent wären hier irreführend: 1 % → 2 % wäre ein Sprung um 100 %.
- Die Schwellen gelten auch für die Startseite, die ⚠-Markierung in *Werte erfassen* und die Hinweise beim *Import*.
- Für einzelne Indikatoren gibt es unter „Schwellen je Indikator …“ eigene Schwellen.""",
            """From which change on the previous year a value should be checked. Only directly following years of the same series are compared: same country, same indicator, same breakdown value.

- **Ordinary indicators:** change in %, e.g. 100 → 130 = 30 %.
- **Rates** (unit “%”, “% of GDP” …): difference in **percentage points**, e.g. 5.0 % → 8.0 % = 3 points. Percent would mislead here: 1 % → 2 % would be a jump of 100 %.
- The thresholds also apply to the start page, the ⚠ marks in *Enter values* and the hints in *Import*.
- Single indicators can have their own thresholds under “Thresholds per indicator …”.""",
        ),
    ),
    "outlier_z": (
        ("z-Wert (Ausreißer)", "z-score (outliers)"),
        (
            """Der z-Wert misst, wie weit ein Wert von den Werten der **anderen Länder im selben Jahr** entfernt ist, in Vielfachen der üblichen Streuung. Verglichen wird innerhalb desselben Indikators und Untergliederungswerts.

Gerechnet wird auf **logarithmischer Skala**: z = (ln(Wert) − Mittelwert) / Standardabweichung. So zählen Verhältnisse statt Differenzen; doppelt so groß ist bei 1 Mio. und bei 1 Mrd. gleich weit entfernt.

- **Beispiel:** Streuen die Werte mit 0,5 auf der Log-Skala, bedeutet z = 3 etwa das 4,5-Fache des typischen Wertes (z = −3: ein Viertel bis ein Fünftel).
- **z = 3** (Standard): nur etwa 0,3 % normal verteilter Werte liegen so weit draußen.
- **Kleiner** (z. B. 2): mehr Befunde, auch unauffällige. **Größer** (z. B. 4): nur grobe Fehler wie Tausend statt Millionen.
- Negativer z-Wert: auffällig klein; positiver: auffällig groß. Er steht in der Spalte „Befund“.
- Geprüft werden nur positive Werte und nur, wenn mindestens 8 Länder einen Wert haben.
- Echte Extremwerte (sehr kleine oder sehr reiche Länder) sind möglich: ein Befund ist kein Fehler.""",
            """The z-score measures how far a value is from the values of the **other countries in the same year**, in multiples of the usual spread. Values are compared within the same indicator and breakdown value.

It is computed on a **logarithmic scale**: z = (ln(value) − mean) / standard deviation. Ratios count instead of differences; twice as large is equally far at 1 million and at 1 billion.

- **Example:** if the values spread by 0.5 on the log scale, z = 3 means about 4.5 times the typical value (z = −3: a quarter to a fifth).
- **z = 3** (default): only about 0.3 % of normally distributed values lie that far out.
- **Smaller** (e.g. 2): more findings, also unremarkable ones. **Larger** (e.g. 4): only gross errors like thousands instead of millions.
- A negative z-score means conspicuously small, a positive one conspicuously large. It is shown in the “Finding” column.
- Only positive values are checked, and only when at least 8 countries have a value.
- Real extremes (very small or very rich countries) are possible: a finding is not an error.""",
        ),
    ),
    "provisional": (
        ("Lange vorläufig", "Provisional for long"),
        (
            """Werte mit der Fußnote **„v“ (vorläufig)** werden gemeldet, wenn die Fußnote länger als die eingestellte Zahl an Monaten besteht. Gezählt wird ab dem Tag, an dem die Fußnote gesetzt wurde.

- Liegt der endgültige Wert vor: Wert in *Werte erfassen* aktualisieren und die Fußnote entfernen.
- Viele Fußnoten auf einmal entfernt die *Massenbearbeitung*.""",
            """Values with the footnote **“v” (provisional)** are reported when the footnote has been set for longer than the given number of months. Counting starts on the day the footnote was set.

- Once the final value is available: update it in *Enter values* and remove the footnote.
- *Bulk editing* removes many footnotes at once.""",
        ),
    ),
    "own_thresholds": (
        ("Schwellen je Indikator", "Thresholds per indicator"),
        (
            """Was als großer Sprung gilt, hängt vom Indikator ab: Beim Bruttoinlandsprodukt sind 10 % schon auffällig, bei Warenexporten in kleine Partnerländer sind 30 % normal.

- **Eigene Schwelle** in % oder, bei Quoten, in Prozentpunkten. Leeres Feld: die allgemeine Schwelle.
- Gilt in der Prüfliste, auf der Startseite, in *Werte erfassen* und beim *Import*.
- Wird **in diesem Browser für Ihr Konto** gespeichert; andere Personen haben ihre eigenen Schwellen.
- „Alle zurücksetzen“ entfernt alle eigenen Schwellen.""",
            """What counts as a large jump depends on the indicator: for gross domestic product 10 % is already conspicuous, for exports of goods to small partner countries 30 % are normal.

- **Own threshold** in % or, for rates, in percentage points. Empty field: the general threshold.
- Applies to the check list, the start page, *Enter values* and *Import*.
- Remembered **in this browser for your account**; other people have their own thresholds.
- “Reset all” removes all own thresholds.""",
        ),
    ),
    "coverage": (
        ("Abdeckung lesen", "Reading the coverage"),
        (
            """Die Matrix zeigt je Land (Zeile) und Jahr (Spalte), ob ein Wert vorhanden ist: **hellblau** vorhanden, **rot** fehlt.

- **Balken oben:** Anteil der Länder, die das Jahr gemeldet haben.
- **Zahl rechts:** fehlende Jahre des Landes im gewählten Zeitraum.
- Sortierung **„nach Lücken“** bringt die Länder mit den meisten Lücken nach oben.
- Bei untergliederten Indikatoren zählt **„alle Werte zusammen“** ein Land als vorhanden, sobald es für irgendeinen Untergliederungswert gemeldet hat.
- Das jüngste Jahr ist oft noch lückenhaft, weil internationale Zahlen verzögert kommen (siehe *Aktualität*).""",
            """The matrix shows per country (row) and year (column) whether a value exists: **light blue** available, **red** missing.

- **Bars on top:** share of countries that have reported the year.
- **Number on the right:** the country's missing years in the chosen period.
- Sorting **“by gaps”** puts the countries with the most gaps on top.
- For indicators with a breakdown, **“all values together”** counts a country as available once it has reported for any breakdown value.
- The latest year is often still patchy, as international figures arrive late (see *Up-to-dateness*).""",
        ),
    ),
    "status": (
        ("Aktualität", "Up-to-dateness"),
        (
            """Zeigt je Indikator, wie aktuell die Daten sind. **Erwartet** wird das Jahr „aktuelles Jahr minus 2“, weil internationale Zahlen verzögert kommen.

- ● **vollständig** (grün): mindestens 90 % der Länder haben das erwartete Jahr gemeldet.
- ● **teilweise** (grau): mindestens 60 %, oder das neueste Jahr ist höchstens ein Jahr älter als erwartet.
- ● **im Rückstand** (rot): deutlich zu wenige.
- Bei untergliederten Indikatoren gilt ein Land als gemeldet, sobald es für irgendeinen Untergliederungswert einen Wert hat.
- Zeile auswählen, dann öffnet „Werte für … erfassen“ die Erfassung für das erwartete Jahr.""",
            """Shows per indicator how up to date the data are. **Expected** is the year “current year minus 2”, as international figures arrive late.

- ● **complete** (green): at least 90 % of the countries have reported the expected year.
- ● **partly** (gray): at least 60 %, or the latest year is at most one year older than expected.
- ● **behind** (red): clearly too few.
- For indicators with a breakdown, a country counts as reported once it has a value for any breakdown value.
- Select a row, then “Enter values for …” opens the value entry for the expected year.""",
        ),
    ),
    "feed_level": (
        ("Ebene", "Level"),
        (
            """Wie fein die Änderungen gezeigt werden:

- **Alle Änderungen:** alle Tabellen; mehr als 20 neue Einträge derselben Person in derselben Tabelle am selben Tag (etwa ein Import) werden zu einer Zeile.
- **Einzelne Werte:** jede Änderung an einem Wert und an seinen Quellen, Lizenzen und Fußnoten in einer eigenen Zeile.
- **Je Indikator zusammengefasst:** eine Zeile je Person, Tag, Indikator und Art, z. B. „… hat 28 Werte von „Warenexporte“ geändert (5 Länder, 2020–2023)“; dazu Änderungen an den Indikatoren selbst.
- **Stammdaten:** Länder, Indikatoren, Quellen, Lizenzen, Fußnoten … ohne Werte.

Gezeigt werden höchstens 300 Zeilen. Für ältere Änderungen den Zeitraum, die Person oder den Indikator eingrenzen.""",
            """How finely the changes are shown:

- **All changes:** all tables; more than 20 new entries by the same person in the same table on the same day (an import, say) become one line.
- **Single values:** every change of a value and of its sources, licences and footnotes in a line of its own.
- **Summarised per indicator:** one line per person, day, indicator and kind, e.g. “… changed 28 values of “Exports of goods” (5 countries, 2020–2023)”; plus changes of the indicators themselves.
- **Master data:** countries, indicators, sources, licences, footnotes … without values.

At most 300 lines are shown. For older changes, narrow down the period, person or indicator.""",
        ),
    ),
    "compare": (
        ("Stände vergleichen", "Compare states"),
        (
            """Vergleicht alle Werte an zwei Tagen, jeweils zum **Ende des Tages**.

- **neu:** nur in Stand 2 vorhanden; **entfernt:** nur in Stand 1; **geändert:** anderer Wert.
- Typisch: Stand 1 = Tag der letzten Veröffentlichung, Stand 2 = heute. „Als Excel herunterladen“ dokumentiert die Revision.
- Die Zeiten werden in UTC gespeichert: Eine Änderung kurz nach Mitternacht kann noch zum Vortag zählen.""",
            """Compares all values on two days, each at the **end of the day**.

- **new:** only in state 2; **removed:** only in state 1; **changed:** different value.
- Typical: state 1 = day of the last publication, state 2 = today. “Download as Excel” documents the revision.
- Times are stored in UTC: a change shortly after midnight may still count for the previous day.""",
        ),
    ),
    "explorer_display": (
        ("Darstellung", "Display"),
        (
            """- **Werte:** wie gespeichert, mit Einheit.
- **Index:** jedes Land hat im **Basisjahr** den Wert 100. So lassen sich Entwicklungen unabhängig von der Größe vergleichen, etwa Deutschland mit Malta. Hat ein Land im Basisjahr keinen Wert, fehlt seine Linie.
- **Veränderung zum Vorjahr** in %; nur zwischen direkt aufeinanderfolgenden Jahren.
- **Durchschnitt von Ländergruppen:** gestrichelte Linie mit dem **ungewichteten** Mittel der Mitglieder: Malta zählt so viel wie Deutschland.""",
            """- **Values:** as stored, with unit.
- **Index:** every country is 100 in the **base year**. This compares developments independently of size, e.g. Germany with Malta. A country without a value in the base year has no line.
- **Change on previous year** in %; only between directly following years.
- **Country group averages:** dashed line with the **unweighted** mean of the members: Malta counts as much as Germany.""",
        ),
    ),
    "explorer_views": (
        ("Gespeicherte Ansichten", "Saved views"),
        (
            """- **Speichern** merkt sich die komplette Einstellung: Indikator, Untergliederung, Länder, Zeitraum, Darstellung und Reiter.
- Ansichten liegen **nur in diesem Browser** und nur für Ihr Konto.
- **Link kopieren** erzeugt einen Link mit der kompletten Einstellung. Wer ihn öffnet und sich anmeldet, sieht dieselbe Ansicht; so lassen sich Ansichten weitergeben.""",
            """- **Save** remembers the whole setting: indicator, breakdown, countries, period, display and tab.
- Views live **only in this browser** and only for your account.
- **Copy link** creates a link carrying the whole setting. Whoever opens it and logs in sees the same view; that is how views are shared.""",
        ),
    ),
    "explorer_scatter": (
        ("Zusammenhang", "Relationship"),
        (
            """Ein Punkt je Land im gewählten Jahr: **x-Achse** dieser Indikator, **y-Achse** der Indikator aus der Seitenleiste.

- Ohne gewählte Länder werden alle Länder gezeigt.
- Nur Länder mit einem Wert für beide Indikatoren erscheinen.
- Bei vielen Punkten werden nur die äußersten beschriftet; die Wertetabelle nennt alle.
- Ein Zusammenhang ist noch keine Ursache.""",
            """One point per country in the chosen year: **x axis** this indicator, **y axis** the indicator from the sidebar.

- Without chosen countries all countries are shown.
- Only countries with a value for both indicators appear.
- With many points only the outermost are labelled; the value table lists all.
- A relationship is not yet a cause.""",
        ),
    ),
    "breakdown": (
        ("Untergliederung", "Breakdown"),
        (
            """Dieser Indikator hat **mehrere Werte je Land und Jahr**, z. B. einen je Partnerland. Hier wählen Sie, welcher gezeigt oder bearbeitet wird.

- Ein Land ist nie sein eigenes Partnerland.
- **„alle Werte zusammen“** (wo angeboten): Ein Land zählt als gemeldet, sobald es für irgendeinen Untergliederungswert einen Wert hat.
- Bei einer Mehrfachauswahl bedeutet ein leeres Feld: alle.""",
            """This indicator has **several values per country and year**, e.g. one per partner country. Here you choose which one is shown or edited.

- A country is never its own partner country.
- **“all values together”** (where offered): a country counts as reported once it has a value for any breakdown value.
- In a multiple choice, an empty field means: all.""",
        ),
    ),
    "timelapse": (
        ("Zeitraffer", "Time lapse"),
        (
            """Jede Blase ist ein Land: **waagerecht** und **senkrecht** je ein Indikator, die **Größe** ein dritter, die **Farbe** der Kontinent.

- **▶ Abspielen** lässt die Jahre ablaufen; der Schieberegler springt zu einem Jahr.
- Zwischen zwei gemeldeten Jahren wird **geschätzt** (gleichmäßig verteilt), nie vor dem ersten oder nach dem letzten Jahr.
- **Logarithmische Achse:** sinnvoll bei Werten über viele Größenordnungen wie BIP je Einwohner; gleiche Abstände bedeuten gleiche Verhältnisse.
- **Klick auf eine Blase** markiert das Land mit seiner Spur; Klick auf einen Kontinent in der Legende blendet ihn aus.""",
            """Every bubble is a country: **horizontal** and **vertical** one indicator each, the **size** a third one, the **colour** the continent.

- **▶ Play** runs through the years; the slider jumps to a year.
- Between two reported years values are **estimated** (evenly spread), never before the first or after the last year.
- **Logarithmic axis:** useful for values over many orders of magnitude such as GDP per capita; equal distances mean equal ratios.
- **Click a bubble** to mark the country with its trail; click a continent in the legend to hide it.""",
        ),
    ),
    "navigator": (
        ("Datennavigator", "Data navigator"),
        (
            """Das Datenmodell als Diagramm, gefüllt mit den aktuellen Daten. Jeder **Kasten** ist eine Tabelle, die **Linien** zeigen, wie sie zusammenhängen (gestrichelt: Zuordnungen m:n).

- **Klick auf die Kopfzeile** eines Kastens wählt die Tabelle; links lassen sich dann Einträge als Filter wählen.
- **Filter wirken über die Linien auf alle anderen Tabellen.** Gefilterte Tabellen haben eine rote Kopfzeile.
- **Mehrere Filter** werden kombiniert: „Europa“ und „Weltbank“ ergeben die Werte europäischer Länder aus der Weltbank.
- **Klick auf einen Eintrag** öffnet die Einzelansicht; von dort lässt sich zu verknüpften Einträgen weiterwandern.
- Ziehen verschiebt, das Mausrad zoomt, „Ansicht einpassen“ zeigt wieder alles.""",
            """The data model as a diagram, filled with the current data. Every **box** is a table, the **lines** show how they are related (dashed: m:n links).

- **Click the header** of a box to select the table; on the left you can then pick entries as a filter.
- **Filters spread along the lines to all other tables.** Filtered tables have a red header.
- **Several filters** are combined: “Europe” and “World Bank” give the values of European countries from the World Bank.
- **Click an entry** to open its record view; from there you can walk on to linked entries.
- Drag to move, use the mouse wheel to zoom, “Fit view” shows everything again.""",
        ),
    ),
    "indicator_year": (
        ("Jahr und Gruppendurchschnitt", "Year and group average"),
        (
            """- Voreingestellt ist das **neueste Jahr, für das fast alle Länder gemeldet haben** (mindestens 90 % des besten Jahres).
- Neuere Jahre lassen sich wählen, sind aber oft lückenhaft: Karte, Rangliste und Durchschnitte beruhen dann auf weniger Ländern („Gemeldet“).
- Der **Durchschnitt der Ländergruppen** ist ungewichtet: Jedes Mitglied zählt gleich, Malta so viel wie Deutschland.""",
            """- The default is the **latest year almost all countries have reported** (at least 90 % of the best year).
- Newer years can be chosen but are often patchy: map, ranking and averages then rest on fewer countries (“Reported”).
- The **country group average** is unweighted: every member counts the same, Malta as much as Germany.""",
        ),
    ),
    "entry_table": (
        ("Werte eintragen", "Entering values"),
        (
            """- **Doppelklick** auf eine Zelle der Spalte mit dem Jahr oder der Fußnoten, Wert eintippen, **Eingabetaste**.
- Zahlen im Format der eingestellten Sprache, z. B. 1.234,5 im Deutschen.
- **⚠ rot hinterlegt:** großer Sprung zum Vorjahr nach den Schwellen der Prüfliste. Nur ein Hinweis, gespeichert wird trotzdem.
- **Fußnoten:** Kürzel, mehrere mit Leerzeichen getrennt; die gültigen Kürzel stehen links.
- **Speichern** übernimmt alle neuen und geänderten Werte auf einmal. Jede Änderung bleibt in der Historie.
- Eine geleerte Zelle löscht keinen Wert; Werte löschen Sie unter *Administration › Tabellen*.""",
            """- **Double-click** a cell in the year or footnotes column, type the value, press **Enter**.
- Numbers in the format of the chosen language, e.g. 1,234.5 in English.
- **⚠ with red background:** large jump on the previous year by the check list's thresholds. Only a hint; the value is saved anyway.
- **Footnotes:** codes, several separated by spaces; the valid codes are listed on the left.
- **Save** stores all new and changed values at once. Every change stays in the history.
- Emptying a cell does not delete a value; delete values under *Administration › Tables*.""",
        ),
    ),
    "entry_new_values": (
        ("Für neue Werte", "For new values"),
        (
            """Quelle und Lizenz, die **neue** Werte beim Speichern bekommen.

- **„wie im Vorjahr“:** Der neue Wert übernimmt Quellen und Lizenzen vom Vorjahreswert desselben Landes; fehlt dieser, die häufigsten Angaben des Indikators.
- Geänderte Werte behalten ihre bisherigen Angaben.
- Später ändern lassen sich die Angaben einzeln unter *Administration › Tabellen* oder für viele Werte in der *Massenbearbeitung*.""",
            """Source and licence that **new** values get when saved.

- **“as in previous year”:** the new value takes the sources and licences of the same country's previous-year value; without one, the indicator's most frequent ones.
- Changed values keep their information.
- Change them later one by one under *Administration › Tables* or for many values in *Bulk editing*.""",
        ),
    ),
    "import_file": (
        ("Import", "Import"),
        (
            """Übernimmt Werte aus **CSV** (Trennzeichen ; , oder Tab) oder **Excel** (.xlsx, .xls).

- **Aufbau** und Spalten werden erkannt und vorgeschlagen; bitte prüfen.
- **Länder** werden über ISO-Codes (DE, DEU) und deutsche oder englische Namen erkannt; „Österreich“, „Oesterreich“ und „AUT“ sind gleich. Nicht erkannte Länder ordnen Sie von Hand zu.
- Leere Zellen und Kennzeichen wie „..“, „-“, „n/a“ werden übersprungen.
- Dezimalkomma oder -punkt wird erkannt.
- **Dateien von Eurostat, OECD, Weltbank, IWF, ILOSTAT, FAO und WHO** werden erkannt; dann wählen Sie statt Spalten die Datenreihe aus.
- Gespeichert wird erst mit **„… Werte übernehmen“**, nach der Vorschau.""",
            """Takes over values from **CSV** (separator ; , or tab) or **Excel** (.xlsx, .xls).

- **Layout** and columns are detected and suggested; please check them.
- **Countries** are recognised by ISO codes (DE, DEU) and German or English names; “Österreich”, “Oesterreich” and “AUT” are the same. Map unrecognised countries by hand.
- Empty cells and markers like “..”, “-”, “n/a” are skipped.
- Decimal comma or point is detected.
- **Files from Eurostat, the OECD, the World Bank, the IMF, ILOSTAT, the FAO and the WHO** are recognised; you then choose the series instead of columns.
- Nothing is saved before **“Take over … values”**, after the preview.""",
        ),
    ),
    "provider_import": (
        ("Dateien von Datenanbietern", "Files from data providers"),
        (
            """Eine Datei eines Anbieters wie Eurostat oder der OECD enthält meist viele Datenreihen je Land, z. B. das BIP in mehreren Einheiten. Wählen Sie je **Dimension** (Einheit, Merkmal, Geschlecht …) einen Wert; übernommen wird die so bestimmte Reihe.

- **Eurostat:** TSV (auch .tsv.gz), SDMX-CSV 1.0 und 2.0 (mit Codes oder Bezeichnungen), JSON-stat, SDMX-ML und Excel (mit eingeschalteten Codes), aus dem Data Browser unter *Download*. Länder werden über den Eurostat-Code erkannt (EL = Griechenland, UK = Vereinigtes Königreich).
- **OECD:** SDMX-CSV aus dem Data Explorer (*Download* → *Table in CSV* oder *Full data in CSV*), *Table in Excel* (Labels „Both“ oder „Identifier“), SDMX-ML oder SDMX-JSON der Schnittstelle. Länder sind ISO-Codes (DEU, FRA).
- **Weltbank (World Development Indicators):** die CSV-, ZIP- oder Excel-Datei einer Indikatorseite (*Download*), ein CSV- oder Excel-Export aus DataBank, JSON der Schnittstelle oder der ganze Massendownload WDI_CSV.zip (daraus wird nur der gewählte Indikator gelesen). Länder sind ISO-Codes.
- **IWF:** CSV von data.imf.org (*Download* → *CSV*, eine Zeitreihe je Zeile) SDMX-CSV, SDMX-ML oder SDMX-JSON. Die frühere IFS ist dort auf Datensätze wie CPI, ER oder IL verteilt. Länder sind ISO-Codes.
- **ILOSTAT:** CSV oder Excel des Bulk-Downloads (mit Codes, auch .csv.gz), JSON, SDMX-CSV, SDMX-ML oder SDMX-JSON des Data Explorers. Länder sind ISO-Codes.
- **FAO:** CSV oder XLS der FAOSTAT-Website oder ein Massendownload (ZIP; bei den großen Handelsmatrizen wird nur die gewählte Auswahl gelesen). Länder sind M49-Codes (276 = Deutschland).
- **WHO:** CSV einer Indikatorseite von data.who.int oder JSON der GHO-Schnittstelle. Länder sind ISO-Codes bzw. M49-Codes.
- **Ländergruppen** (EU27_2020, OECD, WLD, Einkommensgruppen …) und Regionen werden übersprungen. **Nur Jahreswerte** werden übernommen.
- **Indikator:** Steht der Datensatzcode bei einem Indikator unter *Kennung bei der Quelle*, wird er ausgewählt; mit z. B. „nama_10_gdp?unit=CP_MEUR&na_item=B1GQ“ auch die Werte der Dimensionen. Bei der Weltbank ist der Code der Indikator selbst, z. B. „SP.POP.TOTL“; die anderen Anbieter stellen ihr Kürzel voran, z. B. „IMF:IMF.STA/CPI“, „ILO:UNE_DEAP_SEX_AGE_RT“, „FAO:QCL“, „WHO:WHOSIS_000001“.
- Als **Quelle** wird der Anbieter vorgeschlagen, falls vorhanden.""",
            """A file from a provider such as Eurostat or the OECD usually holds many series per country, e.g. GDP in several units. Choose one value per **dimension** (unit, item, sex …); the series so defined is taken over.

- **Eurostat:** TSV (also .tsv.gz), SDMX-CSV 1.0 and 2.0 (with codes or labels), JSON-stat, SDMX-ML and Excel (with codes turned on), from the Data Browser under *Download*. Countries are recognised by their Eurostat code (EL = Greece, UK = United Kingdom).
- **OECD:** SDMX-CSV from the Data Explorer (*Download* → *Table in CSV* or *Full data in CSV*), *Table in Excel* (labels “Both” or “Identifier”), SDMX-ML or SDMX-JSON from the API. Countries are ISO codes (DEU, FRA).
- **World Bank (World Development Indicators):** the CSV, ZIP or Excel file of an indicator page (*Download*), a CSV or Excel export from DataBank, JSON from the API or the whole bulk download WDI_CSV.zip (only the chosen indicator is read from it). Countries are ISO codes.
- **IMF:** CSV from data.imf.org (*Download* → *CSV*, one time series per row) SDMX-CSV, SDMX-ML or SDMX-JSON. The former IFS is split there into datasets such as CPI, ER or IL. Countries are ISO codes.
- **ILOSTAT:** CSV or Excel of the bulk download (with codes, also .csv.gz), JSON, SDMX-CSV, SDMX-ML or SDMX-JSON of the Data Explorer. Countries are ISO codes.
- **FAO:** CSV or XLS from the FAOSTAT website or a bulk download (ZIP; of the big trade matrices only the chosen selection is read). Countries are M49 codes (276 = Germany).
- **WHO:** CSV of a data.who.int indicator page or JSON from the GHO API. Countries are ISO or M49 codes.
- **Country groups** (EU27_2020, OECD, WLD, income groups …) and regions are skipped. **Only annual values** are taken over.
- **Indicator:** if an indicator has the dataset code as its *code at the source*, it is selected; with e.g. “nama_10_gdp?unit=CP_MEUR&na_item=B1GQ” the dimension values as well. At the World Bank the code is the indicator itself, e.g. “SP.POP.TOTL”; the other providers put their prefix first, e.g. “IMF:IMF.STA/CPI”, “ILO:UNE_DEAP_SEX_AGE_RT”, “FAO:QCL”, “WHO:WHOSIS_000001”.
- The **provider** is suggested as source, if it exists.""",
        ),
    ),
    "indicator_wizard": (
        ("Neuer Indikator", "New indicator"),
        (
            """Der Assistent legt einen Indikator für die gewählte Reihe an, in vier Schritten. Jeder Schritt wird geprüft, bevor es weitergeht; mit „Zurück“ bleibt alles Eingegebene erhalten.

1. **Bezeichnung:** Name und Beschreibung auf Deutsch und Englisch. Vorgeschlagen ist der Titel des Datensatzes mit den gewählten Merkmalen; Eurostat liefert ihn in beiden Sprachen, OECD und Weltbank nur auf Englisch. Die Namen müssen eindeutig sein.
2. **Thema und Untergliederung:** ein bestehendes Thema oder ein neues (Name in beiden Sprachen, Farbe optional). Liefert der Anbieter die Werte je Partnerland, ist die Untergliederung vorgeschlagen.
3. **Einheit und Darstellung:** eine bestehende Einheit oder eine neue (Symbol in beiden Sprachen; Faktor und Basiseinheit optional), dazu Nachkommastellen und der Faktor des Indikators (meist 1).
4. **Kennung und Überblick:** Die *Kennung bei der Quelle* verbindet den Indikator mit der Reihe beim Anbieter. Darunter steht alles noch einmal.

Pflichtangaben tragen ein **Sternchen**, Felder mit *(optional)* dürfen leer bleiben. Erst „Indikator anlegen“ schreibt in die Datenbank: das neue Thema und die neue Einheit, falls gewählt, dann den Indikator.""",
            """The wizard creates an indicator for the chosen series, in four steps. Each step is checked before going on; “Back” keeps everything entered.

1. **Names:** name and description in German and English. Suggested is the dataset's title with the chosen characteristics; Eurostat delivers it in both languages, the OECD and the World Bank only in English. The names must be unique.
2. **Topic and breakdown:** an existing topic or a new one (name in both languages, colour optional). If the provider delivers the values per partner country, the breakdown is suggested.
3. **Unit and display:** an existing unit or a new one (symbol in both languages; factor and base unit optional), plus decimal places and the indicator's factor (usually 1).
4. **Code and overview:** the *code at the source* connects the indicator with the series at the provider. Below, everything is listed once more.

Required fields carry an **asterisk**, fields marked *(optional)* may stay empty. Only “Create indicator” writes to the database: the new topic and unit, if chosen, then the indicator.""",
        ),
    ),
    "import_steps": (
        ("Import in Schritten", "Import in steps"),
        (
            """Der Import fragt nur, was die Daten nicht selbst sagen:

1. **Daten:** Datei wählen oder bei einem Anbieter abrufen.
2. **Indikator:** Dateien und Abrufe der Anbieter finden ihn über die *Kennung bei der Quelle*. Eine eigene Tabelle nennt ihn nie; dann wird er gewählt.
3. **Aufbau der Tabelle** bzw. **Reihe:** die Spalten Land, Jahr und Wert oder die Reihe eines Datensatzes, dazu nicht erkannte Länder.
4. **Angaben:** Quelle, Lizenz und Fußnoten; bei Anbietern auch Kennzeichen und Umrechnungsfaktor.
5. **Prüfen und übernehmen:** die Vorschau, dann speichern.

Schritte, die die Daten vollständig beantworten, sind als *erkannt* markiert und werden übersprungen. Ein Klick auf einen Schritt öffnet ihn trotzdem, um etwas zu ändern.""",
            """The import only asks what the data do not say themselves:

1. **Data:** choose a file or fetch from a provider.
2. **Indicator:** files and fetches from the providers find it through the *code at the source*. An own table never names it; then it is chosen.
3. **Table layout** or **Series:** the country, year and value columns or the series of a dataset, plus countries not recognised.
4. **Details:** source, licence and footnotes; for providers also flags and conversion factor.
5. **Check and save:** the preview, then saving.

Steps the data answer completely are marked *recognised* and skipped. A click on a step still opens it, to change something.""",
        ),
    ),
    "import_origin": (
        ("Herkunft der Daten", "Source of the data"),
        (
            """- **Datei:** eine CSV- oder Excel-Datei, oder eine bei einem Anbieter (Eurostat, OECD, Weltbank, IWF, ILOSTAT, FAO, WHO) heruntergeladene Datei.
- **Schnittstelle:** die Daten werden direkt beim Anbieter abgerufen (**Eurostat**, **OECD**, **Weltbank**, **IWF**, **ILOSTAT**, **FAO**, **WHO**), ohne Umweg über eine Datei. Dafür braucht der Server einen Internetzugang. Indikator, Quelle, Lizenz und Fußnoten kommen hier mit den Daten: Der Indikator ist der, dessen *Kennung bei der Quelle* die abgerufene Reihe nennt, Quelle ist der Anbieter, Lizenz die des Anbieters (meist CC BY 4.0), und die Kennzeichen der Werte werden zu Fußnoten.

Beide Wege führen zur selben Vorschau: Daten aus der Schnittstelle werden genauso aufbereitet wie eine heruntergeladene Datei.""",
            """- **File:** a CSV or Excel file, or a file downloaded from a provider (Eurostat, OECD, World Bank, IMF, ILOSTAT, FAO, WHO).
- **API:** the data are fetched directly from the provider (**Eurostat**, **OECD**, **World Bank**, **IMF**, **ILOSTAT**, **FAO**, **WHO**), without a file. The server needs internet access for this. Indicator, source, licence and footnotes come with the data here: the indicator is the one whose *code at the source* names the fetched series, the source is the provider, the licence the provider's (mostly CC BY 4.0), and the values' flags become footnotes.

Both lead to the same preview: data from the API are prepared exactly like a downloaded file.""",
        ),
    ),
    "api_search": (
        ("Abruf über die Schnittstelle", "Fetching through the API"),
        (
            """1. **Anbieter wählen:** Eurostat, OECD, Weltbank, IWF, ILOSTAT, FAO oder WHO.
2. **Datensatz suchen:** Rechts steht der ganze Katalog des Anbieters, nach seinen Themen gruppiert. Eingrenzen lässt er sich mit Stichwörtern oder Code (z. B. „Bevölkerung Januar“ oder „nama_10_gdp“ bei Eurostat, „population“ bei der OECD, „SP.POP.TOTL“ bei der Weltbank), nach Thema (auch per Klick links in der Themenliste), danach, ob schon ein Indikator verknüpft ist (★), bei Eurostat auch nach Art und Aktualität der Daten. Eine Zeile anklicken wählt den Datensatz. Außer Eurostat führen alle Anbieter ihre Kataloge nur auf Englisch (ILOSTAT auch auf Französisch und Spanisch).
3. **Eingrenzen:** Je Dimension die gewünschten Werte wählen; leer heißt alle. Vorgeschlagen sind Jahreswerte und Summen. Länder und Partnerländer bleiben meist leer. Ein Indikator der Weltbank hat keine Dimensionen, es kommen immer alle Länder. Die FAO lädt immer ihren ganzen Bereich herunter und filtert danach; sehr große Bereiche wie die Handelsmatrix (400 MB) werden dafür auf die Festplatte des Servers geladen, das dauert ein bis zwei Minuten.
4. **Ab Jahr** begrenzt den Zeitraum.
5. **Daten abrufen.** Danach geht es weiter wie bei einer Datei.

Zu große Auswahlen beantworten die Anbieter nicht oder nur zeitversetzt; dann bitte weiter eingrenzen.

Mit ★ markiert sind die Datensätze, die ein Indikator in seiner *Kennung bei der Quelle* nennt; die Spalte „Indikator in der Datenbank“ nennt ihn, z. B. „nama_10_gdp?unit=CP_MEUR&na_item=B1GQ“; die genannten Werte sind dann schon ausgewählt. Nach dem Abruf wird der Indikator über diese Kennung gefunden. Verweist noch keiner auf die Reihe, lässt er sich dort einmal verknüpfen.""",
            """1. **Choose the provider:** Eurostat, OECD, World Bank, IMF, ILOSTAT, FAO or WHO.
2. **Search dataset:** on the right is the provider's whole catalogue, grouped by its topics. Narrow it down by keywords or code (e.g. “population January” or “nama_10_gdp” at Eurostat, “population” at the OECD, “SP.POP.TOTL” at the World Bank), by topic (also by a click in the topic list on the left), by whether an indicator is linked already (★), and at Eurostat also by kind and how recent the data are. Clicking a row chooses the dataset. Except Eurostat, all providers keep their catalogues in English only (ILOSTAT also in French and Spanish).
3. **Narrow down:** choose the wanted values per dimension; empty means all. Annual data and totals are suggested. Countries and partner countries usually stay empty. A World Bank indicator has no dimensions; all countries always come. The FAO always downloads its whole domain and filters afterwards; very large domains such as the trade matrix (400 MB) are downloaded to the server's disk for that, which takes a minute or two.
4. **From year** limits the period.
5. **Fetch data.** From then on it works like a file.

Providers don't answer too large selections, or only later; then please narrow them down.

Marked with ★ are the datasets an indicator names in its *code at the source*; the column “Indicator in the database” names it, e.g. “nama_10_gdp?unit=CP_MEUR&na_item=B1GQ”; the values named there are already chosen. After fetching, the indicator is found through this code. If none refers to the series yet, it can be linked there once.""",
        ),
    ),
    "import_bulk": (
        ("Große Dateien", "Large files"),
        (
            """Manche Massendownloads sind zu groß, um sie ganz zu lesen: die World Development Indicators der Weltbank (WDI_CSV.zip, 270 MB, rund 1.500 Indikatoren) oder die Handelsmatrizen der FAO (TCL, TM, bis 400 MB, entpackt 8 GB).

Von solchen Dateien liest der Import zuerst nur die mitgelieferten Codelisten: welche Indikatoren, Länder, Produkte usw. es gibt. Hier wählen Sie, was davon Sie brauchen; leer heißt alle. **Ab Jahr** begrenzt den Zeitraum.

**Auswahl lesen** geht die Datei dann einmal durch und behält nur die gewählten Zeilen; bei der Handelsmatrix dauert das etwa eine halbe Minute. Danach geht es weiter wie bei jeder anderen Datei eines Anbieters: Indikator, Reihe, Angaben, Prüfen.

Mehr als 2 Millionen Werte werden nicht übernommen; die Schätzung unter der Auswahl zeigt, ob es passt. Kleinere Dateien (unter 100 MB) werden wie bisher ganz gelesen.""",
            """Some bulk downloads are too large to be read whole: the World Bank's World Development Indicators (WDI_CSV.zip, 270 MB, about 1,500 indicators) or FAO's trade matrices (TCL, TM, up to 400 MB, 8 GB unpacked).

Of such files the import first reads only the code lists that come with them: which indicators, countries, products etc. there are. Here you choose what you need of them; empty means all. **From year** limits the period.

**Read selection** then goes through the file once and keeps only the chosen rows; for the trade matrix that takes about half a minute. After that it works like any other file from a provider: indicator, series, details, check.

More than 2 million values are not taken; the estimate below the selection shows whether it fits. Smaller files (under 100 MB) are read whole as before.""",
        ),
    ),
    "import_bulk_single": (
        ("Genau eine Reihe", "Exactly one series"),
        (
            """Ein Indikator der Weltbank ist ein eigener Datensatz mit eigenem Code (z. B. SP.POP.TOTL), genau wie beim Download einer Indikatorseite oder beim Abruf über die Schnittstelle. Darum wird je Lesen genau einer gewählt; der Indikator der Datenbank wird dann über seine *Kennung bei der Quelle* gefunden.

Die Liste ist nach den Themen der Weltbank gruppiert; mit ★ markiert und vorn stehen die Indikatoren, die schon mit einem Indikator der Datenbank verknüpft sind. Tippen sucht in Code und Name.""",
            """A World Bank indicator is a dataset of its own with its own code (e.g. SP.POP.TOTL), just like the download of an indicator page or a fetch through the API. So exactly one is chosen per reading; the database's indicator is then found through its *code at the source*.

The list is grouped by the World Bank's topics; marked with ★ and first are the indicators already linked to an indicator of the database. Typing searches code and name.""",
        ),
    ),
    "provider_factor": (
        ("Umrechnungsfaktor", "Conversion factor"),
        (
            """Jeder Wert der Datei wird damit multipliziert, bevor er mit der Datenbank verglichen und gespeichert wird.

- Beispiel: Eurostat meldet die Bevölkerung in Personen, der Indikator führt *Mio. Personen*: Faktor 0,000001.
- Liegen die Werte der Datei um eine Zehnerpotenz neben den gespeicherten, schlägt die Vorschau den passenden Faktor vor.""",
            """Every value of the file is multiplied by it before it is compared with the database and saved.

- Example: Eurostat reports the population in persons, the indicator keeps *million persons*: factor 0.000001.
- If the file's values are a power of ten away from the stored ones, the preview suggests the matching factor.""",
        ),
    ),
    "provider_flags": (
        ("Kennzeichen als Fußnote", "Flags as footnotes"),
        (
            """Eurostat kennzeichnet Werte mit Buchstaben, auch kombiniert („ep“ = geschätzt und vorläufig), die OECD mit einem Buchstaben je Wert („E“ = geschätzt). Hier legen Sie fest, welche Fußnote ein Wert mit dem Kennzeichen bekommt.

- Vorgeschlagen: p → v (vorläufig), e → s (geschätzt), b → b (Zeitreihenbruch), f → p (Prognose), u → u (geringe Zuverlässigkeit).
- Fußnoten werden nur hinzugefügt, nie entfernt: ein früher vorläufiger Wert behält sein „v“, bis Sie es in der *Massenbearbeitung* entfernen.
- Vorläufige Werte erscheinen nach einiger Zeit in der *Prüfliste*.""",
            """Eurostat marks values with letters, also combined (“ep” = estimated and provisional), the OECD with one letter per value (“E” = estimated). Here you set which footnote a value with that flag gets.

- Suggested: p → v (provisional), e → s (estimated), b → b (break in series), f → p (forecast), u → u (low reliability).
- Footnotes are only added, never removed: a formerly provisional value keeps its “v” until you remove it in *Bulk editing*.
- Provisional values show up on the *Check list* after a while.""",
        ),
    ),
    "import_layout": (
        ("Aufbau der Datei", "File layout"),
        (
            """- **Eine Spalte je Jahr** („breit“, wie bei Weltbank oder Eurostat): eine Länderspalte, dann Spalten 2019, 2020, …
- **Spalten Land, Jahr, Wert** („lang“): ein Wert je Zeile.
- Bei untergliederten Indikatoren kommt eine Spalte mit dem Untergliederungswert hinzu, z. B. „Partnerland“, oder ein fester Wert für die ganze Datei.

Wechselt der Aufbau, ändern sich die Spalten, die zugeordnet werden müssen.""",
            """- **One column per year** (“wide”, as at the World Bank or Eurostat): a country column, then columns 2019, 2020, …
- **Columns country, year, value** (“long”): one value per row.
- For indicators with a breakdown there is also a column with the breakdown value, e.g. “partner country”, or one fixed value for the whole file.

Changing the layout changes the columns to be mapped.""",
        ),
    ),
    "bulk_action": (
        ("Massenbearbeitung", "Bulk editing"),
        (
            """Gibt vielen Werten auf einmal eine Quelle, Lizenz, Downloadquelle oder Fußnote, oder nimmt sie ihnen.

- Zuerst die Werte eingrenzen, dann Zeilen auswählen: Klick, Strg-Klick, Umschalt-Klick oder „Alle auswählen“. Höchstens 5.000 Werte werden gelistet.
- **Hinzufügen:** Werte, die den Eintrag schon haben, werden übersprungen.
- **Entfernen:** nur bei Werten, die ihn haben.
- Vor dem Ausführen kommt eine Sicherheitsabfrage. Jede Änderung erscheint im *Verlauf*.""",
            """Gives many values a source, licence, download source or footnote at once, or takes it away.

- First narrow down the values, then select rows: click, Ctrl-click, Shift-click or “Select all”. At most 5,000 values are listed.
- **Add:** values that already have the entry are skipped.
- **Remove:** only for values that have it.
- A confirmation comes before anything is done. Every change appears in the *Activity*.""",
        ),
    ),
    "export_layout": (
        ("Export", "Export"),
        (
            """Erzeugt Veröffentlichungstabellen als Excel-Datei.

- **Jeder Indikator** wird ein eigenes Tabellenblatt.
- **Aufbau:** Länder in Zeilen und Jahre in Spalten, oder umgekehrt.
- Zahlen sind echte Zahlen mit der richtigen Anzahl Nachkommastellen; Excel zeigt sie im Format des Lesers.
- **Fußnoten** stehen als Zellkommentare und als Liste unter der Tabelle, darunter die **Quellenangabe**.
- Die Vorschau zeigt das erste Tabellenblatt.""",
            """Creates publication tables as an Excel file.

- **Every indicator** becomes a sheet of its own.
- **Layout:** countries in rows and years in columns, or the other way round.
- Numbers are real numbers with the right decimal places; Excel shows them in the reader's format.
- **Footnotes** appear as cell comments and as a list below the table, followed by the **citation**.
- The preview shows the first sheet.""",
        ),
    ),
    "table_mode": (
        ("Ansicht und Versionen", "View and versions"),
        (
            """Nichts wird überschrieben: Jede Änderung legt eine **neue Version** an, Löschen setzt nur eine Löschmarke.

- **Aktuell:** der heutige Stand.
- **Stand zum:** die Tabelle, wie sie am Ende des gewählten Tages aussah.
- **Gelöscht:** gelöschte Einträge mit ihrem letzten Inhalt. „Wiederherstellen“ legt sie **unter neuer Nummer** neu an.
- Ein Eintrag, der noch verwendet wird, lässt sich nicht löschen; die Meldung nennt, wo er verwendet wird.
- Die **Historie** unter der Tabelle zeigt alle Versionen des ausgewählten Eintrags.""",
            """Nothing is overwritten: every change creates a **new version**, deleting only sets a deletion mark.

- **Current:** today's state.
- **As of:** the table as it looked at the end of the chosen day.
- **Deleted:** deleted entries with their last content. “Restore” creates them again **under a new number**.
- An entry that is still in use cannot be deleted; the message names where it is used.
- The **history** below the table shows all versions of the selected entry.""",
        ),
    ),
    "history": (
        ("Historie", "History"),
        (
            """Alle Versionen des ausgewählten Eintrags, die neueste zuerst, mit Zeitpunkt, Person und den geänderten Feldern (hervorgehoben).

- **Diese Version wiederherstellen** speichert den Inhalt der gewählten Version als **neueste** Version. Die Versionen dazwischen bleiben erhalten; nichts geht verloren.""",
            """All versions of the selected entry, newest first, with time, person and the changed fields (highlighted).

- **Restore this version** stores the content of the chosen version as the **newest** version. The versions in between remain; nothing is lost.""",
        ),
    ),
    "user_role": (
        ("Rollen", "Roles"),
        (
            """- **nur lesen:** alles ansehen, auswerten und exportieren; das Menü *Erfassen* ist ausgeblendet.
- **schreiben:** zusätzlich Werte und Stammdaten anlegen, ändern und löschen.
- **Vollzugriff:** alle Rechte auf die Datenbank, auch am Schema vorbei. Nur für Betrieb und Entwicklung.
- Ein gesperrtes Konto kann sich nicht mehr anmelden; seine Änderungen bleiben erhalten.""",
            """- **read only:** look at, analyse and export everything; the *Enter* menu is hidden.
- **write:** also create, change and delete values and master data.
- **full access:** all rights on the database, also around the schema. Only for operations and development.
- A locked account can no longer log in; its changes remain.""",
        ),
    ),
}


def help_text(key: str, lang: str) -> Tuple[str, str]:
    """Title and body of the explanation behind a "?" button."""
    title, body = HELP[key]
    return title[_index(lang)], body[_index(lang)]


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

    'name_kurz_de' -> 'Kurzname (de)'; columns and foreign keys use `COLUMN_NAMES`,
    e.g. 'laendernamen_en' -> 'Country name (en)' in English.
    """
    for suffix in ("_de", "_en"):
        if name.endswith(suffix):
            return f"{field_title(name[: -len(suffix)], lang)} ({suffix[1:]})"
    if name in COLUMN_NAMES:
        return COLUMN_NAMES[name][_index(lang)]
    if name in TABLE_NAMES:
        return table_title(name, lang)
    return name.replace("_", " ").capitalize()
