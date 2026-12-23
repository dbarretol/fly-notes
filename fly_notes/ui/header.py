"""Title bar: drag area, always-on-top pin, minimize and close buttons."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from typing import Any

from ..config import AppConfig
from .icons import button_face


class HeaderBar(tk.Frame):
    """Title bar with drag, always-on-top pin, minimize, and close buttons."""

    def __init__(
        self,
        master: tk.Misc,
        cfg: AppConfig,
        on_close: Callable[[], None],
        on_minimize: Callable[[], None],
        on_toggle_pin: Callable[[], None] | None = None,
        pinned: bool = True,
        **kwargs: Any,
    ) -> None:
        self._cfg = cfg
        super().__init__(
            master,
            bg=self._cfg.colors.header_bg,
            height=self._cfg.settings.header_height,
            highlightthickness=0,
            bd=0,
            **kwargs,
        )
        self.pack_propagate(False)

        self._title_lbl = tk.Label(
            self,
            text=self._cfg.string("app_title"),
            fg=self._cfg.colors.text_on_header,
            bg=self._cfg.colors.header_bg,
            font=self._cfg.fonts.header,
        )
        self._title_lbl.pack(side="left", padx=self._cfg.spacing.lg, pady=self._cfg.spacing.md)

        colors = self._cfg.colors
        # Packed from the right: close, then minimize, then the pin.
        self._close_btn = self._make_button(
            "btn_close",
            on_close,
            hover_bg=colors.btn_close_hover_bg,
            hover_fg=colors.text_on_danger,
        )
        self._min_btn = self._make_button(
            "btn_minimize", on_minimize, hover_bg=colors.btn_header_hover_bg
        )
        self._pin_btn = self._make_button(
            "btn_pin_on",
            on_toggle_pin or "",
            hover_bg=colors.btn_header_hover_bg,
            padx=self._cfg.spacing.md,
        )
        self.set_pinned(pinned)

    def _make_button(
        self,
        key: str,
        command: Callable[[], None] | str,
        hover_bg: str,
        hover_fg: str | None = None,
        padx: int | None = None,
    ) -> tk.Button:
        """A flat header button labelled ``strings.<key>`` (an icon by default, see
        ``button_face``) that takes *hover_bg* (and *hover_fg*) under the pointer."""
        colors = self._cfg.colors
        text, font = button_face(self._cfg, self, key, self._cfg.fonts.header)
        hover_fg = hover_fg or colors.header_icon
        button = tk.Button(
            self,
            text=text,
            command=command,
            bg=colors.header_bg,
            fg=colors.header_icon,
            bd=0,
            activebackground=hover_bg,
            activeforeground=hover_fg,
            padx=self._cfg.spacing.lg if padx is None else padx,
            font=font,
            cursor="hand2",
            relief="flat",
        )
        button.pack(side="right", fill="y")
        button.bind("<Enter>", lambda _e: button.config(bg=hover_bg, fg=hover_fg))
        button.bind("<Leave>", lambda _e: button.config(bg=colors.header_bg, fg=colors.header_icon))
        return button

    def set_pinned(self, pinned: bool) -> None:
        """Show whether the window currently stays on top."""
        key = "btn_pin_on" if pinned else "btn_pin_off"
        text, font = button_face(self._cfg, self, key, self._cfg.fonts.header)
        self._pin_btn.config(text=text, font=font)

    @property
    def pin_text(self) -> str:
        return self._pin_btn.cget("text")

    @property
    def draggable_widgets(self) -> list[tk.Widget]:
        """Widgets that should initiate window drag."""
        return [self, self._title_lbl]
