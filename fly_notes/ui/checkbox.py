"""Canvas-drawn checkbox, consistent across platforms."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable

from .drawing import RoundedRect, draw_rounded_rect, recolor_rounded_rect

# Gap between the canvas edge and the box, so its border isn't clipped.
_BOX_PAD = 2
# Corner radius of the square box (when ``round_box`` is off).
_BOX_RADIUS = 3
# Stroke width of the check mark.
_CHECK_WIDTH = 2.5


class CustomCheckbox(tk.Canvas):
    """
    Canvas-drawn checkbox — consistent across all platforms.

    Draws a circle (``round_box``) or a rounded-rect box, with a checkmark. Supports hover feedback
    and checked/unchecked states with distinct visual treatment.
    """

    def __init__(
        self,
        master: tk.Misc,
        *,
        bg: str,
        check_color: str,
        border_color: str,
        hover_color: str,
        box_color: str,
        mark_color: str,
        size: int = 18,
        checked: bool = False,
        command: Callable[[], None] | None = None,
        round_box: bool = False,
        **kwargs,
    ) -> None:
        super().__init__(
            master,
            width=size,
            height=size,
            bg=bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            **kwargs,
        )
        self._size = size
        self._checked = checked
        self._command = command
        self._bg = bg
        self._check_color = check_color
        self._border_color = border_color
        self._hover_color = hover_color
        self._box_color = box_color
        self._mark_color = mark_color
        self._is_hovered = False
        self._round = round_box

        self._pad = _BOX_PAD
        self._radius = _BOX_RADIUS
        self._check_width = _CHECK_WIDTH

        self.bind("<Button-1>", self._on_click)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

        # Drawn once; hover and toggle only recolour the box and show or hide the mark.
        s, pad = size, self._pad
        self._oval: int | None = None
        self._rect: RoundedRect | None = None
        if round_box:
            self._oval = self.create_oval(pad, pad, s - pad, s - pad)
        else:
            self._rect = draw_rounded_rect(
                self, pad, pad, s - pad, s - pad, self._radius, "", "", 1
            )
        cx, cy = s / 2, s / 2
        self._mark = tuple(
            self.create_line(*points, fill=mark_color, width=self._check_width, capstyle="round")
            for points in ((cx - 4, cy, cx - 1, cy + 3), (cx - 1, cy + 3, cx + 5, cy - 4))
        )
        self._draw()

    @property
    def checked(self) -> bool:
        return self._checked

    @checked.setter
    def checked(self, value: bool) -> None:
        if self._checked != value:
            self._checked = value
            self._draw()

    def _on_click(self, event: tk.Event | None = None) -> None:
        self._checked = not self._checked
        self._draw()
        if self._command:
            self._command()

    def _on_enter(self, event: tk.Event | None = None) -> None:
        if not self._is_hovered:
            self._is_hovered = True
            self._draw()

    def _on_leave(self, event: tk.Event | None = None) -> None:
        if self._is_hovered:
            self._is_hovered = False
            self._draw()

    def _draw(self) -> None:
        """Colour the box for the current state and show the mark when checked."""
        if self._checked:
            fill, outline, border_w = self._check_color, self._check_color, 2.0
        elif self._is_hovered:
            fill, outline, border_w = self._hover_color, self._check_color, 2.0
        else:
            fill, outline, border_w = self._box_color, self._border_color, 1.5

        if self._oval is not None:
            self.itemconfigure(self._oval, fill=fill, outline=outline, width=border_w)
        elif self._rect is not None:
            recolor_rounded_rect(self, self._rect, fill, outline, border_w)
        state = "normal" if self._checked else "hidden"
        for line in self._mark:
            self.itemconfigure(line, state=state)

    def set_canvas_bg(self, color: str) -> None:
        """Update background (used when row bg changes on hover/drag)."""
        self.config(bg=color)
