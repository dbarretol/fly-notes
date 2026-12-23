"""Regenerate the README screenshot, ``docs/images/fly-notes.png``.

    uv run python scripts/screenshot.py            # light theme
    uv run python scripts/screenshot.py --dark     # also docs/images/fly-notes-dark.png

The app runs on sample tasks in a temporary data folder, never on your own
``tasks.json``, at a fixed size. The window is captured with ``PrintWindow``,
which also works for Fly Notes' layered (translucent) window, and saved as a
PNG. Like the app, the script is DPI aware, so text is drawn at the main
display's scaling: the README picture was taken at 125 %. Keep the mouse
pointer away from the window while it is open: a hovered row would show its
delete button in the picture.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import struct
import sys
import tempfile
import time
import tkinter as tk
import zlib
from ctypes import wintypes
from pathlib import Path

from fly_notes.config import load_config
from fly_notes.model.task import Task
from fly_notes.paths import APP_PATHS, AppPaths
from fly_notes.ui.app import FlyNotesApp

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "docs" / "images"

WIDTH, HEIGHT = 360, 600
# Away from the screen corner, where the taskbar or a notification could overlap it.
POSITION = (80, 80)

SAMPLE_TASKS = [
    ("Review the pull request for the release", False),
    ("Book the dentist appointment", False),
    ("Draft the quarterly update: wins, numbers, and the two open risks", False),
    ("Water the plants", False),
    ("Pay the electricity bill", True),
    ("Reply to the team thread", True),
]


def write_sample_data(folder: Path, theme: str) -> Path:
    """Write ``config.json`` and ``tasks.json`` into *folder*; return the config file."""
    tasks = [Task.new(text, completed=done).to_dict() for text, done in SAMPLE_TASKS]
    (folder / "tasks.json").write_text(json.dumps(tasks, indent=2), encoding="utf-8")
    config = {
        "settings": {
            "theme": theme,
            "tasks_file": "tasks.json",  # taken from the data folder: the temporary one
            "default_width": WIDTH,
            "default_height": HEIGHT,
        },
        # The window fades when it loses focus; the picture shows it fully opaque.
        "transparency": {"inactive": 1.0},
    }
    config_file = folder / "config.json"
    config_file.write_text(json.dumps(config, indent=2), encoding="utf-8")
    return config_file


def png_bytes(width: int, height: int, bgra: bytes) -> bytes:
    """Encode top-down 32-bit BGRA pixels as an 8-bit RGB PNG."""
    stride = width * 4
    rows = []
    for y in range(height):
        pixels = bgra[y * stride : (y + 1) * stride]
        rgb = bytearray(width * 3)
        rgb[0::3] = pixels[2::4]
        rgb[1::3] = pixels[1::4]
        rgb[2::3] = pixels[0::4]
        rows.append(b"\x00" + bytes(rgb))  # filter type 0 for every row

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"".join(rows), 9))
        + chunk(b"IEND", b"")
    )


class _BitmapInfoHeader(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


_GA_ROOT = 2
_PW_RENDERFULLCONTENT = 2  # also draws layered and DirectComposition content


def capture_window(widget: tk.Misc) -> tuple[int, int, bytes]:
    """The top-level window of *widget* as (width, height, top-down BGRA pixels)."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    handle = wintypes.HANDLE
    user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.GetAncestor.restype = wintypes.HWND
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    gdi32.SelectObject.argtypes = [wintypes.HDC, handle]
    gdi32.SelectObject.restype = handle
    gdi32.GetDIBits.argtypes = [
        wintypes.HDC,
        wintypes.HBITMAP,
        wintypes.UINT,
        wintypes.UINT,
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.UINT,
    ]
    gdi32.DeleteObject.argtypes = [handle]
    gdi32.DeleteDC.argtypes = [wintypes.HDC]

    hwnd = user32.GetAncestor(widget.winfo_id(), _GA_ROOT)
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    width, height = rect.right - rect.left, rect.bottom - rect.top

    screen_dc = user32.GetDC(None)
    memory_dc = gdi32.CreateCompatibleDC(screen_dc)
    bitmap = gdi32.CreateCompatibleBitmap(screen_dc, width, height)
    previous = gdi32.SelectObject(memory_dc, bitmap)
    try:
        if not user32.PrintWindow(hwnd, memory_dc, _PW_RENDERFULLCONTENT):
            raise OSError(ctypes.get_last_error(), "PrintWindow failed")
        info = _BitmapInfoHeader(
            biSize=ctypes.sizeof(_BitmapInfoHeader),
            biWidth=width,
            biHeight=-height,  # negative: rows top to bottom
            biPlanes=1,
            biBitCount=32,
        )
        pixels = ctypes.create_string_buffer(width * height * 4)
        if not gdi32.GetDIBits(memory_dc, bitmap, 0, height, pixels, ctypes.byref(info), 0):
            raise OSError(ctypes.get_last_error(), "GetDIBits failed")
        return width, height, pixels.raw
    finally:
        gdi32.SelectObject(memory_dc, previous)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(memory_dc)
        user32.ReleaseDC(None, screen_dc)


def take_screenshot(output: Path, theme: str = "light") -> tuple[int, int]:
    """Open the app on sample tasks, save the window as *output*; return its size."""
    with tempfile.TemporaryDirectory(prefix="fly-notes-screenshot-") as tmp:
        folder = Path(tmp)
        config_file = write_sample_data(folder, theme)
        paths = AppPaths(mode="source", data_dir=folder, assets_dir=APP_PATHS.assets_dir)
        cfg = load_config(config_file=config_file, paths=paths)
        if Path(cfg.settings.tasks_file).parent != folder:
            raise RuntimeError(f"refusing to run on {cfg.settings.tasks_file}")

        root = tk.Tk()
        root.withdraw()
        try:
            app = FlyNotesApp(root, cfg)
            root.geometry(f"{WIDTH}x{HEIGHT}+{POSITION[0]}+{POSITION[1]}")
            root.deiconify()
            root.update()
            time.sleep(0.4)  # let the window finish drawing and any fade settle
            root.update()
            width, height, pixels = capture_window(root)
            app.manager.flush()
        finally:
            root.destroy()

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(png_bytes(width, height, pixels))
    return width, height


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Regenerate the README screenshot.")
    parser.add_argument("--dark", action="store_true", help="also save fly-notes-dark.png")
    parser.add_argument("--out", type=Path, default=IMAGES, help="folder for the PNG files")
    args = parser.parse_args(argv)

    if sys.platform != "win32":
        parser.error("needs Windows (PrintWindow)")
    # The same DPI mode as the app (fly_notes/__main__.py), before any Tk window exists.
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
    shots = [("light", "fly-notes.png")]
    if args.dark:
        shots.append(("dark", "fly-notes-dark.png"))
    for theme, name in shots:
        width, height = take_screenshot(args.out / name, theme)
        print(f"{args.out / name} ({width}x{height})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
