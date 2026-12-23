"""Colour presets (``settings.theme``) and font fallbacks."""

from __future__ import annotations

from .defaults import DEFAULT_CONFIG

# The "dark" preset: the same flat layout on a warm charcoal surface.
DARK_COLORS: dict[str, str] = {
    # Surfaces
    "header_bg": "#2A2720",
    "content_bg": "#22201A",
    "item_bg": "#22201A",
    "item_bg_completed": "#22201A",
    "footer_bg": "#22201A",
    "separator_color": "#36322A",
    "window_border": "#4A4535",
    # Text
    "text_primary": "#F2EBD3",
    "text_secondary": "#C2B89A",
    "text_completed": "#A39A80",
    "text_on_header": "#F2EBD3",
    "text_placeholder": "#8F876F",
    "section_header": "#B5AB8C",
    "header_icon": "#C2B89A",
    # Interactive
    "border_color": "#3D392D",
    "border_focus": "#E0B341",
    "item_border": "#22201A",
    "entry_bg": "#2B2820",
    "entry_border": "#3D392D",
    "btn_danger_bg": "#C82333",
    "text_on_danger": "#FFFFFF",
    "btn_danger_hover": "#A71D2A",
    "btn_close_hover_bg": "#C82333",
    "btn_header_hover_bg": "#3A362B",
    "link_color": "#E6BE55",
    "link_hover": "#F2D27A",
    # Feedback
    "drag_highlight": "#2F2B22",
    "drag_border": "#E0B341",
    "checkbox_check": "#4FA562",
    "checkbox_mark": "#FFFFFF",
    "checkbox_bg": "#2B2820",
    "checkbox_border": "#8A8168",
    "checkbox_hover_bg": "#2C3A29",
    "scrollbar_thumb": "#4A4535",
    "scrollbar_track": "#22201A",
    # State
    "shadow_color": "#00000000",
    "empty_state_fg": "#958C72",
}

# Font family -> (family, extra styles) to use when it is not installed.
FONT_FALLBACKS: dict[str, tuple[str, tuple[str, ...]]] = {
    "Segoe UI Variable Text": ("Segoe UI", ()),
    "Segoe UI Variable Text Semibold": ("Segoe UI", ("bold",)),
}

THEMES: dict[str, dict[str, str]] = {
    "light": dict(DEFAULT_CONFIG["colors"]),
    "dark": DARK_COLORS,
}
