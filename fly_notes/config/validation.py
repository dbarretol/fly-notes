"""Checks for each section of the config, and the WCAG contrast warnings."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from ..colors import contrast_ratio, is_hex_color
from .themes import THEMES

logger = logging.getLogger(__name__)


_CONTRAST_PAIRS: list[tuple[str, str, float]] = [
    ("text_primary", "item_bg", 4.5),
    ("text_completed", "item_bg_completed", 4.5),
    ("text_on_header", "header_bg", 4.5),
    ("text_secondary", "content_bg", 4.5),
    ("section_header", "content_bg", 4.5),
    ("text_placeholder", "item_bg", 3.0),
    ("header_icon", "header_bg", 4.5),
    ("text_primary", "entry_bg", 4.5),
    ("text_placeholder", "entry_bg", 3.0),
    ("link_color", "footer_bg", 4.5),
    ("link_color", "content_bg", 4.5),  # "Show N more" link in the task list
    ("empty_state_fg", "content_bg", 3.0),
    ("text_on_danger", "btn_danger_bg", 4.5),  # delete button while hovered
    ("text_on_danger", "btn_danger_hover", 4.5),  # delete button while pressed
    ("text_on_danger", "btn_close_hover_bg", 4.5),  # close button while hovered
    ("checkbox_mark", "checkbox_check", 3.0),  # a graphic, so the non-text minimum
]


def _validate_colors(colors: dict[str, str]) -> None:
    for key, val in colors.items():
        digits = val.lstrip("#") if isinstance(val, str) else ""
        # Tk accepts #RGB and #RRGGBB only. The alpha in #RRGGBBAA is blended in
        # Python for shadow_color, but no other colour key can use that form.
        if not is_hex_color(val) or (len(digits) == 8 and key != "shadow_color"):
            raise ValueError(f"colors.{key}: '{val}' is not a valid hex colour")


def _validate_contrast(colors: dict[str, str]) -> None:
    for fg_key, bg_key, min_ratio in _CONTRAST_PAIRS:
        fg, bg = colors.get(fg_key), colors.get(bg_key)
        if not fg or not bg:
            continue
        # Skip colours with alpha — luminance calc is unreliable
        if len(fg.lstrip("#")) == 8 or len(bg.lstrip("#")) == 8:
            continue
        try:
            ratio = contrast_ratio(fg, bg)
        except ValueError:
            # _validate_colors rejects bad colours first, so this is a bug in the check.
            logger.warning("Could not check the contrast of %s on %s", fg_key, bg_key)
            continue
        if ratio < min_ratio:
            logger.warning(
                "WCAG contrast fail: %s (%s) on %s (%s) = %.2f:1 (need %.1f:1)",
                fg_key,
                fg,
                bg_key,
                bg,
                ratio,
                min_ratio,
            )


def _is_int(value: Any) -> bool:
    """A real int: ``bool`` is an ``int`` subclass, but ``true`` is not a size."""
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_transparency(trans: dict[str, Any]) -> None:
    for key in ("active", "inactive"):
        if key not in trans:
            continue
        val = trans[key]
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not 0.0 < val <= 1.0:
            raise ValueError(
                f"transparency.{key}: must be a number above 0 and up to 1, got {val!r}"
            )
    if "active" in trans and "inactive" in trans and trans["inactive"] > trans["active"]:
        raise ValueError(
            f"transparency.inactive ({trans['inactive']}) must not be above "
            f"transparency.active ({trans['active']})"
        )


# Settings that must be at least 1: a zero size, limit or delay would break the window.
_POSITIVE_INT_SETTINGS = (
    "default_width",
    "default_height",
    "min_width",
    "min_height",
    "drag_threshold",
    "max_task_length",
    "header_height",
    "footer_height",
    "max_visible_tasks",
    "checkbox_size",
    "scrollbar_width",
    "undo_timeout_ms",
)
# Settings where 0 is meaningful (no padding, square corners, no separator, fade at once).
_NON_NEGATIVE_INT_SETTINGS = (
    "item_padding_y",
    "item_padding_x",
    "border_radius",
    "separator_height",
    "inactive_fade_delay_ms",
)
_BOOL_SETTINGS = ("confirm_delete", "group_completed", "always_on_top", "checkbox_round")


def _validate_settings(settings: dict[str, Any]) -> None:
    for key in _POSITIVE_INT_SETTINGS:
        if key in settings and not (_is_int(settings[key]) and settings[key] >= 1):
            raise ValueError(
                f"settings.{key}: must be a whole number of 1 or more, got {settings[key]!r}"
            )
    for key in _NON_NEGATIVE_INT_SETTINGS:
        if key in settings and not (_is_int(settings[key]) and settings[key] >= 0):
            raise ValueError(
                f"settings.{key}: must be a whole number of 0 or more, got {settings[key]!r}"
            )
    for key in _BOOL_SETTINGS:
        if key in settings and not isinstance(settings[key], bool):
            raise ValueError(f"settings.{key}: must be true or false, got {settings[key]!r}")

    theme = settings.get("theme", "light")
    if "theme" in settings and (not isinstance(theme, str) or theme not in THEMES):
        raise ValueError(
            f"settings.theme: must be one of {', '.join(map(repr, THEMES))}, "
            f"got {settings['theme']!r}"
        )

    if "tasks_file" in settings:
        tf = settings["tasks_file"]
        if not isinstance(tf, str) or not tf.strip():
            raise ValueError(f"settings.tasks_file: must be a non-empty string path, got {tf!r}")

    for minimum, default in (("min_width", "default_width"), ("min_height", "default_height")):
        if minimum in settings and default in settings and settings[minimum] > settings[default]:
            raise ValueError(
                f"settings.{minimum} ({settings[minimum]}) must not be above "
                f"settings.{default} ({settings[default]})"
            )


def _validate_spacing(spacing: dict[str, Any]) -> None:
    for key, val in spacing.items():
        if not (_is_int(val) and val >= 0):
            raise ValueError(f"spacing.{key}: must be a whole number of 0 or more, got {val!r}")


def _validate_fonts(fonts: dict[str, Any]) -> None:
    for key, val in fonts.items():
        if not isinstance(val, list) or len(val) < 2:
            raise ValueError(f"fonts.{key}: expected [family, size, ...], got {val!r}")
        family, size, *styles = val
        if not isinstance(family, str) or not family.strip():
            raise ValueError(f"fonts.{key}: the family must be a non-empty string, got {family!r}")
        # Tk reads a positive size as points and a negative one as pixels; 0 is meaningless.
        if not _is_int(size) or size == 0:
            raise ValueError(f"fonts.{key}: the size must be a non-zero whole number, got {size!r}")
        if not all(isinstance(style, str) for style in styles):
            raise ValueError(f'fonts.{key}: styles must be strings like "bold", got {styles!r}')


def _validate_shortcuts(shortcuts: dict[str, Any]) -> None:
    """Shape only. Whether Tk accepts the sequence is checked when it is bound."""
    for key, val in shortcuts.items():
        if not isinstance(val, str) or not val.strip():
            raise ValueError(
                f'shortcuts.{key}: must be a Tk key sequence like "<Control-n>", got {val!r}'
            )


def _validate_strings(strings: dict[str, Any]) -> None:
    for key, val in strings.items():
        if not isinstance(val, str):
            raise ValueError(f"strings.{key}: must be text, got {val!r}")


_SECTION_VALIDATORS: dict[str, Callable[[dict[str, Any]], None]] = {
    "colors": _validate_colors,
    "transparency": _validate_transparency,
    "settings": _validate_settings,
    "spacing": _validate_spacing,
    "fonts": _validate_fonts,
    "shortcuts": _validate_shortcuts,
    "strings": _validate_strings,
}


def _validate_structure(data: dict[str, Any]) -> None:
    for section, validate in _SECTION_VALIDATORS.items():
        validate(data[section])
