import logging
import sys
from logging.handlers import RotatingFileHandler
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


# -- Log file (#92) --


def _close(handlers):
    for handler in handlers:
        handler.close()


def test_logs_go_to_a_rotating_file_in_the_data_folder(tmp_path):
    log_file = tmp_path / "new folder" / "fly-notes.log"
    handlers = __main__._log_handlers(log_file)
    try:
        (file_handler,) = [h for h in handlers if isinstance(h, RotatingFileHandler)]
        assert file_handler.baseFilename == str(log_file)
        assert file_handler.maxBytes == 256 * 1024
        assert file_handler.backupCount == 2
        file_handler.emit(logging.makeLogRecord({"msg": "hello", "levelno": logging.WARNING}))
        file_handler.flush()
        assert "hello" in log_file.read_text(encoding="utf-8")
    finally:
        _close(handlers)


def test_without_a_console_only_the_file_is_used(tmp_path, monkeypatch):
    monkeypatch.setattr(__main__.sys, "stderr", None)
    handlers = __main__._log_handlers(tmp_path / "fly-notes.log")
    try:
        assert [type(h) for h in handlers] == [RotatingFileHandler]
    finally:
        _close(handlers)


def test_a_log_file_that_cannot_be_created_is_skipped(tmp_path, monkeypatch):
    blocker = tmp_path / "not a folder"
    blocker.write_text("", encoding="utf-8")
    monkeypatch.setattr(__main__.sys, "stderr", None)
    handlers = __main__._log_handlers(blocker / "fly-notes.log")
    assert [type(h) for h in handlers] == [logging.NullHandler]
