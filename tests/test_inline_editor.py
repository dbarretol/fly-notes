"""InlineEditor: the wrapping editor a task row shows while the task is edited (#138)."""

import dataclasses
import tkinter as tk

import pytest

from fly_notes.ui.inline_editor import InlineEditor

LONG_TEXT = " ".join(["wrapping"] * 25)


@pytest.fixture
def make_editor(root, cfg):
    """Build an editor in its own window; returns it with the calls it made."""
    windows = []

    def make(text="Original", *, lines=1, config=cfg, wrap_width=200):
        win = tk.Toplevel(root)
        windows.append(win)
        calls = []
        editor = InlineEditor(
            win,
            config,
            text=text,
            wrap_width=wrap_width,
            line_height=20,
            lines=lines,
            text_pad=(3, 3),
            on_commit=lambda: calls.append("commit"),
            on_cancel=lambda: calls.append("cancel"),
            on_resize=lambda: calls.append("resize"),
        )
        editor.pack(anchor="nw")
        win.update()
        return editor, calls

    yield make
    for win in windows:
        win.destroy()


def test_starts_with_the_text_selected_and_the_cursor_at_the_end(make_editor):
    editor, _ = make_editor("Buy milk")
    assert editor.get() == "Buy milk"
    assert editor._text.get("sel.first", "sel.last") == "Buy milk"
    assert editor._text.index("insert") == editor._text.index("end-1c")


@pytest.mark.parametrize("key", ["<Return>", "<KP_Enter>", "<Tab>"])
def test_enter_and_tab_save(make_editor, key):
    editor, calls = make_editor()
    calls.clear()
    assert editor._text.bind(key)
    assert editor._commit_key() == "break"
    assert calls == ["commit"]
    assert editor.get() == "Original"  # Enter adds no line break


def test_escape_cancels_and_stops_there(make_editor):
    editor, calls = make_editor()
    calls.clear()
    assert editor._text.bind("<Escape>")
    assert editor._cancel_key() == "break"
    assert calls == ["cancel"]


def test_pasted_line_breaks_become_spaces(make_editor):
    editor, _ = make_editor("")
    editor._text.insert("end", "first\nsecond\r\nthird")
    editor._on_modified()
    assert editor.get() == "first second third"


def test_text_is_cut_at_max_task_length(make_editor, cfg):
    short = cfg.with_settings(max_task_length=10)
    editor, _ = make_editor("", config=short)
    editor._text.insert("end", "0123456789abc")
    editor._on_modified()
    assert editor.get() == "0123456789"
    editor.set("x" * 50)
    assert editor.get() == "x" * 10


def test_starting_lines_are_corrected_once_laid_out(make_editor):
    # Told the label had 4 lines, but "Short" fits on one: it shrinks once laid out.
    editor, _ = make_editor("Short", lines=4)
    assert editor.line_count == 1
    assert int(editor.cget("height")) == 20 + 2 * 3


def test_grows_and_shrinks_with_its_text(make_editor):
    editor, calls = make_editor("short")
    assert editor.line_count == 1
    calls.clear()

    editor.set(LONG_TEXT)
    editor._fit()
    assert editor.line_count > 1
    assert int(editor.cget("height")) == editor.line_count * 20 + 2 * 3
    assert calls == ["resize"]

    editor.set("short")
    editor._fit()
    assert editor.line_count == 1


def test_width_is_the_wrap_width_plus_the_label_padding(make_editor):
    editor, _ = make_editor(wrap_width=150)
    assert editor.winfo_width() == 150 + 2 * 3


def test_colours_follow_the_theme(make_editor, cfg):
    themed = dataclasses.replace(
        cfg,
        colors=dataclasses.replace(
            cfg.colors, entry_bg="#101010", text_primary="#EEEEEE", border_focus="#F2D46B"
        ),
    )
    editor, _ = make_editor(config=themed)
    assert editor.cget("bg") == "#101010"
    assert editor._text.cget("bg") == "#101010"
    assert editor._text.cget("fg") == "#EEEEEE"
    assert editor._text.cget("insertbackground") == "#F2D46B"
