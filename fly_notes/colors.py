"""Hex colours: parsing, alpha blending and WCAG contrast.

Outside ``ui/`` because the config checks colours too.
"""

from __future__ import annotations

from typing import Any


def hex_to_rgba(color: str) -> tuple[int, int, int, int]:
    """Parse ``#RGB``, ``#RRGGBB`` or ``#RRGGBBAA`` into (r, g, b, a); ``a`` is 255 without alpha.

    Raises ``ValueError`` for anything else.
    """
    digits = color.lstrip("#")
    if len(digits) == 3:
        digits = "".join(c * 2 for c in digits)
    if len(digits) == 6:
        digits += "ff"
    try:
        if len(digits) != 8:
            raise ValueError
        r, g, b, a = (int(digits[i : i + 2], 16) for i in (0, 2, 4, 6))
    except ValueError:
        raise ValueError(f"Cannot parse colour: {color!r}") from None
    return r, g, b, a


def hex_to_rgb(color: str) -> tuple[int, int, int]:
    """Parse a hex colour into (r, g, b), dropping any alpha channel."""
    r, g, b, _ = hex_to_rgba(color)
    return r, g, b


def is_hex_color(value: Any) -> bool:
    """Whether *value* is a ``#RGB``, ``#RRGGBB`` or ``#RRGGBBAA`` string."""
    if not isinstance(value, str) or not value.startswith("#"):
        return False
    try:
        hex_to_rgba(value)
    except ValueError:
        return False
    return True


def is_transparent_hex(color: str) -> bool:
    """Whether *color* is an ``#RRGGBBAA`` colour with an alpha of 0 (nothing to draw)."""
    digits = color.lstrip("#")
    return len(digits) == 8 and digits[6:].lower() == "00"


def blend_alpha_hex(rgba_hex: str, background_hex: str) -> str:
    """Flatten a colour with alpha onto an opaque background.

    Tk widget colour options don't accept an alpha channel, so colours like
    ``shadow_color`` (``#00000015``) can't be used directly as a ``bg``. This
    alpha-composites *rgba_hex* over *background_hex* and returns a plain
    ``#RRGGBB`` string Tk can use. An opaque ``#RRGGBB`` comes back as it is,
    ``#RGB`` is spelled out, and anything unreadable gives the background.
    """
    try:
        r, g, b, a = hex_to_rgba(rgba_hex)
    except ValueError:
        return background_hex
    digits = rgba_hex.lstrip("#")
    if len(digits) == 6:
        return f"#{digits}"
    if a < 255:
        alpha = a / 255.0
        br, bg, bb = hex_to_rgb(background_hex)
        r = round(r * alpha + br * (1 - alpha))
        g = round(g * alpha + bg * (1 - alpha))
        b = round(b * alpha + bb * (1 - alpha))
    return f"#{r:02x}{g:02x}{b:02x}"


def relative_luminance(r: int, g: int, b: int) -> float:
    """WCAG relative luminance of an sRGB colour."""

    def channel(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(fg: str, bg: str) -> float:
    """WCAG contrast ratio of two hex colours, from 1 to 21."""
    l1 = relative_luminance(*hex_to_rgb(fg))
    l2 = relative_luminance(*hex_to_rgb(bg))
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)
