"""window_frame: rounded corners and shadow on Windows 11 (#143)."""

import logging
import sys
import tkinter as tk

import pytest

from fly_notes.platform import window_frame
from fly_notes.platform.window_frame import round_corners


@pytest.fixture
def frame_calls(monkeypatch):
    """Fake the Win32 calls; returns the handles asked to round."""
    calls = []
    monkeypatch.setattr(window_frame, "_frame_handle", lambda _w: 1234)

    def set_preference(hwnd):
        calls.append(hwnd)
        return 0

    monkeypatch.setattr(window_frame, "_set_corner_preference", set_preference)
    return calls


def test_rounds_the_frame_window(root, frame_calls):
    assert round_corners(root) is True
    assert frame_calls == [1234]


def test_refused_request_keeps_square_corners_and_logs(root, monkeypatch, caplog):
    monkeypatch.setattr(window_frame, "_frame_handle", lambda _w: 1234)
    monkeypatch.setattr(window_frame, "_set_corner_preference", lambda _h: -2147024809)
    with caplog.at_level(logging.DEBUG, logger=window_frame.__name__):
        assert round_corners(root) is False
    assert "0x80070057" in caplog.text


def test_window_without_a_frame_yet_is_left_alone(root, monkeypatch, frame_calls):
    monkeypatch.setattr(window_frame, "_frame_handle", lambda _w: 0)
    assert round_corners(root) is False
    assert frame_calls == []


def test_missing_dwm_is_not_an_error(root, monkeypatch):
    def fail(_w):
        raise OSError("no dwmapi")

    monkeypatch.setattr(window_frame, "_frame_handle", fail)
    assert round_corners(root) is False


def test_does_nothing_outside_windows(root, monkeypatch, frame_calls):
    monkeypatch.setattr(sys, "platform", "linux")
    assert round_corners(root) is False
    assert frame_calls == []


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_real_call_on_a_frameless_window_does_not_raise(root):
    win = tk.Toplevel(root)
    try:
        win.overrideredirect(True)
        win.geometry("120x80+0+0")
        win.update()
        assert isinstance(round_corners(win), bool)
    finally:
        win.destroy()
