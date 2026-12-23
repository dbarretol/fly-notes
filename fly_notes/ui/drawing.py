"""Canvas drawing and colour helpers shared by the widgets."""

from __future__ import annotations

import tkinter as tk
from typing import NamedTuple


class RoundedRect(NamedTuple):
    """Canvas item ids of one rounded rectangle, grouped by the colours they take."""

    corners: tuple[int, int, int, int]  # arcs: fill + outline
    body: tuple[int, int]  # centre rectangles: fill only (outline = fill)
    border: int  # outline only


def draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    r: float,
    fill: str,
    outline: str,
    width: float,
    tags: tuple[str, ...] = (),
) -> RoundedRect:
    """Draw a rounded rectangle on *canvas* using arcs + fill rects.

    Shared by ``CustomCheckbox`` and ``TaskItem``'s card background so the
    same corner-drawing logic isn't duplicated per widget. Returns the item
    ids, so the colours can be changed later with ``recolor_rounded_rect``.
    """
    d = r * 2
    a0 = canvas.create_arc(
        x1,
        y1,
        x1 + d,
        y1 + d,
        start=90,
        extent=90,
        fill=fill,
        outline=outline,
        width=width,
        style="pieslice",
        tags=tags,
    )
    a1 = canvas.create_arc(
        x2 - d,
        y1,
        x2,
        y1 + d,
        start=0,
        extent=90,
        fill=fill,
        outline=outline,
        width=width,
        style="pieslice",
        tags=tags,
    )
    a2 = canvas.create_arc(
        x1,
        y2 - d,
        x1 + d,
        y2,
        start=180,
        extent=90,
        fill=fill,
        outline=outline,
        width=width,
        style="pieslice",
        tags=tags,
    )
    a3 = canvas.create_arc(
        x2 - d,
        y2 - d,
        x2,
        y2,
        start=270,
        extent=90,
        fill=fill,
        outline=outline,
        width=width,
        style="pieslice",
        tags=tags,
    )
    # Fill center regions
    b0 = canvas.create_rectangle(x1 + r, y1, x2 - r, y2, fill=fill, outline=fill, tags=tags)
    b1 = canvas.create_rectangle(x1, y1 + r, x2, y2 - r, fill=fill, outline=fill, tags=tags)
    # Clean border on top
    border = canvas.create_rectangle(
        x1, y1, x2, y2, fill="", outline=outline, width=width, tags=tags
    )
    return RoundedRect((a0, a1, a2, a3), (b0, b1), border)


def move_rounded_rect(
    canvas: tk.Canvas, rect: RoundedRect, x1: float, y1: float, x2: float, y2: float, r: float
) -> None:
    """Move and resize a rounded rectangle in place, without recreating its items.

    Uses the same geometry as ``draw_rounded_rect``.
    """
    d = r * 2
    a0, a1, a2, a3 = rect.corners
    canvas.coords(a0, x1, y1, x1 + d, y1 + d)
    canvas.coords(a1, x2 - d, y1, x2, y1 + d)
    canvas.coords(a2, x1, y2 - d, x1 + d, y2)
    canvas.coords(a3, x2 - d, y2 - d, x2, y2)
    b0, b1 = rect.body
    canvas.coords(b0, x1 + r, y1, x2 - r, y2)
    canvas.coords(b1, x1, y1 + r, x2, y2 - r)
    canvas.coords(rect.border, x1, y1, x2, y2)


def recolor_rounded_rect(
    canvas: tk.Canvas, rect: RoundedRect, fill: str, outline: str, width: float
) -> None:
    """Change the colours of a rounded rectangle in place, without recreating it."""
    for item in rect.corners:
        canvas.itemconfigure(item, fill=fill, outline=outline, width=width)
    for item in rect.body:
        canvas.itemconfigure(item, fill=fill, outline=fill)
    canvas.itemconfigure(rect.border, outline=outline, width=width)
