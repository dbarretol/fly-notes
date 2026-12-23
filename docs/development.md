# Development

```powershell
uv sync --extra dev                  # pytest, pytest-cov, ruff, pyright, pyinstaller
uv run pytest                        # test suite
uv run pytest -m "not gui"           # only the tests that need no display
uv run pytest --cov=fly_notes --cov-report=term-missing
uv run ruff check .                  # lint
uv run ruff format .                 # format
uv run pyright                       # type check
```

Project layout:

```
fly-notes/
├── fly_notes/
│   ├── __main__.py            # Startup: DPI awareness, logging, single-instance check, Tk root
│   │                          # (also the PyInstaller entry script)
│   ├── config/                # Typed AppConfig from the defaults and config.json
│   │   ├── defaults.py        # Every key and its default (DEFAULT_CONFIG)
│   │   ├── themes.py          # Colour presets and font fallbacks
│   │   ├── validation.py      # Checks per section, contrast warnings
│   │   ├── model.py           # AppConfig and one dataclass per section
│   │   └── loader.py          # default_config(), load_config(): merge and repair
│   ├── colors.py              # Hex colour parsing, alpha blending, contrast
│   ├── paths.py               # Where the data folder is (.data/ when run from source)
│   ├── model/                 # No Tkinter
│   │   ├── task.py            # Task record and its tasks.json format
│   │   ├── store.py           # TaskManager: tasks, undo, debounced atomic saving
│   │   └── reorder.py         # Drag-and-drop reorder decisions
│   ├── ui/                    # Tkinter widgets
│   │   ├── app.py             # FlyNotesApp: builds the window and wires everything up
│   │   ├── header.py          # Title bar: pin, minimize, close
│   │   ├── entry.py           # New-task input
│   │   ├── task_list.py       # Scrollable, grouped list of rows
│   │   ├── task_item.py       # One task row
│   │   ├── inline_editor.py   # Wrapping editor shown while a task is edited
│   │   ├── checkbox.py        # Canvas-drawn checkbox
│   │   ├── footer.py          # Status, "Clear completed", undo notice
│   │   ├── link.py            # Text link (footer, "Show N more")
│   │   ├── icons.py           # Header and delete icons (Segoe Fluent Icons / MDL2 Assets)
│   │   └── drawing.py         # Rounded rectangles
│   ├── assets/fly_notes.ico   # App icon (window, taskbar and .exe), shipped as package data
│   └── platform/              # Windows-specific
│       ├── window_controller.py  # Borderless drag/resize + taskbar proxy
│       ├── window_state.py    # state.json: geometry, always on top, monitor checks
│       ├── window_frame.py    # Windows 11 rounded corners and shadow (DWM)
│       └── single_instance.py # One running copy per tasks file (Windows named mutex)
├── tests/                     # pytest suite, one file per module; shared fixtures in conftest.py
├── docs/                      # Configuration, architecture and this guide; images/ has the screenshot
├── AGENTS.md                  # Notes for coding agents and contributors
├── .github/                   # CI and release workflows, Dependabot, PR template
├── scripts/release_notes.py   # Release notes from CHANGELOG.md (used by the release workflow)
├── scripts/make_icon.ps1      # Draws fly_notes/assets/fly_notes.ico (16–256 px)
├── scripts/screenshot.py      # Regenerates docs/images/fly-notes.png
├── packaging/FlyNotes.spec    # PyInstaller build spec
├── CHANGELOG.md
├── LICENSE
└── pyproject.toml
```

## Branches and pull requests

```mermaid
flowchart LR
    feat["feat/* · fix/* · refactor/* · perf/* · docs/* · chore/*"] -- "pull request<br/>(CI must pass)" --> dev
    dev -- "release pull request<br/>+ tag vX.Y.Z" --> main
```

- Work happens on short-lived branches, opened as pull requests against `dev`.
- `main` only receives releases from `dev`.
- GitHub Actions ([`ci.yml`](../.github/workflows/ci.yml)) runs ruff and pyright on Ubuntu and
  the test suite on Windows for every pull request and push to `dev` and `main`.
- On every push to `main`, once those checks pass, CI also builds `FlyNotes.exe` and uploads it
  with its SHA-256 as a workflow artifact, kept for 30 days.
- Dependabot ([`dependabot.yml`](../.github/dependabot.yml)) opens weekly pull requests against
  `dev` to update the GitHub Actions and the development tools in `uv.lock`. It also raises
  alerts for vulnerable dependencies and opens security fixes; GitHub sends those against
  `main`, so retarget them to `dev`.
- CodeQL (GitHub's default setup) scans the Python code and the workflows on every pull
  request and push, and weekly.

### Repository rules

Two rulesets apply to everyone, administrators included:

- **Protect main and dev**: changes only through a pull request (no review required), with
  the `Lint` and `Tests (Windows)` checks passing. Force pushes and deletion are blocked.
- **Protect release tags**: a `v*` tag can be created, but never moved or deleted. A wrong
  release is fixed with a new version.
- User-visible changes go in the `[Unreleased]` section of [CHANGELOG.md](../CHANGELOG.md).

## Updating the screenshot

`docs/images/fly-notes.png` is made by a script, so it can be redone when the design changes:

```powershell
uv run python scripts/screenshot.py          # add --dark for fly-notes-dark.png too
```

It opens Fly Notes on sample tasks in a temporary data folder (never your own `tasks.json`) at
360 × 600 px and captures the window. Text follows the main display's scaling; the current
picture was taken at 125 %. Keep the mouse pointer off the window while it is open.

## Building the .exe

```powershell
uv run pyinstaller packaging/FlyNotes.spec --clean
```

The output is `dist/FlyNotes.exe`, a PyInstaller *onefile* build. It unpacks itself to a
temporary folder on every launch, which is why it keeps its data in `%APPDATA%\FlyNotes` (or
next to the `.exe` in portable mode), never in that temporary folder. Its entry script is
`fly_notes/__main__.py`, and the icon comes from `fly_notes/assets/`.

## Publishing a release

1. Move `[Unreleased]` in `CHANGELOG.md` to a `## [X.Y.Z] - date` section, and set the same
   version in `pyproject.toml`.
2. Merge the release pull request from `dev` into `main`.
3. Tag the merge commit and push the tag:

   ```powershell
   git tag -a vX.Y.Z -m "Fly Notes X.Y.Z"
   git push origin vX.Y.Z
   ```

The [`release.yml`](../.github/workflows/release.yml) workflow then checks that the tag is on
`main`, matches the version in `pyproject.toml` and has a `CHANGELOG.md` section. It runs the
tests, builds `FlyNotes.exe` and publishes a GitHub Release with the `.exe`, its SHA-256 file
and that section as notes ([`scripts/release_notes.py`](../scripts/release_notes.py)).

It runs as two jobs. `build` checks, tests and builds with a read-only token and no cache.
`publish`, the only job allowed to write, runs no project code: it checks the checksum, adds a
[build provenance attestation](https://docs.github.com/en/actions/security-for-github-actions/using-artifact-attestations/using-artifact-attestations-to-establish-provenance-for-builds)
for `FlyNotes.exe` and creates the release. Actions in both workflows are pinned by commit SHA,
with the version in a comment; Dependabot keeps them up to date.
