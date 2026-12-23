from pathlib import Path

import pytest

from fly_notes.config.validation import _validate_settings
from fly_notes.paths import APP_DIR_NAME, migrate_source_data, resolve_paths

ICON = Path("fly_notes") / "assets" / "fly_notes.ico"


@pytest.fixture
def env(tmp_path):
    """A fake install layout: exe dir, PyInstaller temp dir, %APPDATA% and home."""
    exe_dir = tmp_path / "Programs" / "FlyNotes"
    exe_dir.mkdir(parents=True)
    meipass = tmp_path / "Temp" / "_MEI12345"
    meipass.mkdir(parents=True)
    return {
        "executable": exe_dir / "FlyNotes.exe",
        "exe_dir": exe_dir,
        "meipass": meipass,
        "appdata": str(tmp_path / "Roaming"),
        "home": tmp_path / "home",
        "source_root": tmp_path / "src",
    }


def _resolve(env, frozen=True, **overrides):
    kwargs = {k: env[k] for k in ("executable", "meipass", "appdata", "home", "source_root")}
    kwargs.update(overrides)
    return resolve_paths(frozen=frozen, **kwargs)


def test_source_mode_keeps_data_in_a_dot_data_folder(env):
    paths = _resolve(env, frozen=False)
    assert paths.mode == "source"
    assert paths.data_dir == env["source_root"] / ".data"
    assert paths.tasks_file == env["source_root"] / ".data" / "tasks.json"
    assert paths.config_file == env["source_root"] / ".data" / "config.json"
    assert paths.icon_file == env["source_root"] / ICON


def test_frozen_exe_stores_data_in_appdata_not_in_temp_extraction_dir(env):
    paths = _resolve(env)
    assert paths.mode == "installed"
    assert paths.data_dir == Path(env["appdata"]) / APP_DIR_NAME
    assert paths.tasks_file == Path(env["appdata"]) / APP_DIR_NAME / "tasks.json"
    # Data must never live under the onefile extraction dir, which is deleted on exit.
    assert env["meipass"] not in paths.tasks_file.parents
    assert env["meipass"] not in paths.config_file.parents


def test_frozen_exe_reads_bundled_assets_from_meipass(env):
    paths = _resolve(env)
    assert paths.icon_file == env["meipass"] / ICON


@pytest.mark.parametrize("marker", ["config.json", "tasks.json"])
def test_portable_mode_when_data_file_sits_next_to_exe(env, marker):
    (env["exe_dir"] / marker).write_text("{}", encoding="utf-8")
    paths = _resolve(env)
    assert paths.mode == "portable"
    assert paths.data_dir == env["exe_dir"].resolve()
    assert paths.config_file == env["exe_dir"].resolve() / "config.json"


def test_missing_appdata_falls_back_to_home_roaming(env):
    paths = _resolve(env, appdata=None)
    assert paths.data_dir == env["home"] / "AppData" / "Roaming" / APP_DIR_NAME


def test_frozen_without_meipass_uses_exe_dir_for_assets(env):
    paths = _resolve(env, meipass=None)
    assert paths.icon_file == env["exe_dir"].resolve() / ICON


def test_relative_tasks_file_is_resolved_against_data_dir(env):
    paths = _resolve(env)
    assert paths.resolve_data_path("lists/work.json") == paths.data_dir / "lists" / "work.json"


def test_absolute_tasks_file_is_kept(env, tmp_path):
    target = tmp_path / "elsewhere" / "tasks.json"
    assert _resolve(env).resolve_data_path(str(target)) == target


def test_empty_tasks_file_is_rejected():
    with pytest.raises(ValueError, match=r"settings\.tasks_file"):
        _validate_settings({"tasks_file": "  "})


def test_the_icon_ships_inside_the_package():
    """The icon is package data (#100), where source mode and the spec look for it."""
    root = Path(__file__).resolve().parent.parent
    assert _resolve_real(root).icon_file.is_file()


def _resolve_real(root):
    return resolve_paths(
        frozen=False, executable=root, meipass=None, appdata=None, home=root, source_root=root
    )


# ── Moving old source-mode data into .data/ (#99) ──

OLD_DATA = [
    "tasks.json",
    "tasks.json.bak",
    "tasks.corrupt-20261201-101500.json",
    "config.json",
    "state.json",
    "fly-notes.log",
    "fly-notes.log.1",
    "tmpab12cd.tmp",
]


def _source_root(env, names):
    root = env["source_root"]
    root.mkdir()
    for name in names:
        (root / name).write_text(name, encoding="utf-8")
    return root


def test_old_data_in_the_project_folder_moves_into_dot_data(env):
    root = _source_root(env, [*OLD_DATA, "README.md", "notes.json"])
    paths = _resolve(env, frozen=False)

    moved, failed = migrate_source_data(paths, source_root=root)

    assert sorted(moved) == sorted(OLD_DATA)
    assert failed == []
    for name in OLD_DATA:
        assert not (root / name).exists()
        assert (paths.data_dir / name).read_text(encoding="utf-8") == name
    # Files the app didn't write stay where they are.
    assert (root / "README.md").exists()
    assert (root / "notes.json").exists()


def test_nothing_moves_once_dot_data_exists(env):
    root = _source_root(env, ["tasks.json"])
    paths = _resolve(env, frozen=False)
    paths.data_dir.mkdir()

    assert migrate_source_data(paths, source_root=root) == ([], [])
    assert (root / "tasks.json").exists()


def test_without_old_data_no_dot_data_folder_is_made(env):
    root = _source_root(env, ["README.md"])
    paths = _resolve(env, frozen=False)

    assert migrate_source_data(paths, source_root=root) == ([], [])
    assert not paths.data_dir.exists()


def test_the_executable_never_moves_files(env):
    (env["exe_dir"] / "tasks.json").write_text("[]", encoding="utf-8")
    paths = _resolve(env)  # portable
    assert migrate_source_data(paths, source_root=env["exe_dir"]) == ([], [])
    assert (env["exe_dir"] / "tasks.json").exists()


def test_a_file_that_cannot_be_moved_is_reported_and_left_in_place(env, monkeypatch):
    root = _source_root(env, ["tasks.json", "state.json"])
    paths = _resolve(env, frozen=False)
    real_replace = Path.replace

    def replace(self, target):
        if self.name == "state.json":
            raise PermissionError("in use")
        return real_replace(self, target)

    monkeypatch.setattr(Path, "replace", replace)

    moved, failed = migrate_source_data(paths, source_root=root)

    assert moved == ["tasks.json"]
    assert failed == ["state.json"]
    assert (root / "state.json").exists()


def test_when_dot_data_cannot_be_made_every_file_is_reported(env, monkeypatch):
    root = _source_root(env, ["tasks.json"])
    paths = _resolve(env, frozen=False)

    def mkdir(self, *args, **kwargs):
        raise PermissionError("read-only")

    monkeypatch.setattr(Path, "mkdir", mkdir)

    assert migrate_source_data(paths, source_root=root) == ([], ["tasks.json"])
    assert (root / "tasks.json").exists()
