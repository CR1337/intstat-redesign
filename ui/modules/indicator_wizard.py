"""Wizard for a new indicator, for a series from a data provider (Eurostat) that no indicator holds yet.

Opened from the import page (`indicator_wizard_server(...)` returns the function that opens it). Four steps in a
dialog: names and descriptions, topic and breakdown, unit and display, source identifier with an overview. Every
step is checked before the next one; required fields carry a *, the others "(optional)". Suggestions come from the
data (`new_indicator.suggest`); a new topic or unit can be created on the way.
"""
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import pandas as pd
from shiny import module, reactive, render, ui

import new_indicator
import queries
from help import help_button
from i18n import t
from messages import friendly
from new_indicator import NEW, STEPS, Draft
import providers
from providers import api as provider_api
from providers.apis import API_PROVIDERS
from providers.base import Dataset
from schema import other_language
from state import State


def _input_id(name: str) -> str:
    return f"wz_{name}"


@module.server
def indicator_wizard_server(
    input, output, session, state: State,
    dataset: Callable[[], Dataset], codes: Callable[[], Dict[str, str]], values: Callable[[], Sequence[float]],
    on_created: Callable[[int], None],
):
    step = reactive.value(0)
    errors: reactive.Value[List[Tuple[str, str]]] = reactive.value([])
    # the draft is read from the inputs when a step is left, so going back and forth keeps every entry
    box: Dict[str, object] = {"draft": Draft(), "auto_reference": "", "dataset": None, "codes": {}}

    def draft() -> Draft:
        return box["draft"]  # type: ignore[return-value]

    def tables() -> Dict[str, pd.DataFrame]:
        db = state.db()
        return {
            "indicators": queries.indicators(db), "themes": db.current("themen"),
            "units": db.current("einheiten"), "breakdowns": db.current("ugl"),
        }

    def open_wizard() -> None:
        lang = state.lang()
        ds = dataset()
        chosen = codes()
        # the labels are in the language they were fetched in; files of the OECD and World Bank are English
        label_lang = ds.language or getattr(ds.module, "FILE_LANGUAGE", lang)
        by_language = {label_lang: new_indicator.labels_of(ds)}
        api = API_PROVIDERS.get(ds.provider)
        for other in (lang, other_language(lang)):
            # the names in the other language come from the dataset's structure, if the provider has that language
            if other in by_language or api is None or other not in api.LANGUAGES:
                continue
            try:
                struct = api.structure(ds.code, other)
                by_language[other] = new_indicator.Labels(struct.title or ds.title, struct.dimensions, struct.codes)
            except provider_api.ApiError:
                pass
        found = tables()
        proposal = new_indicator.suggest(ds, chosen, by_language, values(), found["units"], found["breakdowns"])
        box.update({"draft": proposal, "auto_reference": proposal.reference, "dataset": ds, "codes": chosen})
        errors.set([])
        step.set(0)
        # opened from the import page's handler, so the ids are given this module's namespace explicitly
        ui.modal_show(ui.modal(
            ui.output_ui(session.ns("body")),
            title=ui.span(t("wizard_title", lang), help_button("indicator_wizard", lang)),
            footer=ui.output_ui(session.ns("footer")),
            size="l",
            easy_close=False,
        ))

    def provider_name() -> str:
        ds: Dataset = box["dataset"]  # type: ignore[assignment]
        return providers.display_name(ds.module, state.lang()) if ds is not None else ""

    # reading and checking

    def collect() -> None:
        """The inputs of the current step into the draft."""
        found = {}
        for name in STEPS[step()][1]:
            if _input_id(name) in input:
                found[name] = input[_input_id(name)]()
        draft().update(found)

    def check(index: int) -> List[Tuple[str, str]]:
        found = tables()
        return new_indicator.problems(STEPS[index][0], draft(), found["indicators"], found["themes"], found["units"])

    def leave_placement() -> None:
        """A changed breakdown changes the identifier, unless it was edited by hand."""
        current = draft()
        if current.reference == box["auto_reference"]:
            current.reference = new_indicator.reference(box["dataset"], box["codes"], current)  # type: ignore[arg-type]
            box["auto_reference"] = current.reference

    @reactive.effect
    @reactive.event(input.next)
    def _next():
        with reactive.isolate():
            collect()
            found = check(step())
            errors.set(found)
            if found:
                return
            if STEPS[step()][0] == "placement":
                leave_placement()
            step.set(min(step() + 1, len(STEPS) - 1))

    @reactive.effect
    @reactive.event(input.back)
    def _back():
        with reactive.isolate():
            collect()
            errors.set([])
            step.set(max(step() - 1, 0))

    @reactive.effect
    @reactive.event(input.create)
    def _create():
        lang = state.lang()
        with reactive.isolate():
            collect()
            for index in range(len(STEPS)):
                found = check(index)
                if found:
                    errors.set(found)
                    step.set(index)
                    return
            current = draft()
            try:
                new_id = new_indicator.save(state.db(), current)
            except Exception as e:
                ui.notification_show(friendly(e, lang), type="error", duration=15)
                return
        ui.modal_remove()
        name = current.name_de if lang == "de" else current.name_en
        ui.notification_show(t("wizard_created", lang, name), type="message")
        on_created(new_id)

    # the dialog

    def label(name: str, required: bool) -> str:
        lang = state.lang()
        return f"{t('wizard_' + name, lang)} *" if required else f"{t('wizard_' + name, lang)} {t('wizard_optional', lang)}"

    def problem_text(name: str) -> Optional[ui.Tag]:
        lang = state.lang()
        keys = [key for field, key in errors() if field == name]
        return ui.div(t(keys[0], lang), class_="small text-danger mt-n2 mb-2") if keys else None

    def text(name: str, required: bool, area: bool = False, hint: Optional[str] = None) -> ui.TagList:
        value = getattr(draft(), name)
        widget = (ui.input_text_area(_input_id(name), label(name, required), value=value, rows=3, width="100%")
                  if area else ui.input_text(_input_id(name), label(name, required), value=value, width="100%"))
        return ui.TagList(widget, problem_text(name), ui.div(hint, class_="small text-muted mt-n2 mb-2") if hint else None)

    def select(name: str, required: bool, choices: Dict[str, str], hint: Optional[str] = None) -> ui.TagList:
        value = getattr(draft(), name)
        return ui.TagList(
            ui.input_selectize(_input_id(name), label(name, required), choices,
                               selected=value if value in choices else "", width="100%"),
            problem_text(name),
            ui.div(hint, class_="small text-muted mt-n2 mb-2") if hint else None,
        )

    def theme_choices(lang: str) -> Dict[str, str]:
        themes = tables()["themes"].sort_values(f"name_{lang}")
        return {"": "—", **{str(int(i)): n for i, n in zip(themes["themen_id"], themes[f"name_{lang}"])},
                NEW: t("wizard_new_theme", lang)}

    def unit_choices(lang: str, new: bool = True) -> Dict[str, str]:
        units = tables()["units"].sort_values(f"symbol_{lang}")
        choices = {"": "—", **{str(int(i)): s for i, s in zip(units["einheiten_id"], units[f"symbol_{lang}"])}}
        if new:
            choices[NEW] = t("wizard_new_unit", lang)
        return choices

    def breakdown_choices(lang: str) -> Dict[str, str]:
        found = tables()["breakdowns"]
        return {"": t("wizard_no_breakdown", lang), **{str(int(i)): n for i, n in zip(found["ugl_id"], found["name"])}}

    @render.ui
    def body():
        lang = state.lang()
        index = step()
        errors()
        name = STEPS[index][0]
        steps = ui.div(
            *[
                ui.span(f"{n + 1}. {t('wizard_step_' + key, lang)}",
                        class_="me-3 " + ("fw-semibold text-primary" if n == index else "text-muted"))
                for n, (key, _) in enumerate(STEPS)
            ],
            class_="small mb-3",
        )
        if name == "names":
            fields = [
                ui.layout_columns(text("name_de", True), text("name_en", True), col_widths=[6, 6]),
                ui.layout_columns(text("beschreibung_de", False, area=True), text("beschreibung_en", False, area=True),
                                  col_widths=[6, 6]),
            ]
        elif name == "placement":
            current = draft()
            ds: Dataset = box["dataset"]  # type: ignore[assignment]
            hint = None
            if current.breakdown_dimension:
                hint = t("wizard_breakdown_hint", lang, provider_name(), ds.dimensions.get(current.breakdown_dimension, current.breakdown_dimension))
            fields = [
                select("theme", True, theme_choices(lang)),
                ui.output_ui("new_theme"),
                select("breakdown", False, breakdown_choices(lang), hint),
            ]
        elif name == "unit":
            current = draft()
            provider_unit = current.unit_de if lang == "de" else current.unit_en
            fields = [
                select("unit", True, unit_choices(lang), t("wizard_unit_hint", lang, provider_name(), provider_unit) if provider_unit else None),
                ui.output_ui("new_unit"),
                ui.layout_columns(
                    text("decimals", True, hint=t("wizard_decimals_hint", lang)),
                    text("factor", True, hint=t("wizard_factor_hint", lang)),
                    col_widths=[6, 6],
                ),
            ]
        else:
            fields = [text("reference", False, hint=t("wizard_reference_hint", lang, provider_name())), overview(lang)]
        return ui.div(
            steps,
            *fields,
            ui.p(t("wizard_legend", lang, provider_name()), class_="small text-muted mt-3 mb-0"),
        )

    @render.ui
    def new_theme():
        lang = state.lang()
        if input[_input_id("theme")]() != NEW:
            return None
        errors()
        return ui.div(
            ui.layout_columns(text("theme_de", True), text("theme_en", True), col_widths=[6, 6]),
            text("theme_colour", False, hint=t("wizard_colour_hint", lang)),
            class_="border-start border-3 ps-3 mb-2",
        )

    @render.ui
    def new_unit():
        lang = state.lang()
        if input[_input_id("unit")]() != NEW:
            return None
        errors()
        return ui.div(
            ui.layout_columns(text("unit_de", True), text("unit_en", True), col_widths=[6, 6]),
            ui.layout_columns(
                text("unit_factor", False, hint=t("wizard_unit_factor_hint", lang)),
                select("unit_base", False, {**unit_choices(lang, new=False), "": t("wizard_no_base", lang)}),
                col_widths=[6, 6],
            ),
            class_="border-start border-3 ps-3 mb-2",
        )

    def overview(lang: str) -> ui.Tag:
        current = draft()
        new = f" ({t('wizard_new_marker', lang)})"
        if current.theme == NEW:
            theme = (current.theme_de if lang == "de" else current.theme_en) + new
        else:
            theme = theme_choices(lang).get(current.theme, "")
        if current.unit == NEW:
            unit = (current.unit_de if lang == "de" else current.unit_en) + new
        else:
            unit = unit_choices(lang).get(current.unit, "")
        rows = [
            ("name_de", current.name_de), ("name_en", current.name_en),
            ("beschreibung_de", current.beschreibung_de), ("beschreibung_en", current.beschreibung_en),
            ("theme", theme), ("breakdown", breakdown_choices(lang).get(current.breakdown, "")),
            ("unit", unit), ("decimals", current.decimals), ("factor", current.factor),
        ]
        return ui.div(
            ui.h6(t("wizard_summary", lang), class_="mt-3"),
            ui.tags.table(
                ui.tags.tbody(*[
                    ui.tags.tr(ui.tags.th(t("wizard_" + key, lang), class_="fw-normal text-muted pe-3"), ui.tags.td(value or "—"))
                    for key, value in rows
                ]),
                class_="table table-sm small mb-0",
            ),
        )

    @render.ui
    def footer():
        lang = state.lang()
        index = step()
        last = index == len(STEPS) - 1
        return ui.TagList(
            ui.modal_button(t("cancel", lang)),
            ui.input_action_button("back", t("wizard_back", lang), disabled=index == 0),
            ui.input_action_button("create", t("wizard_create", lang), class_="btn-primary") if last
            else ui.input_action_button("next", t("wizard_next", lang), class_="btn-primary"),
        )

    return open_wizard
