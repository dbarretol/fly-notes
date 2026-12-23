"""
Fly Notes — lightweight floating task widget.

Entry point: configures the platform, creates the root window and launches
the app. Run with ``python -m fly_notes`` or the ``fly-notes`` console script
(``uv run fly-notes`` from a source checkout). It is also the PyInstaller entry script.
"""

import atexit
import logging
import sys
import tkinter as tk
from logging.handlers import RotatingFileHandler
from pathlib import Path

from fly_notes import __version__
from fly_notes.config import load_config
from fly_notes.paths import APP_PATHS, migrate_source_data
from fly_notes.platform.single_instance import SingleInstance, instance_key
from fly_notes.ui.app import FlyNotesApp


def _configure_platform() -> None:
    """Platform-specific setup. MUST run before any Tk window is created."""
    if sys.platform == "win32":
        try:
            import ctypes  # noqa: PLC0415 -- Windows-only, inside the guard

            # 1 = system aware: sharp on the main display; Windows stretches (and blurs)
            # the window on a monitor with another scaling. Per-monitor awareness (2) would
            # need every font and pixel size rebuilt on WM_DPICHANGED, which Tk 8.6 doesn't
            # do, so the window would just stay the wrong size there (#66, README).
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (ImportError, AttributeError, OSError):
            pass


# The log file rotates at about 256 KB and keeps two old copies (fly-notes.log.1, .2).
_LOG_MAX_BYTES = 256 * 1024
_LOG_BACKUPS = 2


def _log_handlers(log_file: Path) -> list[logging.Handler]:
    """A rotating handler for *log_file*, plus ``stderr`` when there is one.

    The windowed ``.exe`` has no console (``sys.stderr`` is ``None``), so the
    file is the only place its warnings end up. A log file that can't be
    created is skipped: logging must never stop the app from starting.
    """
    handlers: list[logging.Handler] = []
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    try:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(
            RotatingFileHandler(
                log_file,
                maxBytes=_LOG_MAX_BYTES,
                backupCount=_LOG_BACKUPS,
                encoding="utf-8",
                delay=True,
            )
        )
    except OSError:
        pass
    return handlers or [logging.NullHandler()]


def _configure_logging(log_file: Path = APP_PATHS.log_file) -> None:
    """Bootstrap application-wide logging to *log_file* (and the console, if any)."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=_log_handlers(log_file),
    )


def main() -> None:
    """Application bootstrap."""
    # Before logging: the log file goes into the data folder this may create.
    moved, not_moved = migrate_source_data(APP_PATHS)
    _configure_logging()
    _configure_platform()
    log = logging.getLogger(__name__)
    if moved:
        log.info("Moved %s from the project folder to %s", ", ".join(moved), APP_PATHS.data_dir)
    if not_moved:
        log.warning("Could not move %s to %s", ", ".join(not_moved), APP_PATHS.data_dir)

    config_problems: list[str] = []
    cfg = load_config(problems=config_problems)

    # One instance per tasks file: a second launch brings the first to the front.
    guard = SingleInstance(instance_key(cfg.settings.tasks_file))
    if not guard.acquire():
        if guard.notify_existing():
            log.info("Fly Notes is already running; brought it to the front")
        else:
            log.warning("Fly Notes is already running; could not bring it to the front")
        return
    atexit.register(guard.release)

    root = tk.Tk()
    root.withdraw()

    log.info("Fly Notes %s starting", __version__)
    app = FlyNotesApp(root, cfg)
    app.listen_for_activation(guard.show_requested)
    app.report_config_problems(config_problems)
    # Safety net: persist any change still waiting on the save debounce if the
    # process exits by a path that bypasses the app's close handler.
    atexit.register(app.manager.flush)
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    main()
