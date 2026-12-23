"""The built-in defaults: every section and key of ``config.json`` with its value."""

from __future__ import annotations

from typing import Any

from ..paths import APP_PATHS

DEFAULT_CONFIG: dict[str, Any] = {
    # Paper and ink: warm paper with a tape-like header band, flat task rows (no card
    # border or shadow), and one ink-blue accent for checks, focus, links and the caret.
    "colors": {
        # Surfaces
        "header_bg": "#F4DA7A",
        "content_bg": "#FCF3D2",
        "item_bg": "#FCF3D2",
        "item_bg_completed": "#FCF3D2",
        "footer_bg": "#FCF3D2",
        "separator_color": "#EFE2B0",
        "window_border": "#DCC46A",
        # Text
        "text_primary": "#2A2618",
        "text_secondary": "#6A6040",
        "text_completed": "#766D4E",
        "text_on_header": "#2A2618",
        "text_placeholder": "#8C8058",
        "section_header": "#6A6040",
        "header_icon": "#4A4228",
        # Interactive
        "border_color": "#EADBA2",
        "border_focus": "#2B4C9B",
        # Same as item_bg: rows without a card border. Set a colour to draw one.
        "item_border": "#FCF3D2",
        "entry_bg": "#FFFAE8",
        "entry_border": "#EADBA2",
        "btn_danger_bg": "#D92D20",
        # The ✕ of the delete and close buttons on their red hover and pressed backgrounds.
        "text_on_danger": "#FFFFFF",
        "btn_danger_hover": "#B42318",
        "btn_close_hover_bg": "#D92D20",
        "btn_header_hover_bg": "#EACB5C",
        "link_color": "#2B4C9B",
        "link_hover": "#1D3675",
        # Feedback
        "drag_highlight": "#F7EAB8",
        "drag_border": "#2B4C9B",
        "checkbox_check": "#2B4C9B",
        # The check mark drawn on checkbox_check.
        "checkbox_mark": "#FFFFFF",
        "checkbox_bg": "#FFFAE8",
        "checkbox_border": "#8F8358",
        "checkbox_hover_bg": "#E3E8F4",
        "scrollbar_thumb": "#E2CF86",
        "scrollbar_track": "#FCF3D2",
        # State
        "shadow_color": "#00000000",
        "empty_state_fg": "#7D7250",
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
    # Sitka Text (task text) and Segoe UI Variable (the interface) ship with Windows;
    # FONT_FALLBACKS maps them to Georgia and Segoe UI where they are missing.
    "fonts": {
        "header": ["Segoe UI Variable Text Semibold", 10],
        "body": ["Sitka Text", 11],
        "body_strike": ["Sitka Text", 11, "overstrike"],
        "footer": ["Segoe UI Variable Text", 9],
        "empty_hint": ["Sitka Text", 10, "italic"],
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
        "empty_state": "Nothing here yet. Type a task above and press Enter.",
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
