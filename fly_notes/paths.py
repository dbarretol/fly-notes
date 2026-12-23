"""
Resolution of where Fly Notes reads its configuration and stores its data.

Three modes:

- **Source** (``uv run fly-notes`` / ``python -m fly_notes``): data lives in
  ``.data/`` in the project folder, which git ignores. Versions before 1.2.0
  wrote it to the project root; ``migrate_source_data`` moves it on the
  first start.
- **Installed executable** (PyInstaller build): user data goes to
  ``%APPDATA%\\FlyNotes``. The executable's own directory is not used for
  data because a *onefile* build runs from a temporary extraction folder
  (``sys._MEIPASS``) that is deleted when the app exits.
- **Portable executable**: if a ``config.json`` or ``tasks.json`` sits next
  to ``FlyNotes.exe``, that directory is used instead, so the app can run
  from a USB stick or a synced folder.

Bundled read-only assets (the window icon) are package data in
``fly_notes/assets/``. A frozen build carries them under ``sys._MEIPASS``.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

APP_DIR_NAME = "FlyNotes"
CONFIG_FILENAME = "config.json"
TASKS_FILENAME = "tasks.json"
LOG_FILENAME = "fly-notes.log"
SOURCE_DATA_DIRNAME = ".data"
ICON_FILENAME = "fly_notes.ico"

_PACKAGE_DIR = Path(__file__).resolve().parent
_SOURCE_ROOT = _PACKAGE_DIR.parent

# What older versions wrote to the project root in source mode, and the app still
# writes to its data folder: tasks, backups, quarantined copies, window state, the
# log and the temporary files of an interrupted save (``tempfile.mkstemp``).
_SOURCE_DATA_PATTERNS = (
    TASKS_FILENAME,
    TASKS_FILENAME + ".bak",
    "tasks.corrupt-*.json",
    CONFIG_FILENAME,
    "state.json",
    LOG_FILENAME + "*",
    "tmp*.tmp",
)


@dataclass(frozen=True)
class AppPaths:
    """Resolved locations for one run of the app."""

    mode: str  # "source" | "installed" | "portable"
    data_dir: Path
    assets_dir: Path  # folder holding the bundled icon

    @property
    def config_file(self) -> Path:
        return self.data_dir / CONFIG_FILENAME

    @property
    def tasks_file(self) -> Path:
        return self.data_dir / TASKS_FILENAME

    @property
    def log_file(self) -> Path:
        return self.data_dir / LOG_FILENAME

    @property
    def icon_file(self) -> Path:
        return self.assets_dir / ICON_FILENAME

    def resolve_data_path(self, value: str) -> Path:
        """Resolve a user-supplied path: relative paths are taken from ``data_dir``."""
        path = Path(os.path.expandvars(os.path.expanduser(value)))
        return path if path.is_absolute() else self.data_dir / path


def resolve_paths(
    *,
    frozen: bool,
    executable: Path,
    meipass: Path | None,
    appdata: str | None,
    home: Path,
    source_root: Path = _SOURCE_ROOT,
) -> AppPaths:
    """Pure path resolution, with every environment input passed explicitly."""
    if not frozen:
        return AppPaths(
            mode="source",
            data_dir=source_root / SOURCE_DATA_DIRNAME,
            assets_dir=source_root / "fly_notes" / "assets",
        )

    exe_dir = executable.resolve().parent
    # The spec bundles the icon at the same place inside the build: fly_notes/assets/.
    assets_dir = (meipass if meipass is not None else exe_dir) / "fly_notes" / "assets"

    if (exe_dir / CONFIG_FILENAME).exists() or (exe_dir / TASKS_FILENAME).exists():
        return AppPaths(mode="portable", data_dir=exe_dir, assets_dir=assets_dir)

    base = Path(appdata) if appdata else home / "AppData" / "Roaming"
    return AppPaths(mode="installed", data_dir=base / APP_DIR_NAME, assets_dir=assets_dir)


def migrate_source_data(
    paths: AppPaths, source_root: Path = _SOURCE_ROOT
) -> tuple[list[str], list[str]]:
    """Move data that an older version left in the project root into ``.data/``.

    Runs only in source mode and only while ``.data/`` doesn't exist yet, so it
    happens once. Returns the names moved and the names that couldn't be moved;
    those stay where they were. It runs before logging is set up, because the log
    file itself goes into ``.data/``, so the caller logs the result.
    """
    if paths.mode != "source" or paths.data_dir.exists():
        return [], []
    found = sorted(
        {path for pattern in _SOURCE_DATA_PATTERNS for path in source_root.glob(pattern)}
    )
    found = [path for path in found if path.is_file()]
    if not found:
        return [], []
    moved: list[str] = []
    failed: list[str] = []
    try:
        paths.data_dir.mkdir(parents=True)
    except OSError:
        return [], [path.name for path in found]
    for path in found:
        try:
            path.replace(paths.data_dir / path.name)
        except OSError:
            failed.append(path.name)
        else:
            moved.append(path.name)
    return moved, failed


def current_paths() -> AppPaths:
    """Resolve paths for the running process."""
    meipass = getattr(sys, "_MEIPASS", None)
    return resolve_paths(
        frozen=bool(getattr(sys, "frozen", False)),
        executable=Path(sys.executable),
        meipass=Path(meipass) if meipass else None,
        appdata=os.environ.get("APPDATA"),
        home=Path.home(),
    )


APP_PATHS = current_paths()
