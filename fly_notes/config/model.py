"""The typed, immutable configuration the app uses: one dataclass per section."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from .themes import FONT_FALLBACKS

Font = tuple[str, int, *tuple[str, ...]]


@dataclass(frozen=True, slots=True)
class Colors:
    """Colour tokens (``#RRGGBB``, or ``#RRGGBBAA`` for ``shadow_color``)."""

    header_bg: str
    content_bg: str
    item_bg: str
    item_bg_completed: str
    footer_bg: str
    separator_color: str
    text_primary: str
    text_secondary: str
    text_completed: str
    text_on_header: str
    text_placeholder: str
    section_header: str
    border_color: str
    border_focus: str
    item_border: str
    entry_bg: str
    entry_border: str
    window_border: str
    header_icon: str
    btn_danger_bg: str
    text_on_danger: str
    btn_danger_hover: str
    btn_close_hover_bg: str
    btn_header_hover_bg: str
    link_color: str
    link_hover: str
    drag_highlight: str
    drag_border: str
    checkbox_check: str
    checkbox_mark: str
    checkbox_bg: str
    checkbox_border: str
    checkbox_hover_bg: str
    scrollbar_thumb: str
    scrollbar_track: str
    shadow_color: str
    empty_state_fg: str


@dataclass(frozen=True, slots=True)
class Transparency:
    """Window opacity, 0.0 to 1.0, while focused and unfocused."""

    active: float
    inactive: float


@dataclass(frozen=True, slots=True)
class Spacing:
    """Spacing scale in pixels."""

    xs: int
    sm: int
    md: int
    lg: int
    xl: int
    xxl: int


@dataclass(frozen=True, slots=True)
class Settings:
    """Sizes, limits and behaviour switches."""

    tasks_file: str
    default_width: int
    default_height: int
    drag_threshold: int
    min_width: int
    min_height: int
    max_task_length: int
    item_padding_y: int
    item_padding_x: int
    header_height: int
    footer_height: int
    border_radius: int
    confirm_delete: bool
    undo_timeout_ms: int
    always_on_top: bool
    inactive_fade_delay_ms: int
    max_visible_tasks: int
    checkbox_size: int
    group_completed: bool
    checkbox_round: bool
    separator_height: int
    scrollbar_width: int
    theme: str


@dataclass(frozen=True, slots=True)
class Fonts:
    """Tk font tuples: ``(family, size, *styles)``."""

    header: Font
    body: Font
    body_strike: Font
    footer: Font
    empty_hint: Font
    badge: Font
    section: Font


@dataclass(frozen=True, slots=True)
class Shortcuts:
    """Tk event sequences for the keyboard shortcuts."""

    new_task: str
    delete_completed: str
    close: str
    undo: str
    edit_task: str
    toggle_always_on_top: str


@dataclass(frozen=True, slots=True)
class Strings:
    """UI text; some are ``str.format`` templates (see ``AppConfig.string``)."""

    app_title: str
    entry_placeholder: str
    clear_completed: str
    clear_completed_zero: str
    empty_state: str
    confirm_delete_title: str
    confirm_delete_msg: str
    undo_deleted: str
    undo_cleared: str
    undo_action: str
    section_pending: str
    section_completed: str
    more_hidden: str
    more_hidden_paged: str
    badge_format: str
    btn_close: str
    btn_minimize: str
    btn_pin_on: str
    btn_pin_off: str
    btn_delete: str


@dataclass(frozen=True, slots=True)
class AppConfig:
    """The whole configuration, one typed section per ``config.json`` section.

    Built once in ``main()`` with ``load_config()`` and passed to the widgets
    that need it; tests use ``default_config()``. Immutable: derive a variant
    with ``dataclasses.replace``.
    """

    colors: Colors
    transparency: Transparency
    spacing: Spacing
    settings: Settings
    fonts: Fonts
    shortcuts: Shortcuts
    strings: Strings

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppConfig:
        """Build from a complete, already validated config dict."""
        return cls(
            colors=Colors(**{k: str(v) for k, v in data["colors"].items()}),
            transparency=Transparency(**{k: float(v) for k, v in data["transparency"].items()}),
            spacing=Spacing(**data["spacing"]),
            settings=Settings(**data["settings"]),
            fonts=Fonts(**{k: tuple(v) for k, v in data["fonts"].items()}),
            shortcuts=Shortcuts(**data["shortcuts"]),
            strings=Strings(**data["strings"]),
        )

    def with_available_fonts(self, families: set[str]) -> AppConfig:
        """Swap each font family that is not in *families* for its ``FONT_FALLBACKS`` entry."""
        swapped: dict[str, Font] = {}
        for name, (family, size, *styles) in (
            (f, getattr(self.fonts, f)) for f in Fonts.__dataclass_fields__
        ):
            if family in families or family not in FONT_FALLBACKS:
                continue
            fallback, extra = FONT_FALLBACKS[family]
            swapped[name] = (fallback, size, *extra, *styles)
        if not swapped:
            return self
        return replace(self, fonts=replace(self.fonts, **swapped))

    def string(self, key: str, **kwargs: Any) -> str:
        """The UI text *key*, formatted with *kwargs*.

        A template the user broke in ``config.json`` (an unknown placeholder)
        is shown as written rather than raising.
        """
        template = getattr(self.strings, key, key)
        try:
            return template.format(**kwargs) if kwargs else template
        except (KeyError, IndexError, ValueError):
            return template

    def with_settings(self, **changes: Any) -> AppConfig:
        """A copy with some ``settings`` replaced (handy in tests)."""
        return replace(self, settings=replace(self.settings, **changes))
