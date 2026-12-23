"""TaskItem: one task row (card, wrapping, inline edit, focus ring)."""

import dataclasses
import tkinter as tk
import types
from typing import cast

import pytest

from fly_notes.config import default_config
from fly_notes.ui import task_item as task_item_module
from fly_notes.ui.task_item import RowCallbacks, RowHeights, TaskItem
from fly_notes.ui.task_list import TaskListView

# ── State, hover and drag callbacks ───────────


def test_task_item_initial_state(root, cfg):
    item = TaskItem(root, cfg, task_id="123", text="Test Task", completed=False)
    assert item.task_id == "123"
    assert item.task_text == "Test Task"
    assert item.completed_var.get() is False
    # Check initial label style
    assert item._label.cget("text") == "Test Task"
    assert item._label.cget("fg") == cfg.colors.text_primary
    item.destroy()


def test_task_item_toggle_style(root, cfg):
    item = TaskItem(root, cfg, task_id="123", text="Test Task", completed=False)

    # Simulate status change
    item._check.checked = True
    item._handle_status_change()

    assert item.completed_var.get() is True
    assert item._label.cget("fg") == cfg.colors.text_completed

    item.destroy()


def test_task_item_drag_callbacks(root, cfg):
    start_called = False
    stop_called = False

    def on_start(item, event):
        nonlocal start_called
        start_called = True

    def on_stop(item, event):
        nonlocal stop_called
        stop_called = True

    item = TaskItem(
        root,
        cfg,
        task_id="123",
        text="Drag Task",
        callbacks=RowCallbacks(on_drag_start=on_start, on_drag_stop=on_stop),
    )

    event = cast(tk.Event, types.SimpleNamespace(x_root=0, y_root=0))
    item._start_drag(event)
    assert start_called is True

    item._stop_drag(event)
    assert stop_called is True
    item.destroy()


def test_task_item_hover_logic(root, cfg):
    item = TaskItem(root, cfg, task_id="123", text="Hover Task")

    # Test enter
    item._on_enter()
    assert item._is_hovered is True
    assert item._delete_visible is True

    # Test leave (pointer inside, so should remain hovered)
    # Mocking pointer_still_inside because it's hard to test GUI coordinates
    item._pointer_still_inside = lambda: True
    item._on_leave()
    assert item._is_hovered is True

    # Test actual leave
    item._pointer_still_inside = lambda: False
    item._on_leave()
    assert item._is_hovered is False
    assert item._delete_visible is False

    item.destroy()


# ── Rounded card + shadow ─────────────────────


def test_task_item_card_canvas_gets_real_size_and_draws_rounded_shapes(root, cfg):
    """Regression for 'border_radius/shadow_color declared but never
    applied': the card canvas must end up with a real pixel size and both
    the shadow + main rounded rect drawn (14 tagged shapes: 2 x [4 arcs +
    2 fill rects + 1 border rect])."""
    win = tk.Toplevel(root)
    try:
        win.geometry("320x100+0+0")
        item = TaskItem(win, cfg, task_id="1", text="Sample task")
        item.pack(fill="x")
        win.update()

        assert item._card_canvas.winfo_width() > 1
        assert item._card_canvas.winfo_height() > 1
        # The card only: the presets' shadow is fully transparent, so it is not drawn.
        assert len(item._card_canvas.find_withtag("card")) == 7

        item.destroy()
    finally:
        win.destroy()


def test_task_item_hover_and_status_change_update_card_fill(root, cfg):
    win = tk.Toplevel(root)
    try:
        win.geometry("320x100+0+0")
        item = TaskItem(win, cfg, task_id="1", text="Sample task")
        item.pack(fill="x")
        win.update()

        assert item._card_fill == cfg.colors.item_bg

        item._on_enter()
        assert item._card_fill == cfg.colors.drag_highlight

        item._on_leave()
        assert item._card_fill == cfg.colors.item_bg

        item._check.checked = True
        item._handle_status_change()
        assert item._card_fill == cfg.colors.item_bg_completed

        item.destroy()
    finally:
        win.destroy()


def test_task_item_drag_active_toggles_outline_without_error(root, cfg):
    win = tk.Toplevel(root)
    try:
        win.geometry("320x100+0+0")
        item = TaskItem(win, cfg, task_id="1", text="Sample task")
        item.pack(fill="x")
        win.update()

        item.set_drag_active(True)
        assert item._drag_active is True
        item.set_drag_active(False)
        assert item._drag_active is False

        item.destroy()
    finally:
        win.destroy()


def test_task_item_card_resizes_with_row_width(root, cfg):
    """The card canvas must track the row's actual allotted width (not
    just its own natural label-text width) -- otherwise the rounded card
    wouldn't stretch to fill the list the way the old square row did."""
    win = tk.Toplevel(root)
    try:
        win.geometry("320x100+0+0")
        canvas = tk.Canvas(win, highlightthickness=0, bd=0)
        canvas.pack(fill="both", expand=True)
        inner = tk.Frame(canvas)
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw", width=320)

        item = TaskItem(inner, cfg, task_id="1", text="Sample task")
        item.pack(fill="x")
        win.update()

        narrow_width = item._card_canvas.winfo_width()

        canvas.itemconfigure(win_id, width=500)
        win.update()

        assert item._card_canvas.winfo_width() > narrow_width

        item.destroy()
    finally:
        win.destroy()


# ── Long task text wraps (#8) ─────────────────


LONG_TEXT = " ".join(["wrapping"] * 25)  # ~225 characters


def _item_in_list_of_width(root, cfg, text, width):
    """A TaskItem inside a canvas-window inner frame, like TaskListView's rows."""
    win = tk.Toplevel(root)
    win.geometry(f"{width}x400+0+0")
    canvas = tk.Canvas(win, highlightthickness=0, bd=0)
    canvas.pack(fill="both", expand=True)
    inner = tk.Frame(canvas)
    win_id = canvas.create_window((0, 0), window=inner, anchor="nw", width=width)
    item = TaskItem(inner, cfg, task_id="1", text=text)
    item.pack(fill="x")
    win.update()
    return win, canvas, win_id, item


def test_long_task_text_wraps_to_fit_the_default_width(root, cfg):
    win, _, _, item = _item_in_list_of_width(root, cfg, LONG_TEXT, cfg.settings.default_width)
    try:
        short_win, _, _, short_item = _item_in_list_of_width(
            root, cfg, "Short", cfg.settings.default_width
        )
        try:
            short_height = short_item._card_canvas.winfo_height()
        finally:
            short_win.destroy()

        wrap = int(item._label.cget("wraplength"))
        assert 0 < wrap < cfg.settings.default_width
        # The whole text fits in the label's width: nothing is clipped at the edge.
        assert item._label.winfo_reqwidth() <= item._label.winfo_width() + 1
        assert item._card_canvas.winfo_height() > 2 * short_height - 20
        # The card only: the presets' shadow is fully transparent, so it is not drawn.
        assert len(item._card_canvas.find_withtag("card")) == 7
    finally:
        win.destroy()


def test_long_task_text_rewraps_when_the_list_is_resized(root, cfg):
    win, canvas, win_id, item = _item_in_list_of_width(root, cfg, LONG_TEXT, 500)
    try:
        wide_wrap = int(item._label.cget("wraplength"))
        wide_height = item._card_canvas.winfo_height()

        win.geometry("250x400+0+0")
        canvas.itemconfigure(win_id, width=250)
        win.update()

        assert int(item._label.cget("wraplength")) < wide_wrap
        assert item._card_canvas.winfo_height() > wide_height
    finally:
        win.destroy()


def test_revealing_the_delete_button_does_not_rewrap_the_text(root, cfg):
    win, _, _, item = _item_in_list_of_width(root, cfg, LONG_TEXT, cfg.settings.default_width)
    try:
        wrap = item._label.cget("wraplength")
        height = item._card_canvas.winfo_height()

        item._show_delete_btn()
        win.update()

        assert item._label.cget("wraplength") == wrap
        assert item._card_canvas.winfo_height() == height
    finally:
        win.destroy()


def test_scroll_region_and_increment_follow_wrapped_rows(root, cfg):
    win = tk.Toplevel(root)
    try:
        win.geometry("320x150+0+0")
        task_list = TaskListView(win, cfg)
        task_list.pack(fill="both", expand=True)
        texts = [LONG_TEXT] + [f"Task {i}" for i in range(5)]
        widgets = []
        for i, text in enumerate(texts):
            w = TaskItem(task_list.inner_frame, cfg, task_id=str(i), text=text)
            task_list.add_widget(w)
            widgets.append(w)
        task_list.update_canvas_width(320)
        task_list.repack()
        win.update()

        long_row, short_row = widgets[0], widgets[1]
        assert long_row.winfo_height() > short_row.winfo_height()

        # Step = shortest row, so a wheel notch never skips a single-line task.
        expected = short_row.winfo_reqheight() + 2 * cfg.spacing.xs
        assert int(task_list._canvas["yscrollincrement"]) == expected

        # The scroll region covers the wrapped (taller) row too.
        scroll_bottom = int(str(task_list._canvas.cget("scrollregion")).split()[3])
        assert scroll_bottom >= task_list.inner_frame.winfo_height()
    finally:
        win.destroy()


# ── Inline edit (#10) ─────────────────────────


def _editable_item(root, cfg, text="Original", on_text_change=None):
    win = tk.Toplevel(root)
    win.geometry("320x120+0+0")
    item = TaskItem(
        win, cfg, task_id="1", text=text, callbacks=RowCallbacks(on_text_change=on_text_change)
    )
    item.pack(fill="x")
    win.update()
    return win, item


def _editor(item):
    """The inline editor of an item that is being edited."""
    assert item._editor is not None
    return item._editor


def test_begin_edit_swaps_label_for_editor_with_the_task_text(root, cfg):
    win, item = _editable_item(root, cfg)
    try:
        item.begin_edit()
        assert item.is_editing
        assert _editor(item).get() == "Original"
        assert not item._label.winfo_manager()
        item.begin_edit()  # second call is a no-op
        assert _editor(item).get() == "Original"
    finally:
        win.destroy()


def test_enter_saves_the_edit_through_the_callback(root, cfg):
    calls = []

    def on_change(item, text):
        calls.append(text)
        return text.strip()

    win, item = _editable_item(root, cfg, on_text_change=on_change)
    try:
        item.begin_edit()
        _editor(item).set(" Fixed ")
        item.commit_edit()

        assert calls == [" Fixed "]
        assert not item.is_editing
        assert item._label.cget("text") == "Fixed"
        assert item.task_text == "Fixed"
        assert item._label.winfo_manager() == "pack"
    finally:
        win.destroy()


def test_escape_cancels_the_edit_without_calling_back(root, cfg):
    calls = []
    win, item = _editable_item(root, cfg, on_text_change=lambda i, t: calls.append(t) or t)
    try:
        item.begin_edit()
        _editor(item).set("changed")
        item.cancel_edit()

        assert calls == []
        assert item._label.cget("text") == "Original"
        assert not item.is_editing
    finally:
        win.destroy()


def test_rejected_edit_keeps_the_original_text(root, cfg):
    """The app returns None for empty/unchanged text: the label must not change."""
    win, item = _editable_item(root, cfg, on_text_change=lambda i, t: None)
    try:
        item.begin_edit()
        _editor(item).set("")
        item.commit_edit()

        assert item._label.cget("text") == "Original"
        assert not item.is_editing
    finally:
        win.destroy()


def test_edited_text_rewraps_the_card(root, cfg):
    win, item = _editable_item(root, cfg, on_text_change=lambda i, t: t)
    try:
        short_height = item._card_canvas.winfo_height()
        item.begin_edit()
        _editor(item).set(_editor(item).get() + " " + LONG_TEXT)
        item.commit_edit()
        win.update()

        assert item._card_canvas.winfo_height() > short_height
    finally:
        win.destroy()


def test_double_click_on_label_starts_editing(root, cfg):
    win, item = _editable_item(root, cfg)
    try:
        win.deiconify()
        win.update()
        # Tk can't synthesize "<Double-...>" directly: two quick clicks make one.
        for _ in range(2):
            item._label.event_generate("<ButtonPress-1>", x=5, y=5)
            item._label.event_generate("<ButtonRelease-1>", x=5, y=5)
        win.update()
        assert item.is_editing
    finally:
        win.destroy()


def test_contains_does_not_match_a_sibling_with_a_longer_name(root, cfg):
    win = tk.Toplevel(root)
    try:
        first = TaskItem(win, cfg, task_id="1", text="1", name="row1")
        tenth = TaskItem(win, cfg, task_id="10", text="10", name="row10")
        assert str(tenth).startswith(str(first))  # the trap: ".row1" is a prefix of ".row10"
        assert first.contains(first._label)
        assert not first.contains(tenth._label)
        assert not first.contains(None)
    finally:
        win.destroy()


# ── Keyboard navigation (#13) ─────────────────


def test_focused_row_draws_a_focus_ring(root, cfg):
    win = tk.Toplevel(root)
    try:
        win.geometry("320x100+0+0")
        item = TaskItem(win, cfg, task_id="1", text="Sample task")
        item.pack(fill="x")
        win.update()

        def outlines():
            return {
                item._card_canvas.itemcget(i, "outline")
                for i in item._card_canvas.find_withtag("card")
            }

        assert cfg.colors.border_focus not in outlines()
        item._on_focus_in()
        assert item.has_focus
        assert cfg.colors.border_focus in outlines()
        item._on_focus_out()
        assert cfg.colors.border_focus not in outlines()
    finally:
        win.destroy()


# ── Config values that used to be ignored or crash (#18) ───


def test_pressed_delete_button_uses_btn_danger_hover(root, cfg):
    item = TaskItem(root, cfg, task_id="1", text="Task")
    assert item._delete_btn.cget("activebackground") == cfg.colors.btn_danger_hover
    item.destroy()


# ── Colours that used to be hard-coded (#87) ──


def test_delete_button_glyph_uses_text_on_danger(root, cfg):
    cfg = dataclasses.replace(cfg, colors=dataclasses.replace(cfg.colors, text_on_danger="#123456"))
    item = TaskItem(root, cfg, task_id="1", text="Task")
    try:
        assert item._delete_btn.cget("activeforeground") == "#123456"
        item._on_delete_btn_enter()
        assert item._delete_btn.cget("fg") == "#123456"
    finally:
        item.destroy()


def test_check_mark_uses_checkbox_mark(root, cfg):
    cfg = dataclasses.replace(cfg, colors=dataclasses.replace(cfg.colors, checkbox_mark="#123456"))
    item = TaskItem(root, cfg, task_id="1", text="Task", completed=True)
    try:
        lines = [i for i in item._check.find_all() if item._check.type(i) == "line"]
        assert lines
        assert {item._check.itemcget(i, "fill") for i in lines} == {"#123456"}
    finally:
        item.destroy()


# ── Building rows without flushing (#113) ─────


def test_building_a_row_does_not_flush_the_idle_queue(root, cfg, monkeypatch):
    calls = []
    monkeypatch.setattr(tk.Misc, "update_idletasks", lambda self: calls.append(self))
    item = TaskItem(root, cfg, task_id="1", text="Sample task")
    try:
        assert calls == []
    finally:
        item.destroy()


def test_initial_card_size_matches_the_laid_out_content(root, cfg):
    """The placeholder size, added up from the children, is what Tk computes."""
    for text in ("Short", LONG_TEXT):
        item = TaskItem(root, cfg, task_id="1", text=text)
        try:
            width = int(item._card_canvas.cget("width"))
            height = int(item._card_canvas.cget("height"))
            item._content.update_idletasks()
            span = 2 * item._radius + item._shadow_px
            assert width == item._content.winfo_reqwidth() + span
            assert height == item._content.winfo_reqheight() + span
        finally:
            item.destroy()


# ── Cheap card redraws (#27) ──────────────────


def _drawn_item(root, cfg):
    win = tk.Toplevel(root)
    win.geometry("320x100+0+0")
    item = TaskItem(win, cfg, task_id="1", text="Sample task")
    item.pack(fill="x")
    win.update()
    assert item._card is not None, "the card should be drawn once the row has a size"
    return win, item


def test_hover_and_focus_recolour_the_card_without_recreating_it(root, cfg):
    win, item = _drawn_item(root, cfg)
    try:
        canvas = item._card_canvas
        items = canvas.find_withtag("card")
        card = item._card
        assert card is not None

        item._on_enter()
        item.set_drag_active(True)
        item.set_drag_active(False)
        item._on_leave()
        item._on_enter()

        assert canvas.find_withtag("card") == items
        assert canvas.itemcget(card.body[0], "fill") == cfg.colors.drag_highlight
        assert canvas.itemcget(card.corners[0], "fill") == cfg.colors.drag_highlight
    finally:
        win.destroy()


def test_focus_ring_is_recoloured_in_place(root, cfg):
    win, item = _drawn_item(root, cfg)
    try:
        card = item._card
        assert card is not None
        item._has_focus = True
        item._redraw_card()
        assert item._card is card
        assert item._card_canvas.itemcget(card.border, "outline") == cfg.colors.border_focus
        assert float(item._card_canvas.itemcget(card.border, "width")) == 2
    finally:
        win.destroy()


def _with_shadow(cfg):
    return dataclasses.replace(
        cfg, colors=dataclasses.replace(cfg.colors, shadow_color="#00000040")
    )


def test_a_transparent_shadow_is_neither_drawn_nor_given_room(root, cfg):
    win, item = _drawn_item(root, cfg)
    try:
        assert item._shadow is None
        assert item._shadow_px == 0
    finally:
        win.destroy()


def test_a_visible_shadow_is_drawn_behind_the_card(root, cfg):
    win, item = _drawn_item(root, _with_shadow(cfg))
    try:
        assert item._shadow is not None
        assert item._shadow_px == 2
        assert len(item._card_canvas.find_withtag("card")) == 14
    finally:
        win.destroy()


def test_a_new_size_moves_the_card_without_recreating_it(root, cfg):
    win, item = _drawn_item(root, _with_shadow(cfg))
    try:
        canvas = item._card_canvas
        items = canvas.find_withtag("card")
        card, shadow = item._card, item._shadow
        assert card is not None
        assert shadow is not None
        w, h = item._card_size
        item._redraw_card(w + 40, h + 10)

        assert canvas.find_withtag("card") == items
        assert item._card is card
        assert item._shadow is shadow
        assert item._card_size == (w + 40, h + 10)
        off, r = item._shadow_px, item._radius
        assert canvas.coords(card.border) == [0, 0, w + 40 - off, h + 10 - off]
        assert canvas.coords(shadow.border) == [off, off, w + 40, h + 10]
        # Bottom-right corner arc and the horizontal body follow the new size.
        assert canvas.coords(card.corners[3]) == [
            w + 40 - off - 2 * r,
            h + 10 - off - 2 * r,
            w + 40 - off,
            h + 10 - off,
        ]
        assert canvas.coords(card.body[1]) == [0, r, w + 40 - off, h + 10 - off - r]
    finally:
        win.destroy()


def test_a_resized_card_matches_a_freshly_drawn_one(root, cfg):
    """Moving the items gives the same geometry as drawing them at that size."""
    win, item = _drawn_item(root, _with_shadow(cfg))
    try:
        w, h = item._card_size
        item._redraw_card(w + 25, h + 7)
        moved = [item._card_canvas.coords(i) for i in item._card_canvas.find_withtag("card")]

        item._card_canvas.delete("card")
        item._card = item._shadow = None
        item._redraw_card(w + 25, h + 7)
        fresh = [item._card_canvas.coords(i) for i in item._card_canvas.find_withtag("card")]
        assert moved == fresh
    finally:
        win.destroy()


def test_shadow_colour_is_flattened_once(root, cfg, monkeypatch):
    win, item = _drawn_item(root, cfg)
    try:
        calls = []
        monkeypatch.setattr(task_item_module, "blend_alpha_hex", lambda *a: calls.append(a))
        w, h = item._card_size
        item._redraw_card(w + 10, h)
        item._on_enter()
        assert calls == []
    finally:
        win.destroy()


def test_inline_editor_background_follows_the_theme(root, tmp_path):
    dark = default_config(tasks_file=tmp_path / "tasks.json", theme="dark")
    win, item = _editable_item(root, dark)
    try:
        item.begin_edit()
        assert _editor(item).cget("bg") == dark.colors.entry_bg
    finally:
        win.destroy()


# ── Flat rows and optional card border (#77) ───


def _card_outlines(item):
    return {
        item._card_canvas.itemcget(i, "outline") for i in item._card_canvas.find_withtag("card")
    }


def test_rows_are_flat_when_item_border_matches_item_bg(root, cfg):
    assert cfg.colors.item_border == cfg.colors.item_bg
    win, item = _editable_item(root, cfg)
    try:
        assert cfg.colors.item_bg in _card_outlines(item)
        item._on_enter()
        # The outline follows the hover fill: still no visible border.
        assert cfg.colors.drag_highlight in _card_outlines(item)
        assert cfg.colors.item_bg not in _card_outlines(item) - {item._shadow_fill}
    finally:
        win.destroy()


def test_a_different_item_border_draws_a_card_border(root, cfg):
    boxed = dataclasses.replace(cfg, colors=dataclasses.replace(cfg.colors, item_border="#123456"))
    win, item = _editable_item(root, boxed)
    try:
        assert "#123456" in _card_outlines(item)
        item._on_enter()
        assert "#123456" in _card_outlines(item)
    finally:
        win.destroy()


# ── Row heights without building the row (#122) ──


@pytest.mark.parametrize("shadow", [False, True])
@pytest.mark.parametrize("width", [220, 340, 520])
def test_row_heights_match_the_built_row(root, cfg, width, shadow):
    cfg = _with_shadow(cfg) if shadow else cfg
    win = tk.Toplevel(root)
    try:
        win.geometry(f"{width}x600+0+0")
        canvas = tk.Canvas(win, highlightthickness=0, bd=0)
        canvas.pack(fill="both", expand=True)
        inner = tk.Frame(canvas)
        canvas.create_window((0, 0), window=inner, anchor="nw", width=width)
        heights = RowHeights(win, cfg)
        cases = [(text, done) for text in ("Short", LONG_TEXT, "x" * 90) for done in (False, True)]
        items = [
            TaskItem(inner, cfg, task_id=str(i), text=text, completed=done)
            for i, (text, done) in enumerate(cases)
        ]
        for item in items:
            item.pack(fill="x")
        win.update()

        for item, (text, done) in zip(items, cases, strict=True):
            assert heights.card_height(text, done, width) == item.winfo_height(), (text, done)
    finally:
        win.destroy()


# ── Editing long tasks (#138) ─────────────────


def test_editing_a_wrapped_task_keeps_its_lines_and_row_height(root, cfg):
    win, _, _, item = _item_in_list_of_width(root, cfg, LONG_TEXT, cfg.settings.default_width)
    try:
        height = item._card_canvas.winfo_height()
        label_height = item._label.winfo_height()
        item.begin_edit()
        win.update()
        editor = _editor(item)

        assert editor.line_count > 1
        assert editor.winfo_height() == label_height
        assert item._card_canvas.winfo_height() == height
        assert editor.winfo_width() == int(item._label.cget("wraplength")) + 2 * item._metrics.pad_x
    finally:
        win.destroy()


def test_typing_more_lines_grows_the_row_while_editing(root, cfg):
    win, _, _, item = _item_in_list_of_width(root, cfg, "Short", cfg.settings.default_width)
    try:
        height = item._card_canvas.winfo_height()
        item.begin_edit()
        _editor(item).set(LONG_TEXT)
        _editor(item)._fit()
        win.update()
        assert item._card_canvas.winfo_height() > height

        item.cancel_edit()
        win.update()
        assert item._card_canvas.winfo_height() == height
    finally:
        win.destroy()


def test_delete_button_stays_hidden_while_editing(root, cfg):
    win, item = _editable_item(root, cfg)
    try:
        item._on_enter()
        assert item._delete_visible
        item.begin_edit()
        assert not item._delete_visible
        item._on_enter()
        assert not item._delete_visible
        item.cancel_edit()
        assert item._delete_visible
    finally:
        win.destroy()


# ── Checkbox on the first line (#139) ──────────


@pytest.mark.parametrize("font_size", [8, 11, 18])
@pytest.mark.parametrize("checkbox_size", [14, 18, 34])
def test_checkbox_is_centred_on_the_first_line(root, cfg, font_size, checkbox_size):
    fonts = dataclasses.replace(
        cfg.fonts,
        body=(cfg.fonts.body[0], font_size),
        body_strike=(cfg.fonts.body[0], font_size, "overstrike"),
    )
    custom = dataclasses.replace(cfg.with_settings(checkbox_size=checkbox_size), fonts=fonts)
    win, _, _, item = _item_in_list_of_width(root, custom, LONG_TEXT, 260)
    try:
        label, check, metrics = item._label, item._check, item._metrics
        assert label.winfo_height() > 2 * metrics.line_height  # wraps
        first_line_centre = label.winfo_y() + metrics.pad_y + metrics.line_height / 2
        check_centre = check.winfo_y() + check.winfo_height() / 2
        assert abs(check_centre - first_line_centre) <= 1
    finally:
        win.destroy()


@pytest.mark.parametrize("width", [220, 340])
def test_row_heights_match_a_row_with_a_large_checkbox(root, cfg, width):
    custom = cfg.with_settings(checkbox_size=34)
    win = tk.Toplevel(root)
    try:
        win.geometry(f"{width}x600+0+0")
        canvas = tk.Canvas(win, highlightthickness=0, bd=0)
        canvas.pack(fill="both", expand=True)
        inner = tk.Frame(canvas)
        canvas.create_window((0, 0), window=inner, anchor="nw", width=width)
        heights = RowHeights(win, custom)
        items = [
            TaskItem(inner, custom, task_id=str(i), text=text)
            for i, text in enumerate(("Short", LONG_TEXT))
        ]
        for item in items:
            item.pack(fill="x")
        win.update()

        for item in items:
            assert heights.card_height(item.task_text, False, width) == item.winfo_height()
    finally:
        win.destroy()
