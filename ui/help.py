"""The "?" buttons: a small round button next to a label or heading that opens an explanation in a popover.

The texts live in i18n.HELP. Their markup is deliberately small: a blank line starts a paragraph, lines starting
with "- " form a list, **…** is bold and *…* italic (used for page names).
"""
import re
from typing import List

from htmltools import Tag, TagChild
from shiny import ui

from i18n import help_text, t

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITALIC = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")


def _inline(text: str) -> List[TagChild]:
    """**bold** and *italic* in one line of text."""
    parts: List[TagChild] = []
    position = 0
    for match in _BOLD.finditer(text):
        parts += _italic(text[position:match.start()])
        parts.append(ui.tags.strong(*_italic(match.group(1))))
        position = match.end()
    return parts + _italic(text[position:])


def _italic(text: str) -> List[TagChild]:
    parts: List[TagChild] = []
    position = 0
    for match in _ITALIC.finditer(text):
        parts += [text[position:match.start()], ui.tags.em(match.group(1))]
        position = match.end()
    return [p for p in parts + [text[position:]] if p]


def render_body(body: str) -> List[Tag]:
    """Paragraphs and lists of a help text as tags."""
    blocks: List[Tag] = []
    for block in body.strip().split("\n\n"):
        lines = [line.strip() for line in block.strip().splitlines() if line.strip()]
        items = [line[2:] for line in lines if line.startswith("- ")]
        text = " ".join(line for line in lines if not line.startswith("- "))
        if text:
            blocks.append(ui.p(*_inline(text)))
        if items:
            blocks.append(ui.tags.ul(*[ui.tags.li(*_inline(item)) for item in items]))
    return blocks


def help_button(key: str, lang: str) -> Tag:
    """A "?" that opens the explanation `key` from i18n.HELP; click again, ✕, Escape or a click elsewhere closes it.

    The explanation travels in data attributes and www/app.js shows it in a Bootstrap popover. Kept out of the
    page's text that way, it doesn't become part of the label or heading the button sits in, and the "?" itself
    comes from CSS for the same reason; the button is named by its aria-label.
    """
    title, body = help_text(key, lang)
    return ui.tags.button(
        type="button", class_="help-btn", title=t("help_open", lang, title),
        **{
            "aria-label": t("help_open", lang, title),
            "data-help": key,
            "data-help-title": title,
            "data-help-content": "".join(str(tag) for tag in render_body(body)),
            "data-help-close": t("help_close", lang),
        },
    )


def labelled(label: str, key: str, lang: str) -> Tag:
    """A label text followed by its "?" button, for the label of an input or a heading."""
    return ui.span(label, help_button(key, lang), class_="label-with-help")
