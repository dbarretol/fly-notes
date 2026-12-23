"""The built-in defaults: every section and key of ``config.json`` with its value."""

from __future__ import annotations

from typing import Any

from ..paths import APP_PATHS

DEFAULT_CONFIG: dict[str, Any] = {
    # Sticky-note look: one pale-yellow surface, flat task rows (no card border or
    # shadow), an amber accent for focus and links, and a green check mark.
    "colors": {
        # Surfaces
        "header_bg": "#FCEE9E",
        "content_bg": "#FFF8C5",
        "item_bg": "#FFF8C5",
        "item_bg_completed": "#FFF8C5",
        "footer_bg": "#FFF8C5",
        "separator_color": "#F0E39C",
        "window_border": "#E6D36E",
        # Text
        "text_primary": "#3B3200",
        "text_secondary": "#5E5214",
        "text_completed": "#6E6224",
        "text_on_header": "#3B3200",
        "text_placeholder": "#8A7D3A",
        "section_header": "#6B5E1C",
        "header_icon": "#5E5214",
        # Interactive
        "border_color": "#EEDF94",
        "border_focus": "#A16207",
        # Same as item_bg: rows without a card border. Set a colour to draw one.
        "item_border": "#FFF8C5",
        "entry_bg": "#FFFCE6",
        "entry_border": "#EEDF94",
        "btn_danger_bg": "#D92D20",
        # The ✕ of the delete and close buttons on their red hover and pressed backgrounds.
        "text_on_danger": "#FFFFFF",
        "btn_danger_hover": "#B42318",
        "btn_close_hover_bg": "#D92D20",
        "btn_header_hover_bg": "#F5E27E",
        "link_color": "#8A5206",
        "link_hover": "#6B3F04",
        # Feedback
        "drag_highlight": "#FFF1A6",
        "drag_border": "#A16207",
        "checkbox_check": "#3E8E4F",
        # The check mark drawn on checkbox_check.
        "checkbox_mark": "#FFFFFF",
        "checkbox_bg": "#FFFCE6",
        "checkbox_border": "#B3A055",
        "checkbox_hover_bg": "#E4F2D2",
        "scrollbar_thumb": "#E5D27C",
        "scrollbar_track": "#FFF8C5",
        # State
        "shadow_color": "#00000000",
        "empty_state_fg": "#857832",
    },
    "transparency": {
        "active": 1.0,
        "inactive": 0.75,
    },
    "spacing": {
        "xs": 2,
        "sm": 4,
        "md": 8,
        "lg": 12,
        "xl": 16,
        "xxl": 24,
    },
    "settings": {
        "tasks_file": str(APP_PATHS.tasks_file),
        "default_width": 320,
        "default_height": 440,
        "drag_threshold": 18,
        "min_width": 240,
        "min_height": 180,
        "max_task_length": 300,
        "item_padding_y": 5,
        "item_padding_x": 10,
        "header_height": 38,
        "footer_height": 32,
        "border_radius": 3,
        "confirm_delete": False,
        "undo_timeout_ms": 5000,
        # Starting value only: the header pin (or Ctrl+T) choice is remembered in state.json.
        "always_on_top": True,
        # Wait this long after the window loses focus before fading it.
        "inactive_fade_delay_ms": 800,
        "max_visible_tasks": 100,
        "checkbox_size": 18,
        "checkbox_round": True,
        "group_completed": True,
        "separator_height": 1,
        "scrollbar_width": 8,
        # Colour preset: "light" (the colours above) or "dark" (DARK_COLORS). Colours set
        # in config.json are applied on top of the preset.
        "theme": "light",
    },
    # Segoe UI Variable ships with Windows 11; FONT_FALLBACKS maps it to Segoe UI elsewhere.
    "fonts": {
        "header": ["Segoe UI Variable Text Semibold", 10],
        "body": ["Segoe UI Variable Text", 11],
        "body_strike": ["Segoe UI Variable Text", 11, "overstrike"],
        "footer": ["Segoe UI Variable Text", 9],
        "empty_hint": ["Segoe UI Variable Text", 10, "italic"],
        "badge": ["Segoe UI Variable Text", 9],
        "section": ["Segoe UI Variable Text Semibold", 9],
    },
    "shortcuts": {
        "new_task": "<Control-n>",
        "delete_completed": "<Control-d>",
        # Not <Escape>: Escape means "cancel" (it clears the entry), never "quit".
        "close": "<Control-w>",
        "undo": "<Control-z>",
        # Edits the task under the mouse pointer (or the one with keyboard focus).
        "edit_task": "<F2>",
        "toggle_always_on_top": "<Control-t>",
    },
    "strings": {
        "app_title": "Fly Notes",
        "entry_placeholder": "Add a new task…",
        # The counts are in the footer badge only (#141); "{count}" still works here.
        "clear_completed": "Clear completed",
        "clear_completed_zero": "Clear completed",
        "empty_state": "No tasks yet — type above to start!",
        "confirm_delete_title": "Delete Task",
        "confirm_delete_msg": "Remove this task permanently?",
        "undo_deleted": "Task deleted",
        "undo_cleared": "{count} completed task(s) cleared",
        "undo_action": "Undo",
        "section_pending": "To do",
        "section_completed": "Done",
        "more_hidden": "Show {count} more",
        "more_hidden_paged": "Show {count} more (of {hidden})",
        "badge_format": "{done} of {total} done",
        "btn_close": "✕",
        "btn_minimize": "—",
        # Header pin: filled while the window stays on top, outlined when it doesn't.
        "btn_pin_on": "▲",
        "btn_pin_off": "△",
        # Row delete button. These five button texts are drawn as icons where an
        # icon font is installed, unless config.json changes them (ui/icons.py).
        "btn_delete": "✕",
    },
}
