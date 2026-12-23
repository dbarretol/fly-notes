"""TaskEntryBar: the new-task input."""

import tkinter as tk

from fly_notes.config import default_config
from fly_notes.ui.entry import TaskEntryBar, text_inset
from fly_notes.ui.task_item import TaskItem

# ── Escape / shortcuts ────────────────────────


def test_escape_in_entry_clears_text_and_restores_placeholder(root, cfg):
    submitted = []
    bar = TaskEntryBar(root, cfg, on_submit=submitted.append)
    bar.pack()
    bar.focus_entry()
    bar.entry_widget.insert(0, "half-typed task")

    result = bar._cancel()

    assert result == "break"
    assert bar.get_text() == ""
    assert bar.entry_widget.get() == cfg.string("entry_placeholder")
    assert submitted == []
    bar.destroy()


def test_entry_background_follows_the_theme(root, tmp_path):
    dark = default_config(tasks_file=tmp_path / "tasks.json", theme="dark")
    bar = TaskEntryBar(root, dark, on_submit=lambda _text: None)

    assert bar.entry_widget.cget("bg") == dark.colors.entry_bg
    bar.destroy()


def test_caret_takes_the_accent_colour(root, cfg):
    bar = TaskEntryBar(root, cfg, on_submit=lambda _text: None)

    assert bar.entry_widget.cget("insertbackground") == cfg.colors.border_focus
    bar.destroy()


# ── Inner padding and border (#142) ───────────


def test_text_has_inner_padding_inside_the_border(root, cfg):
    win = tk.Toplevel(root)
    bar = TaskEntryBar(win, cfg, on_submit=lambda _text: None)
    bar.pack(fill="x")
    try:
        win.update()
        entry = bar.entry_widget
        # The border is the box's highlight ring, then the padding, then the text.
        assert entry.winfo_x() == 2 + text_inset(cfg)
        assert text_inset(cfg) >= cfg.spacing.sm
        assert entry.cget("highlightthickness") == 0
    finally:
        win.destroy()


def test_typed_text_lines_up_with_the_checkboxes(root, cfg):
    """The field's text starts in the column of the rows' checkboxes, as the app packs them."""
    win = tk.Toplevel(root)
    bar = TaskEntryBar(win, cfg, on_submit=lambda _text: None)
    bar.pack(fill="x", padx=cfg.spacing.lg)
    row = TaskItem(win, cfg, task_id="1", text="Task")
    row.pack(fill="x", padx=cfg.spacing.md)
    try:
        win.update()
        text_x = bar.entry_widget.winfo_rootx()
        check_x = row._check.winfo_rootx()
        assert text_x == check_x
    finally:
        win.destroy()


def test_border_takes_the_focus_colour_while_the_field_has_focus(root, cfg):
    win = tk.Toplevel(root)
    bar = TaskEntryBar(win, cfg, on_submit=lambda _text: None)
    bar.pack()
    win.update()
    try:
        assert bar._box.cget("highlightbackground") == cfg.colors.entry_border
        bar.entry_widget.event_generate("<FocusIn>")
        assert bar._box.cget("highlightbackground") == cfg.colors.border_focus
        assert bar.get_text() == ""  # the placeholder handler still runs
        bar.entry_widget.event_generate("<FocusOut>")
        assert bar._box.cget("highlightbackground") == cfg.colors.entry_border
    finally:
        win.destroy()
