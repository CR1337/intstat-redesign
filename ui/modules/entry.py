from datetime import date
from typing import Dict, List, Optional

import pandas as pd
from shiny import module, reactive, render, req, ui

import colours
import breakdowns
import queries
from formatting import missing, number, parse_number, percent
from help import labelled
from i18n import t
from messages import friendly
from quality import rate_indicators
from schema import Labels
from state import State, keep

JUMP_STYLE = colours.cell_background(colours.RED_LIGHT)
# columns of the grid, in this order; only "value" and "footnotes" can be edited
COLUMNS = ("country", "previous", "value", "change", "footnotes")


@module.ui
def entry_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("controls"), width=320),
        ui.output_ui("header"),
        ui.output_data_frame("grid"),
        ui.output_ui("save_bar"),
    )


@module.server
def entry_server(input, output, session, state: State):
    # indicator and year asked for by another page (Prüfliste, Aktualität)
    requested: reactive.Value[dict] = reactive.value({})

    @reactive.effect
    def _open_request():
        request = state.request_for("entry")
        if not request:
            return
        requested.set(request)
        if request.get("indicator"):
            ui.update_selectize("indicator", selected=str(request["indicator"]))
        if request.get("year"):
            ui.update_numeric("year", value=int(request["year"]))
        if request.get("breakdown"):
            ui.update_selectize("breakdown", selected=str(request["breakdown"]))
        ui.update_selectize("group", selected="")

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
        as_before = {"": t("as_previous_year", lang)}
        return ui.TagList(
            ui.input_selectize(
                "indicator", t("indicator", lang), grouped,
                selected=keep(input, "indicator", None) or str(requested.get().get("indicator") or ""), width="100%",
            ),
            ui.output_ui("breakdown_box"),
            ui.input_numeric(
                "year", t("year", lang), value=keep(input, "year", None) or requested.get().get("year") or date.today().year - 1,
                min=1900, max=2100, step=1, width="100%",
            ),
            ui.input_selectize(
                "group", t("only_group", lang), {"": t("all_countries", lang), **lbl.choices("laendergruppen")},
                selected=keep(input, "group", ""), width="100%",
            ),
            ui.hr(),
            ui.h6(labelled(t("for_new_values", lang), "entry_new_values", lang)),
            ui.input_selectize("source", t("source", lang), {**as_before, **lbl.choices("quellen")}, selected=keep(input, "source", ""), width="100%"),
            ui.input_selectize("licence", t("licence", lang), {**as_before, **lbl.choices("lizenzen")}, selected=keep(input, "licence", ""), width="100%"),
            ui.p(t("footnote_codes_hint", lang, ", ".join(sorted(footnote_codes()))), class_="small text-muted"),
        )

    @reactive.calc
    def footnote_codes() -> Dict[str, int]:
        df = state.db().fetch_df("SELECT kuerzel, metadaten_id FROM view_metadaten_aktuell;")
        return dict(zip(df["kuerzel"], df["metadaten_id"].astype(int)))

    def indicator() -> pd.Series:
        req(input.indicator())
        df = indicators()
        match = df[df["indikatoren_id"] == int(input.indicator())]
        req(not match.empty)
        return match.iloc[0]

    @render.ui
    def breakdown_box():
        wanted = keep(input, "breakdown", None) or requested.get().get("breakdown")
        return breakdowns.selector("breakdown", state.db(), labels(), indicator(), state.lang(), wanted)

    def breakdown() -> queries.Breakdown:
        """WITHOUT_BREAKDOWN, or the breakdown value (e.g. partner country) the entered values are for."""
        return breakdowns.current(input, "breakdown", indicator())

    def breakdown_value() -> Optional[int]:
        return breakdown() if isinstance(breakdown(), int) else None

    def is_rate() -> bool:
        return int(indicator()["indikatoren_id"]) in rate_indicators(state.db())

    @reactive.calc
    def base() -> pd.DataFrame:
        """One row per country: laender_id, name, previous and current value (and its id)."""
        state.version()
        req(input.year())
        year = int(input.year())
        db = state.db()
        countries = queries.countries(db)
        if input.group():
            countries = countries[countries["laender_id"].isin(queries.group_members(db, int(input.group())))]
        if breakdown_value() is not None:
            # no country trades with itself
            countries = countries[countries["laender_id"] != queries.breakdown_country(db, breakdown_value())]
        values = queries.values(db, [int(indicator()["indikatoren_id"])], first_year=year - 1, last_year=year, breakdown=breakdown())
        previous = values[values["jahr"] == year - 1].set_index("laender_id")["wert"]
        current = values[values["jahr"] == year].set_index("laender_id")
        links = queries.links_for(db, list(current["daten_id"]))["metadaten"]
        codes = {v: k for k, v in footnote_codes().items()}
        lang = state.lang()
        rows = []
        for country in countries.to_dict("records"):
            id_ = int(country["laender_id"])
            daten_id = int(current.loc[id_, "daten_id"]) if id_ in current.index else None
            rows.append(
                {
                    "laender_id": id_,
                    "name": country[f"name_{lang}"],
                    "previous": previous.get(id_),
                    "current": current.loc[id_, "wert"] if id_ in current.index else None,
                    "daten_id": daten_id,
                    "footnotes": " ".join(sorted(codes.get(m, "") for m in links.get(daten_id, []))) if daten_id else "",
                }
            )
        return pd.DataFrame(rows).sort_values("name").reset_index(drop=True)

    def change_text(previous, value) -> str:
        if missing(previous) or missing(value):
            return ""
        lang = state.lang()
        limit = state.thresholds().jump_limit(int(indicator()["indikatoren_id"]), is_rate())
        if is_rate():
            points = value - previous
            text = f"{'+' if points > 0 else ''}{number(points, 1, lang)} {t('points', lang)}"
            jump = abs(points) > limit
        else:
            if previous == 0:
                return ""
            change = (value - previous) / abs(previous) * 100
            text = percent(change, lang)
            jump = abs(change) > limit
        return f"⚠ {text}" if jump else text

    def titles() -> List[str]:
        lang = state.lang()
        year = int(input.year())
        unit = indicator()[f"einheit_{lang}"] or ""
        return [
            t("country", lang),
            f"{year - 1} ({unit})",
            f"{year} ({unit})",
            t("change_previous", lang),
            t("footnotes", lang),
        ]

    @render.ui
    def header():
        lang = state.lang()
        row = indicator()
        return ui.div(
            ui.h4(
                labelled(f"{breakdowns.series_name(row[f'name_{lang}'], breakdown(), labels())} {input.year()}", "entry_table", lang),
                class_="mb-1",
            ),
            ui.p(t("entry_hint", lang), class_="text-muted small"),
        )

    @render.data_frame
    def grid():
        lang = state.lang()
        df = base()
        decimals = int(indicator()["dezimalstellen"])
        frame = pd.DataFrame(
            {
                titles()[0]: df["name"],
                titles()[1]: [number(v, decimals, lang) for v in df["previous"]],
                titles()[2]: [number(v, decimals, lang) for v in df["current"]],
                titles()[3]: [change_text(p, c) for p, c in zip(df["previous"], df["current"])],
                titles()[4]: df["footnotes"],
            }
        )
        jumps = [i for i, text in enumerate(frame[titles()[3]]) if text.startswith("⚠")]
        styles = [{"rows": jumps, "cols": [3], "style": JUMP_STYLE}] if jumps else None
        return render.DataGrid(frame, editable=True, width="100%", height="60vh", styles=styles, summary=t("grid_summary", state.lang()))

    @grid.set_patches_fn
    def _patches(*, patches):
        """Only the value and the footnotes can be edited; a new value also updates the change column."""
        lang = state.lang()
        df = base()
        result = []
        for patch in patches:
            column = patch["column_index"]
            row = patch["row_index"]
            if column == COLUMNS.index("value"):
                try:
                    value = parse_number(patch["value"], lang)
                except ValueError:
                    ui.notification_show(t("not_a_number", lang, patch["value"]), type="warning")
                    continue
                decimals = int(indicator()["dezimalstellen"])
                result.append({**patch, "value": number(value, decimals, lang) if value is not None else ""})
                result.append(
                    {"row_index": row, "column_index": COLUMNS.index("change"), "value": change_text(df.loc[row, "previous"], value)}
                )
            elif column == COLUMNS.index("footnotes"):
                unknown = [c for c in str(patch["value"]).split() if c not in footnote_codes()]
                if unknown:
                    ui.notification_show(t("unknown_footnotes", lang, ", ".join(unknown)), type="warning")
                    continue
                result.append(patch)
        return result

    @render.ui
    def save_bar():
        lang = state.lang()
        if not state.db().can_write:
            return None
        return ui.div(
            ui.input_action_button("save", t("save", lang), class_="btn-primary"),
            ui.span(t("entry_save_hint", lang), class_="small text-muted"),
            class_="d-flex gap-3 align-items-center mt-2",
        )

    @reactive.effect
    @reactive.event(input.save)
    def _save():
        lang = state.lang()
        db = state.db()
        df = base()
        edited = grid.data_patched()
        year = int(input.year())
        indicator_id = int(indicator()["indikatoren_id"])
        codes = footnote_codes()
        counts = {"new": 0, "changed": 0, "unchanged": 0}
        errors: List[str] = []

        with ui.Progress(min=0, max=len(df)) as progress:
            progress.set(message=t("saving", lang))
            for i, row in df.iterrows():
                progress.set(i)
                text = edited.iloc[i, COLUMNS.index("value")]
                footnotes_text = edited.iloc[i, COLUMNS.index("footnotes")]
                try:
                    value = parse_number(text, lang)
                except ValueError:
                    errors.append(f"{row['name']}: {text}")
                    continue
                footnotes = {codes[c] for c in str(footnotes_text).split() if c in codes}
                old_footnotes = set(str(row["footnotes"]).split())
                if value is None:
                    continue
                if not missing(row["current"]) and float(row["current"]) == value \
                        and set(str(footnotes_text).split()) == old_footnotes:
                    counts["unchanged"] += 1
                    continue
                try:
                    links = None
                    if missing(row["daten_id"]):
                        links = queries.default_links(db, indicator_id, int(row["laender_id"]), year, breakdown_value())
                        if input.source():
                            links["quellen"] = {int(input.source())}
                        if input.licence():
                            links["lizenzen"] = {int(input.licence())}
                    result = queries.save_value(
                        db, indicator_id, int(row["laender_id"]), year, value, links=links, footnotes=footnotes,
                        breakdown_value=breakdown_value(),
                    )
                    removed = {codes[c] for c in old_footnotes - set(str(footnotes_text).split()) if c in codes}
                    for footnote in removed:
                        queries.remove_links(db, "metadaten", [result.daten_id], footnote)
                    # an unchanged value with changed footnotes counts as a change
                    counts["new" if result.status == "new" else "changed"] += 1
                except Exception as e:
                    errors.append(f"{row['name']}: {friendly(e, lang)}")

        summary = t("entry_summary", lang, counts["new"], counts["changed"])
        if errors:
            ui.notification_show(ui.TagList(ui.div(summary), *[ui.div(e) for e in errors]), type="warning", duration=15)
        else:
            ui.notification_show(summary, type="message")
        state.changed()
