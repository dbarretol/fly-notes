"""Colour presets (``settings.theme``) and font fallbacks."""

from __future__ import annotations

from .defaults import DEFAULT_CONFIG

# The "dark" preset: neutral graphite, with the note's yellow as the accent.
DARK_COLORS: dict[str, str] = {
    # Surfaces
    "header_bg": "#25272D",
    "content_bg": "#1D1F24",
    "item_bg": "#1D1F24",
    "item_bg_completed": "#1D1F24",
    "footer_bg": "#1D1F24",
    "separator_color": "#2C2F36",
    "window_border": "#3A3D45",
    # Text
    "text_primary": "#ECE6D2",
    "text_secondary": "#A9A290",
    "text_completed": "#918B7A",
    "text_on_header": "#ECE6D2",
    "text_placeholder": "#7E786A",
    "section_header": "#A9A290",
    "header_icon": "#BDB6A2",
    # Interactive
    "border_color": "#30333A",
    "border_focus": "#F2D46B",
    "item_border": "#1D1F24",
    "entry_bg": "#24262C",
    "entry_border": "#30333A",
    "btn_danger_bg": "#C82333",
    "text_on_danger": "#FFFFFF",
    "btn_danger_hover": "#A71D2A",
    "btn_close_hover_bg": "#C82333",
    "btn_header_hover_bg": "#33363E",
    "link_color": "#F2D46B",
    "link_hover": "#F7E29A",
    # Feedback
    "drag_highlight": "#262931",
    "drag_border": "#F2D46B",
    "checkbox_check": "#F2D46B",
    "checkbox_mark": "#1D1F24",
    "checkbox_bg": "#24262C",
    "checkbox_border": "#7E786A",
    "checkbox_hover_bg": "#333024",
    "scrollbar_thumb": "#3A3D45",
    "scrollbar_track": "#1D1F24",
    # State
    "shadow_color": "#00000000",
    "empty_state_fg": "#8E8878",
}

# Font family -> (family, extra styles) to use when it is not installed.
FONT_FALLBACKS: dict[str, tuple[str, tuple[str, ...]]] = {
    "Sitka Text": ("Georgia", ()),
    "Segoe UI Variable Text": ("Segoe UI", ()),
    "Segoe UI Variable Text Semibold": ("Segoe UI", ("bold",)),
}

THEMES: dict[str, dict[str, str]] = {
    "light": dict(DEFAULT_CONFIG["colors"]),
    "dark": DARK_COLORS,
}
