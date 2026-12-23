import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from fly_notes import __main__


@pytest.mark.parametrize("error", [None, AttributeError, OSError])
def test_windows_startup_requests_system_dpi_awareness(monkeypatch, error):
    # Don't modify the real test process's DPI awareness or need a Tk window.
    set_dpi_awareness = Mock(side_effect=error)
    ctypes = SimpleNamespace(
        windll=SimpleNamespace(shcore=SimpleNamespace(SetProcessDpiAwareness=set_dpi_awareness))
    )
    monkeypatch.setitem(sys.modules, "ctypes", ctypes)
    monkeypatch.setattr(__main__, "sys", SimpleNamespace(platform="win32"))

    __main__._configure_platform()

    set_dpi_awareness.assert_called_once_with(1)
