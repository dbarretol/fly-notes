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


def test_configure_logging_writes_to_the_log_file(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(__main__.logging, "basicConfig", lambda **kwargs: seen.update(kwargs))
    __main__._configure_logging(tmp_path / "fly-notes.log")
    files = [h for h in seen["handlers"] if isinstance(h, RotatingFileHandler)]
    try:
        assert seen["level"] == logging.INFO
        assert [h.baseFilename for h in files] == [str(tmp_path / "fly-notes.log")]
    finally:
        for handler in seen["handlers"]:
            handler.close()


def test_main_builds_the_app_reports_config_problems_and_shows_the_window(monkeypatch):
    """The normal start, with the window, the instance guard and the app replaced (#95)."""
    calls = []
    cfg = SimpleNamespace(settings=SimpleNamespace(tasks_file="C:/data/tasks.json"))

    def load_config(problems):
        problems.append("settings.theme: bad")
        return cfg

    class Guard:
        def __init__(self, key):
            calls.append(("guard", key == __main__.instance_key("C:/data/tasks.json")))

        def acquire(self):
            return True

        def release(self):
            pass

        def show_requested(self):
            return False

    class Root:
        def withdraw(self):
            calls.append("withdraw")

        def deiconify(self):
            calls.append("deiconify")

        def mainloop(self):
            calls.append("mainloop")

    class App:
        def __init__(self, root, config):
            calls.append(("app", config is cfg))
            self.manager = SimpleNamespace(flush=lambda: None)

        def listen_for_activation(self, show_requested):
            calls.append("listen")

        def report_config_problems(self, problems):
            calls.append(("problems", problems))

    exit_hooks = []
    monkeypatch.setattr(__main__, "migrate_source_data", lambda paths: ([], []))
    monkeypatch.setattr(__main__, "_configure_logging", lambda: None)
    monkeypatch.setattr(__main__, "_configure_platform", lambda: None)
    monkeypatch.setattr(__main__, "load_config", load_config)
    monkeypatch.setattr(__main__, "SingleInstance", Guard)
    monkeypatch.setattr(__main__.tk, "Tk", Root)
    monkeypatch.setattr(__main__, "FlyNotesApp", App)
    monkeypatch.setattr(__main__.atexit, "register", exit_hooks.append)

    __main__.main()

    assert calls == [
        ("guard", True),
        "withdraw",
        ("app", True),
        "listen",
        ("problems", ["settings.theme: bad"]),
        "deiconify",
        "mainloop",
    ]
    # The instance lock is released and pending saves are flushed at exit.
    assert len(exit_hooks) == 2


def test_main_logs_the_data_it_moved_out_of_the_project_folder(monkeypatch, caplog):
    """The move into .data/ (#99) runs before logging exists, so main logs its result."""

    class Stop(Exception):
        pass

    def load_config(problems):
        raise Stop

    order = []
    monkeypatch.setattr(
        __main__,
        "migrate_source_data",
        lambda paths: order.append("migrate") or (["tasks.json", "state.json"], ["config.json"]),
    )
    monkeypatch.setattr(__main__, "_configure_logging", lambda: order.append("logging"))
    monkeypatch.setattr(__main__, "_configure_platform", lambda: None)
    monkeypatch.setattr(__main__, "load_config", load_config)

    with caplog.at_level(logging.INFO, logger=__main__.__name__), pytest.raises(Stop):
        __main__.main()

    assert order == ["migrate", "logging"]
    assert "Moved tasks.json, state.json from the project folder" in caplog.text
    assert "Could not move config.json" in caplog.text
