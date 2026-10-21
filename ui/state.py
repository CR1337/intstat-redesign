from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

from shiny import Inputs, reactive

from db import Database


@dataclass
class State:
    """Shared by all modules of one browser session."""

    db: reactive.Value[Optional[Database]]
    lang: Callable[[], str]
    # bumped after every write, so every view that reads data reloads
    version: reactive.Value[int]

    def changed(self) -> None:
        self.version.set(self.version.get() + 1)


def keep(input: Inputs, name: str, default: Any = None) -> Any:
    """Current value of an input, for re-rendering it (e.g. on a language switch) without losing it."""
    with reactive.isolate():
        try:
            value = input[name]()
        except Exception:
            return default
    return default if value is None else value
