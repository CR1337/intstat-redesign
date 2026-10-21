from datetime import date
from typing import Dict, List, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from shiny import module, reactive, render, req, ui  # noqa: E402

from i18n import t, table_title  # noqa: E402
from schema import Labels, attribute_lists, linked_ids  # noqa: E402
from state import State, keep  # noqa: E402

DEFAULT_START: date = date(2000, 1, 1)


@module.ui
def explorer_ui():
    return ui.layout_sidebar(
        ui.sidebar(ui.output_ui("controls"), width=320),
        ui.output_ui("hint"),
        ui.output_plot("chart", height="380px"),
        ui.layout_columns(
            ui.card(ui.output_data_frame("values_grid"), ui.output_ui("download_button")),
            ui.output_ui("details"),
            col_widths=[7, 5],
        ),
    )


@module.server
def explorer_server(input, output, session, state: State):

    @reactive.calc
    def labels() -> Labels:
        state.version()
        db = state.db()
        req(db)
        return Labels(db, state.lang())

    @reactive.calc
    def indicators() -> pd.DataFrame:
        state.version()
        db = state.db()
        req(db)
        return db.current("indikatoren")

    @render.ui
    def controls():
        lang = state.lang()
        lbl = labels()

        # indicators grouped by topic
        grouped: Dict[str, Dict[str, str]] = {}
        for _, row in indicators().iterrows():
            topic = lbl.label("themen", row["themen_id"])
            grouped.setdefault(topic, {})[str(int(row["indikatoren_id"]))] = row[f"name_{lang}"]
        grouped = {k: dict(sorted(v.items(), key=lambda i: i[1])) for k, v in sorted(grouped.items())}

        start, end = keep(input, "period", (DEFAULT_START, date.today()))

        return ui.TagList(
            ui.input_selectize(
                "indicator", t("indicator", lang), grouped, selected=keep(input, "indicator"), width="100%"
            ),
            ui.input_selectize(
                "countries",
                t("countries", lang),
                lbl.choices("laender"),
                selected=keep(input, "countries", []),
                multiple=True,
                width="100%",
            ),
            ui.div(
                ui.input_selectize(
                    "group", t("country_group", lang), lbl.choices("laendergruppen"), width="100%"
                ),
                ui.input_action_button("add_group", t("add_group", lang), class_="btn-sm btn-outline-secondary mb-3"),
            ),
            ui.input_date_range(
                "period",
                t("date_range", lang),
                start=start,
                end=end,
                separator=t("date_separator", lang),
                width="100%",
            ),
            ui.input_selectize(
                "breakdown",
                t("breakdown", lang),
                {"": t("all", lang), **lbl.choices("ugl_werte")},
                selected=keep(input, "breakdown", ""),
                width="100%",
            ),
        )

    @reactive.effect
    @reactive.event(input.add_group)
    def _add_group():
        req(input.group())
        zo = state.db().current("laendergruppen_zo")
        members = zo[zo["laendergruppen_id"] == int(input.group())]["laender_id"]
        selected = list(input.countries() or []) + [str(int(m)) for m in members]
        ui.update_selectize("countries", selected=list(dict.fromkeys(selected)))

    # data

    @reactive.calc
    def indicator() -> Optional[pd.Series]:
        if not input.indicator():
            return None
        df = indicators()
        match = df[df["indikatoren_id"] == int(input.indicator())]
        return None if match.empty else match.iloc[0]

    @reactive.calc
    def unit() -> str:
        row = indicator()
        if row is None:
            return ""
        units = state.db().current("einheiten")
        match = units[units["einheiten_id"] == row["einheiten_id"]]
        return "" if match.empty else str(match.iloc[0][f"symbol_{state.lang()}"])

    @reactive.calc
    def values() -> pd.DataFrame:
        state.version()
        countries = [int(c) for c in input.countries() or []]
        req(indicator() is not None, countries)
        start, end = input.period()
        sql = f"""
            SELECT d.daten_id, d.laender_id, d.datum, d.wert, d.berechnet
            FROM view_daten_aktuell d
            WHERE d.indikatoren_id = %s
            AND d.laender_id IN ({", ".join(["%s"] * len(countries))})
            AND d.datum BETWEEN %s AND %s
        """
        params: List[object] = [int(input.indicator()), *countries, start, end]
        if input.breakdown():
            sql += """
            AND EXISTS (
                SELECT 1 FROM view_ugl_zo_aktuell z
                WHERE z.daten_id = d.daten_id AND z.untergliederungswerte_id = %s
            )"""
            params.append(int(input.breakdown()))
        df = state.db().fetch_df(sql + " ORDER BY d.laender_id, d.datum;", params)
        df["land"] = [labels().label("laender", i) for i in df["laender_id"]]
        df["wert"] = df["wert"].round(int(indicator()["dezimalstellen"]))
        return df

    @render.ui
    def hint():
        lang = state.lang()
        if indicator() is None or not input.countries():
            return ui.p(t("choose_indicator", lang), class_="text-muted")
        if values().empty:
            return ui.p(t("no_data", lang), class_="text-muted")
        return None

    @render.plot
    def chart():
        df = values()
        req(not df.empty)
        lang = state.lang()
        fig, ax = plt.subplots()
        for country, group in df.groupby("land"):
            ax.plot(group["datum"], group["wert"], marker="o", label=country)
        ax.set_title(indicator()[f"name_{lang}"])
        ax.set_ylabel(unit())
        ax.grid(alpha=0.3)
        ax.legend()
        fig.autofmt_xdate()
        return fig

    def table_frame() -> pd.DataFrame:
        lang = state.lang()
        df = values()
        value_title = f"{t('value', lang)} ({unit()})" if unit() else t("value", lang)
        return pd.DataFrame(
            {
                "ID": df["daten_id"].astype(int),
                t("country", lang): df["land"],
                t("date", lang): df["datum"].astype(str),
                value_title: df["wert"],
                t("calculated", lang): ["✓" if b else "" for b in df["berechnet"]],
            }
        )

    @render.data_frame
    def values_grid():
        return render.DataGrid(table_frame(), selection_mode="row", width="100%", height="300px")

    @render.ui
    def download_button():
        req(not values().empty)
        return ui.download_button("download", t("download_csv", state.lang()), class_="btn-sm mt-2")

    @render.download(filename=lambda: f"daten_{date.today().isoformat()}.csv")
    def download():
        yield table_frame().to_csv(index=False, sep=";")

    @render.ui
    def details():
        lang = state.lang()
        try:
            selected = values_grid.data_view(selected=True)
        except Exception:
            selected = None
        if selected is None or len(selected) == 0:
            body = [ui.p(t("details_hint", lang), class_="text-muted mb-0")]
        else:
            daten_id = int(selected.iloc[0, 0])
            body = []
            for alist in attribute_lists("daten"):
                names = sorted(labels().label(alist.references, i) for i in linked_ids(state.db(), alist, daten_id))
                body.append(
                    ui.div(ui.strong(table_title(alist.name, lang)), ": ", ", ".join(names) or "—", class_="mb-1")
                )
        return ui.card(ui.card_header(t("details", lang)), *body)
