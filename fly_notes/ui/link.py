"""A text link: link-colored, underlined while hovered, runs a command when clicked."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from typing import Any

from ..config import AppConfig


class LinkLabel(tk.Label):
    """A label that acts as a link, used by the footer and the "Show N more" row.

    With *focusable*, Tab reaches it, it shows the focus ring, and Return or
    Space run *command* like a click.
    """

    def __init__(
        self,
        master: tk.Misc,
        cfg: AppConfig,
        command: Callable[[], None],
        bg: str,
        focusable: bool = False,
        **kwargs: Any,
    ) -> None:
        self._cfg = cfg
        self._font = cfg.fonts.footer
        if focusable:
            kwargs.update(
                takefocus=True,
                highlightthickness=1,
                highlightbackground=bg,
                highlightcolor=cfg.colors.border_focus,
            )
        super().__init__(
            master,
            fg=cfg.colors.link_color,
            bg=bg,
            font=self._font,
            cursor="hand2",
            **kwargs,
        )
        self._command = command
        self.bind("<Button-1>", self._run)
        if focusable:
            self.bind("<Return>", self._run)
            self.bind("<space>", self._run)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _run(self, _event: tk.Event | None = None) -> None:
        self._command()

    def _on_enter(self, _event: tk.Event | None = None) -> None:
        self.config(fg=self._cfg.colors.link_hover, font=(*self._font[:2], "underline"))

    def _on_leave(self, _event: tk.Event | None = None) -> None:
        self.config(fg=self._cfg.colors.link_color, font=self._font)
