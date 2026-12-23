# Fly Notes

[![CI](https://github.com/dbarretol/fly-notes/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/dbarretol/fly-notes/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/dbarretol/fly-notes)](https://github.com/dbarretol/fly-notes/releases/latest)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
![Platform: Windows](https://img.shields.io/badge/platform-Windows%2011-0078D6)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**A small floating to-do list for Windows that stays out of your way.**

Fly Notes is a borderless task widget that sits on top of your other windows. It fades when you
are working elsewhere and keeps your list in a plain local JSON file, with no account, no cloud
and no telemetry. It is written in Python with Tkinter, with no third-party runtime
dependencies, and ships as a single `.exe`.

<p align="center">
  <img src="docs/images/fly-notes.png" width="330"
       alt="Fly Notes window, warm paper with a yellow header band and ink-blue check marks: a header with the always-on-top pin, the new-task field, a 'To do' section with four tasks (one wrapping onto two lines), a 'Done' section with two struck-through tasks, and a footer reading '2 of 6 done' with a 'Clear completed' link">
</p>

## Contents

- [Features](#features)
- [Getting started](#getting-started)
- [Using Fly Notes](#using-fly-notes)
- [Configuration](#configuration)
- [Where your data lives](#where-your-data-lives)
- [How it works](#how-it-works)
- [Development](#development)
- [Platform notes and limitations](#platform-notes-and-limitations)
- [Roadmap and changelog](#roadmap-and-changelog)
- [License](#license)

## Features

**A window that floats, not one that gets in the way**

- Borderless widget that stays **always on top** by default. The pin in the header or
  `Ctrl+T` turns this off and on, and the choice is remembered.
- **Fades** to a translucent state shortly after it loses focus, and comes back fully opaque
  when you return.
- Move it by dragging the header, and **resize it from any edge or corner**.
- **Remembers its size and position** between sessions. If that spot is no longer on a
  connected monitor (say, after undocking a laptop), it opens at the default position.
- Minimizes to and restores from the **Windows taskbar**, even though the window has no
  native frame.
- **Single instance**: launching it again brings the open window to the front instead of
  starting a second copy that would overwrite the same tasks.

**Tasks**

- Type and press `Enter` to add a task. Long tasks wrap onto several lines.
- Tick the checkbox to complete a task. Completed tasks move to their own **Done**
  section, struck through, and the footer shows your progress ("2 of 6 done").
- **Edit in place** by double-clicking a task (or pressing `F2`).
- **Reorder** by dragging a task, or with `Alt+↑` / `Alt+↓`.
- Delete one task, or **clear all completed** ones at once. Both can be **undone**, from the
  footer's "Undo" link or with `Ctrl+Z`, and tasks come back at their original position.
- Very long lists render a page at a time, with a **"Show N more"** link.
- **Fully usable from the keyboard** (see [Keyboard shortcuts](#keyboard-shortcuts)).

**Your data is safe and yours**

- Saved automatically to a local `tasks.json`. Writes are atomic, so a crash or power cut
  mid-save can't leave a half-written file.
- The previous version is kept as `tasks.json.bak`. A file that can't be read is set aside,
  never overwritten, and the backup is restored automatically.

**Configurable**

- A paper-and-ink look by default (warm paper, a yellow header band, one ink-blue accent and
  flat task rows) and an optional [dark theme](docs/configuration.md#dark-theme) in graphite
  and yellow.
- Colors, transparency, spacing, fonts, shortcuts, behavior and every UI string can be
  overridden with an optional `config.json`.

## Getting started

### Option A: download the executable (no Python needed)

1. Download `FlyNotes.exe` from the
   [latest release](https://github.com/dbarretol/fly-notes/releases/latest).
2. Run it. There is nothing to install.

> [!NOTE]
> The executable is not code-signed, so Windows SmartScreen may show a warning the first time.
> Choose **More info → Run anyway**, or run from source (option B) or
> [build the `.exe` yourself](docs/development.md#building-the-exe).
>
> To check that the file is the one published, compare its hash with the SHA-256 in the release
> notes (or in `FlyNotes.exe.sha256`). PowerShell prints it in capitals; the letters are the
> same:
>
> ```powershell
> (Get-FileHash .\FlyNotes.exe -Algorithm SHA256).Hash
> ```
>
> Each release also carries a signed [build provenance attestation](https://docs.github.com/en/actions/security-for-github-actions/using-artifact-attestations/using-artifact-attestations-to-establish-provenance-for-builds).
> With the [GitHub CLI](https://cli.github.com/), this checks that the file was built by this
> repository's release workflow:
>
> ```powershell
> gh attestation verify .\FlyNotes.exe -R dbarretol/fly-notes
> ```

### Option B: run from source

Requires **Windows 11**, **Python 3.12+** (Tkinter is included in the standard Windows
installer) and, ideally, [uv](https://docs.astral.sh/uv/).

```powershell
git clone https://github.com/dbarretol/fly-notes.git
cd fly-notes
uv sync
uv run fly-notes          # or: uv run python -m fly_notes
```

Without uv:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e .
fly-notes                 # or: python -m fly_notes
```

## Using Fly Notes

| To… | Do this |
|---|---|
| Add a task | Type in the top field and press `Enter` |
| Complete / reopen a task | Click its checkbox (or focus it and press `Space`) |
| Edit a task | Double-click its text, or hover it and press `F2`. `Enter` saves, `Esc` cancels |
| Reorder | Drag the task's text, or focus it and press `Alt+↑` / `Alt+↓` |
| Delete a task | Hover it and click its trash-can button, or focus it and press `Delete` |
| Undo a delete or clear | Click **Undo** in the footer within a few seconds, or press `Ctrl+Z` later |
| Move / resize the window | Drag the header / drag any edge or corner |
| Keep it on top or not | Click the header pin (filled on top, outlined normal) or press `Ctrl+T` |
| Minimize / close | Use the minimize / close buttons in the header (`Ctrl+W` closes) |

### Keyboard shortcuts

Anywhere in the window:

| Key | Action |
|---|---|
| `Ctrl+N` | Focus the new-task field |
| `Enter` | Add the typed task |
| `Esc` | Clear the new-task field (it never closes the app) |
| `F2` | Edit the task under the pointer, or the focused one |
| `Ctrl+D` | Clear completed tasks |
| `Ctrl+Z` | Undo the last deletion or clear (repeat to go further back) |
| `Ctrl+T` | Toggle always on top |
| `Ctrl+W` | Close Fly Notes |

On a focused task (reach the list with `Tab`, or `↓` from the new-task field; the focused
task shows a highlighted border):

| Key | Action |
|---|---|
| `↑` / `↓` | Previous / next task (`↑` on the first task returns to the new-task field) |
| `Space` | Mark complete / not complete |
| `Delete` | Delete the task (undo with `Ctrl+Z`) |
| `Alt+↑` / `Alt+↓` | Move the task up / down within its section |
| `F2` / `Enter` | Edit the task |

The window-wide shortcuts can be changed in the `shortcuts` section of `config.json`, using
Tk event syntax (for example `"close": "<Control-q>"`).

## Configuration

Fly Notes works out of the box. To change colors, transparency, sizes, fonts, shortcuts or any
UI text, put a `config.json` with only the keys you want to change in the
[data folder](#where-your-data-lives). A mistake in it can't break the app. All keys, the
[dark theme](docs/configuration.md#dark-theme) and card borders are described in
[docs/configuration.md](docs/configuration.md).

## Where your data lives

All files sit together in one data folder:

- `tasks.json`: your tasks.
- `tasks.json.bak`: the previous save.
- `state.json`: window size, position and the always-on-top choice.
- `config.json`: optional, your overrides.
- `fly-notes.log`: warnings and errors, such as a value in `config.json` that was not
  used or a save that failed. It never contains the text of your tasks. It is kept
  under about 256 KB, with the two previous copies as `fly-notes.log.1` and `.2`.

```mermaid
flowchart TD
    start([Fly Notes starts]) --> frozen{Running the packaged .exe?}
    frozen -- "No (from source)" --> src[".data folder in the project<br/>(ignored by git)"]
    frozen -- Yes --> portable{"config.json or tasks.json<br/>next to FlyNotes.exe?"}
    portable -- "Yes (portable mode)" --> exe["The .exe's own folder"]
    portable -- No --> appdata["%APPDATA%\FlyNotes"]
```

- **Portable use** (for example from a USB stick or a synced folder): put a `tasks.json`
  containing `[]` next to `FlyNotes.exe`.
- **Custom tasks file**: `settings.tasks_file` points the tasks file elsewhere. A relative
  path is taken from the data folder, and environment variables such as `%USERPROFILE%` are
  expanded. `state.json` and the backup follow the tasks file.
- **From source**: versions before 1.2.0 kept the data in the project folder itself. The first
  start moves it into `.data/` and notes it in the log. A relative `settings.tasks_file` is
  now taken from `.data/` too.
- **Reset the window**: delete `state.json` to return to the default size, position and
  always-on-top setting.

## How it works

The architecture, how saving and recovery work, and how the borderless window keeps its taskbar
button are described in [docs/architecture.md](docs/architecture.md).

## Development

```powershell
uv sync --extra dev
uv run pytest
```

Linting, the project layout, branches and pull requests, building the `.exe` and publishing a
release are in [docs/development.md](docs/development.md).

Every pull request runs lint, type checks and the tests on Windows in GitHub Actions, and
`main` and `dev` only change through pull requests that pass them. Dependabot keeps the
actions and development tools up to date and reports vulnerable dependencies, and CodeQL
scans the Python code and the workflows.

Bug reports and ideas are welcome as [issues](https://github.com/dbarretol/fly-notes/issues).

## Platform notes and limitations

- **Windows only, by design.** The borderless window, the taskbar proxy and the
  single-instance check all rely on Windows behavior. The `.exe` runs only on Windows.
- **macOS and Linux are unsupported and untested.** The app starts, with a warning in the log,
  but:
  - the window may lose its dock or taskbar entry, with no way to restore it after minimizing;
  - transparency depends on the window manager;
  - a second copy is not prevented.

  The task list, dragging and resizing are plain Tk and should still work.
- **Display scaling is read once, at startup.** Fly Notes is *system DPI aware*: it is sharp on
  the main display, at its scaling. On a second monitor with a different scaling (for example
  100 % and 150 %), Windows stretches the window to the right size, so it looks slightly
  blurry there. Tk 8.6 doesn't rescale a running window when it moves between monitors.
  Supporting that would mean rebuilding every font and pixel size on each move, so it isn't
  done. If the main display's scaling changes while Fly Notes is open, restart it.
- Tasks are stored locally only. There is no sync between machines, although a synced folder
  in [portable mode](#where-your-data-lives) can be used for that.

## Roadmap and changelog

- Planned work is tracked in [issues](https://github.com/dbarretol/fly-notes/issues) and grouped
  by [milestone](https://github.com/dbarretol/fly-notes/milestones).
- Changes in each release are listed in [CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE)
