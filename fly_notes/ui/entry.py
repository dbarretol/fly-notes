"""Task input field with placeholder behaviour."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from typing import Any

from ..config import AppConfig

# Width of the field's border.
_BORDER_PX = 2


def text_inset(cfg: AppConfig) -> int:
    """Inner horizontal padding of the field (#142).

    The app packs the bar ``spacing.lg`` from the window's edge, and the task
    list packs each row ``spacing.md`` from it, with its checkbox
    ``border_radius + item_padding_x`` inside the card. This padding puts the
    typed text in the same column as the checkboxes.
    """
    settings, spacing = cfg.settings, cfg.spacing
    row_content = spacing.md + settings.border_radius + settings.item_padding_x
    return max(spacing.sm, row_content - spacing.lg - _BORDER_PX)


class TaskEntryBar(tk.Frame):
    """Input field with placeholder behaviour."""

    def __init__(
        self,
        master: tk.Misc,
        cfg: AppConfig,
        on_submit: Callable[[str], None],
        **kwargs: Any,
    ) -> None:
        self._cfg = cfg
        super().__init__(
            master,
            bg=self._cfg.colors.content_bg,
            highlightthickness=0,
            bd=0,
            **kwargs,
        )
        self._on_submit = on_submit
        self._placeholder = self._cfg.string("entry_placeholder")

        # tk.Entry has no inner horizontal padding, so a frame draws the border
        # (in the focus colour while the field has focus) around a padded Entry.
        self._box = tk.Frame(
            self,
            bg=self._cfg.colors.entry_bg,
            bd=0,
            highlightthickness=_BORDER_PX,
            highlightbackground=self._cfg.colors.entry_border,
            highlightcolor=self._cfg.colors.entry_border,
        )
        self._box.pack(fill="x")
        self._entry = tk.Entry(
            self._box,
            bg=self._cfg.colors.entry_bg,
            fg=self._cfg.colors.text_placeholder,
            insertbackground=self._cfg.colors.text_primary,
            font=self._cfg.fonts.body,
            bd=0,
            highlightthickness=0,
        )
        self._entry.pack(fill="x", padx=text_inset(self._cfg), ipady=self._cfg.spacing.md)
        # A click on the padding focuses the field too.
        self._box.bind("<Button-1>", lambda _e: self.focus_entry())
        self._entry.insert(0, self._placeholder)
        self._entry.bind("<FocusIn>", self._focus_in)
        self._entry.bind("<FocusOut>", self._focus_out)
        self._entry.bind(
            "<FocusIn>", lambda _e: self._set_border(self._cfg.colors.border_focus), add="+"
        )
        self._entry.bind(
            "<FocusOut>", lambda _e: self._set_border(self._cfg.colors.entry_border), add="+"
        )
        self._entry.bind("<Return>", lambda _: self._submit())
        self._entry.bind("<Escape>", self._cancel)

    @property
    def entry_widget(self) -> tk.Entry:
        return self._entry

    def focus_entry(self) -> None:
        self._entry.focus_set()
        self._focus_in()

    def get_text(self) -> str:
        """Return stripped text, or empty string if placeholder."""
        raw = self._entry.get().strip()
        if raw == self._placeholder:
            return ""
        return raw

    def clear(self) -> None:
        self._entry.delete(0, tk.END)

    # ── Placeholder ──────────────────────────

    def _set_border(self, color: str) -> None:
        self._box.config(highlightbackground=color, highlightcolor=color)

    def _focus_in(self, event: tk.Event | None = None) -> None:
        if self._entry.get() == self._placeholder:
            self._entry.delete(0, tk.END)
            self._entry.config(fg=self._cfg.colors.text_primary)

    def _focus_out(self, event: tk.Event | None = None) -> None:
        if not self._entry.get().strip():
            self._entry.delete(0, tk.END)
            self._entry.insert(0, self._placeholder)
            self._entry.config(fg=self._cfg.colors.text_placeholder)

    def _cancel(self, event: tk.Event | None = None) -> str:
        """Escape: discard the typed text and leave the field.

        Returns ``"break"`` so the key never reaches window-level bindings
        (e.g. a user-configured ``<Escape>`` close shortcut).
        """
        self.clear()
        self.winfo_toplevel().focus_set()
        self._focus_out()
        return "break"

    def _submit(self) -> None:
        text = self.get_text()
        if text:
            self._on_submit(text[: self._cfg.settings.max_task_length])
            self.clear()
