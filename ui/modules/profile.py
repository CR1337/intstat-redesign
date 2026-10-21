from datetime import date
from typing import Dict, Optional

import pandas as pd
from shiny import module, reactive, render, req, ui

import charts
import queries
from formatting import percent, with_unit
from i18n import t
from schema import Labels
from state import State, keep

SPARKLINE_YEARS: int = 15


@module.ui
def profile_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("controls"), width=300),
        ui.output_ui("content"),
    )


@module.server
def profile_server(input, output, session, state: State):
    requested: reactive.Value[Optional[int]] = reactive.value(None)

    @reactive.effect
    def _open_request():
        request = state.request_for("profile")
        if request and request.get("country"):
            requested.set(int(request["country"]))
            ui.update_selectize("country", selected=str(request["country"]))

    @reactive.calc
    def countries() -> pd.DataFrame:
        state.version()
        req(state.db())
        return queries.countries(state.db())

    @reactive.calc
    def labels() -> Labels:
        state.version()
        req(state.db())
        return Labels(state.db(), state.lang())

    @render.ui
    def controls():
        lang = state.lang()
        df = countries()
        choices = {str(r["laender_id"]): f"{r[f'name_{lang}']} ({r['iso3']})" for r in df.to_dict("records")}
        choices = dict(sorted(choices.items(), key=lambda c: c[1]))
        default = requested.get() or (int(df["laender_id"].iloc[0]) if not df.empty else None)
        return ui.TagList(
            ui.input_selectize("country", t("country", lang), choices, selected=str(keep(input, "country", default))),
            ui.output_ui("pdf_button"),
        )

    def country_id() -> int:
        req(input.country())
        return int(input.country())

    @reactive.calc
    def profile() -> Dict[str, object]:
        """Everything the page and the PDF show for one country."""
        db = state.db()
        state.version()
        lang = state.lang()
        id_ = country_id()
        country = countries().set_index("laender_id").loc[id_]
        indicators = queries.indicators(db).set_index("indikatoren_id")
        history = queries.values(db, country_ids=[id_], first_year=date.today().year - SPARKLINE_YEARS - 2)
        latest = queries.latest_values(db, id_)
        links = queries.links_for(db, list(latest["daten_id"]))

        rows = []
        for value in latest.sort_values("indikatoren_id").to_dict("records"):
            indicator = indicators.loc[value["indikatoren_id"]]
            own = history[history["indikatoren_id"] == value["indikatoren_id"]].sort_values("jahr")
            previous = own[own["jahr"] == value["jahr"] - 1]["wert"]
            change = (
                (value["wert"] - previous.iloc[0]) / abs(previous.iloc[0]) * 100
                if not previous.empty and previous.iloc[0] else None
            )
            footnotes = [
                labels().label("metadaten", i).split(" – ")[0]
                for i in links["metadaten"].get(int(value["daten_id"]), [])
            ]
            rows.append(
                {
                    "topic": indicator[f"thema_{lang}"] or "",
                    "indicator": indicator[f"name_{lang}"],
                    "year": int(value["jahr"]),
                    "value": with_unit(value["wert"], indicator["dezimalstellen"], indicator[f"einheit_{lang}"] or "", lang),
                    "change": percent(change, lang) if change is not None else "",
                    "footnotes": " ".join(sorted(footnotes)),
                    "trend": list(own["wert"]),
                    "years": list(own["jahr"]),
                    "daten_id": int(value["daten_id"]),
                }
            )
        rows.sort(key=lambda r: (r["topic"], r["indicator"]))

        memberships = queries.memberships(db)
        group_ids = memberships[memberships["laender_id"] == id_]["laendergruppen_id"]
        groups = sorted(labels().label("laendergruppen", g) for g in group_ids)
        notes = db.fetch_df("SELECT name FROM view_ugl_werte_aktuell WHERE laender_id = %s;", [id_])["name"].tolist()
        return {
            "name": country[f"name_{lang}"],
            "iso": f"{country['iso2']} / {country['iso3']}",
            "continent": country[f"kontinent_{lang}"],
            "groups": groups,
            "notes": notes,
            "rows": rows,
            "citation": queries.citation(db, [r["daten_id"] for r in rows], lang),
        }

    @render.ui
    def content():
        lang = state.lang()
        p = profile()
        header = ui.div(
            ui.h3(p["name"], class_="mb-1"),
            ui.div(f"{t('col_iso', lang)}: {p['iso']} · {t('continent', lang)}: {p['continent']}", class_="text-muted"),
            ui.div(*[ui.span(g, class_="badge text-bg-light border me-1") for g in p["groups"]], class_="my-2"),
            *[ui.div(f"ℹ {n}", class_="small text-muted") for n in p["notes"]],
            class_="mb-3",
        )
        body = []
        current_topic = None
        for row in p["rows"]:
            if row["topic"] != current_topic:
                current_topic = row["topic"]
                body.append(ui.tags.tr(ui.tags.th(current_topic, colspan=6, class_="table-light")))
            body.append(
                ui.tags.tr(
                    ui.tags.td(row["indicator"]),
                    ui.tags.td(str(row["year"])),
                    ui.tags.td(row["value"], class_="text-end"),
                    ui.tags.td(row["change"], class_="text-end text-muted small"),
                    ui.tags.td(row["footnotes"], class_="small"),
                    ui.tags.td(ui.HTML(charts.sparkline(row["trend"]))),
                )
            )
        table = ui.tags.table(
            ui.tags.thead(
                ui.tags.tr(
                    *[ui.tags.th(t(k, lang)) for k in ("indicator", "year", "value", "change_previous", "footnotes", "trend")]
                )
            ),
            ui.tags.tbody(*body),
            class_="table table-sm align-middle",
        )
        return ui.TagList(header, ui.card(table), ui.p(p["citation"], class_="small text-muted"))

    @render.ui
    def pdf_button():
        req(input.country())
        return ui.download_button("pdf", t("download_factsheet", state.lang()), class_="btn-sm btn-outline-primary w-100")

    @render.download(filename=lambda: f"laenderprofil_{profile()['iso'].split(' / ')[1]}_{date.today().isoformat()}.pdf")
    def pdf():
        lang = state.lang()
        p = profile()
        headings = [t(k, lang) for k in ("indicator", "year", "value", "change_previous", "footnotes")]
        rows = [
            dict(zip(headings, [r["indicator"], r["year"], r["value"], r["change"], r["footnotes"]]))
            for r in p["rows"]
        ]
        series = {r["indicator"]: (r["years"], r["trend"]) for r in p["rows"] if len(r["trend"]) > 1}
        subtitle = f"{p['iso']} · {p['continent']} · {', '.join(p['groups'])}"
        yield charts.factsheet_pdf(p["name"], subtitle, rows, series, p["citation"], headings)
