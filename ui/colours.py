"""Corporate design colours for charts, grid highlights and Excel files.

The page itself is styled by www/style.css, which repeats these values as CSS variables; keep both in sync.
Blue and red are the highlight colours, gray is for secondary marks, and the site stays light.
"""
from typing import Dict, List, Tuple

RGB = Tuple[int, int, int]

_BLUE: RGB = (0, 98, 152)
_RED: RGB = (236, 78, 96)
_GRAY: RGB = (153, 153, 153)
_WHITE: RGB = (255, 255, 255)
_BLACK: RGB = (30, 30, 30)
# not part of the corporate design; only where a meaning needs it (the "complete" traffic light)
_GREEN: RGB = (0, 178, 136)


def _hex(rgb: RGB) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def _mix(colour: RGB, other: RGB, share: float) -> RGB:
    """`share` of `other` mixed into `colour`."""
    return tuple(round(c + (o - c) * share) for c, o in zip(colour, other))


def tint(colour: RGB, share: float) -> str:
    """Lighter: `share` white mixed in."""
    return _hex(_mix(colour, _WHITE, share))


def shade(colour: RGB, share: float) -> str:
    """Darker: `share` black mixed in."""
    return _hex(_mix(colour, (0, 0, 0), share))


BLUE: str = _hex(_BLUE)
RED: str = _hex(_RED)
GRAY: str = _hex(_GRAY)
WHITE: str = _hex(_WHITE)
BLACK: str = _hex(_BLACK)
GREEN: str = _hex(_GREEN)

BLUE_DARK: str = shade(_BLUE, 0.4)
BLUE_MEDIUM: str = tint(_BLUE, 0.5)
BLUE_LIGHT: str = tint(_BLUE, 0.8)
BLUE_PALE: str = tint(_BLUE, 0.9)
# red text on white needs a darker red to stay readable
RED_DARK: str = shade(_RED, 0.2)
RED_LIGHT: str = tint(_RED, 0.8)
GRAY_LIGHT: str = tint(_GRAY, 0.8)
GRAY_PALE: str = tint(_GRAY, 0.9)
# the corporate gray is too light for small text on white
TEXT_MUTED: str = shade(_GRAY, 1 / 3)

# line and point colours, in this order: the corporate colours, then lighter and darker blue and red;
# once they repeat, markers and dotted lines tell the series apart
SERIES: List[str] = [BLUE, RED, BLACK, GRAY, BLUE_MEDIUM, tint(_RED, 0.45), BLUE_DARK, shade(_RED, 0.45)]
MARKERS: List[str] = ["o", "s", "^", "D", "v", "P"]
# sequential scale for maps, light to dark
SCALE: List[str] = [BLUE_LIGHT, BLUE, BLUE_DARK]
MISSING: str = GRAY_LIGHT

TRAFFIC_LIGHTS: Dict[str, str] = {"green": GREEN, "yellow": GRAY, "red": RED}


def excel(colour: str) -> str:
    """openpyxl wants RRGGBB without '#'."""
    return colour.lstrip("#")


def cell_background(colour: str) -> Dict[str, str]:
    """A DataGrid style that fills cells."""
    return {"background-color": colour}
