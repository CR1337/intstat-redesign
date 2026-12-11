"""Export: publication tables as formatted Excel files (#17)."""
import io
import numbers
from datetime import date
from typing import Dict, List, Optional

import pandas as pd
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from shiny import module, reactive, render, req, ui

import breakdowns
import colours
import queries
from help import labelled
from i18n import t
from schema import LABEL_SEPARATOR, Labels
from state import State, keep

HEADER_FILL = PatternFill("solid", fgColor=colours.excel(colours.BLUE_PALE))
MUTED = colours.excel(colours.TEXT_MUTED)


@module.ui
def export_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("controls"), width=320),
        ui.output_ui("header"),
        ui.output_data_frame("preview"),
    )


@module.server
def export_server(input, output, session, state: State):
    # a selection sent by another page (Datennavigator)
    requested: reactive.Value[dict] = reactive.value({})

    @reactive.effect
    def _open_request():
        request = state.request_for("export")
        if not request:
            return
        requested.set(request)
        ui.update_selectize("indicators", selected=[str(i) for i in request.get("indicators", [])])
        ui.update_selectize("countries", selected=[str(c) for c in request.get("countries", [])])
        ui.update_selectize("group", selected="")
        if request.get("first_year"):
            ui.update_numeric("first_year", value=int(request["first_year"]))
        if request.get("last_year"):
            ui.update_numeric("last_year", value=int(request["last_year"]))

    @reactive.calc
    def labels() -> Labels:
        state.version()
        req(state.db())
        return Labels(state.db(), state.lang())

    @reactive.calc
    def indicators() -> pd.DataFrame:
        state.version()
        req(state.db())
        return queries.indicators(state.db()).set_index("indikatoren_id")

    @render.ui
    def controls():
        lang = state.lang()
        lbl = labels()
        layouts = {"countries": t("layout_countries_years", lang), "years": t("layout_years_countries", lang)}
        pending = requested.get()
        return ui.TagList(
            ui.input_selectize("indicators", t("nav_indicator", lang), {str(i): r[f"name_{lang}"] for i, r in indicators().iterrows()}, selected=keep(input, "indicators", []) or [str(i) for i in pending.get("indicators", [])], multiple=True, width="100%"),
            ui.input_selectize("countries", t("countries", lang), lbl.choices("laender"), selected=keep(input, "countries", []) or [str(c) for c in pending.get("countries", [])], multiple=True, width="100%", options={"placeholder": t("all_countries", lang)}),
            ui.input_selectize("group", t("only_group", lang), {"": t("all_countries", lang), **lbl.choices("laendergruppen")}, selected=keep(input, "group", ""), width="100%"),
            ui.output_ui("breakdown_box"),
            ui.input_numeric("first_year", t("from_year", lang), value=keep(input, "first_year", None) or pending.get("first_year") or date.today().year - 10, step=1, width="100%"),
            ui.input_numeric("last_year", t("to_year", lang), value=keep(input, "last_year", None) or pending.get("last_year") or date.today().year - 1, step=1, width="100%"),
            ui.input_radio_buttons("layout", labelled(t("layout", lang), "export_layout", lang), layouts, selected=keep(input, "layout", "countries")),
            ui.download_button("excel", t("download_excel", lang), class_="btn-primary w-100 mt-2"),
        )

    def breakdown_ids() -> List[int]:
        """The breakdowns (ugl) of the chosen indicators, e.g. Partnerland for the trade indicators."""
        chosen = [int(i) for i in input.indicators() or []]
        return sorted({u for u in (breakdowns.of_indicator(indicators().loc[i]) for i in chosen if i in indicators().index) if u})

    @render.ui
    def breakdown_box():
        """For indicators with a breakdown: which breakdown values to include (none chosen: all)."""
        lang = state.lang()
        lbl = labels()
        boxes = []
        for ugl_id in breakdown_ids():
            name = f"breakdown_{ugl_id}"
            boxes.append(ui.input_selectize(
                name, breakdowns.title(lbl, ugl_id, lang), breakdowns.value_choices(state.db(), lbl, ugl_id),
                selected=keep(input, name, []), multiple=True, width="100%",
                options={"placeholder": t("all", lang), "plugins": ["remove_button"]},
            ))
        return ui.TagList(*boxes)

    def chosen_breakdown_values(ugl_id: int) -> Optional[List[int]]:
        try:
            values = input[f"breakdown_{ugl_id}"]()
        except Exception:
            return None
        return [int(v) for v in values] if values else None

    def country_ids() -> List[int]:
        db = state.db()
        ids = [int(c) for c in input.countries() or []]
        if input.group():
            members = queries.group_members(db, int(input.group()))
            ids = [c for c in ids if c in members] if ids else members
        return ids or [int(i) for i in queries.countries(db)["laender_id"]]

    @reactive.calc
    def tables() -> Dict[int, Dict[str, object]]:
        """Per indicator: the pivot table, footnotes per cell and the citation."""
        state.version()
        req(input.indicators(), input.first_year(), input.last_year())
        db = state.db()
        lang = state.lang()
        lbl = labels()
        footnote_texts = lbl.of("metadaten")
        result = {}
        for indicator_id in [int(i) for i in input.indicators()]:
            ugl_id = breakdowns.of_indicator(indicators().loc[indicator_id])
            df = queries.values(
                db, [indicator_id], country_ids(), int(input.first_year()), int(input.last_year()),
                queries.WITHOUT_BREAKDOWN if ugl_id is None else queries.ANY_BREAKDOWN,
            )
            df["land"] = [lbl.label("laender", i) for i in df["laender_id"]]
            if ugl_id is not None:
                # one row (or column) per country and breakdown value, e.g. "Deutschland · Frankreich"
                wanted = chosen_breakdown_values(ugl_id)
                if wanted is not None:
                    df = df[df["ugl_werte_id"].isin(wanted)]
                df["land"] = [f"{land}{LABEL_SEPARATOR}{lbl.label('ugl_werte', u)}" for land, u in zip(df["land"], df["ugl_werte_id"])]
            links = queries.links_for(db, list(df["daten_id"]))["metadaten"]
            df["footnotes"] = [[footnote_texts.get(m, "") for m in links.get(int(d), [])] for d in df["daten_id"]]
            if input.layout() == "years":
                rows, columns = "jahr", "land"
            else:
                rows, columns = "land", "jahr"
            pivot = df.pivot_table(index=rows, columns=columns, values="wert", aggfunc="first").sort_index()
            notes = {(r[rows], r[columns]): r["footnotes"] for r in df.to_dict("records") if r["footnotes"]}
            result[indicator_id] = {
                "pivot": pivot,
                "notes": notes,
                "citation": queries.citation(db, list(df["daten_id"]), lang),
                "row_title": t("year", lang) if rows == "jahr" else (
                    t("country", lang) if ugl_id is None else f"{t('country', lang)}{LABEL_SEPARATOR}{lbl.label('ugl', ugl_id)}"
                ),
            }
        return result

    @render.ui
    def header():
        lang = state.lang()
        if not input.indicators():
            return ui.p(t("export_hint", lang), class_="text-muted")
        first = int(input.indicators()[0])
        row = indicators().loc[first]
        return ui.div(
            ui.h4(f"{row[f'name_{lang}']} ({row[f'einheit_{lang}']})"),
            ui.p(t("export_preview", lang, len(input.indicators())), class_="text-muted small"),
        )

    @render.data_frame
    def preview():
        req(input.indicators())
        first = int(input.indicators()[0])
        table = tables()[first]
        pivot = table["pivot"].copy()
        pivot.columns = [str(c) for c in pivot.columns]
        pivot.insert(0, table["row_title"], [str(i) for i in pivot.index])
        decimals = int(indicators().loc[first, "dezimalstellen"])
        return render.DataGrid(pivot.round(decimals), width="100%", height="60vh", summary=t("grid_summary", state.lang()))

    @render.download(filename=lambda: f"intstat2_export_{date.today().isoformat()}.xlsx")
    def excel():
        lang = state.lang()
        workbook = Workbook()
        workbook.remove(workbook.active)
        used_names = set()
        for indicator_id, table in tables().items():
            row = indicators().loc[indicator_id]
            name = _sheet_name(row[f"name_{lang}"], used_names)
            _write_sheet(workbook.create_sheet(name), row, table, lang)
        buffer = io.BytesIO()
        workbook.save(buffer)
        yield buffer.getvalue()


def _sheet_name(name: str, used: set) -> str:
    """Excel sheet names: at most 31 characters, unique, without []:*?/\\."""
    clean = "".join(c for c in name if c not in "[]:*?/\\")[:31]
    candidate, n = clean, 2
    while candidate in used:
        candidate = f"{clean[:28]} {n}"
        n += 1
    used.add(candidate)
    return candidate


def _write_sheet(sheet, indicator: pd.Series, table: Dict[str, object], lang: str) -> None:
    pivot: pd.DataFrame = table["pivot"]
    notes: Dict = table["notes"]
    decimals = int(indicator["dezimalstellen"])
    number_format = "#,##0" + ("." + "0" * decimals if decimals > 0 else "")

    sheet["A1"] = indicator[f"name_{lang}"]
    sheet["A1"].font = Font(bold=True, size=14, color=colours.excel(colours.BLUE))
    sheet["A2"] = f"{t('unit', lang)}: {indicator[f'einheit_{lang}']}"
    if indicator[f"beschreibung_{lang}"]:
        sheet["A3"] = indicator[f"beschreibung_{lang}"]
        sheet["A3"].font = Font(italic=True, color=MUTED)

    header_row = 5
    sheet.cell(header_row, 1, table["row_title"])
    for j, column in enumerate(pivot.columns, start=2):
        sheet.cell(header_row, j, int(column) if isinstance(column, numbers.Real) else str(column))
    for cell in sheet[header_row]:
        cell.font = Font(bold=True)
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center")

    used_footnotes = set()
    for i, (index, values) in enumerate(pivot.iterrows(), start=header_row + 1):
        sheet.cell(i, 1, int(index) if isinstance(index, numbers.Real) else str(index))
        for j, (column, value) in enumerate(values.items(), start=2):
            if pd.isna(value):
                continue
            cell = sheet.cell(i, j, float(value))
            cell.number_format = number_format
            footnotes = notes.get((index, column))
            if footnotes:
                cell.comment = Comment("\n".join(footnotes), "Intstat2")
                used_footnotes.update(footnotes)

    row = header_row + len(pivot) + 2
    if used_footnotes:
        sheet.cell(row, 1, t("footnotes", lang)).font = Font(bold=True)
        for text in sorted(used_footnotes):
            row += 1
            sheet.cell(row, 1, text)
        row += 2
    # the citation ends with "Stand: <date>"
    sheet.cell(row, 1, table["citation"]).font = Font(color=MUTED)

    sheet.column_dimensions["A"].width = 28
    for j in range(2, len(pivot.columns) + 2):
        sheet.column_dimensions[get_column_letter(j)].width = 12
    sheet.freeze_panes = sheet.cell(header_row + 1, 2)
