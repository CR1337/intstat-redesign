import asyncio
import hashlib
import json
import math
import re
from typing import Dict, List, Optional, Tuple

import pandas as pd
from shiny import module, reactive, render, req, ui
from shiny.types import SilentException

import breakdowns
import colours
import importing
import providers
import queries
from formatting import missing, number
from help import help_button, labelled
from i18n import field_title, t
from messages import friendly, unreadable_file
from modules.indicator_wizard import indicator_wizard_server
from providers import api as provider_api
from providers import bulk as provider_bulk
from providers.apis import API_PROVIDERS
from providers.base import Dataset
from quality import rate_indicators
from schema import Labels
from state import State, keep

# key of values without a breakdown value in lookups by (country, breakdown value, year)
NO_BREAKDOWN: int = -1

STATUS_STYLES = {
    "new": colours.cell_background(colours.BLUE_PALE),
    "changed": colours.cell_background(colours.BLUE_LIGHT),
    "error": colours.cell_background(colours.RED_LIGHT),
}


# the steps of the import wizard; "layout" is the column mapping of an own table or the series of provider data
STEPS: Tuple[str, ...] = ("data", "indicator", "layout", "details", "check")


@module.ui
def importer_ui():
    """A wizard: the data, then only what they do not say themselves, then the preview.

    Every step stays in the page (hidden ones too), so the inputs of skipped steps keep their values.
    """
    return ui.div(
        ui.output_ui("stepper"),
        ui.navset_hidden(
            ui.nav_panel(
                "data",
                ui.layout_sidebar(ui.sidebar(ui.output_ui("controls"), width=340), ui.output_ui("overview")),
                value="data",
            ),
            ui.nav_panel("indicator", ui.output_ui("indicator_step"), value="indicator"),
            ui.nav_panel("layout", ui.output_ui("mapping"), value="layout"),
            ui.nav_panel("details", ui.output_ui("details_step"), value="details"),
            ui.nav_panel(
                "check",
                ui.output_ui("recognised"),
                ui.output_ui("summary"),
                ui.output_data_frame("preview"),
                ui.output_ui("apply_bar"),
                value="check",
            ),
            id="step", selected="data",
        ),
        ui.output_ui("step_nav"),
        class_="import-wizard",
    )


@module.server
def importer_server(input, output, session, state: State):

    @reactive.calc
    def labels() -> Labels:
        state.version()
        req(state.db())
        return Labels(state.db(), state.lang())

    @reactive.calc
    def indicators() -> pd.DataFrame:
        state.version()
        req(state.db())
        return queries.indicators(state.db())

    @output(suspend_when_hidden=False)
    @render.ui
    def controls():
        """Tabs for the origin of the data: a file, or fetched from a provider's API."""
        lang = state.lang()
        file_tab = ui.div(
            ui.input_file(
                "file", labelled(t("import_file", lang), "import_file", lang),
                accept=[".csv", ".xlsx", ".xls", ".txt", ".tsv", ".gz", ".zip", ".json", ".xml"], width="100%",
                button_label=t("file_browse", lang), placeholder=t("file_none", lang),
            ),
            # a bulk archive too large to read whole: what to read from it
            ui.output_ui("bulk_filters"),
            class_="pt-3",
        )
        api_tab = ui.div(
            ui.input_radio_buttons(
                "api_provider", t("api_provider", lang),
                {key: providers.display_name(module, lang) for key, module in API_PROVIDERS.items()},
                selected=keep(input, "api_provider", next(iter(API_PROVIDERS))), width="100%",
            ),
            ui.output_ui("api_filters"),
            ui.input_numeric("api_since", t("api_since", lang), value=keep(input, "api_since", None), min=1900, max=2100, width="100%"),
            ui.output_ui("api_estimate"),
            ui.input_action_button("api_fetch", t("api_fetch", lang), class_="btn-primary w-100"),
            class_="api-box pt-3",
        )
        return ui.TagList(
            ui.div(
                ui.navset_tab(
                    ui.nav_panel(t("origin_file", lang), file_tab, value="file"),
                    ui.nav_panel(t("origin_api", lang), api_tab, value="api"),
                    id="origin", selected=keep(input, "origin", "file"),
                ),
                # the "?" sits in the tab bar, after the two tabs
                ui.div(help_button("import_origin", lang), class_="origin-help"),
                class_="origin-tabs",
            ),
        )

    wanted: Dict[str, str] = {}
    CHOOSE = ""

    @output(suspend_when_hidden=False)
    @render.ui
    def indicator_step():
        """Step 2: the indicator, found through its source identifier or chosen; a breakdown value or column."""
        lang = state.lang()
        if origin() == "api":
            # fetched data: the indicator is the one linked to the series, or one is linked here
            return ui.card(ui.card_header(labelled(t("wiz_step_indicator", lang), "import_steps", lang)), ui.output_ui("api_meta"))
        grouped: Dict[str, Dict[str, str]] = {}
        for row in indicators().to_dict("records"):
            grouped.setdefault(row[f"thema_{lang}"] or "—", {})[str(row["indikatoren_id"])] = row[f"name_{lang}"]
        grouped = {k: dict(sorted(v.items(), key=lambda i: i[1])) for k, v in sorted(grouped.items())}
        # an indicator the wizard has just created is chosen once its name is in the list; nothing is chosen for the
        # person: an own table never names its indicator
        selected = wanted.pop("indicator", None) or keep(input, "indicator", CHOOSE)
        return ui.card(
            ui.card_header(labelled(t("wiz_step_indicator", lang), "import_steps", lang)),
            ui.output_ui("indicator_intro"),
            ui.layout_columns(
                ui.input_selectize("indicator", t("indicator", lang), {CHOOSE: t("wiz_choose", lang), **grouped},
                                   selected=selected, width="100%"),
                ui.output_ui("breakdown_box"),
                col_widths=[6, 6], class_="filter-row",
            ),
            ui.output_ui("indicator_extras"),
        )

    @output(suspend_when_hidden=False)
    @render.ui
    def indicator_intro():
        """What the data say about their indicator."""
        lang = state.lang()
        ds = dataset()
        if ds is None:
            return ui.p(t("wiz_indicator_own", lang), class_="mb-2")
        matches = providers.matching_indicators(ds, references())
        if matches:
            name = indicators().set_index("indikatoren_id").loc[matches[0][0], f"name_{lang}"]
            return ui.div(t("wiz_indicator_found", lang, name, references().get(matches[0][0]) or ""),
                          class_="alert alert-success small py-2")
        return ui.div(t("wiz_indicator_missing", lang, providers.display_name(ds.module, lang), ds.code),
                      class_="alert alert-warning small py-2")

    @output(suspend_when_hidden=False)
    @render.ui
    def indicator_extras():
        """For provider files: the identifier that would find the chosen indicator next time, or a new indicator."""
        lang = state.lang()
        ds = dataset()
        if ds is None:
            return None
        reference = providers.reference(ds, selected_codes())
        row = indicator()
        hint = None
        if row is not None and (row["quellen_indikatoren_id"] or "").strip().lower() != reference.lower():
            hint = ui.p(t("provider_reference", lang, reference), class_="small text-muted mt-1 mb-0")
        return ui.TagList(
            hint,
            # a file's series may be one no indicator is meant for yet
            ui.div(
                ui.span(t("wizard_offer_file", lang), class_="small text-muted me-2"),
                ui.input_action_button("new_indicator", t("wizard_open", lang), class_="btn-sm"),
                class_="mt-2",
            ),
        )

    @output(suspend_when_hidden=False)
    @render.ui
    def details_step():
        """Step 4: source, licence and footnotes; for provider data also the flags and the conversion factor."""
        lang = state.lang()
        lbl = labels()
        ds = dataset_or_none()
        header = ui.card_header(labelled(t("wiz_step_details", lang), "import_steps", lang))
        factor = None
        if ds is not None:
            factor = ui.input_numeric("factor", labelled(t("provider_factor", lang), "provider_factor", lang),
                                      value=keep(input, "factor", 1), width="100%")
        if origin() == "api":
            source, licence = provider_source(), provider_licence()
            parts = [f"{t('source', lang)}: {lbl.label('quellen', source)}" if source is not None else "",
                     f"{t('licence', lang)}: {lbl.label('lizenzen', licence)}" if licence is not None else "",
                     t("api_footnotes_from_flags", lang)]
            # what the database lacks for this provider is asked, never left out silently
            missing = []
            if source is None:
                missing.append(ui.input_selectize("source", t("source", lang), {"": t("as_previous_year", lang), **lbl.choices("quellen")},
                                                  selected=keep(input, "source", ""), width="100%"))
            if licence is None:
                missing.append(ui.input_selectize("licence", t("licence", lang), {"": t("as_previous_year", lang), **lbl.choices("lizenzen")},
                                                  selected=keep(input, "licence", ""), width="100%"))
            question = [
                t("api_missing_source", lang, providers.display_name(ds.module, lang)) if ds is not None and source is None else "",
                t("api_missing_licence", lang, getattr(ds.module, "LICENCE", "")) if ds is not None and licence is None else "",
                t("api_missing_choose", lang),
            ]
            return ui.card(
                header,
                ui.div(" · ".join(p for p in parts if p), class_="alert alert-success small py-2"),
                ui.p(" ".join(q for q in question if q), class_="mb-2") if missing else None,
                ui.layout_columns(*missing, factor, col_widths=[3] * (len(missing) + 1), class_="filter-row"),
                ui.output_ui("provider_extras"),
            )
        intro = t("wiz_details_own", lang) if ds is None else t("wiz_details_provider", lang, providers.display_name(ds.module, lang))
        return ui.card(
            header,
            ui.p(intro, class_="mb-2"),
            ui.layout_columns(
                ui.input_selectize("source", t("source", lang), {"": t("as_previous_year", lang), **lbl.choices("quellen")},
                                   selected=keep(input, "source", ""), width="100%"),
                ui.input_selectize("licence", t("licence", lang), {"": t("as_previous_year", lang), **lbl.choices("lizenzen")},
                                   selected=keep(input, "licence", ""), width="100%"),
                ui.input_selectize("footnote", t("footnote_for_all", lang), {"": "—", **lbl.choices("metadaten")},
                                   selected=keep(input, "footnote", ""), width="100%"),
                factor,
                col_widths=[3, 3, 3, 3], class_="filter-row",
            ),
            ui.output_ui("provider_extras"),
        )

    def dataset_or_none() -> Optional[Dataset]:
        """The provider data, None for an own table or before there are data."""
        try:
            return dataset()
        except SilentException:
            return None

    def indicator_id() -> Optional[int]:
        """The indicator the values are for: chosen for a file, found through its source identifier for the API."""
        if origin() == "api":
            return api_indicator_id()
        value = input.indicator() if "indicator" in input else None
        return int(value) if value else None

    def indicator() -> Optional[pd.Series]:
        chosen = indicator_id()
        if chosen is None:
            return None
        match = indicators()[indicators()["indikatoren_id"] == chosen]
        return None if match.empty else match.iloc[0]

    def source_id() -> Optional[int]:
        if origin() == "api" and provider_source() is not None:
            return provider_source()
        return int(input.source()) if "source" in input and input.source() else None

    def licence_id() -> Optional[int]:
        if origin() == "api" and provider_licence() is not None:
            return provider_licence()
        return int(input.licence()) if "licence" in input and input.licence() else None

    def general_footnotes() -> List[int]:
        """The footnote for all values; from the API only the flags become footnotes."""
        if origin() == "api":
            return []
        return [int(input.footnote())] if input.footnote() else []

    # an indicator with a breakdown: the breakdown value for the whole file, or a column with one per row
    FROM_COLUMN = "column"

    @output(suspend_when_hidden=False)
    @render.ui
    def breakdown_box():
        lang = state.lang()
        ugl_id = breakdowns.of_indicator(indicator())
        if ugl_id is None:
            return None
        choices = {FROM_COLUMN: t("breakdown_from_column", lang), **breakdowns.value_choices(state.db(), labels(), ugl_id)}
        selected = keep(input, "breakdown", FROM_COLUMN)
        return ui.input_selectize(
            "breakdown", breakdowns.title(labels(), ugl_id, lang), choices,
            selected=selected if selected in choices else FROM_COLUMN, width="100%",
        )

    def breakdown_from_column() -> bool:
        if breakdowns.of_indicator(indicator()) is None:
            return False
        if origin() == "api":
            # fetched data bring the breakdown as a dimension (e.g. partner countries)
            return True
        # waits until the breakdown input exists, and follows its changes
        return input.breakdown() == FROM_COLUMN

    def fixed_breakdown() -> Optional[int]:
        """The breakdown value chosen for the whole file, None without a breakdown or when it comes from a column."""
        if breakdowns.of_indicator(indicator()) is None or origin() == "api":
            return None
        value = input.breakdown()
        req(value)
        return None if value == FROM_COLUMN else int(value)

    @reactive.calc
    def breakdown_lookup() -> Dict[str, int]:
        ugl_id = breakdowns.of_indicator(indicator())
        if ugl_id is None:
            return {}
        values = state.db().fetch_df(
            "SELECT ugl_werte_id, name, laender_id FROM view_ugl_werte_aktuell WHERE untergliederungen_id = %s;", [ugl_id]
        )
        return importing.breakdown_lookup(values, queries.countries(state.db()))

    # file and column mapping

    @reactive.calc
    def upload() -> Tuple[bytes, str]:
        file = input.file()
        req(file)
        with open(file[0]["datapath"], "rb") as f:
            return f.read(), file[0]["name"]

    def unreadable(e: Exception):
        ui.notification_show(unreadable_file(e, state.lang()), type="error", duration=10)
        req(False)

    def origin() -> str:
        """'file' or 'api' (fetched from Eurostat); a file until the sidebar is drawn."""
        try:
            return input.origin()
        except SilentException:
            return "file"

    @reactive.calc
    def dataset() -> Optional[Dataset]:
        """The data of a provider (Eurostat, OECD, World Bank), from a file or fetched; None for an ordinary file.

        Both arrive as the same Dataset, so everything after this point treats them alike.
        """
        if origin() == "api":
            fetched = api_data()
            req(fetched is not None)
            return fetched
        if bulk_or_none() is not None:
            # a bulk archive: only the rows read from it, once they are chosen and read
            read = bulk_data()
            req(read is not None and read[0] == input.file()[0]["datapath"])
            return read[1]
        content, name = upload()
        try:
            return providers.read(content, name)
        except Exception as e:
            unreadable(e)

    @reactive.calc
    def frame() -> pd.DataFrame:
        # a bulk archive is never read whole
        req(bulk_or_none() is None)
        content, name = upload()
        try:
            return importing.read_file(content, name)
        except Exception as e:
            unreadable(e)

    # the file the column mapping was made for: a new file is recognised afresh instead of keeping old choices
    mapped_file: Dict[str, str] = {"path": ""}

    @output(suspend_when_hidden=False)
    @render.ui
    def mapping():
        """Step 3: the columns of an own table, or the series of provider data."""
        if dataset() is not None:
            return provider_mapping()
        lang = state.lang()
        df = frame()
        path = input.file()[0]["datapath"]
        same_file = mapped_file["path"] == path
        mapped_file["path"] = path
        # a different layout shows different column choices, so the mapping follows the layout buttons
        current_layout = input.layout() if "layout" in input else None
        layout = (current_layout if same_file else None) or importing.detect_layout(df)
        guess = importing.guess_columns(df, layout)
        columns = list(df.columns)

        def chosen(name: str, default: Optional[str]) -> Optional[str]:
            value = keep(input, name, default) if same_file else default
            return value if value in columns else default

        layouts = {"wide": t("layout_wide", lang), "long": t("layout_long", lang)}
        selects = [
            ui.input_radio_buttons("layout", labelled(t("layout", lang), "import_layout", lang), layouts, selected=layout, inline=True),
            ui.input_select("country_column", t("country_column", lang), columns, selected=chosen("country_column", guess["country"])),
        ]
        if breakdown_from_column():
            breakdown_guess = importing.guess_breakdown_column(df, exclude=[guess["country"]]) or columns[0]
            selects.append(ui.input_select(
                "breakdown_column", t("breakdown_column", lang), columns, selected=chosen("breakdown_column", breakdown_guess),
            ))
        if layout == "long":
            selects += [
                ui.input_select("year_column", t("year_column", lang), columns, selected=chosen("year_column", guess["year"])),
                ui.input_select("value_column", t("value_column", lang), columns, selected=chosen("value_column", guess["value"])),
            ]
        else:
            years = importing.year_columns(df)
            selects.append(ui.p(t("year_columns_found", lang, len(years), years[0] if years else "", years[-1] if years else ""), class_="small text-muted"))
        return ui.card(
            ui.card_header(labelled(t("import_columns", lang, len(df)), "import_steps", lang)),
            ui.layout_columns(*selects, col_widths=[3] * len(selects), class_="filter-row"),
            ui.output_ui("unmatched"),
        )

    @reactive.calc
    def long() -> pd.DataFrame:
        if dataset() is not None:
            return provider_long()
        df = frame()
        layout = input.layout()
        # the browser may still report columns of the previous file or layout until the mapping is redrawn
        req(layout, input.country_column() in df.columns)
        breakdown_column = None
        if breakdown_from_column():
            req(input.breakdown_column() in df.columns)
            breakdown_column = input.breakdown_column()
        if layout == "long":
            req(input.year_column() in df.columns, input.value_column() in df.columns)
            return importing.to_long(df, "long", input.country_column(), input.year_column(), input.value_column(), breakdown_column)
        return importing.to_long(df, "wide", input.country_column(), breakdown=breakdown_column)

    @reactive.calc
    def lookup() -> Dict[str, int]:
        state.version()
        return importing.country_lookup(queries.countries(state.db()))

    def match(raw: str, key: Optional[str] = None, manual: Optional[Dict[str, int]] = None) -> Optional[int]:
        """The country of a row; provider files are matched by their code (`match_key`, e.g. GR for Eurostat's EL)."""
        if manual and raw in manual:
            return manual[raw]
        return importing.match_country(raw if key is None else key, lookup())

    def unmatched_names() -> List[str]:
        df = long()
        if "problem" in df:
            # aggregates (EU27_2020) are no countries and are skipped anyway
            df = df[df["problem"] == ""]
        pairs = df[["country_raw"] + (["match_key"] if "match_key" in df else [])].dropna(subset=["country_raw"])
        return sorted({
            r["country_raw"] for r in pairs.drop_duplicates().to_dict("records")
            if str(r["country_raw"]).strip() and match(r["country_raw"], r.get("match_key")) is None
        })

    def mapping_input(prefix: str, name: str) -> str:
        """The id of the input assigning a name by hand; from the name, so it stays with it when the list changes."""
        return f"{prefix}_{hashlib.md5(name.encode('utf-8')).hexdigest()[:12]}"

    def unknown_breakdown_values() -> List[str]:
        """Breakdown values of the rows that are not in the database (none without a breakdown from the data)."""
        if not breakdown_from_column():
            return []
        df = long()
        if "problem" in df:
            df = df[df["problem"] == ""]
        values = {str(v) for v in df["breakdown_raw"].dropna() if str(v).strip()}
        return sorted(v for v in values if breakdown_lookup().get(importing.normalise(v)) is None)

    @output(suspend_when_hidden=False)
    @render.ui
    def unmatched():
        """Countries and breakdown values the database does not know: assigned by hand or skipped."""
        lang = state.lang()
        names = unmatched_names()
        values = unknown_breakdown_values()
        parts = []
        if names:
            choices = {"": t("skip_rows", lang), **labels().choices("laender")}
            inputs = [
                # plain selects: a provider may bring a hundred countries the database lacks, too many for selectize
                ui.input_select(mapping_input("map", name), name, choices,
                                selected=keep(input, mapping_input("map", name), ""), width="100%")
                for name in names
            ]
            parts += [
                ui.h6(t("provider_unmatched" if dataset() is not None else "unmatched_countries", lang, len(names)), class_="mt-2"),
                ui.layout_columns(*inputs, col_widths=[3] * len(inputs), class_="filter-row"),
            ]
        if values:
            ugl_id = breakdowns.of_indicator(indicator())
            choices = {"": t("skip_rows", lang), **breakdowns.value_choices(state.db(), labels(), ugl_id)}
            inputs = [
                ui.input_select(mapping_input("bmap", value), value, choices,
                                selected=keep(input, mapping_input("bmap", value), ""), width="100%")
                for value in values
            ]
            parts += [
                ui.h6(t("unmatched_breakdown", lang, len(values), labels().label("ugl", ugl_id)), class_="mt-3"),
                ui.layout_columns(*inputs, col_widths=[3] * len(inputs), class_="filter-row"),
            ]
        return ui.div(*parts) if parts else None

    def chosen_by_hand(prefix: str, names: List[str]) -> Dict[str, int]:
        """name -> id chosen for it; reading the inputs makes them dependencies, so a choice updates the preview."""
        result = {}
        for name in names:
            input_id = mapping_input(prefix, name)
            chosen = input[input_id]() if input_id in input else ""
            if chosen:
                result[name] = int(chosen)
        return result

    def manual_mapping() -> Dict[str, int]:
        return chosen_by_hand("map", unmatched_names())

    def manual_breakdowns() -> Dict[str, int]:
        return chosen_by_hand("bmap", unknown_breakdown_values())

    # fetching from a provider's API (Eurostat, OECD, World Bank): search its catalogue, narrow the dimensions, fetch

    api_data: reactive.Value[Optional[Dataset]] = reactive.value(None)

    def api_module():
        """The API module of the chosen provider (providers.api describes what each offers)."""
        chosen = input.api_provider() if "api_provider" in input else None
        return API_PROVIDERS.get(chosen or "", next(iter(API_PROVIDERS.values())))

    @reactive.effect
    @reactive.event(input.api_provider, ignore_init=True)
    def _other_provider():
        # data of the previous provider would otherwise stay on the page
        api_data.set(None)

    def api_failed(e: Exception):
        lang = state.lang()
        key = ("api_too_large" if isinstance(e, provider_api.TooLarge)
               else "api_format_changed" if isinstance(e, provider_api.FormatChanged) else "api_error")
        ui.notification_show(t(key, lang, providers.display_name(api_module(), lang), str(e)), type="error", duration=12)
        req(False)

    @reactive.calc
    def api_catalogue() -> pd.DataFrame:
        try:
            return api_module().catalogue(state.lang())
        except provider_api.ApiError as e:
            api_failed(e)

    @reactive.calc
    def references() -> Dict[int, Optional[str]]:
        """indikatoren_id -> source identifier (Kennung bei der Quelle)."""
        table = indicators()
        return dict(zip(table["indikatoren_id"].astype(int), table["quellen_indikatoren_id"]))

    @reactive.calc
    def linked_datasets() -> Dict[str, Dict[str, List[str]]]:
        """Datasets indicators name in their source identifier (lower case), with the codes they name."""
        return providers.referenced_datasets(references())

    # the provider's catalogue, browsed in the main area: topics on the left, every entry in a grid on the right

    chosen_code: reactive.Value[str] = reactive.value("")
    TOPIC_SEPARATOR = "||"
    ALL, LINKED, UNLINKED = "", "linked", "unlinked"

    @reactive.effect
    @reactive.event(input.api_provider, ignore_init=True)
    def _forget_choice():
        chosen_code.set("")

    @reactive.calc
    def linked_names() -> Dict[str, List[str]]:
        """Dataset code (lower case) -> names of the indicators whose source identifier names it."""
        lang = state.lang()
        names: Dict[str, List[str]] = {}
        for name, reference in zip(indicators()[f"name_{lang}"], indicators()["quellen_indikatoren_id"]):
            code, _ = providers.parse_reference(reference)
            if code:
                names.setdefault(code, []).append(name)
        return names

    def topic_value(category: str, subcategory: str = "") -> str:
        return f"{category}{TOPIC_SEPARATOR}{subcategory}" if subcategory else category

    @reactive.calc
    def catalogue_filtered_without_topic() -> pd.DataFrame:
        """The catalogue after search and the other filters, before the topic: the counts in the topic tree."""
        table = api_catalogue()
        text = (input.api_search() or "").strip() if "api_search" in input else ""
        hits = provider_api.search(table, text, limit=None)
        linked = set(linked_names())
        wanted = input.api_linked() if "api_linked" in input else ALL
        if wanted == LINKED:
            hits = hits[hits["code"].str.lower().isin(linked)]
        elif wanted == UNLINKED:
            hits = hits[~hits["code"].str.lower().isin(linked)]
        kind = input.api_kind() if "api_kind" in input else ""
        if kind:
            hits = hits[hits["kind"] == kind]
        until = input.api_until() if "api_until" in input else None
        if until:
            hits = hits[hits["end"].map(provider_api.year).fillna(0) >= int(until)]
        return hits

    @reactive.calc
    def catalogue_filtered() -> pd.DataFrame:
        hits = catalogue_filtered_without_topic()
        topic = input.api_topic() if "api_topic" in input else ""
        if topic:
            category, _, subcategory = topic.partition(TOPIC_SEPARATOR)
            hits = hits[provider_api.in_topic(hits, "" if topic == "-" else category, subcategory)]
        return hits

    @output(suspend_when_hidden=False)
    @render.ui
    def overview():
        """Which files can be read and what the chosen one is, or the provider's catalogue to choose from."""
        lang = state.lang()
        if origin() == "api":
            return catalogue_browser(lang)
        if not input.file():
            return file_kinds(lang)
        ds = dataset_or_none()
        opened = bulk_or_none()
        if opened is not None and ds is None:
            struct = opened.structure
            sizes = ", ".join(f"{number(len(struct.codes[d]), 0, lang)} × {title}" for d, title in struct.dimensions.items())
            text = t("bulk_file", lang, providers.display_name(providers.PROVIDERS[opened.provider], lang), struct.code,
                     opened.file_format, sizes)
            return ui.TagList(
                ui.div(ui.strong(input.file()[0]["name"]), ": ", text, class_="alert alert-info py-2 loaded-file"),
                file_kinds(lang),
            )
        if ds is not None:
            text = t("provider_file", lang, providers.display_name(ds.module, lang), ds.code, ds.file_format,
                     number(int(ds.observations["value"].notna().sum()), 0, lang))
        else:
            try:
                df = frame()
            except SilentException:
                return file_kinds(lang)
            text = t("wiz_loaded_table", lang, len(df), len(df.columns))
        return ui.TagList(
            ui.div(ui.strong(input.file()[0]["name"]), ": ", text, class_="alert alert-success py-2 loaded-file"),
            file_kinds(lang),
        )

    def file_kinds(lang: str):
        """What can be imported from where, as a table."""
        # one row per provider module: its name, and the texts fmt_<key>_formats and fmt_<key>_where
        rows = [(t("fmt_own", lang), t("fmt_own_formats", lang), t("fmt_own_where", lang))] + [
            (providers.display_name(module, lang), t(f"fmt_{key}_formats", lang), t(f"fmt_{key}_where", lang))
            for key, module in providers.PROVIDERS.items()
        ]

        return ui.card(
            ui.card_header(labelled(t("fmt_title", lang), "provider_import", lang)),
            ui.p(t("fmt_intro", lang), class_="small mb-2"),
            ui.tags.table(
                ui.tags.thead(ui.tags.tr(*[ui.tags.th(t(k, lang)) for k in ("fmt_source", "fmt_formats", "fmt_where")])),
                ui.tags.tbody(*[
                    ui.tags.tr(ui.tags.td(ui.strong(source)), ui.tags.td(formats), ui.tags.td(where))
                    for source, formats, where in rows
                ]),
                class_="table table-sm small mb-1 file-kinds",
            ),
            ui.p(t("fmt_after", lang), class_="small text-muted mb-0"),
            class_="mb-3",
        )

    def catalogue_browser(lang: str):
        table = api_catalogue()
        module = api_module()
        name = providers.display_name(module, lang)
        filters = [
            ui.input_text("api_search", labelled(t("api_search", lang), "api_search", lang), value=keep(input, "api_search", ""),
                          placeholder=t("api_search_placeholder", lang), width="100%"),
            ui.input_selectize("api_topic", t("api_topic", lang), topic_choices(table, lang),
                               selected=keep(input, "api_topic", ""), width="100%"),
            ui.input_select("api_linked", t("api_linked_filter", lang), {
                ALL: t("api_linked_all", lang), LINKED: t("api_linked_yes", lang), UNLINKED: t("api_linked_no", lang),
            }, selected=keep(input, "api_linked", ALL), width="100%"),
        ]
        kinds = [k for k in ("dataset", "table") if k in set(table["kind"])]
        if len(kinds) > 1:
            filters.append(ui.input_select("api_kind", t("api_kind", lang), {
                "": t("api_kind_all", lang), **{k: t(f"api_kind_{k}", lang) for k in kinds},
            }, selected=keep(input, "api_kind", ""), width="100%"))
        if table["end"].map(provider_api.year).notna().any():
            filters.append(ui.input_numeric("api_until", t("api_until", lang), value=keep(input, "api_until", None),
                                            min=1900, max=2100, width="100%"))
        # open while choosing; once data are fetched it folds away to make room for the preview
        is_open = api_data() is None
        filters_row = ui.layout_columns(*filters, col_widths={3: [5, 4, 3], 4: [4, 3, 3, 2], 5: [3, 3, 2, 2, 2]}[len(filters)],
                                        class_="filter-row")
        missing = missing_references(table, module, lang)
        return ui.accordion(
            ui.accordion_panel(
                t("api_catalogue_title", lang, name, number(len(table), 0, lang)),
                missing,
                filters_row,
                ui.layout_columns(
                    ui.div(ui.output_ui("api_tree"), class_="topic-tree"),
                    ui.div(ui.output_ui("api_count"), ui.output_data_frame("api_grid"), class_="catalogue-grid"),
                    col_widths=[3, 9],
                ),
                value="catalogue",
            ),
            id="api_browser", open="catalogue" if is_open else False, class_="mb-3",
        )

    def missing_references(table: pd.DataFrame, module, lang: str):
        """Indicators naming a dataset of this provider that its catalogue no longer has (renamed or withdrawn)."""
        known = set(table["code"].str.lower())
        missing = []
        for name, text in zip(indicators()[f"name_{lang}"], indicators()["quellen_indikatoren_id"]):
            code, _ = providers.parse_reference(text)
            if code and module.owns(code) and code not in known:
                missing.append(f"{name} ({str(text).split('?', 1)[0]})")
        if not missing:
            return None
        return ui.tags.details(
            ui.tags.summary(t("api_missing_refs", lang, len(missing), providers.display_name(module, lang))),
            ui.p(", ".join(sorted(missing)), class_="mb-1"),
            ui.div(t("api_missing_refs_hint", lang)),
            class_="alert alert-warning small py-2 missing-refs",
        )

    def topic_choices(table: pd.DataFrame, lang: str) -> Dict[str, str]:
        choices = {"": t("api_topic_all", lang)}
        for category, subcategories in provider_api.topic_tree(table).items():
            if not category:
                choices["-"] = t("api_no_topic", lang)
                continue
            choices[topic_value(category)] = category
            for subcategory in subcategories:
                if subcategory:
                    choices[topic_value(category, subcategory)] = f"{category} › {subcategory}"
        return choices

    @render.ui
    def api_tree():
        """The provider's topics with the number of entries, after search and filters; a click filters the grid."""
        lang = state.lang()
        tree = provider_api.topic_tree(catalogue_filtered_without_topic())
        current = input.api_topic() if "api_topic" in input else ""
        pick = session.ns("api_topic_pick")

        def link(label: str, value: str, count: int, strong: bool = False):
            active = " active" if value == current else ""
            return ui.tags.a(
                ui.span(label, class_="fw-semibold" if strong else ""), ui.span(number(count, 0, lang), class_="badge text-bg-light ms-1"),
                href="#", class_=f"topic-link{active}",
                onclick=f"Shiny.setInputValue({json.dumps(pick)}, {json.dumps(value)}, {{priority: 'event'}}); return false;",
            )

        items = [ui.div(link(t("api_topic_all", lang), "", len(catalogue_filtered_without_topic()), True), class_="topic-item mb-1")]
        for category, subcategories in tree.items():
            total = sum(subcategories.values())
            if not category:
                items.append(ui.div(link(t("api_no_topic", lang), "-", total, True), class_="topic-item"))
                continue
            named = {s: n for s, n in subcategories.items() if s}
            head = link(category, topic_value(category), total, True)
            if not named:
                items.append(ui.div(head, class_="topic-item"))
                continue
            opened = current.split(TOPIC_SEPARATOR)[0] == category
            items.append(ui.tags.details(
                ui.tags.summary(head),
                ui.tags.ul(*[ui.tags.li(link(s, topic_value(category, s), n)) for s, n in named.items()], class_="list-unstyled topic-sub"),
                open=opened or None,
            ))
        if len(items) == 1:
            items.append(ui.p(t("api_no_hits", lang), class_="small text-muted"))
        return ui.div(ui.p(t("api_topics", lang), class_="small text-muted mb-1"), *items)

    @reactive.effect
    @reactive.event(input.api_topic_pick)
    def _topic_picked():
        ui.update_selectize("api_topic", selected=input.api_topic_pick())

    @render.ui
    def api_count():
        lang = state.lang()
        hits = catalogue_filtered()
        chosen = chosen_code()
        return ui.p(t("api_hits", lang, number(len(hits), 0, lang)) + (" " + t("api_choose_hint", lang) if not chosen else ""),
                    class_="small text-muted mb-1")

    GRID_COLUMNS = ("code", "title", "topic", "indicator", "period", "values", "updated")

    @render.data_frame
    def api_grid():
        lang = state.lang()
        hits = catalogue_filtered()
        text = (input.api_search() or "").strip() if "api_search" in input else ""
        if not text:
            # browsing: grouped by topic, the linked entries first within it
            linked = set(linked_names())
            hits = hits.assign(_linked=~hits["code"].str.lower().isin(linked)).sort_values(
                ["category", "subcategory", "_linked", "title"], key=lambda c: c.str.casefold() if c.dtype == object else c,
            ).drop(columns="_linked")
        names = linked_names()
        columns = {
            t("api_col_code", lang): hits["code"],
            t("api_col_title", lang): hits["title"],
            t("api_col_topic", lang): [" › ".join(p for p in (c, s) if p) for c, s in zip(hits["category"], hits["subcategory"])],
            t("api_col_indicator", lang): ["★ " + ", ".join(names[c.lower()]) if c.lower() in names else "" for c in hits["code"]],
        }
        if hits["end"].astype(str).str.strip().ne("").any():
            columns[t("api_col_period", lang)] = [f"{a}–{b}" if a or b else "" for a, b in zip(hits["start"], hits["end"])]
        if hits["values"].notna().any():
            columns[t("api_col_values", lang)] = [number(v, 0, lang) if pd.notna(v) else "" for v in hits["values"]]
        if hits["updated"].astype(str).str.strip().ne("").any():
            columns[t("api_col_updated", lang)] = hits["updated"]
        frame = pd.DataFrame(columns).reset_index(drop=True)
        # long codes (OECD) may break anywhere; titles wide enough to stay short
        styles = [{"cols": [0], "style": {"overflow-wrap": "anywhere", "min-width": "7.5rem"}}, {"cols": [1], "style": {"min-width": "12rem"}}]
        return render.DataGrid(frame, selection_mode="row", width="100%", height="60vh", styles=styles,
                               summary=t("grid_summary", state.lang()))

    @reactive.effect
    @reactive.event(input.api_grid_cell_selection)
    def _dataset_picked():
        try:
            picked = api_grid.data_view(selected=True)
        except Exception:
            return
        if picked is not None and len(picked):
            chosen_code.set(str(picked.iloc[0, 0]))

    @reactive.effect
    def _single_hit():
        # a search that leaves exactly one entry chooses it, e.g. a typed code
        hits = catalogue_filtered()
        if len(hits) == 1:
            with reactive.isolate():
                if chosen_code() != hits["code"].iloc[0]:
                    chosen_code.set(str(hits["code"].iloc[0]))

    @reactive.calc
    def api_structure() -> provider_api.Structure:
        code = chosen_code()
        # after switching the provider the previous provider's choice is forgotten a moment later
        req(code, code in set(api_catalogue()["code"]))
        try:
            return api_module().structure(code, state.lang())
        except provider_api.ApiError as e:
            api_failed(e)

    def filter_input(dimension: str, prefix: str = "api") -> str:
        return f"{prefix}_dim_" + re.sub(r"\W", "_", dimension)

    def reference_presets(struct: provider_api.Structure) -> Dict[str, List[str]]:
        """The codes of every indicator linked to this dataset, so one request brings all their series; fitted to the
        dimensions the provider has now, in case it renamed some."""
        presets: Dict[str, List[str]] = {}
        for text in references().values():
            code, named = providers.parse_reference(text)
            if code != struct.code.lower():
                continue
            for dimension, value in providers.resolve(struct.codes, named)[0].items():
                if value not in presets.setdefault(dimension, []):
                    presets[dimension].append(value)
        return presets

    def dimension_inputs(struct: provider_api.Structure, prefix: str, lang: str, single: Tuple[str, ...] = (),
                         groups: Optional[Dict[str, Dict[str, str]]] = None) -> list:
        """A choice of codes per dimension (empty = all); for `single` dimensions exactly one code, grouped by
        `groups` (e.g. the WDI's topics) and with linked datasets marked ★."""
        presets = reference_presets(struct)
        inputs = []
        for dimension, title in struct.dimensions.items():
            codes = struct.codes[dimension]
            if len(codes) <= 1:
                continue
            kept = keep(input, filter_input(dimension, prefix))
            kept = [kept] if isinstance(kept, str) else list(kept or [])
            kept = [c for c in kept if c in codes]
            preset = [c for c in presets.get(dimension, []) if c in codes]
            if dimension in single:
                # the codes linked to an indicator first, then by group (topic)
                linked, marked = linked_datasets(), t("api_linked_yes", lang)
                by_group: Dict[str, Dict[str, str]] = {}
                for c, label in sorted(codes.items()):
                    group = marked if c.lower() in linked else (groups or {}).get(dimension, {}).get(c) or "—"
                    by_group.setdefault(group, {})[c] = ("★ " if group == marked else "") + code_text(c, label)
                ordered = sorted(by_group.items(), key=lambda item: (item[0] != marked, item[0].casefold()))
                choices = {"": t("bulk_choose", lang, title)}
                choices.update(dict(ordered) if len(by_group) > 1 else next(iter(by_group.values()), {}))
                inputs.append(ui.input_selectize(
                    filter_input(dimension, prefix), labelled(title, "import_bulk_single", lang), choices,
                    selected=(kept or preset or [""])[0], width="100%",
                ))
                continue
            selected = preset or kept or struct.default_codes(dimension)
            inputs.append(ui.input_selectize(
                filter_input(dimension, prefix), title, {c: code_text(c, l) for c, l in codes.items()}, selected=selected,
                multiple=True, width="100%", options={"placeholder": t("api_all", lang, len(codes)), "plugins": ["remove_button"]},
            ))
        return inputs

    def chosen_filters(struct: provider_api.Structure, prefix: str) -> Dict[str, List[str]]:
        """Chosen codes per dimension; a dimension without choice comes complete."""
        result = {}
        for dimension, codes in struct.codes.items():
            if len(codes) <= 1:
                continue
            # waits until the input exists
            value = input[filter_input(dimension, prefix)]()
            chosen = [c for c in ([value] if isinstance(value, str) else list(value or [])) if c in codes]
            if chosen:
                result[dimension] = chosen
        return result

    @output(suspend_when_hidden=False)
    @render.ui
    def api_filters():
        lang = state.lang()
        if not chosen_code():
            return ui.div(t("api_choose_in_catalogue", lang), class_="alert alert-info small py-2")
        struct = api_structure()
        return ui.div(
            ui.div(t("api_chosen", lang), class_="small text-muted"),
            ui.p(ui.code(struct.code), " ", struct.title, class_="small fw-semibold mb-2"),
            drift_box(lang, struct.codes, struct.code),
            *dimension_inputs(struct, "api", lang),
        )

    def drift_box(lang: str, codes: Dict[str, Dict[str, str]], dataset_code: str):
        """What changed at the provider since indicators were linked to this dataset: followed, or not findable."""
        drift = providers.reference_drift(codes, dataset_code, references())
        if not drift:
            return None
        names = dict(zip(indicators()["indikatoren_id"].astype(int), indicators()[f"name_{lang}"]))
        lines, broken = [], False
        for indicator_id, changes in drift.items():
            for change in changes:
                broken |= change.kind not in providers.ADJUSTED
                lines.append(ui.tags.li(t(f"drift_{change.kind}", lang, names.get(indicator_id, indicator_id),
                                          change.dimension, change.code, change.now)))
        return ui.div(
            ui.strong(t("drift_title", lang)),
            ui.tags.ul(*lines, class_="mb-1 ps-3"),
            ui.div(t("drift_broken_hint" if broken else "drift_adjusted_hint", lang)),
            class_=f"alert {'alert-warning' if broken else 'alert-info'} small py-2 drift-box",
        )

    def api_choices() -> Dict[str, List[str]]:
        return chosen_filters(api_structure(), "api")

    @render.ui
    def api_estimate():
        lang = state.lang()
        struct = api_structure()
        row = api_catalogue()[api_catalogue()["code"] == struct.code]
        start, end = (row["start"].iloc[0], row["end"].iloc[0]) if not row.empty else ("", "")
        count = api_module().estimate(struct, api_choices(), start, end, input.api_since())
        if count is None:
            # without years in the catalogue (OECD): the number of series, i.e. values per year
            return ui.p(t("api_estimate_series", lang, number(provider_api.series_count(struct, api_choices()), 0, lang)),
                        class_="small text-muted")
        large = count > provider_api.LARGE_SELECTION
        return ui.p(
            t("api_estimate_large" if large else "api_estimate", lang, number(count, 0, lang)),
            class_="small " + ("text-danger" if large else "text-muted"),
        )

    @reactive.effect
    @reactive.event(input.api_fetch)
    async def _fetch():
        lang = state.lang()
        struct = api_structure()
        module = api_module()
        choices, since = api_choices(), input.api_since()
        # a large selection may take a minute: the download runs in a thread, so the progress shows at once and the
        # server keeps answering other sessions meanwhile
        try:
            fetched = await with_progress(t("api_fetching", lang, struct.code, providers.display_name(module, lang)),
                                          module.fetch, struct.code, choices, since, lang)
        except provider_api.NoData:
            ui.notification_show(t("api_empty", lang, providers.display_name(module, lang)), type="warning", duration=8)
            return
        except provider_api.ApiError as e:
            api_failed(e)
        if fetched.observations.empty:
            ui.notification_show(t("api_empty", lang, providers.display_name(module, lang)), type="warning", duration=8)
            return
        api_data.set(fetched)

    async def with_progress(message: str, function, *args):
        """`function(*args)` in a thread, with a progress bar fed by what it reports (providers.api.reporting): the
        megabytes of a large download, the share of a bulk file read."""
        lang = state.lang()
        seen: Dict[str, object] = {"stage": "", "share": None, "done": 0}

        def hook(stage: str, share: Optional[float], done: int) -> None:
            seen.update(stage=stage, share=share, done=done)

        with ui.Progress(min=0, max=1) as progress:
            progress.set(message=message)
            # the task copies the context, so the thread sees the hook
            with provider_api.reporting(hook):
                task = asyncio.ensure_future(asyncio.to_thread(function, *args))
            while not task.done():
                await asyncio.wait({task}, timeout=0.5)
                if seen["stage"]:
                    share = seen["share"]
                    detail = t(f"progress_{seen['stage']}", lang, number(int(seen["done"]) / 1024 ** 2, 0, lang),
                               number(100 * share, 0, lang) if share is not None else "…")
                    progress.set(value=share if share is not None else 0, message=message, detail=detail)
            return task.result()

    # a bulk archive too large to read whole (the World Bank's WDI, FAOSTAT's trade matrices): its code lists say
    # what can be chosen, and only the chosen rows are read

    bulk_data: reactive.Value[Optional[Tuple[str, Dataset]]] = reactive.value(None)  # (file path, rows read)

    @reactive.calc
    def bulk() -> Optional[provider_bulk.Bulk]:
        file = input.file()
        req(file)
        try:
            return providers.open_bulk(file[0]["datapath"], file[0]["name"])
        except Exception as e:
            unreadable(e)

    def bulk_or_none() -> Optional[provider_bulk.Bulk]:
        """The opened bulk archive of the chosen file; None for every other file, or before there is one."""
        try:
            return bulk()
        except SilentException:
            return None

    def bulk_choices() -> Dict[str, List[str]]:
        return chosen_filters(bulk().structure, "bulk")

    def megabytes(size: int, lang: str) -> str:
        return number(size / 1024 ** 2, 0 if size >= 10 * 1024 ** 2 else 1, lang)

    @output(suspend_when_hidden=False)
    @render.ui
    def bulk_filters():
        lang = state.lang()
        opened = bulk_or_none()
        if opened is None:
            return None
        struct = opened.structure
        module = providers.PROVIDERS[opened.provider]
        seconds = max(1, round(opened.data_bytes / provider_bulk.BYTES_PER_SECOND))
        return ui.div(
            ui.hr(),
            ui.h6(labelled(t("bulk_title", lang), "import_bulk", lang)),
            ui.p(t("bulk_intro", lang, providers.display_name(module, lang), megabytes(opened.data_bytes, lang),
                   number(seconds, 0, lang)), class_="small"),
            ui.p(ui.code(struct.code), " ", struct.title, class_="small fw-semibold mb-2"),
            drift_box(lang, struct.codes, struct.code),
            *dimension_inputs(struct, "bulk", lang, single=opened.single, groups=opened.groups),
            ui.input_numeric("bulk_since", t("api_since", lang), value=keep(input, "bulk_since", None), min=1900,
                             max=2100, width="100%"),
            ui.output_ui("bulk_estimate"),
            ui.input_action_button("bulk_read", t("bulk_read", lang), class_="btn-primary w-100"),
            class_="bulk-box",
        )

    @render.ui
    def bulk_estimate():
        lang = state.lang()
        opened = bulk()
        req(opened is not None)
        choices = bulk_choices()
        missing = opened.missing(choices)
        if missing:
            names = ", ".join(opened.structure.dimensions[d] for d in missing)
            return ui.p(t("bulk_choose_first", lang, names), class_="small text-muted")
        count = opened.estimate(choices, input.bulk_since())
        if count is None:
            return None
        large = count > provider_bulk.MAX_VALUES
        return ui.p(
            t("bulk_estimate_large" if large else "bulk_estimate", lang, number(count, 0, lang),
              number(provider_bulk.MAX_VALUES, 0, lang)),
            class_="small " + ("text-danger" if large else "text-muted"),
        )

    @reactive.effect
    @reactive.event(input.bulk_read)
    async def _bulk_read():
        lang = state.lang()
        opened = bulk()
        req(opened is not None)
        choices, since = bulk_choices(), input.bulk_since()
        missing = opened.missing(choices)
        if missing:
            names = ", ".join(opened.structure.dimensions[d] for d in missing)
            ui.notification_show(t("bulk_choose_first", lang, names), type="warning", duration=8)
            return
        file = input.file()[0]
        try:
            data = await with_progress(t("bulk_reading", lang, file["name"]), opened.read, choices, since)
        except provider_api.NoData:
            ui.notification_show(t("bulk_empty", lang), type="warning", duration=8)
            return
        except provider_api.TooLarge:
            ui.notification_show(t("bulk_too_large", lang, number(provider_bulk.MAX_VALUES, 0, lang)), type="error",
                                 duration=12)
            return
        except Exception as e:
            unreadable(e)
        bulk_data.set((file["datapath"], data))

    # a new indicator for the series: the wizard asks for everything the database needs

    def series_values() -> List[float]:
        """The values of the chosen series as they would be imported (with the conversion factor)."""
        try:
            rows = provider_long()
        except SilentException:
            return []
        rows = rows[(rows["problem"] == "") & (rows["value_raw"] != "")]
        return [float(v) for v in rows["value_raw"]]

    def indicator_created(new_id: int) -> None:
        if origin() == "file":
            wanted["indicator"] = str(new_id)
        # fetched data find the new indicator through its source identifier
        state.changed()

    open_wizard = indicator_wizard_server(
        "wizard", state=state, dataset=dataset, codes=lambda: selected_codes(), values=series_values,
        on_created=indicator_created,
    )

    @reactive.effect
    @reactive.event(input.new_indicator)
    def _new_indicator():
        with reactive.isolate():
            open_wizard()

    # data provider files (Eurostat): the file holds many series per country, one is chosen by its dimensions

    def dimension_input(dimension: str) -> str:
        return "dim_" + re.sub(r"\W", "_", dimension)

    def flag_input(letter: str) -> str:
        return "flag_" + re.sub(r"\W", "_", letter)

    def code_text(code: str, label: str) -> str:
        return code if label == code else f"{code} – {label}"

    @reactive.calc
    def indicator_presets() -> Dict[str, str]:
        """The codes the indicator names in its source identifier, e.g. nama_10_gdp?unit=CP_MEUR.

        For a file the chosen indicator; for fetched data the most specific indicator linked to the dataset.
        """
        ds = dataset()
        if ds is None:
            return {}
        if origin() == "api":
            matches = providers.matching_indicators(ds, references())
            return matches[0][1] if matches else {}
        row = indicator()
        if row is None:
            return {}
        code, choices = providers.parse_reference(row["quellen_indikatoren_id"])
        return choices if code == ds.code.lower() else {}

    def selected_codes() -> Dict[str, str]:
        """The code per dimension of the series shown, without depending on the indicator (unlike chosen_codes)."""
        ds = dataset()
        result = {}
        for dimension in ds.choice_dimensions():
            codes = ds.codes[dimension]
            if len(codes) == 1:
                result[dimension] = next(iter(codes))
            elif dimension_input(dimension) in input and input[dimension_input(dimension)]() in codes:
                result[dimension] = input[dimension_input(dimension)]()
        return result

    @reactive.calc
    def api_indicator_id() -> Optional[int]:
        """The indicator whose source identifier names the fetched dataset and the chosen series."""
        ds = api_data()
        if ds is None:
            return None
        return providers.indicator_for(ds, references(), selected_codes())

    @output(suspend_when_hidden=False)
    @render.ui
    def api_meta():
        """The indicator of fetched data, or the choice of an indicator to link to the series."""
        lang = state.lang()
        ds = dataset()
        req(ds is not None and origin() == "api")
        reference = providers.reference(ds, selected_codes())
        row = indicator()
        if row is None:
            choices = {"": "—", **{str(i): n for i, n in sorted(
                zip(indicators()["indikatoren_id"], indicators()[f"name_{lang}"]), key=lambda item: item[1])}}
            chosen = keep(input, "link_indicator", "")
            return ui.div(
                ui.p(t("api_no_indicator", lang, reference, providers.display_name(ds.module, lang)), class_="mb-2"),
                ui.layout_columns(
                    ui.input_selectize("link_indicator", t("indicator", lang), choices, selected=chosen, width="100%"),
                    ui.div(
                        ui.input_action_button("link", t("api_link", lang), class_="btn-primary"),
                        ui.output_ui("link_hint"),
                        class_="pt-4",
                    ),
                    col_widths=[6, 6],
                ),
                ui.div(
                    ui.span(t("wizard_offer", lang), class_="me-2"),
                    ui.input_action_button("new_indicator", t("wizard_open", lang)),
                    class_="mt-1 mb-1",
                ),
                class_="alert alert-warning py-2 my-2",
            )
        return ui.div(t("wiz_indicator_found", lang, row[f"name_{lang}"], row["quellen_indikatoren_id"] or reference),
                      class_="alert alert-success small py-2 mb-0")

    @output(suspend_when_hidden=False)
    @render.ui
    def link_hint():
        """The identifier the chosen indicator has so far, which linking replaces."""
        chosen = input.link_indicator()
        previous = references().get(int(chosen)) if chosen else None
        if not previous:
            return None
        return ui.p(t("api_link_replaces", state.lang(), previous), class_="small text-muted mt-1 mb-0")

    @reactive.effect
    @reactive.event(input.link)
    def _link():
        """Writes the series' identifier into the chosen indicator, so it is found from now on."""
        lang = state.lang()
        chosen = input.link_indicator()
        if not chosen:
            return
        reference = providers.reference(dataset(), selected_codes())
        try:
            state.db().call_proc("update_value_indikatoren_quellen_indikatoren_id", [int(chosen), reference])
        except Exception as e:
            ui.notification_show(friendly(e, lang), type="error", duration=12)
            return
        name = indicators().set_index("indikatoren_id").loc[int(chosen), f"name_{lang}"]
        ui.notification_show(t("api_linked", lang, reference, name), type="message")
        state.changed()

    @reactive.calc
    def provider_licence() -> Optional[int]:
        """The licence the provider publishes under, e.g. CC BY 4.0 for Eurostat."""
        ds = dataset()
        if ds is None or not getattr(ds.module, "LICENCE", ""):
            return None
        state.version()
        licences = state.db().fetch_df("SELECT lizenzen_id, name FROM view_lizenzen_aktuell;")
        hits = licences[licences["name"].str.casefold() == ds.module.LICENCE.casefold()]
        return None if hits.empty else int(hits["lizenzen_id"].iloc[0])

    @reactive.calc
    def provider_source() -> Optional[int]:
        """The source whose short name is one of the provider's, e.g. Eurostat or WB."""
        ds = dataset()
        if ds is None:
            return None
        sources = state.db().fetch_df("SELECT quellen_id, name_kurz_de, name_kurz_en FROM view_quellen_aktuell;")
        module = ds.module
        names = {n.casefold() for n in (module.NAME, *getattr(module, "SOURCE_NAMES", ()), *getattr(module, "NAMES", {}).values())}
        hits = sources[sources["name_kurz_de"].fillna("").str.casefold().isin(names)
                       | sources["name_kurz_en"].fillna("").str.casefold().isin(names)]
        return None if hits.empty else int(hits["quellen_id"].iloc[0])

    @reactive.effect
    def _preselect():
        """A new provider file selects the indicator that names its dataset, the provider as source and its licence.

        Without such an indicator the choice is emptied, so the values never go to the indicator of a previous file.
        """
        ds = dataset()
        if ds is None or origin() == "api":
            return
        with reactive.isolate():
            matches = providers.matching_indicators(ds, references())
            ui.update_selectize("indicator", selected=str(matches[0][0]) if matches else CHOOSE)
            if provider_source() is not None:
                ui.update_selectize("source", selected=str(provider_source()))
            if provider_licence() is not None:
                ui.update_selectize("licence", selected=str(provider_licence()))

    def chosen_breakdown_dimension() -> Optional[str]:
        """The dimension whose codes become the breakdown values, for indicators with a breakdown from the file."""
        if not breakdown_from_column():
            return None
        value = input.breakdown_dimension()
        req(value in dataset().choice_dimensions())
        return value

    def chosen_codes() -> Dict[str, str]:
        """One code per dimension; dimensions with a single code need no choice."""
        ds = dataset()
        breakdown = chosen_breakdown_dimension()
        result = {}
        for dimension in ds.choice_dimensions():
            codes = ds.codes[dimension]
            if dimension == breakdown:
                continue
            if len(codes) == 1:
                result[dimension] = next(iter(codes))
                continue
            value = input[dimension_input(dimension)]()
            req(value in codes)
            result[dimension] = value
        return result

    def provider_mapping():
        lang = state.lang()
        ds = dataset()
        presets = indicator_presets()
        dimensions = ds.choice_dimensions()
        selects = []
        breakdown = None
        if origin() == "api":
            # the indicator follows the chosen series; redrawing the choices on every change would lose them
            references()
            with reactive.isolate():
                from_column = breakdown_from_column()
        else:
            from_column = breakdown_from_column()
        if from_column:
            candidates = ds.breakdown_candidates() or dimensions
            try:
                breakdown = input.breakdown_dimension()
            except SilentException:
                breakdown = None
            if breakdown not in dimensions:
                breakdown = candidates[0] if candidates else None
            selects.append(ui.input_select(
                "breakdown_dimension", t("provider_breakdown_dimension", lang),
                {d: ds.dimensions[d] for d in dimensions}, selected=breakdown,
            ))
        fixed = []
        for dimension in dimensions:
            codes = ds.codes[dimension]
            if dimension == breakdown:
                continue
            if len(codes) == 1:
                code, label = next(iter(codes.items()))
                fixed.append(f"{ds.dimensions[dimension]}: {code_text(code, label)}")
                continue
            kept = keep(input, dimension_input(dimension))
            selected = next((c for c in (presets.get(dimension), kept, ds.default_code(dimension)) if c in codes), None)
            selects.append(ui.input_selectize(
                dimension_input(dimension), ds.dimensions[dimension],
                {c: code_text(c, l) for c, l in codes.items()}, selected=selected,
            ))
        about = [ds.title, t("provider_updated", lang, ds.updated) if ds.updated else ""]
        if ds.origin.startswith(("http://", "https://")):
            about.append(t("provider_fetched", lang))
        return ui.card(
            ui.card_header(
                labelled(t("provider_file", lang, providers.display_name(ds.module, lang), ds.code, ds.file_format,
                           number(int(ds.observations["value"].notna().sum()), 0, lang)), "provider_import", lang),
            ),
            ui.p(" · ".join(a for a in about if a), class_="small text-muted mb-1") if any(about) else None,
            ui.p(ui.tags.code(ds.origin), class_="small text-muted mb-1 text-break") if ds.origin.startswith("http") else None,
            ui.p(t("provider_fixed", lang, "; ".join(fixed)), class_="small text-muted mb-1") if fixed else None,
            ui.p(t("provider_not_annual_note", lang), class_="small text-muted mb-1") if "not_annual" in ds.notes else None,
            ui.div(t("provider_structure_changed_note", lang), class_="alert alert-warning small py-2")
            if "structure_changed" in ds.notes else None,
            # for fetched data the sidebar shows this next to the dataset's dimensions
            drift_box(lang, ds.codes, ds.code) if origin() != "api" else None,
            ui.layout_columns(*selects, col_widths=[3] * len(selects), class_="filter-row") if selects else None,
            ui.output_ui("unmatched"),
        )

    def provider_long() -> pd.DataFrame:
        factor = input.factor()
        req(factor)
        return providers.to_long(dataset(), chosen_codes(), chosen_breakdown_dimension(), float(factor))

    @reactive.calc
    def footnote_codes() -> Dict[str, int]:
        """metadaten.kuerzel -> metadaten_id."""
        state.version()
        df = state.db().fetch_df("SELECT metadaten_id, kuerzel FROM view_metadaten_aktuell;")
        return {str(k): int(i) for k, i in zip(df["kuerzel"], df["metadaten_id"])}

    def present_flags() -> List[str]:
        rows = long()
        return providers.flags_in(rows[(rows["problem"] == "") & (rows["value_raw"] != "")])

    @output(suspend_when_hidden=False)
    @render.ui
    def provider_extras():
        lang = state.lang()
        ds = dataset()
        req(ds is not None)
        inputs = []
        choices = {"": t("provider_no_footnote", lang), **labels().choices("metadaten")}
        for letter in present_flags():
            meaning = ds.module.FLAGS.get(letter, ("", ""))[0 if lang == "de" else 1]
            default = footnote_codes().get(ds.module.DEFAULT_FOOTNOTES.get(letter, ""), "")
            inputs.append(ui.input_selectize(
                flag_input(letter), code_text(letter, meaning) if meaning else letter, choices,
                selected=keep(input, flag_input(letter), str(default)),
            ))
        if not inputs:
            return None
        return ui.TagList(
            ui.h6(t("provider_flags", lang), help_button("provider_flags", lang), class_="mt-3"),
            ui.layout_columns(*inputs, col_widths=[3] * len(inputs), class_="filter-row"),
        )

    def flag_footnotes() -> Dict[str, int]:
        """flag letter -> footnote it becomes when saving."""
        if dataset() is None:
            return {}
        result = {}
        for letter in present_flags():
            chosen = keep(input, flag_input(letter), "")
            if chosen:
                result[letter] = int(chosen)
        return result

    # the file's values against the database: a power of ten between them is almost always a unit difference

    @reactive.calc
    def factor_suggestion() -> Optional[float]:
        if dataset() is None:
            return None
        df = preview_rows()
        pairs = df[df["status"].isin(["changed", "unchanged"])]
        return providers.suggest_factor(pairs["wert"].tolist(), pairs["alt"].tolist())

    @render.ui
    def factor_hint():
        lang = state.lang()
        suggestion = factor_suggestion()
        if suggestion is None:
            return None
        return ui.div(
            ui.span(t("provider_factor_hint", lang, _power_text(suggestion, lang)), class_="me-2"),
            ui.input_action_button("apply_factor", t("provider_factor_apply", lang, _power_text(suggestion, lang)), class_="btn-sm"),
            class_="alert alert-warning py-2 my-2",
        )

    @reactive.effect
    @reactive.event(input.apply_factor)
    def _apply_factor():
        suggestion = factor_suggestion()
        if suggestion is not None:
            ui.update_numeric("factor", value=float(f"{float(input.factor()) * suggestion:.12g}"))

    # preview

    @reactive.calc
    def preview_rows() -> pd.DataFrame:
        """Each file row with its interpretation: status new / changed / unchanged / skipped / error."""
        state.version()
        req(indicator_id() is not None)
        lang = state.lang()
        df = long()
        manual = manual_mapping()
        manual_values = manual_breakdowns()
        language = importing.decimal_language(df["value_raw"])
        chosen_indicator = indicator_id()
        has_breakdown = breakdowns.of_indicator(indicator()) is not None
        fixed = fixed_breakdown()
        existing = queries.values(
            state.db(), indicator_ids=[chosen_indicator], breakdown=queries.ANY_BREAKDOWN if has_breakdown else queries.WITHOUT_BREAKDOWN,
        )
        existing["ugl"] = existing["ugl_werte_id"].fillna(NO_BREAKDOWN).astype(int)
        existing = existing.set_index(["laender_id", "ugl", "jahr"])
        rows = []
        for record in df.to_dict("records"):
            country_id = match(record["country_raw"], record.get("match_key"), manual)
            if not has_breakdown:
                breakdown_id = None
            elif fixed is not None:
                breakdown_id = fixed
            else:
                breakdown_id = breakdown_lookup().get(importing.normalise(record["breakdown_raw"]))
                if breakdown_id is None:
                    breakdown_id = manual_values.get(str(record["breakdown_raw"]))
            key = NO_BREAKDOWN if breakdown_id is None else breakdown_id
            year = importing.parse_year(record["year_raw"])
            status, message, value, old = "new", "", None, None
            try:
                value, is_missing = importing.parse_value(record["value_raw"], language)
            except ValueError:
                status, message = "error", t("not_a_number", lang, record["value_raw"])
                is_missing = False
            problem = record.get("problem") or ""
            if problem:
                status, message = "skipped", t("provider_" + problem, lang)
            elif status != "error":
                if is_missing:
                    status = "skipped"
                elif not str(record["country_raw"]).strip():
                    status = "skipped"
                elif country_id is None and record.get("match_key"):
                    # a provider's country code is exact: the country is simply not kept in the database
                    status, message = "skipped", t("provider_unknown_country", lang)
                elif country_id is None:
                    status, message = "error", t("unknown_country", lang, record["country_raw"])
                elif has_breakdown and breakdown_id is None and "match_key" in record:
                    status, message = "skipped", t("provider_unknown_breakdown", lang, record["breakdown_raw"])
                elif has_breakdown and breakdown_id is None:
                    status, message = "error", t("unknown_breakdown_value", lang, record["breakdown_raw"])
                elif year is None:
                    status, message = "error", t("unknown_year", lang, record["year_raw"])
                elif (country_id, key, year) in existing.index:
                    old = float(existing.loc[(country_id, key, year), "wert"])
                    status = "unchanged" if abs(old - value) < 1e-9 else "changed"
            rows.append(
                {
                    **record, "laender_id": country_id, "ugl_werte_id": breakdown_id, "ugl": key, "jahr": year,
                    "wert": value, "alt": old, "status": status, "message": message,
                }
            )
        result = pd.DataFrame(rows)
        result["warning"] = jump_warnings(result, existing, chosen_indicator)
        # what needs attention first: errors, then changes and new values
        order = {"error": 0, "changed": 1, "new": 2, "unchanged": 3, "skipped": 4}
        result["order"] = result["status"].map(order) - (result["warning"] != "") * 0.5
        return result.sort_values(["order", "row"], kind="stable").reset_index(drop=True)

    def jump_warnings(df: pd.DataFrame, existing: pd.DataFrame, indicator_id: int) -> List[str]:
        """A jump against the previous year (from the file or the database) is a warning, not an error."""
        lang = state.lang()
        rate = indicator_id in rate_indicators(state.db())
        limit = state.thresholds().jump_limit(indicator_id, rate)
        known = {(c, b, y): v for (c, b, y), v in existing["wert"].items()}
        for record in df[df["status"].isin(["new", "changed", "unchanged"])].to_dict("records"):
            known[(record["laender_id"], record["ugl"], record["jahr"])] = record["wert"]
        result = []
        for record in df.to_dict("records"):
            previous = known.get((record["laender_id"], record["ugl"], (record["jahr"] or 0) - 1))
            if record["status"] not in ("new", "changed") or previous is None or missing(previous):
                result.append("")
                continue
            if rate:
                jump = abs(record["wert"] - previous) > limit
            else:
                jump = previous != 0 and abs(record["wert"] - previous) / abs(previous) * 100 > limit
            result.append(t("import_jump", lang, number(previous, 2, lang)) if jump else "")
        return result

    @render.ui
    def summary():
        lang = state.lang()
        counts = preview_rows()["status"].value_counts()
        warnings = int((preview_rows()["warning"] != "").sum())
        parts = [
            ui.span(f"{t('status_' + s, lang)}: {int(counts.get(s, 0))}", class_=f"badge text-bg-{c} me-2")
            for s, c in (("new", "success"), ("changed", "primary"), ("unchanged", "secondary"), ("skipped", "light"), ("error", "danger"))
        ]
        if warnings:
            parts.append(ui.span(f"⚠ {t('import_warnings', lang)}: {warnings}", class_="badge text-bg-warning"))
        return ui.div(ui.div(*parts), ui.output_ui("factor_hint"), class_="my-2")

    @render.data_frame
    def preview():
        lang = state.lang()
        df = preview_rows()
        names = labels()
        decimals = int(indicators().set_index("indikatoren_id").loc[indicator_id(), "dezimalstellen"])
        frame = pd.DataFrame(
            {
                t("file_row", lang): df["row"],
                t("in_file", lang): df["country_raw"],
                t("country", lang): [names.label("laender", i) if not missing(i) else "" for i in df["laender_id"]],
                **(
                    {field_title("ugl_werte", lang): [names.label("ugl_werte", i) if not missing(i) else "" for i in df["ugl_werte_id"]]}
                    if breakdowns.of_indicator(indicator()) is not None else {}
                ),
                t("year", lang): df["jahr"],
                t("old_value", lang): [number(v, decimals, lang) for v in df["alt"]],
                t("new_value", lang): [number(v, decimals, lang) for v in df["wert"]],
                t("col_status", lang): [t("status_" + s, lang) for s in df["status"]],
                **({t("provider_flag", lang): df["flag"]} if "flag" in df else {}),
                t("note", lang): [m or w for m, w in zip(df["message"], df["warning"])],
            }
        )
        styles = [
            {"rows": [i for i, s in enumerate(df["status"]) if s == status], "style": style}
            for status, style in STATUS_STYLES.items()
            if (df["status"] == status).any()
        ]
        return render.DataGrid(frame, width="100%", height="50vh", filters=True, styles=styles, summary=t("grid_summary", state.lang()))

    @render.ui
    def apply_bar():
        lang = state.lang()
        df = preview_rows()
        n = int(df["status"].isin(["new", "changed"]).sum())
        if not state.db().can_write or n == 0:
            return None
        return ui.div(
            ui.input_action_button("apply", t("import_apply", lang, n), class_="btn-primary"),
            class_="mt-2",
        )

    def breakdown_value(record: dict) -> Optional[int]:
        return None if missing(record["ugl_werte_id"]) else int(record["ugl_werte_id"])

    @reactive.effect
    @reactive.event(input.apply)
    def _apply():
        lang = state.lang()
        db = state.db()
        df = preview_rows()
        todo = df[df["status"].isin(["new", "changed"])]
        indicator = indicator_id()
        source, licence = source_id(), licence_id()
        footnotes = general_footnotes()
        by_flag = flag_footnotes()
        counts = {"new": 0, "changed": 0}
        errors: List[str] = []
        with ui.Progress(min=0, max=max(len(todo), 1)) as progress:
            progress.set(message=t("saving", lang))
            for n, record in enumerate(todo.to_dict("records")):
                progress.set(n)
                links: Optional[Dict] = None
                if record["status"] == "new":
                    links = queries.default_links(db, indicator, int(record["laender_id"]), int(record["jahr"]), breakdown_value(record))
                    if source is not None:
                        links["quellen"] = {source}
                    if licence is not None:
                        links["lizenzen"] = {licence}
                try:
                    result = queries.save_value(
                        db, indicator, int(record["laender_id"]), int(record["jahr"]), float(record["wert"]),
                        links=links, breakdown_value=breakdown_value(record),
                        footnotes=footnotes + sorted({by_flag[f] for f in str(record.get("flag") or "") if f in by_flag}),
                    )
                    if record["status"] == "changed":
                        # a changed value gets the chosen source and licence in addition to its own
                        if source is not None:
                            queries.add_links(db, "quellen", result.daten_id, [source])
                        if licence is not None:
                            queries.add_links(db, "lizenzen", result.daten_id, [licence])
                    counts["new" if result.status == "new" else "changed"] += 1
                except Exception as e:
                    errors.append(f"{record['country_raw']} {record['jahr']}: {friendly(e, lang)}")
        summary = t("entry_summary", lang, counts["new"], counts["changed"])
        if errors:
            ui.notification_show(ui.TagList(ui.div(summary), *[ui.div(e) for e in errors[:10]]), type="warning", duration=15)
        else:
            ui.notification_show(summary, type="message")
        state.changed()


    # the wizard: which step is shown, which need an answer the data do not give, and moving between them

    current_step: reactive.Value[str] = reactive.value("data")
    visited: reactive.Value[frozenset] = reactive.value(frozenset({"data"}))

    def go(target: str) -> None:
        with reactive.isolate():
            visited.set(visited() | {target})
        current_step.set(target)
        ui.update_navset("step", selected=target)

    def has_data() -> bool:
        """A readable file is chosen, or data are fetched."""
        try:
            if origin() == "api":
                return api_data() is not None
            return dataset() is not None or frame() is not None
        except SilentException:
            return False

    def step_title(name: str, lang: str) -> str:
        if name == "layout":
            return t("wiz_step_series" if dataset_or_none() is not None else "wiz_step_layout", lang)
        return t(f"wiz_step_{name}", lang)

    def needs(name: str) -> bool:
        """Whether a step asks something the data do not answer themselves."""
        try:
            return _needs(name)
        except SilentException:
            # not answerable yet (e.g. inputs still being drawn): better shown than skipped
            return True

    def _needs(name: str) -> bool:
        ds = dataset_or_none()
        if name == "indicator":
            if origin() == "api":
                return api_indicator_id() is None
            # an own table never names its indicator
            return ds is None or not providers.matching_indicators(ds, references())
        if name == "layout":
            return provider_needs_series(ds) if ds is not None else table_needs_columns()
        if name == "details":
            # an own table says nothing about source and licence; a provider whose source or licence the database
            # lacks has them asked
            if ds is None or provider_source() is None or provider_licence() is None:
                return True
            return bool(flags_without_footnote(ds))
        return False

    def answered_by_hand(choices) -> Dict[str, int]:
        """Hand assignments made so far; none while the rows they belong to cannot be built yet."""
        try:
            return choices()
        except SilentException:
            return {}

    def flags_without_footnote(ds: Dataset) -> List[str]:
        """Flags in the data with no footnote of their own in the database: their meaning would be lost unasked."""
        flags = providers.flags_in(ds.observations[ds.observations["value"].notna()])
        return [f for f in flags if ds.module.DEFAULT_FOOTNOTES.get(f, "") not in footnote_codes()]

    def unknown_breakdown(values, manual: Dict[str, int]) -> bool:
        return any(breakdown_lookup().get(importing.normalise(v)) is None and v not in manual for v in values)

    def provider_needs_series(ds: Dataset) -> bool:
        """A dimension neither the indicator nor the provider's usual choice decides, a breakdown dimension to choose,
        or countries and breakdown values the database does not know."""
        presets = indicator_presets()
        breakdown = None
        if breakdown_from_column():
            candidates = ds.breakdown_candidates()
            if len(candidates) != 1:
                # none (some other dimension must carry the breakdown) or several to choose from
                return True
            breakdown = candidates[0]
            if unknown_breakdown(providers.breakdown_values_in(ds, breakdown), answered_by_hand(manual_breakdowns)):
                return True
        for dimension in ds.choice_dimensions():
            codes = ds.codes[dimension]
            if dimension == breakdown or len(codes) <= 1 or presets.get(dimension) in codes:
                continue
            if not any(c in codes for c in ds.module.PREFERRED_CODES.get(dimension, ())):
                return True
        # countries the database does not have would be skipped without a word; aggregates (no code) are no countries
        manual = answered_by_hand(manual_mapping)
        return any(key is not None and match(raw, key, manual) is None for raw, key in providers.countries_in(ds))

    def table_needs_columns() -> bool:
        """Columns not recognised by their names, a breakdown column not found, or countries and breakdown values
        not recognised."""
        df = frame()
        layout = importing.detect_layout(df)
        guess = importing.guess_columns(df, layout, strict=True)
        if guess["country"] is None or (layout == "long" and (guess["year"] is None or guess["value"] is None)):
            return True
        breakdown_column = None
        if breakdown_from_column():
            breakdown_column = importing.guess_breakdown_column(df, exclude=[guess["country"]])
            if breakdown_column is None:
                return True
        rows = importing.to_long(df, layout, guess["country"], guess["year"], guess["value"], breakdown_column)
        if breakdown_column is not None:
            values = {str(v) for v in rows["breakdown_raw"].dropna() if str(v).strip()}
            if unknown_breakdown(values, answered_by_hand(manual_breakdowns)):
                return True
        names = {str(n) for n in rows["country_raw"].dropna() if str(n).strip()}
        # countries already assigned by hand count as answered
        manual = answered_by_hand(manual_mapping)
        return any(match(n, manual=manual) is None for n in names)

    def complete(name: str) -> bool:
        """Whether a step has every answer it needs (it may still show recognised ones)."""
        try:
            if name == "data":
                return has_data()
            if name == "indicator":
                fixed_breakdown()
                return indicator_id() is not None
            if name == "layout":
                long()
            return True
        except SilentException:
            return False

    def next_needed(after: str) -> str:
        """The next step that asks something; the preview when the data answer everything else."""
        for name in STEPS[STEPS.index(after) + 1:-1]:
            if needs(name):
                return name
        return "check"

    @reactive.effect
    @reactive.event(input.file, api_data, bulk_data, ignore_init=True)
    def _new_data():
        """New data start the wizard afresh, at the first step with a question."""
        with reactive.isolate():
            visited.set(frozenset({"data"}))
            if has_data():
                go(next_needed("data"))

    @reactive.effect
    @reactive.event(input.origin, ignore_init=True)
    def _other_origin():
        go("data")

    @output(suspend_when_hidden=False)
    @render.ui
    def stepper():
        lang = state.lang()
        current = current_step()
        loaded = has_data()
        pick = session.ns("step_pick")
        items = []
        for number_, name in enumerate(STEPS, 1):
            if name == "data":
                status = "done" if loaded else "open"
            elif not loaded:
                status = "disabled"
            elif name == "check":
                status = ""
            elif name in visited():
                status = "done" if complete(name) else "open"
            else:
                status = "needed" if needs(name) else "recognised"
            badge = {"recognised": t("wiz_recognised", lang), "needed": t("wiz_needed", lang),
                     "open": t("wiz_needed", lang) if name != "data" else ""}.get(status, "")
            items.append(ui.tags.li(
                ui.tags.a(
                    ui.span(str(number_), class_="import-step-number"),
                    ui.span(
                        ui.span(step_title(name, lang), class_="import-step-title"),
                        ui.span(badge, class_="import-step-badge") if badge else None,
                        class_="import-step-text",
                    ),
                    href="#", **({"onclick": f"Shiny.setInputValue({json.dumps(pick)}, {json.dumps(name)}, {{priority: 'event'}}); return false;"}
                                 if status != "disabled" else {"aria-disabled": "true"}),
                ),
                class_=f"import-step {status}" + (" active" if name == current else ""),
                **{"data-step": name},
            ))
        return ui.tags.ol(*items, class_="import-steps")

    @reactive.effect
    @reactive.event(input.step_pick)
    def _step_picked():
        name = input.step_pick()
        if name in STEPS and (name == "data" or has_data()):
            go(name)

    @output(suspend_when_hidden=False)
    @render.ui
    def step_nav():
        lang = state.lang()
        current = current_step()
        back = None
        if current != "data":
            back = ui.input_action_button("back", t("wiz_back", lang))
        if current == "check":
            forward = ui.input_action_button("restart", t("wiz_restart", lang))
            hint = None
        else:
            ready = complete(current)
            target = next_needed(current) if ready else STEPS[STEPS.index(current) + 1]
            forward = ui.input_action_button("next", t("wiz_next", lang, step_title(target, lang)),
                                             class_="btn-primary", disabled=not ready)
            missing_key = f"wiz_missing_{current}"
            if current == "data" and origin() == "file" and bulk_or_none() is not None:
                missing_key = "wiz_missing_data_bulk"
            hint = None if ready else ui.span(t(missing_key, lang), class_="small text-muted me-3")
        return ui.div(
            ui.div(back),
            ui.div(hint, forward, class_="d-flex align-items-center"),
            class_="import-nav d-flex justify-content-between align-items-center",
        )

    @reactive.effect
    @reactive.event(input.next)
    def _next():
        current = current_step()
        if current != "check" and complete(current):
            go(next_needed(current))

    @reactive.effect
    @reactive.event(input.back)
    def _back():
        current = current_step()
        if current != "data":
            go(STEPS[STEPS.index(current) - 1])

    @reactive.effect
    @reactive.event(input.restart)
    def _restart():
        go("data")

    @render.ui
    def recognised():
        """On the last step: what the values are imported as, whether recognised or chosen."""
        lang = state.lang()
        lbl = labels()
        row = indicator()
        req(row is not None)
        source, licence = source_id(), licence_id()
        parts = [
            f"{t('indicator', lang)}: {row[f'name_{lang}']}",
            f"{t('source', lang)}: {lbl.label('quellen', source) if source is not None else t('as_previous_year', lang)}",
            f"{t('licence', lang)}: {lbl.label('lizenzen', licence) if licence is not None else t('as_previous_year', lang)}",
        ]
        if fixed_breakdown() is not None:
            parts.append(f"{breakdowns.title(lbl, breakdowns.of_indicator(row), lang)}: {lbl.label('ugl_werte', fixed_breakdown())}")
        return ui.div(
            ui.p(" · ".join(parts), class_="fw-semibold mb-0"),
            ui.p(t("wiz_check_hint", lang), class_="small text-muted mb-0"),
            class_="mb-2",
        )

def _power_text(factor: float, lang: str) -> str:
    """0.000001 -> '0,000001', 1000 -> '1.000' (German)."""
    return number(factor, max(0, -int(round(math.log10(factor)))), lang)
