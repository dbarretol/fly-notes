"""
Validated, typed configuration: built-in defaults merged with ``config.json``.

``load_config()`` returns an immutable ``AppConfig`` with one dataclass per
section (``cfg.colors.header_bg``, ``cfg.spacing.md``, ...). Nothing is read
at import time: ``main()`` builds the config and passes it to the UI.

- ``defaults``: every key and its built-in value;
- ``themes``: the colour presets and font fallbacks;
- ``validation``: the checks per section and the contrast warnings;
- ``model``: the dataclasses;
- ``loader``: ``default_config()`` and ``load_config()``.
"""

from .defaults import DEFAULT_CONFIG
from .loader import default_config, load_config
from .model import (
    AppConfig,
    Colors,
    Font,
    Fonts,
    Settings,
    Shortcuts,
    Spacing,
    Strings,
    Transparency,
)
from .themes import DARK_COLORS, FONT_FALLBACKS, THEMES

__all__ = [
    "DARK_COLORS",
    "DEFAULT_CONFIG",
    "FONT_FALLBACKS",
    "THEMES",
    "AppConfig",
    "Colors",
    "Font",
    "Fonts",
    "Settings",
    "Shortcuts",
    "Spacing",
    "Strings",
    "Transparency",
    "default_config",
    "load_config",
]
