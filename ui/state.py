from __future__ import annotations

import base64
import itertools
import json
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional

from shiny import Inputs, reactive

from db import Database
from quality import Thresholds

_requests = itertools.count(1)


@dataclass
class State:
    """Shared by all modules of one browser session."""

    db: reactive.Value[Optional[Database]]
    lang: Callable[[], str]
    # bumped after every write, so every view that reads data reloads
    version: reactive.Value[int]
    # a request to open a page, e.g. {"page": "profile", "country": 5}; see `navigate`
    goto: reactive.Value[Optional[Dict[str, Any]]] = field(default_factory=lambda: reactive.value(None))
    # the explorer selection, kept up to date by the explorer (for saved views and settings)
    explorer_config: reactive.Value[Optional[Dict[str, Any]]] = field(default_factory=lambda: reactive.value(None))
    # saved explorer views of the logged-in user, name -> configuration; kept in the browser with the settings
    saved_views: reactive.Value[Dict[str, Dict[str, Any]]] = field(default_factory=lambda: reactive.value({}))
    # from which deviation a value needs checking (check list, start page, entry, import); kept with the settings
    thresholds: reactive.Value[Thresholds] = field(default_factory=lambda: reactive.value(Thresholds()))

    def changed(self) -> None:
        self.version.set(self.version.get() + 1)

    def navigate(self, page: str, **params: Any) -> None:
        # the counter makes every request a new value, even when it repeats the last one
        self.goto.set({"page": page, "request": next(_requests), **params})

    def request_for(self, page: str) -> Optional[Dict[str, Any]]:
        """The current navigation request if it is meant for `page` (reactive)."""
        request = self.goto()
        return request if request and request["page"] == page else None


def keep(input: Inputs, name: str, default: Any = None) -> Any:
    """Current value of an input, for re-rendering it (e.g. on a language switch) without losing it."""
    with reactive.isolate():
        try:
            value = input[name]()
        except Exception:
            return default
    if isinstance(value, tuple):
        # a multiple selectize reports a tuple, but takes several selected values only as a list
        value = list(value)
    return default if value is None else value


def encode_view(config: Dict[str, Any]) -> str:
    """An explorer configuration as a URL parameter, so a link carries the whole view."""
    text = json.dumps(config, default=str, separators=(",", ":"))
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


def decode_view(text: str) -> Optional[Dict[str, Any]]:
    try:
        config = json.loads(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)))
    except ValueError:
        return None
    return config if isinstance(config, dict) else None
