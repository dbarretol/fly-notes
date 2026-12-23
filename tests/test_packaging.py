import tomllib
from pathlib import Path

import fly_notes
from fly_notes.__main__ import main

ROOT = Path(__file__).resolve().parent.parent


def test_version_matches_pyproject():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert fly_notes.__version__ == pyproject["project"]["version"]


def test_console_script_points_at_package_main():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["scripts"]["fly-notes"] == "fly_notes.__main__:main"
    assert callable(main)


def test_every_subpackage_is_found_by_the_build():
    """A package listed by hand (as before #96) was missing from the wheel until added."""
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    setuptools_cfg = pyproject["tool"]["setuptools"]
    assert "packages" not in setuptools_cfg or "find" in setuptools_cfg["packages"]
    assert setuptools_cfg["packages"]["find"]["include"] == ["fly_notes*"]
    # Discovery only finds folders with an __init__.py.
    for folder in (ROOT / "fly_notes").rglob("*"):
        if folder.is_dir() and folder.name != "__pycache__" and any(folder.glob("*.py")):
            assert (folder / "__init__.py").is_file(), folder


def test_build_spec_and_license_are_present():
    assert (ROOT / "packaging" / "FlyNotes.spec").is_file()
    assert (ROOT / "LICENSE").read_text(encoding="utf-8").startswith("MIT License")
