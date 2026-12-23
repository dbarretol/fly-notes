"""Icon glyphs for the header buttons and the delete button (#140)."""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont

from ..config import AppConfig
from ..config.defaults import DEFAULT_CONFIG
from ..config.model import Font

# Windows 11 ships the first, Windows 10 the second; both have these glyphs
# at the same code points.
ICON_FAMILIES = ("Segoe Fluent Icons", "Segoe MDL2 Assets")

# The icon drawn for each button string, while that string keeps its default.
ICON_GLYPHS = {
    "btn_pin_on": "\ue841",  # PinnedFill: the window stays on top
    "btn_pin_off": "\ue718",  # Pin, outlined: it doesn't
    "btn_minimize": "\ue921",  # ChromeMinimize
    "btn_close": "\ue8bb",  # ChromeClose
    "btn_delete": "\ue74d",  # Delete: a trash can, unlike the app's close button
}

# The installed font families, read once: they don't change while the app runs.
_families: frozenset[str] | None = None


def icon_family(widget: tk.Misc) -> str | None:
    """The first icon font of ``ICON_FAMILIES`` that is installed, or None."""
    global _families  # a cache of a system-wide list that does not change
    if _families is None:
        _families = frozenset(tkfont.families(widget))
    return next((family for family in ICON_FAMILIES if family in _families), None)


def button_face(cfg: AppConfig, widget: tk.Misc, key: str, font: Font) -> tuple[str, Font]:
    """Text and font of the button whose label is ``strings.<key>``.

    While the string keeps its default, the button shows its icon in the
    icon font, at the size of *font*. A text set in ``config.json``, or a
    system without an icon font, gets the text as written, in *font*.
    """
    text = cfg.string(key)
    family = icon_family(widget)
    if family is None or text != DEFAULT_CONFIG["strings"][key]:
        return text, font
    return ICON_GLYPHS[key], (family, font[1])
