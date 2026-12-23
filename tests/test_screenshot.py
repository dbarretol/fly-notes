"""Tests for scripts/screenshot.py, which regenerates the README screenshot (#94)."""

import importlib.util
import json
import struct
import sys
import zlib
from pathlib import Path

import pytest

from fly_notes.config import load_config
from fly_notes.paths import AppPaths

_PATH = Path(__file__).resolve().parent.parent / "scripts" / "screenshot.py"
_spec = importlib.util.spec_from_file_location("screenshot", _PATH)
assert _spec is not None
assert _spec.loader is not None
screenshot = importlib.util.module_from_spec(_spec)
sys.modules["screenshot"] = screenshot
_spec.loader.exec_module(screenshot)


def _decode_png(data: bytes) -> tuple[int, int, bytes]:
    """Width, height and filtered RGB rows of a PNG made by png_bytes."""
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    pos, chunks = 8, {}
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        kind = data[pos + 4 : pos + 8]
        body = data[pos + 8 : pos + 8 + length]
        (crc,) = struct.unpack(">I", data[pos + 8 + length : pos + 12 + length])
        assert crc == zlib.crc32(kind + body)
        chunks[kind] = chunks.get(kind, b"") + body
        pos += 12 + length
    width, height, depth, color_type = struct.unpack(">IIBB", chunks[b"IHDR"][:10])
    assert (depth, color_type) == (8, 2)
    assert b"IEND" in chunks
    return width, height, zlib.decompress(chunks[b"IDAT"])


def test_png_bytes_turns_bgra_into_rgb_rows():
    # 2x2 pixels, BGRA: blue, green / red, white.
    bgra = bytes([255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 255, 255])
    width, height, raw = _decode_png(screenshot.png_bytes(2, 2, bgra))
    assert (width, height) == (2, 2)
    first_row = b"\x00" + bytes([0, 0, 255, 0, 255, 0])
    second_row = b"\x00" + bytes([255, 0, 0, 255, 255, 255])
    assert raw == first_row + second_row


def test_sample_data_keeps_the_tasks_file_in_the_temporary_folder(tmp_path):
    config_file = screenshot.write_sample_data(tmp_path, "dark")
    paths = AppPaths(mode="source", data_dir=tmp_path, assets_dir=tmp_path)

    cfg = load_config(config_file=config_file, paths=paths)

    assert Path(cfg.settings.tasks_file) == tmp_path / "tasks.json"
    assert cfg.settings.theme == "dark"
    assert cfg.transparency.inactive == 1.0
    tasks = json.loads((tmp_path / "tasks.json").read_text(encoding="utf-8"))
    assert [t["text"] for t in tasks] == [text for text, _ in screenshot.SAMPLE_TASKS]
    assert sum(t["completed"] for t in tasks) == 2


@pytest.mark.gui
def test_take_screenshot_saves_the_window_as_a_png(tmp_path):
    output = tmp_path / "shot.png"

    width, height = screenshot.take_screenshot(output)

    assert (width, height) == (screenshot.WIDTH, screenshot.HEIGHT)
    decoded_width, decoded_height, raw = _decode_png(output.read_bytes())
    assert (decoded_width, decoded_height) == (width, height)
    assert len(raw) == height * (1 + width * 3)
    # Not a blank capture: the window has text, borders and a background.
    assert len(set(raw)) > 10
