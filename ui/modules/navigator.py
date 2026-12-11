"""Datennavigator: the ER diagram as a map of the data.

The overview shows every table with the rows matching the filters; filters spread along the lines to all
other tables. Clicking a row opens the record view: one record with everything linked to it, to walk on.
"""
import itertools
import json
from typing import Any, Dict, List, Optional, Set, Tuple

import pandas as pd
from shiny import module, reactive, render, req, ui
from shiny.module import resolve_id

import erd
import formatting
import queries
from display import format_value, visible_fields
from help import help_button
from i18n import field_title, t, table_title
from modules.history import history_server, history_ui
from schema import DEFINITIONS, LABEL_SEPARATOR, Labels, id_column
from state import State

LAYOUT: Dict[str, Tuple[int, int]] = erd.layout()
_only_boxes = itertools.count(1)
SAMPLES: int = 3          # rows named in each box of the overview
ITEMS: int = 6            # linked records named per group in the record view
ROW_LIMIT: int = 1000     # rows listed in the sidebar
TEXT_LENGTH: int = 30     # characters that fit into a line of a box
CENTRE_WIDTH: int = 300
GROUP_GAP: int = 90
GROUPS_PER_ROW: int = 3


def _short(text: str, length: int = TEXT_LENGTH) -> str:
    return text if len(text) <= length else text[: length - 1] + "…"


def _count(n: int, lang: str) -> str:
    return formatting.number(n, 0, lang)


def edge_sentence(edge: erd.Edge, lang: str) -> str:
    if edge.kind == "fk":
        how_many = t("nav_exactly_one" if edge.required else "nav_at_most_one", lang)
        return t("nav_edge_fk", lang, table_title(edge.a, lang), how_many, table_title(edge.b, lang), field_title(edge.name, lang))
    return t("nav_edge_mn", lang, table_title(edge.a, lang), table_title(edge.b, lang), table_title(edge.source, lang))


def relation_title(edge: erd.Edge, seen_from: str, lang: str) -> str:
    """Name of the records on the other end of `edge`, seen from a record of `seen_from`."""
    if edge.kind == "fk":
        if seen_from == edge.a:
            return field_title(edge.name, lang)
        parallel = [e for e in erd.EDGES if e.kind == "fk" and (e.a, e.b) == (edge.a, edge.b)]
        title = table_title(edge.a, lang)
        return f"{title} ({field_title(edge.name, lang)})" if len(parallel) > 1 else title
    if seen_from == edge.a:
        return table_title(edge.name, lang)
    title = table_title(edge.a, lang)
    return f"{title} ({table_title(edge.name, lang)})" if edge.name != edge.b else title


@module.ui
def navigator_ui():
    canvas = resolve_id("canvas")
    return ui.layout_sidebar(
        ui.sidebar(
            ui.output_ui("side"),
            ui.output_ui("years_box"),
            ui.output_ui("table_box"),
            ui.output_data_frame("rows"),
            ui.output_ui("history_box"),
            width=420,
        ),
        ui.div(id=canvas, class_="navigator-canvas"),
        ui.div(
            ui.output_text("legend", inline=True),
            ui.tags.button(
                ui.output_text("fit_label", inline=True),
                type="button",
                class_="btn btn-sm btn-outline-secondary",
                onclick=f"IntstatNavigator.fit('{canvas}')",
            ),
            class_="d-flex justify-content-between align-items-center gap-3 small text-muted mt-2",
        ),
        ui.output_ui("drawing"),
    )


@module.server
def navigator_server(input, output, session, state: State):
    filters: reactive.Value[Dict[str, Set[int]]] = reactive.value({})
    selected_table: reactive.Value[str] = reactive.value("daten")
    # the records walked through in the record view; the last one is shown, empty means the overview
    trail: reactive.Value[List[Tuple[str, int]]] = reactive.value([])
    # (table, input id) of the "Nur diese Einträge" input. Every rendering gets a new id: the browser keeps the
    # last value of an input, and an old empty value would otherwise wipe a filter set elsewhere ("Als Filter verwenden")
    only_input: reactive.Value[Tuple[str, str]] = reactive.value(("", ""))

    def set_only(table: str, ids: Set[int]) -> None:
        """Show `ids` in the input of `table`, if it is the one on screen."""
        with reactive.isolate():
            shown_table, name = only_input()
        if shown_table == table:
            ui.update_selectize(name, selected=[str(i) for i in ids])

    @reactive.calc
    def snapshot() -> erd.Snapshot:
        state.version()
        req(state.db())
        return erd.Snapshot.load(state.db())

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

    @reactive.calc
    def year_range() -> Tuple[int, int]:
        years = pd.to_datetime(snapshot().frames["daten"]["datum"]).dt.year
        return (int(years.min()), int(years.max())) if len(years) else (2000, 2000)

    def chosen_years() -> Optional[Tuple[int, int]]:
        """The years slider, if it narrows the values at all."""
        try:
            first, last = (int(y) for y in input.years())
        except Exception:
            return None
        return None if (first, last) == year_range() else (first, last)

    @reactive.calc
    def active_filters() -> Dict[str, Set[int]]:
        result = {table: set(ids) for table, ids in filters().items() if ids}
        years = chosen_years()
        if years is not None:
            daten = snapshot().frames["daten"]
            year = pd.to_datetime(daten["datum"]).dt.year
            in_range = {int(i) for i in daten.loc[year.between(*years), "daten_id"]}
            result["daten"] = result["daten"] & in_range if "daten" in result else in_range
        return result

    @reactive.calc
    def matching() -> Dict[str, Set[int]]:
        return erd.propagate(snapshot(), active_filters())

    def record() -> Optional[Tuple[str, int]]:
        return trail()[-1] if trail() else None

    # texts for rows

    def value_text(row: pd.Series, lang: str) -> str:
        indicator = indicators().loc[int(row["indikatoren_id"])] if int(row["indikatoren_id"]) in indicators().index else None
        if indicator is None:
            return formatting.number(row["wert"], 2, lang)
        return formatting.with_unit(row["wert"], int(indicator["dezimalstellen"]), indicator[f"einheit_{lang}"] or "", lang)

    def row_text(table: str, id_: int, lang: str, known: str = "") -> str:
        """Readable text of a row; for values without the part the reader already sees (`known`)."""
        if table != "daten":
            return labels().label(table, id_)
        row = snapshot().row("daten", id_)
        if row is None:
            return f"#{id_}"
        parts = [p for p in labels().row_label("daten", row).split(LABEL_SEPARATOR) if p != known]
        return f"{LABEL_SEPARATOR.join(parts)}: {value_text(row, lang)}"

    def newest_first(table: str, ids: List[int]) -> List[int]:
        if table != "daten":
            return ids
        df = snapshot().frames["daten"]
        df = df[df["daten_id"].isin(ids)].sort_values("datum", ascending=False)
        return [int(i) for i in df["daten_id"]]

    def samples(table: str, ids: Optional[Set[int]]) -> List[int]:
        if table == "daten":
            df = snapshot().frames["daten"]
            if ids is not None:
                df = df[df["daten_id"].isin(ids)]
            return [int(i) for i in df.sort_values("datum", ascending=False)["daten_id"].head(SAMPLES)]
        items = labels().of(table).items()
        if ids is not None:
            items = [item for item in items if item[0] in ids]
        return [i for i, _ in sorted(items, key=lambda item: item[1].lower())[:SAMPLES]]

    # the drawing

    def overview_drawing(lang: str) -> Dict[str, Any]:
        snap = snapshot()
        found = matching()
        active = active_filters()
        boxes = []
        for table in erd.TABLES:
            x, y = LAYOUT[table]
            ids = found.get(table)
            total = len(snap.ids(table))
            count = total if ids is None else len(ids)
            if ids is None:
                headline = t("nav_entries", lang, _count(total, lang))
            else:
                headline = t("nav_count", lang, _count(count, lang), _count(total, lang))
            lines: List[Dict[str, Any]] = [{"text": headline, "cls": "count"}]
            for id_ in samples(table, ids):
                lines.append({"text": _short(row_text(table, id_, lang)), "act": {"kind": "record", "table": table, "id": id_}})
            classes = []
            if table in active:
                classes.append("filtered")
            if count == 0:
                classes.append("empty")
            if table == selected_table():
                classes.append("selected")
            boxes.append({
                "id": table, "x": x, "y": y, "w": erd.BOX_WIDTH, "h": erd.box_height(1 + SAMPLES),
                "title": _short(table_title(table, lang), 24), "lines": lines, "cls": " ".join(classes),
                "act": {"kind": "table", "table": table}, "tip": DEFINITIONS[table]["description"],
            })

        # parallel relations (Quellen and Downloadquellen) share one line
        pairs: Dict[Tuple[str, str], List[erd.Edge]] = {}
        for edge in erd.EDGES:
            key = tuple(sorted((edge.a, edge.b)))
            pairs.setdefault(key, []).append(edge)
        edges = []
        for (a, b), group in pairs.items():
            counts = [erd.link_count(snap, e, found) for e in group]
            mn = [(e, c) for e, c in zip(group, counts) if e.kind == "mn"]
            classes = ["mn" if mn and len(mn) == len(group) else "fk"]
            if sum(counts) == 0:
                classes.append("empty")
            if selected_table() in (a, b):
                classes.append("active")
            edges.append({
                "from": group[0].a, "to": group[0].b, "cls": " ".join(classes),
                "label": " · ".join(f"{relation_title(e, e.a, lang)}: {_count(c, lang)}" for e, c in mn),
                "tip": "\n".join(f"{edge_sentence(e, lang)} {t('nav_links', lang, _count(c, lang))}" for e, c in zip(group, counts)),
            })
        return {"key": "overview", "boxes": boxes, "edges": edges}

    def record_drawing(table: str, id_: int, lang: str) -> Dict[str, Any]:
        snap = snapshot()
        lbl = labels()
        row = snap.row(table, id_)
        if row is None:
            centre_lines = [{"text": t("nav_not_found", lang), "cls": "none"}]
        else:
            centre_lines = []
            for f in visible_fields(table, lang):
                value = value_text(row, lang) if (table, f.column) == ("daten", "wert") else format_value(f, row[f.column], lbl)
                if value:
                    centre_lines.append({"text": _short(f"{f.title}: {value}", 42)})
        centre_h = erd.box_height(len(centre_lines))
        centre_label = lbl.label(table, id_)
        boxes = [{
            "id": "centre", "x": -CENTRE_WIDTH // 2, "y": 0, "w": CENTRE_WIDTH, "h": centre_h,
            "title": _short(lbl.label(table, id_) if row is not None else f"#{id_}", 34),
            "badge": table_title(table, lang), "lines": centre_lines, "cls": "centre",
        }]
        edges = []

        groups = erd.neighbourhood(snap, table, id_)
        parents = [g for g in groups if g.direction == "parent"]
        others = [g for g in groups if g.direction != "parent"]
        # what the record refers to above it, what refers to it or is linked with it below, a few per row
        above = [parents[i:i + GROUPS_PER_ROW] for i in range(0, len(parents), GROUPS_PER_ROW)]
        below = [others[i:i + GROUPS_PER_ROW] for i in range(0, len(others), GROUPS_PER_ROW)]

        def height(group: erd.Group) -> int:
            return erd.box_height(min(len(group.ids), ITEMS) + (len(group.ids) > ITEMS))

        placed: List[Tuple[erd.Group, int, int]] = []
        y = 0
        for row_groups in above:
            y -= max(height(g) for g in row_groups) + GROUP_GAP
            placed += [(g, i, y) for i, g in enumerate(row_groups)]
        y = centre_h + GROUP_GAP
        for row_groups in below:
            placed += [(g, i, y) for i, g in enumerate(row_groups)]
            y += max(height(g) for g in row_groups) + GROUP_GAP // 2

        for n, (group, i, y) in enumerate(placed):
            in_row = sum(1 for g, _, gy in placed if gy == y)
            x = round((i - (in_row - 1) / 2) * erd.COLUMN_GAP - erd.BOX_WIDTH / 2)
            more = {"kind": "more", "table": group.table, "from": table, "id": id_}
            lines = [
                {"text": _short(row_text(group.table, other, lang, known=centre_label)), "act": {"kind": "record", "table": group.table, "id": other}}
                for other in newest_first(group.table, group.ids)[:ITEMS]
            ]
            if len(group.ids) > ITEMS:
                lines.append({"text": t("nav_more", lang, _count(len(group.ids) - ITEMS, lang)), "act": more, "cls": "more"})
            if not lines:
                lines = [{"text": t("nav_none", lang), "cls": "none"}]
            box_id = f"group{n}"
            boxes.append({
                "id": box_id, "x": x, "y": y, "w": erd.BOX_WIDTH, "h": height(group),
                "title": _short(relation_title(group.edge, table, lang), 22), "badge": _count(len(group.ids), lang),
                "lines": lines, "cls": "" if group.ids else "empty", "act": more if group.ids else None,
                "tip": table_title(group.table, lang),
            })
            edges.append({
                "from": "centre", "to": box_id, "cls": ("mn" if group.edge.kind == "mn" else "fk") + ("" if group.ids else " empty"),
                "label": "", "tip": edge_sentence(group.edge, lang),
            })
        return {"key": f"record:{table}:{id_}", "boxes": boxes, "edges": edges}

    @render.ui
    def drawing():
        lang = state.lang()
        current = record()
        data = record_drawing(*current, lang) if current else overview_drawing(lang)
        data["input"] = session.ns("act")
        # "</" would end the script tag
        payload = json.dumps(data, default=str).replace("</", "<\\/")
        return ui.tags.script(ui.HTML(f"IntstatNavigator.draw('{session.ns('canvas')}', {payload});"))

    @render.text
    def legend():
        return t("nav_legend" if record() is None else "nav_legend_record", state.lang())

    @render.text
    def fit_label():
        return t("nav_fit", state.lang())

    # clicks in the drawing

    def open_record(table: str, id_: int, fresh: bool) -> None:
        with reactive.isolate():
            walked = [] if fresh else list(trail())
        if not walked or walked[-1] != (table, id_):
            walked.append((table, id_))
        trail.set(walked)

    def show_overview(new_filters: Optional[Dict[str, Set[int]]], table: str) -> None:
        if new_filters is not None:
            filters.set(new_filters)
            set_only(table, new_filters.get(table, set()))
        selected_table.set(table)
        trail.set([])

    @reactive.effect
    @reactive.event(input.act)
    def _act():
        act = input.act()
        kind = act.get("kind")
        if kind == "table":
            selected_table.set(act["table"])
        elif kind == "record":
            open_record(act["table"], int(act["id"]), fresh=record() is None)
        elif kind == "more":
            show_overview({act["from"]: {int(act["id"])}}, act["table"])

    @reactive.effect
    @reactive.event(input.crumb)
    def _crumb():
        trail.set(trail()[: int(input.crumb()) + 1])

    @reactive.effect
    @reactive.event(input.back)
    def _back():
        trail.set([])

    # sidebar: filters

    @render.ui
    def side():
        lang = state.lang()
        if record() is not None:
            return record_side(lang)
        chips = []
        for table, ids in filters().items():
            if not ids:
                continue
            names = sorted(row_text(table, i, lang) for i in ids)
            text = ", ".join(names[:3]) + (f" … (+{len(names) - 3})" if len(names) > 3 else "")
            chips.append(ui.span(
                ui.tags.b(f"{table_title(table, lang)}: "), text,
                ui.tags.button(
                    "✕", type="button", title=t("nav_remove_filter", lang),
                    onclick=f"Shiny.setInputValue('{session.ns('remove')}', '{table}', {{priority: 'event'}})",
                ),
                class_="nav-chip",
            ))
        return ui.TagList(
            ui.p(t("nav_hint", lang), help_button("navigator", lang), class_="small text-muted"),
            ui.h6(t("nav_filters", lang)),
            ui.div(*chips) if chips else ui.p(t("nav_no_filters", lang), class_="small text-muted"),
            ui.input_action_button("clear", t("nav_clear_filters", lang), class_="btn-sm btn-outline-secondary mb-3") if chips else None,
        )

    @render.ui
    def years_box():
        lang = state.lang()
        if record() is not None:
            return None
        first, last = year_range()
        with reactive.isolate():
            try:
                value = tuple(int(y) for y in input.years())
            except Exception:
                value = (first, last)
        return ui.input_slider("years", t("nav_years", lang), min=first, max=last, value=value, step=1, sep="", width="100%")

    @reactive.effect
    @reactive.event(input.remove)
    def _remove():
        table = input.remove()
        current = dict(filters())
        current.pop(table, None)
        filters.set(current)
        set_only(table, set())

    @reactive.effect
    @reactive.event(input.clear)
    def _clear():
        for table in filters():
            set_only(table, set())
        filters.set({})
        ui.update_slider("years", value=year_range())

    # sidebar: the selected table

    @reactive.calc
    def choosable() -> Optional[Set[int]]:
        """Rows of the selected table that fit the other filters, to choose from."""
        table = selected_table()
        others = {k: v for k, v in active_filters().items() if k != table}
        return erd.propagate(snapshot(), others).get(table)

    @render.ui
    def table_box():
        lang = state.lang()
        if record() is not None:
            return None
        table = selected_table()
        ids = matching().get(table)
        count = len(snapshot().ids(table)) if ids is None else len(ids)
        parts = [
            ui.h5(table_title(table, lang), class_="mt-2 mb-1"),
            ui.p(t("nav_rows", lang, _count(count, lang)), class_="small text-muted mb-2"),
        ]
        if table == "daten":
            parts.append(ui.p(t("nav_daten_hint", lang), class_="small text-muted"))
        else:
            allowed = choosable()
            with reactive.isolate():
                chosen = filters().get(table, set())
            choices = {
                str(i): label for i, label in sorted(labels().of(table).items(), key=lambda item: item[1].lower())
                if allowed is None or i in allowed or i in chosen
            }
            name = f"only_{table}_{next(_only_boxes)}"
            only_input.set((table, name))
            parts.append(ui.input_selectize(
                name, t("nav_only", lang), choices, selected=[str(i) for i in chosen],
                multiple=True, width="100%", options={"placeholder": t("nav_only_placeholder", lang), "plugins": ["remove_button"]},
            ))
            parts.append(ui.p(t("nav_row_hint", lang), class_="small text-muted"))
        parts.append(ui.div(
            ui.input_action_button("to_explorer", t("nav_to_explorer", lang), class_="btn-sm btn-outline-primary"),
            ui.input_action_button("to_export", t("nav_to_export", lang), class_="btn-sm btn-outline-primary"),
            class_="d-flex gap-2 mb-2",
        ))
        if count > ROW_LIMIT:
            parts.append(ui.p(t("nav_rows_capped", lang, _count(ROW_LIMIT, lang)), class_="small text-muted mb-1"))
        return ui.TagList(*parts)

    @reactive.effect
    def _only():
        table, name = only_input()
        if not name or table != selected_table():
            return
        # raises a silent exception until the browser has reported the new input, and reruns once it has
        ids = {int(i) for i in input[name]() or []}
        with reactive.isolate():
            current = dict(filters())
        if ids == current.get(table, set()):
            return
        if ids:
            current[table] = ids
        else:
            current.pop(table, None)
        filters.set(current)

    @reactive.calc
    def row_frame() -> pd.DataFrame:
        lang = state.lang()
        table = selected_table()
        ids = matching().get(table)
        df = snapshot().frames[table]
        if ids is not None:
            df = df[df[id_column(table)].isin(ids)]
        lbl = labels()
        if table == "daten":
            df = df.sort_values(["indikatoren_id", "laender_id", "datum"]).head(ROW_LIMIT)
            return pd.DataFrame({
                t("col_id", lang): [int(i) for i in df["daten_id"]],
                field_title("indikatoren", lang): [lbl.label("indikatoren", i) for i in df["indikatoren_id"]],
                field_title("laender", lang): [lbl.label("laender", i) for i in df["laender_id"]],
                **(
                    {field_title("ugl_werte", lang): [lbl.label("ugl_werte", i) if pd.notna(i) else "" for i in df["ugl_werte_id"]]}
                    if df["ugl_werte_id"].notna().any() else {}
                ),
                t("year", lang): [formatting.year(d) for d in df["datum"]],
                field_title("wert", lang): [value_text(r, lang) for _, r in df.iterrows()],
            })
        frame = pd.DataFrame({
            t("col_id", lang): [int(i) for i in df[id_column(table)]],
            t("nav_label", lang): [lbl.label(table, i) for i in df[id_column(table)]],
        })
        return frame.sort_values(t("nav_label", lang), key=lambda s: s.str.lower()).head(ROW_LIMIT)

    @render.data_frame
    def rows():
        if record() is not None:
            return None
        return render.DataGrid(row_frame(), selection_mode="row", width="100%", height="40vh", summary=t("grid_summary", state.lang()))

    @reactive.effect
    @reactive.event(input.rows_cell_selection)
    def _row_chosen():
        """Only a click opens a record: the grid keeps its last selection, which must not reopen it on return."""
        with reactive.isolate():
            if record() is not None:
                return
            try:
                chosen = rows.data_view(selected=True)
            except Exception:
                return
            if chosen is not None and len(chosen):
                open_record(selected_table(), int(chosen.iloc[0, 0]), fresh=True)

    # links to other pages

    def selection_for_pages() -> Optional[Dict[str, Any]]:
        lang = state.lang()
        found = matching()
        indicator_ids = found.get("indikatoren")
        if not indicator_ids:
            ui.notification_show(t("nav_need_indicator", lang), type="warning")
            return None
        lbl = labels()
        years = chosen_years()
        return {
            "indicators": sorted(indicator_ids, key=lambda i: lbl.label("indikatoren", i).lower()),
            "countries": sorted(found["laender"]) if "laender" in found else [],
            "years": years or year_range(),
        }

    @reactive.effect
    @reactive.event(input.to_explorer)
    def _to_explorer():
        selection = selection_for_pages()
        if selection is None:
            return
        first, last = selection["years"]
        state.navigate("explorer", config={
            "indicator": str(selection["indicators"][0]),
            "countries": [str(c) for c in selection["countries"]],
            "period": [f"{first}-01-01", f"{last}-12-31"],
            "tab": "time",
        })

    @reactive.effect
    @reactive.event(input.to_export)
    def _to_export():
        selection = selection_for_pages()
        if selection is None:
            return
        first, last = selection["years"]
        state.navigate("export", indicators=selection["indicators"], countries=selection["countries"], first_year=first, last_year=last)

    # record view

    def record_side(lang: str) -> ui.TagList:
        table, id_ = record()
        crumbs = []
        for i, (crumb_table, crumb_id) in enumerate(trail()):
            text = _short(labels().label(crumb_table, crumb_id), 28)
            if i == len(trail()) - 1:
                crumbs.append(ui.tags.b(text))
            else:
                crumbs.append(ui.tags.a(
                    text, href="#",
                    onclick=f"Shiny.setInputValue('{session.ns('crumb')}', {i}, {{priority: 'event'}}); return false;",
                ))
                crumbs.append(" › ")
        buttons = [ui.input_action_button("use_filter", t("nav_use_filter", lang), class_="btn-sm btn-primary")]
        if table == "laender":
            buttons.append(ui.input_action_button("to_profile", t("nav_open_profile", lang), class_="btn-sm btn-outline-primary"))
        if table == "indikatoren":
            buttons.append(ui.input_action_button("to_indicator", t("nav_open_indicator", lang), class_="btn-sm btn-outline-primary"))
        if table == "daten":
            buttons.append(ui.input_action_button("value_to_explorer", t("nav_to_explorer", lang), class_="btn-sm btn-outline-primary"))
        buttons.append(ui.input_action_button("open_table", t("nav_open_table", lang), class_="btn-sm btn-outline-secondary"))
        return ui.TagList(
            ui.input_action_button("back", t("nav_back", lang), class_="btn-sm btn-outline-secondary mb-3"),
            ui.div(*crumbs, class_="nav-crumbs small mb-2") if len(trail()) > 1 else None,
            ui.h5(row_text(table, id_, lang), class_="mb-1"),
            ui.p(table_title(table, lang), class_="small text-muted"),
            ui.div(*buttons, class_="d-flex flex-wrap gap-2 mb-3"),
            ui.p(t("nav_record_hint", lang), class_="small text-muted"),
        )

    @reactive.effect
    @reactive.event(input.use_filter)
    def _use_filter():
        table, id_ = record()
        show_overview({table: {id_}}, table)

    @reactive.effect
    @reactive.event(input.open_table)
    def _open_table():
        table, id_ = record()
        state.navigate("tables", table=table, row=id_)

    @reactive.effect
    @reactive.event(input.to_profile)
    def _to_profile():
        state.navigate("profile", country=record()[1])

    @reactive.effect
    @reactive.event(input.to_indicator)
    def _to_indicator():
        state.navigate("indicator", indicator=record()[1])

    @reactive.effect
    @reactive.event(input.value_to_explorer)
    def _value_to_explorer():
        row = snapshot().row("daten", record()[1])
        if row is not None:
            state.navigate("explorer", config={
                "indicator": str(int(row["indikatoren_id"])), "countries": [str(int(row["laender_id"]))], "tab": "time",
            })

    def history_table() -> str:
        return record()[0] if record() else "daten"

    def history_id() -> Optional[int]:
        return record()[1] if record() else None

    history_server("history", state, history_table, history_id, labels, lambda id_: None)

    @render.ui
    def history_box():
        return history_ui("history") if record() is not None else None
