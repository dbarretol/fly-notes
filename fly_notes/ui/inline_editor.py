"""The editor a task row shows in place of its label while the task is edited."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable

from ..config import AppConfig

# The editor's border: it takes the place of the label's inner padding.
_BORDER_PX = 1


class InlineEditor(tk.Frame):
    """A word-wrapping editor sized like the task label it replaces (#138).

    The text wraps at the label's wrap width and the editor is as tall as the
    lines it holds, so a task that takes three lines still takes three while
    it is edited. Enter, Tab and losing focus save; Escape cancels. The text
    stays on one logical line (pasted line breaks become spaces) and is cut
    at ``max_task_length``.

    The frame has a fixed size, set from the text, and holds a ``tk.Text``.
    """

    def __init__(
        self,
        master: tk.Misc,
        cfg: AppConfig,
        *,
        text: str,
        wrap_width: int,
        line_height: int,
        lines: int,
        text_pad: tuple[int, int],
        on_commit: Callable[[], None],
        on_cancel: Callable[[], None],
        on_resize: Callable[[], None],
    ) -> None:
        pad_x, pad_y = text_pad
        super().__init__(master, bg=cfg.colors.entry_bg, bd=0, highlightthickness=0)
        self.pack_propagate(False)
        self._max_length = cfg.settings.max_task_length
        self._line_height = line_height
        self._pad_y = pad_y
        self._on_commit = on_commit
        self._on_cancel = on_cancel
        self._on_resize = on_resize
        self._lines = 0

        # The border and Text padding add up to the label's own inner padding,
        # so the text sits where the label's text was.
        self._text = tk.Text(
            self,
            bg=cfg.colors.entry_bg,
            fg=cfg.colors.text_primary,
            insertbackground=cfg.colors.border_focus,
            font=cfg.fonts.body,
            wrap="word",
            width=1,
            height=1,
            bd=0,
            padx=max(0, pad_x - _BORDER_PX),
            pady=max(0, pad_y - _BORDER_PX),
            highlightthickness=_BORDER_PX,
            highlightbackground=cfg.colors.entry_border,
            highlightcolor=cfg.colors.border_focus,
            undo=True,
        )
        self._text.pack(fill="both", expand=True)
        self.set(text)
        self._text.tag_add("sel", "1.0", "end-1c")
        self._text.mark_set("insert", "end-1c")
        self._text.edit_reset()

        self.config(width=wrap_width + 2 * pad_x)
        # Until the Text is laid out, Tk can't count its wrapped lines: start
        # with the *lines* of the label, which wraps the same text at the same width.
        self._set_lines(max(1, lines))

        for sequence in ("<Return>", "<KP_Enter>", "<Tab>"):
            self._text.bind(sequence, self._commit_key)
        self._text.bind("<Escape>", self._cancel_key)
        self._text.bind("<FocusOut>", lambda _e: on_commit())
        self._text.bind("<<Modified>>", self._on_modified)
        self._text.bind("<Configure>", lambda _e: self._fit())

    # ── Keys ─────────────────────────────────

    def _commit_key(self, _event: tk.Event | None = None) -> str:
        # "break": the Text never inserts the line break or the tab.
        self._on_commit()
        return "break"

    def _cancel_key(self, _event: tk.Event | None = None) -> str:
        # "break": Escape never reaches window-level bindings while editing.
        self._on_cancel()
        return "break"

    # ── Text ─────────────────────────────────

    def get(self) -> str:
        """The text being edited."""
        return self._text.get("1.0", "end-1c")

    def set(self, text: str) -> None:
        """Replace the text, kept to one line and ``max_task_length``."""
        self._text.delete("1.0", "end")
        self._text.insert("1.0", self._clean(text))
        self._text.edit_modified(False)

    def focus_text(self) -> None:
        self._text.focus_set()

    def has_focus(self) -> bool:
        return self._text.focus_get() is self._text

    @property
    def line_count(self) -> int:
        """How many lines the editor is tall."""
        return self._lines

    def _clean(self, text: str) -> str:
        return " ".join(text.splitlines())[: self._max_length]

    def _on_modified(self, _event: tk.Event | None = None) -> None:
        if not self._text.edit_modified():
            return
        value = self.get()
        clean = self._clean(value)
        if clean != value:
            cursor = self._text.index("insert")
            self.set(clean)
            self._text.mark_set("insert", cursor)
        self._text.edit_modified(False)
        self._fit()

    # ── Size ─────────────────────────────────

    def _fit(self) -> None:
        """Grow or shrink to the number of lines the text wraps to."""
        if self._text.winfo_width() <= 1:
            return
        counted = self._text.tk.call(
            str(self._text), "count", "-update", "-displaylines", "1.0", "end"
        )
        self._set_lines(max(1, int(counted or 0)))

    def _set_lines(self, lines: int) -> None:
        if lines == self._lines:
            return
        self._lines = lines
        self.config(height=lines * self._line_height + 2 * self._pad_y)
        self._on_resize()
