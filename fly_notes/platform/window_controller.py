"""
Borderless-window controller — dragging, 8-direction resizing, taskbar proxy.

Handles all platform-specific quirks for a frameless, always-on-top
Tk window that still appears in the OS taskbar.

Platform support: **Windows-only by design.** The taskbar-proxy trick in
``_create_taskbar_proxy``/``minimize_window`` exists specifically to work
around ``overrideredirect(True)`` removing the window from the Windows
taskbar. On macOS/Linux window managers, ``overrideredirect`` behaves
differently (often no taskbar entry at all, or different reparenting/
decoration rules per WM), so:

- The hidden proxy ``Toplevel`` still gets created (harmless), but it does
  not reliably restore the real window on those platforms — there may be
  no taskbar icon to click in the first place.
- Minimize/restore behavior is untested and unsupported outside Windows.

No hard guard blocks construction on other platforms (see
``_warn_if_unsupported_platform``) — the rest of the app (dragging,
resizing, task list) still works, and failing hard would break local
development/testing on non-Windows machines for no functional benefit.
A warning is logged instead so the degraded behavior is visible rather
than silent.
"""

from __future__ import annotations

import contextlib
import logging
import sys
import tkinter as tk
from collections.abc import Callable
from typing import Any

from ..config import AppConfig
from ..paths import APP_PATHS

logger = logging.getLogger(__name__)

# How long after minimizing the proxy's own <Map>/<Unmap> events are ignored: they come
# from iconifying it ourselves, not from the user clicking the taskbar button.
_PROXY_SETTLE_MS = 300

ICON_PATH = APP_PATHS.icon_file

_CURSOR_MAP = {
    "n": "sb_v_double_arrow",
    "s": "sb_v_double_arrow",
    "e": "sb_h_double_arrow",
    "w": "sb_h_double_arrow",
    "ne": "size_ne_sw",
    "nw": "size_nw_se",
    "se": "size_nw_se",
    "sw": "size_ne_sw",
}

# Edge → (dx_sign_for_width, dy_sign_for_height, moves_x, moves_y)
_EDGE_EFFECTS = {
    "n": (False, True, False, True),
    "s": (False, True, False, False),
    "e": (True, False, False, False),
    "w": (True, False, True, False),
    "ne": (True, True, False, True),
    "nw": (True, True, True, True),
    "se": (True, True, False, False),
    "sw": (True, True, True, False),
}


def compute_resize_geometry(
    edge: str,
    dx: int,
    dy: int,
    start_w: int,
    start_h: int,
    start_win_x: int,
    start_win_y: int,
    min_width: int,
    min_height: int,
) -> tuple[int, int, int, int]:
    """Pure geometry calculation for 8-direction borderless window resize.

    Given the drag edge, the pointer displacement since the drag started
    (*dx*, *dy*), the window's starting size/position, and the minimum
    allowed size, return the new ``(x, y, w, h)`` — clamped to
    *min_width*/*min_height* — with no dependency on Tkinter, so it can
    be unit-tested without a real display.
    """
    new_x, new_y = start_win_x, start_win_y
    new_w, new_h = start_w, start_h

    affects_w, affects_h, moves_x, moves_y = _EDGE_EFFECTS[edge]

    if affects_w:
        if moves_x:
            # West edge: growing = negative dx
            proposed_w = start_w - dx
            if proposed_w >= min_width:
                new_w = proposed_w
                new_x = start_win_x + dx
            else:
                new_w = min_width
                new_x = start_win_x + (start_w - min_width)
        else:
            # East edge: growing = positive dx
            new_w = max(min_width, start_w + dx)

    if affects_h:
        if moves_y:
            # North edge: growing = negative dy
            proposed_h = start_h - dy
            if proposed_h >= min_height:
                new_h = proposed_h
                new_y = start_win_y + dy
            else:
                new_h = min_height
                new_y = start_win_y + (start_h - min_height)
        else:
            # South edge: growing = positive dy
            new_h = max(min_height, start_h + dy)

    return new_x, new_y, new_w, new_h


class WindowController:
    """Manages borderless-window dragging, 8-direction resizing and taskbar proxy.

    Usage::

        # my_callback(new_width: int)
        ctrl = WindowController(root, cfg, on_resize_callback=my_callback)
        ctrl.bind_drag(header_widget)
        ctrl.setup_resize_handles(bg_color)
    """

    _GRIP = 6

    def __init__(
        self,
        root: tk.Tk | tk.Toplevel,
        cfg: AppConfig,
        on_resize_callback: Callable[[int], None] | None = None,
        on_close: Callable[[], None] | None = None,
    ) -> None:
        self._cfg = cfg
        self._warn_if_unsupported_platform()
        self.root = root
        self.on_resize_callback = on_resize_callback
        # Called when the user closes the app from the taskbar entry. The app
        # passes its own close handler so pending saves are flushed first.
        self.on_close = on_close
        # Kept in step by the app's always-on-top toggle; re-applied on restore.
        self.always_on_top: bool = True

        # Drag state
        self._offset_x: int = 0
        self._offset_y: int = 0

        # Resize state
        self._is_resizing: bool = False
        self._resize_edge: str = ""
        self._start_x: int = 0
        self._start_y: int = 0
        self._start_w: int = 0
        self._start_h: int = 0
        self._start_win_x: int = 0
        self._start_win_y: int = 0

        # Resize grip widgets (tracked for cleanup)
        self._grip_widgets: list[tk.Frame] = []

        # Taskbar proxy
        self._was_minimized: bool = False
        self._proxy_programmatic: bool = False
        self._proxy = self._create_taskbar_proxy()
        self._apply_icon()

    @staticmethod
    def _warn_if_unsupported_platform() -> None:
        """Log (not raise) when running outside the only supported platform.

        See the module docstring: the taskbar-proxy minimize/restore trick
        is Windows-only by design. No hard guard here — the rest of the
        app remains usable on other platforms.
        """
        if sys.platform != "win32":
            logger.warning(
                "WindowController: running on %r, not 'win32'. Borderless "
                "minimize/restore via taskbar proxy is Windows-only and may "
                "not work correctly on this platform.",
                sys.platform,
            )

    # ── Dragging ─────────────────────────────

    def bind_drag(self, widget: tk.Widget) -> None:
        """Make *widget* a drag handle for the root window."""
        widget.bind("<Button-1>", self._start_move)
        widget.bind("<B1-Motion>", self._do_move)

    def _start_move(self, event: tk.Event) -> None:
        self._offset_x = event.x
        self._offset_y = event.y

    def _do_move(self, event: tk.Event) -> None:
        x = self.root.winfo_x() + event.x - self._offset_x
        y = self.root.winfo_y() + event.y - self._offset_y
        self.root.geometry(f"+{x}+{y}")

    # ── 8-direction resizing ─────────────────

    def setup_resize_handles(
        self, bg_color: str, header_color: str | None = None, header_height: int = 0
    ) -> None:
        """Create invisible grip frames around the window edges.

        Since #77 the header has its own colour: grips along the top edge must
        use it too, otherwise a lighter frame appears around the header. When a
        header colour and height are given, the top part of the side grips is
        overlaid with the header colour as well.
        """
        # Destroy old grips if re-called
        for grip in self._grip_widgets:
            with contextlib.suppress(tk.TclError):
                grip.destroy()
        self._grip_widgets.clear()

        g = self._GRIP
        specs = [
            ("n", {"x": 0, "y": 0, "relwidth": 1.0, "height": g}),
            ("s", {"x": 0, "rely": 1.0, "y": -g, "relwidth": 1.0, "height": g}),
            ("e", {"rely": 0, "relx": 1.0, "x": -g, "width": g, "relheight": 1.0}),
            ("w", {"x": 0, "y": 0, "width": g, "relheight": 1.0}),
            ("ne", {"relx": 1.0, "x": -g, "y": 0, "width": g, "height": g}),
            ("nw", {"x": 0, "y": 0, "width": g, "height": g}),
            ("se", {"relx": 1.0, "x": -g, "rely": 1.0, "y": -g, "width": g, "height": g}),
            ("sw", {"x": 0, "rely": 1.0, "y": -g, "width": g, "height": g}),
        ]

        def add_grip(edge: str, place_kw: dict[str, Any], color: str) -> None:
            grip = tk.Frame(self.root, bg=color, cursor=_CURSOR_MAP[edge])
            grip.place(**place_kw)
            grip.bind("<Button-1>", lambda e, ed=edge: self._start_resize(ed, e))
            grip.bind("<B1-Motion>", self._do_resize)
            grip.bind("<ButtonRelease-1>", self._stop_resize)
            self._grip_widgets.append(grip)

        for edge, place_kw in specs:
            top = edge in {"n", "ne", "nw"}
            add_grip(edge, place_kw, header_color if top and header_color else bg_color)

        if header_color and header_height > 0:
            # Overlay the header-coloured portion of the left and right grips.
            for edge, place_kw in (
                ("w", {"x": 0, "y": 0, "width": g, "height": header_height}),
                ("e", {"relx": 1.0, "x": -g, "y": 0, "width": g, "height": header_height}),
            ):
                add_grip(edge, place_kw, header_color)

    def _start_resize(self, edge: str, event: tk.Event) -> None:
        self._is_resizing = True
        self._resize_edge = edge
        self._start_x = event.x_root
        self._start_y = event.y_root
        self._start_w = self.root.winfo_width()
        self._start_h = self.root.winfo_height()
        self._start_win_x = self.root.winfo_x()
        self._start_win_y = self.root.winfo_y()

    def _do_resize(self, event: tk.Event) -> None:
        if not self._is_resizing:
            return

        new_x, new_y, new_w, new_h = compute_resize_geometry(
            edge=self._resize_edge,
            dx=event.x_root - self._start_x,
            dy=event.y_root - self._start_y,
            start_w=self._start_w,
            start_h=self._start_h,
            start_win_x=self._start_win_x,
            start_win_y=self._start_win_y,
            min_width=self._cfg.settings.min_width,
            min_height=self._cfg.settings.min_height,
        )

        self.root.geometry(f"{new_w}x{new_h}+{new_x}+{new_y}")

        if self.on_resize_callback:
            # Pass new_w directly rather than letting the callback re-read
            # root.winfo_width(): immediately after geometry(), Tk hasn't
            # processed the pending configure request yet, so a re-read
            # without update_idletasks() reliably returns the *previous*
            # width (confirmed empirically in a tight resize loop).
            self.on_resize_callback(new_w)

    def _stop_resize(self, event: tk.Event) -> None:
        self._is_resizing = False
        self._resize_edge = ""

    # ── Taskbar proxy ────────────────────────

    def _create_taskbar_proxy(self) -> tk.Toplevel:
        """Create a hidden proxy window that represents the app in the taskbar.

        This is only meaningful on platforms where ``overrideredirect(True)``
        removes the window from the taskbar (primarily Windows).
        """
        proxy = tk.Toplevel(self.root)
        proxy.title(self._cfg.string("app_title"))
        proxy.geometry("1x1+-32000+-32000")
        proxy.resizable(False, False)
        proxy.protocol("WM_DELETE_WINDOW", self._on_proxy_close)
        proxy.bind("<Map>", self._proxy_restore)
        proxy.bind("<FocusIn>", self._proxy_restore)
        proxy.withdraw()
        return proxy

    def _on_proxy_close(self) -> None:
        """Handle close from the taskbar proxy (e.g. right-click → Close window)."""
        if self.on_close is not None:
            self.on_close()
        else:
            self.root.destroy()

    def _proxy_restore(self, _event: tk.Event | None = None) -> None:
        """Restore main window when the user clicks the taskbar icon."""
        if self._proxy_programmatic or not self._was_minimized:
            return
        self.bring_to_front()

    def bring_to_front(self) -> None:
        """Show the main window (restoring it if minimized) above other windows, focused."""
        if self._was_minimized:
            self._was_minimized = False
            with contextlib.suppress(tk.TclError):
                self._proxy.withdraw()
        self.root.deiconify()
        self.root.overrideredirect(True)
        # Briefly topmost so it surfaces even when "always on top" is off.
        self.root.attributes("-topmost", True)
        self.root.lift()
        self.root.focus_force()
        if not self.always_on_top:
            self.root.after_idle(lambda: self.root.attributes("-topmost", self.always_on_top))

    def minimize_window(self) -> None:
        """Minimize to taskbar via the proxy window."""
        self._was_minimized = True
        self.root.withdraw()
        self._proxy_programmatic = True
        try:
            self._proxy.deiconify()
            self._proxy.after_idle(self._proxy.iconify)
            self._proxy.after(_PROXY_SETTLE_MS, self._clear_proxy_flag)
        except tk.TclError:
            self._proxy_programmatic = False

    def _clear_proxy_flag(self) -> None:
        self._proxy_programmatic = False

    # ── Window icon ──────────────────────────

    def _apply_icon(self) -> None:
        """Set the same custom icon on the main window and the taskbar proxy.

        Without this, both show Tk's generic feather icon — the proxy is
        what actually renders in the Windows taskbar/alt-tab, so it needs
        the icon just as much as the main window does.
        """
        if not ICON_PATH.exists():
            logger.warning("Window icon not found at %s — using Tk default", ICON_PATH)
            return
        try:
            self.root.iconbitmap(default=str(ICON_PATH))
            self._proxy.iconbitmap(default=str(ICON_PATH))
        except tk.TclError:
            logger.warning("Could not apply window icon from %s", ICON_PATH)
