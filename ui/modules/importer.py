from typing import Dict, List, Optional

import pandas as pd
from shiny import module, reactive, render, req, ui

import importing
import queries
from formatting import missing, number
from i18n import t
from messages import friendly
from quality import DEFAULT_JUMP_PERCENT, DEFAULT_JUMP_POINTS, rate_indicators
from schema import Labels
from state import State, keep

STATUS_STYLES = {
    "new": {"background-color": "rgba(25, 135, 84, 0.15)"},
    "changed": {"background-color": "rgba(13, 110, 253, 0.15)"},
    "error": {"background-color": "rgba(220, 53, 69, 0.18)"},
}


@module.ui
def importer_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("controls"), width=340),
        ui.output_ui("mapping"),
        ui.output_ui("summary"),
        ui.output_data_frame("preview"),
        ui.output_ui("apply_bar"),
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

    @render.ui
    def controls():
        lang = state.lang()
        lbl = labels()
        grouped: Dict[str, Dict[str, str]] = {}
        for row in indicators().to_dict("records"):
            grouped.setdefault(row[f"thema_{lang}"] or "—", {})[str(row["indikatoren_id"])] = row[f"name_{lang}"]
        grouped = {k: dict(sorted(v.items(), key=lambda i: i[1])) for k, v in sorted(grouped.items())}
        return ui.TagList(
            ui.input_file("file", t("import_file", lang), accept=[".csv", ".xlsx", ".xls", ".txt"], width="100%"),
            ui.input_selectize("indicator", t("indicator", lang), grouped, selected=keep(input, "indicator"), width="100%"),
            ui.input_selectize("source", t("source", lang), {"": t("as_previous_year", lang), **lbl.choices("quellen")}, selected=keep(input, "source", ""), width="100%"),
            ui.input_selectize("licence", t("licence", lang), {"": t("as_previous_year", lang), **lbl.choices("lizenzen")}, selected=keep(input, "licence", ""), width="100%"),
            ui.input_selectize("footnote", t("footnote_for_all", lang), {"": "—", **lbl.choices("metadaten")}, selected=keep(input, "footnote", ""), width="100%"),
        )

    # file and column mapping

    @reactive.calc
    def frame() -> pd.DataFrame:
        file = input.file()
        req(file)
        with open(file[0]["datapath"], "rb") as f:
            content = f.read()
        try:
            return importing.read_file(content, file[0]["name"])
        except Exception as e:
            ui.notification_show(t("import_unreadable", state.lang(), str(e)), type="error", duration=10)
            req(False)

    @render.ui
    def mapping():
        lang = state.lang()
        df = frame()
        layout = keep(input, "layout", None) or importing.detect_layout(df)
        guess = importing.guess_columns(df, layout)
        columns = list(df.columns)
        layouts = {"wide": t("layout_wide", lang), "long": t("layout_long", lang)}
        selects = [
            ui.input_radio_buttons("layout", t("layout", lang), layouts, selected=layout, inline=True),
            ui.input_select("country_column", t("country_column", lang), columns, selected=keep(input, "country_column", guess["country"])),
        ]
        if layout == "long":
            selects += [
                ui.input_select("year_column", t("year_column", lang), columns, selected=keep(input, "year_column", guess["year"])),
                ui.input_select("value_column", t("value_column", lang), columns, selected=keep(input, "value_column", guess["value"])),
            ]
        else:
            years = importing.year_columns(df)
            selects.append(ui.p(t("year_columns_found", lang, len(years), years[0] if years else "", years[-1] if years else ""), class_="small text-muted"))
        return ui.card(
            ui.card_header(t("import_columns", lang, len(df))),
            ui.layout_columns(*selects, col_widths=[3] * len(selects)),
            ui.output_ui("unmatched"),
        )

    @reactive.calc
    def long() -> pd.DataFrame:
        df = frame()
        layout = input.layout()
        req(layout, input.country_column())
        if layout == "long":
            req(input.year_column(), input.value_column())
            return importing.to_long(df, "long", input.country_column(), input.year_column(), input.value_column())
        return importing.to_long(df, "wide", input.country_column())

    @reactive.calc
    def lookup() -> Dict[str, int]:
        state.version()
        return importing.country_lookup(queries.countries(state.db()))

    def unmatched_names() -> List[str]:
        names = long()["country_raw"].dropna().unique()
        return sorted(n for n in names if str(n).strip() and importing.match_country(n, lookup()) is None)

    @render.ui
    def unmatched():
        lang = state.lang()
        names = unmatched_names()
        if not names:
            return None
        choices = {"": t("skip_rows", lang), **labels().choices("laender")}
        inputs = [
            ui.input_selectize(f"map_{i}", name, choices, selected=keep(input, f"map_{i}", ""), width="100%")
            for i, name in enumerate(names[:60])
        ]
        return ui.div(
            ui.h6(t("unmatched_countries", lang, len(names)), class_="mt-2"),
            ui.layout_columns(*inputs, col_widths=[3] * len(inputs)),
        )

    def manual_mapping() -> Dict[str, int]:
        result = {}
        for i, name in enumerate(unmatched_names()[:60]):
            chosen = keep(input, f"map_{i}", "")
            if chosen:
                result[name] = int(chosen)
        return result

    # preview

    @reactive.calc
    def preview_rows() -> pd.DataFrame:
        """Each file row with its interpretation: status new / changed / unchanged / skipped / error."""
        state.version()
        req(input.indicator())
        lang = state.lang()
        df = long()
        # make the mapping inputs dependencies, so choosing a country updates the preview
        for i in range(min(len(unmatched_names()), 60)):
            if f"map_{i}" in input:
                input[f"map_{i}"]()
        manual = manual_mapping()
        language = importing.decimal_language(df["value_raw"])
        indicator_id = int(input.indicator())
        existing = queries.values(state.db(), indicator_ids=[indicator_id]).set_index(["laender_id", "jahr"])
        rows = []
        for record in df.to_dict("records"):
            country_id = importing.match_country(record["country_raw"], lookup(), manual)
            year = importing.parse_year(record["year_raw"])
            status, message, value, old = "new", "", None, None
            try:
                value, is_missing = importing.parse_value(record["value_raw"], language)
            except ValueError:
                status, message = "error", t("not_a_number", lang, record["value_raw"])
                is_missing = False
            if status != "error":
                if is_missing:
                    status = "skipped"
                elif not str(record["country_raw"]).strip():
                    status = "skipped"
                elif country_id is None:
                    status, message = "error", t("unknown_country", lang, record["country_raw"])
                elif year is None:
                    status, message = "error", t("unknown_year", lang, record["year_raw"])
                elif (country_id, year) in existing.index:
                    old = float(existing.loc[(country_id, year), "wert"])
                    status = "unchanged" if abs(old - value) < 1e-9 else "changed"
            rows.append(
                {**record, "laender_id": country_id, "jahr": year, "wert": value, "alt": old, "status": status, "message": message}
            )
        result = pd.DataFrame(rows)
        result["warning"] = jump_warnings(result, existing, indicator_id)
        # what needs attention first: errors, then changes and new values
        order = {"error": 0, "changed": 1, "new": 2, "unchanged": 3, "skipped": 4}
        result["order"] = result["status"].map(order) - (result["warning"] != "") * 0.5
        return result.sort_values(["order", "row"], kind="stable").reset_index(drop=True)

    def jump_warnings(df: pd.DataFrame, existing: pd.DataFrame, indicator_id: int) -> List[str]:
        """A jump against the previous year (from the file or the database) is a warning, not an error."""
        lang = state.lang()
        rate = indicator_id in rate_indicators(state.db())
        known = {(c, y): v for (c, y), v in existing["wert"].items()}
        for record in df[df["status"].isin(["new", "changed", "unchanged"])].to_dict("records"):
            known[(record["laender_id"], record["jahr"])] = record["wert"]
        result = []
        for record in df.to_dict("records"):
            previous = known.get((record["laender_id"], (record["jahr"] or 0) - 1))
            if record["status"] not in ("new", "changed") or previous is None or missing(previous):
                result.append("")
                continue
            if rate:
                jump = abs(record["wert"] - previous) > DEFAULT_JUMP_POINTS
            else:
                jump = previous != 0 and abs(record["wert"] - previous) / abs(previous) * 100 > DEFAULT_JUMP_PERCENT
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
        return ui.div(*parts, class_="my-2")

    @render.data_frame
    def preview():
        lang = state.lang()
        df = preview_rows()
        names = labels()
        decimals = int(indicators().set_index("indikatoren_id").loc[int(input.indicator()), "dezimalstellen"])
        frame = pd.DataFrame(
            {
                t("file_row", lang): df["row"],
                t("in_file", lang): df["country_raw"],
                t("country", lang): [names.label("laender", i) if not missing(i) else "" for i in df["laender_id"]],
                t("year", lang): df["jahr"],
                t("old_value", lang): [number(v, decimals, lang) for v in df["alt"]],
                t("new_value", lang): [number(v, decimals, lang) for v in df["wert"]],
                t("col_status", lang): [t("status_" + s, lang) for s in df["status"]],
                t("note", lang): [m or w for m, w in zip(df["message"], df["warning"])],
            }
        )
        styles = [
            {"rows": [i for i, s in enumerate(df["status"]) if s == status], "style": style}
            for status, style in STATUS_STYLES.items()
            if (df["status"] == status).any()
        ]
        return render.DataGrid(frame, width="100%", height="50vh", filters=True, styles=styles)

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

    @reactive.effect
    @reactive.event(input.apply)
    def _apply():
        lang = state.lang()
        db = state.db()
        df = preview_rows()
        todo = df[df["status"].isin(["new", "changed"])]
        indicator_id = int(input.indicator())
        footnotes = [int(input.footnote())] if input.footnote() else []
        counts = {"new": 0, "changed": 0}
        errors: List[str] = []
        with ui.Progress(min=0, max=max(len(todo), 1)) as progress:
            progress.set(message=t("saving", lang))
            for n, record in enumerate(todo.to_dict("records")):
                progress.set(n)
                links: Optional[Dict] = None
                if record["status"] == "new":
                    links = queries.default_links(db, indicator_id, int(record["laender_id"]), int(record["jahr"]))
                    if input.source():
                        links["quellen"] = {int(input.source())}
                    if input.licence():
                        links["lizenzen"] = {int(input.licence())}
                try:
                    result = queries.save_value(
                        db, indicator_id, int(record["laender_id"]), int(record["jahr"]), float(record["wert"]),
                        links=links, footnotes=footnotes,
                    )
                    if record["status"] == "changed":
                        # a changed value gets the chosen source and licence in addition to its own
                        if input.source():
                            queries.add_links(db, "quellen", result.daten_id, [int(input.source())])
                        if input.licence():
                            queries.add_links(db, "lizenzen", result.daten_id, [int(input.licence())])
                    counts["new" if result.status == "new" else "changed"] += 1
                except Exception as e:
                    errors.append(f"{record['country_raw']} {record['jahr']}: {friendly(e, lang)}")
        summary = t("entry_summary", lang, counts["new"], counts["changed"])
        if errors:
            ui.notification_show(ui.TagList(ui.div(summary), *[ui.div(e) for e in errors[:10]]), type="warning", duration=15)
        else:
            ui.notification_show(summary, type="message")
        state.changed()
