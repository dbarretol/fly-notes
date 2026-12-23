# Notes for coding agents

Fly Notes is a small Python + Tkinter task widget for Windows. It has no third-party
runtime dependencies.

## Tooling

- Use [uv](https://docs.astral.sh/uv/) as the package and virtual environment manager.
- Run the app: `uv run fly-notes`
- Lint and format: `uv run ruff check .` and `uv run ruff format .` (line length 100)
- Type check: `uv run pyright` (checks `fly_notes/`, `scripts/` and `tests/` as Windows code)
- Tests: `uv run pytest` (`-m "not gui"` skips the ones that open Tk windows). One test file per
  module; shared fixtures (`cfg`, `root`, `app_window`) live in `tests/conftest.py`.
- Build the executable: `uv run pyinstaller packaging/FlyNotes.spec --clean`
- Regenerate the app icon (`fly_notes/assets/fly_notes.ico`):
  `powershell -NoProfile -File scripts/make_icon.ps1`
- Regenerate the README screenshot (`docs/images/fly-notes.png`):
  `uv run python scripts/screenshot.py` (`--dark` adds the dark theme). It uses sample tasks in a
  temporary folder; keep the mouse pointer off the window while it runs.
- Reference docs live in `docs/`: `configuration.md`, `architecture.md` and `development.md`.

## Conventions

- Code, comments, commits, issues and pull requests are in English.
- Branches: `feat/*`, `fix/*`, `refactor/*`, `perf/*`, `docs/*` and `chore/*` branch off
  `dev` and go back to it through a pull request. `main` only receives release pull requests
  from `dev`. Rulesets enforce this: `main` and `dev` take no direct or force pushes and need
  the `Lint` and `Tests (Windows)` checks, and `v*` tags can't be moved or deleted
  ([docs/development.md](docs/development.md#repository-rules)).
- Imports go at the top of the file (ruff `PLC0415`). The only exceptions are the
  Windows-only `ctypes` imports inside a `try` that falls back when they fail; they carry
  a `# noqa: PLC0415` with the reason.
- Record user-visible changes under `[Unreleased]` in `CHANGELOG.md`.
- Releases are published by pushing a `vX.Y.Z` tag on `main` (`.github/workflows/release.yml`).
  The tag must match the version in `pyproject.toml`, and `CHANGELOG.md` must have its section.
- `tasks.json`, `config.json` and `state.json` hold personal data. Never commit them, and use a
  temporary or portable data folder when running the app for tests. From source, the app keeps
  its data in the gitignored `.data/` folder.
