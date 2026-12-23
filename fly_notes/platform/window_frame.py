"""Rounded corners and the system shadow for the frameless window on Windows 11 (#143).

An ``overrideredirect`` window gets neither from Windows by default. Windows 11's
DWM draws both once the window asks for rounded corners; Windows 10 and other
systems refuse the request, and the window keeps its square look.
"""

from __future__ import annotations

import logging
import sys
import tkinter as tk

logger = logging.getLogger(__name__)

# DwmSetWindowAttribute: DWMWA_WINDOW_CORNER_PREFERENCE = DWMWCP_ROUND.
_DWMWA_WINDOW_CORNER_PREFERENCE = 33
_DWMWCP_ROUND = 2


def _set_corner_preference(hwnd: int) -> int:
    """Ask DWM to round *hwnd*'s corners; returns the HRESULT (0 on success)."""
    import ctypes  # noqa: PLC0415 -- Windows-only, inside the guard
    from ctypes import wintypes  # noqa: PLC0415 -- Windows-only, inside the guard

    preference = ctypes.c_int(_DWMWCP_ROUND)
    return ctypes.windll.dwmapi.DwmSetWindowAttribute(
        wintypes.HWND(hwnd),
        _DWMWA_WINDOW_CORNER_PREFERENCE,
        ctypes.byref(preference),
        ctypes.sizeof(preference),
    )


def _frame_handle(window: tk.Misc) -> int:
    """The handle of the window Windows draws: the parent of Tk's own toplevel."""
    import ctypes  # noqa: PLC0415 -- Windows-only, inside the guard

    return ctypes.windll.user32.GetParent(window.winfo_id())


def round_corners(window: tk.Misc) -> bool:
    """Give *window* rounded corners and a shadow; return whether Windows agreed.

    Safe to call again: Tk makes a new frame when ``overrideredirect`` is set
    again on restore, and the new one needs asking too.
    """
    if sys.platform != "win32":
        return False
    try:
        hwnd = _frame_handle(window)
        if not hwnd:
            return False
        result = _set_corner_preference(hwnd)
    except (AttributeError, OSError, tk.TclError) as exc:
        logger.debug("Rounded corners unavailable: %s", exc)
        return False
    if result != 0:
        # E_INVALIDARG before Windows 11: the window keeps square corners.
        logger.debug("Rounded corners refused (HRESULT %#010x)", result & 0xFFFFFFFF)
        return False
    return True
