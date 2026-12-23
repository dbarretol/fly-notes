"""TaskListView: scrolling, grouping, the row cap and the 'Show N more' link."""

import dataclasses
import random
import tkinter as tk

import pytest

from fly_notes.config import default_config
from fly_notes.config.validation import _CONTRAST_PAIRS
from fly_notes.model.store import TaskManager
from fly_notes.ui.task_item import TaskItem
from fly_notes.ui.task_list import TaskListView

# ── max_visible_tasks ─────────────────────────


def test_repack_caps_rendered_rows_to_max_visible_tasks(root, cfg):
    """With max_visible_tasks=3 and 5 tasks loaded, at most 3 task rows
    are actually packed (rendered) — the rest stay unpacked, with a
    '+N more' indicator instead."""
    cfg = cfg.with_settings(max_visible_tasks=3)
    task_list = TaskListView(root, cfg)
    widgets = []
    for i in range(5):
        w = TaskItem(task_list.inner_frame, cfg, task_id=str(i), text=f"Task {i}")
        task_list.add_widget(w)
        widgets.append(w)

    try:
        task_list.repack()
        packed = [w for w in widgets if w.winfo_manager()]
        assert len(packed) == 3
        assert packed == widgets[:3]

        indicator_texts = [
            w.cget("text") for w in task_list.inner_frame.pack_slaves() if isinstance(w, tk.Label)
        ]
        assert cfg.string("more_hidden", count=2) in indicator_texts
    finally:
        for w in widgets:
            w.destroy()
        task_list.destroy()


# ── Resizing (#112) ───────────────────────────


def test_update_canvas_width_does_not_flush_the_layout(root, cfg, monkeypatch):
    """A resize motion event must not lay out every row synchronously: that
    made each step cost ~0.5 s with 100 tasks and stopped Tk from merging
    a burst of motion events into one layout pass."""
    win = tk.Toplevel(root)
    try:
        win.geometry("320x150+0+0")
        task_list = TaskListView(win, cfg)
        task_list.pack(fill="both", expand=True)
        for i in range(5):
            task_list.add_widget(
                TaskItem(task_list.inner_frame, cfg, task_id=str(i), text=f"Task {i}")
            )
        task_list.repack()
        win.update()

        flushes = []
        for widget in (task_list.inner_frame, task_list._canvas, win):
            monkeypatch.setattr(widget, "update_idletasks", lambda: flushes.append(1))
            monkeypatch.setattr(widget, "update", lambda: flushes.append(1))
        task_list.update_canvas_width(400)
        assert flushes == []
    finally:
        win.destroy()


def test_scroll_region_follows_a_resize(root, cfg):
    """Without the flush, the inner frame's <Configure> still updates the
    scroll region to the new width once Tk lays the rows out."""
    win = tk.Toplevel(root)
    try:
        win.geometry("320x150+0+0")
        task_list = TaskListView(win, cfg)
        task_list.pack(fill="both", expand=True)
        for i in range(20):
            task_list.add_widget(
                TaskItem(task_list.inner_frame, cfg, task_id=str(i), text=f"Task {i}")
            )
        task_list.update_canvas_width(300)
        task_list.repack()
        win.update()

        for width in range(300, 200, -10):
            task_list.update_canvas_width(width)
        win.update()

        region = [int(v) for v in str(task_list._canvas.cget("scrollregion")).split()]
        assert region[2] - region[0] == 210
        assert region[3] >= task_list.inner_frame.winfo_height()
        assert task_list.inner_frame.winfo_width() == 210
        widths = {w.winfo_width() for w in task_list.task_widgets if w.winfo_manager()}
        assert len(widths) == 1
        assert widths.pop() < 210
    finally:
        win.destroy()


# ── Scroll affordance ─────────────────────────


def test_scrollbar_activates_when_content_exceeds_visible_height(root, cfg):
    """With enough tasks to overflow a short window, the scrollbar must
    become visible (packed): with 11+ tasks the scrollbar used to be
    barely perceptible."""
    win = tk.Toplevel(root)
    try:
        win.geometry("320x150+0+0")
        task_list = TaskListView(win, cfg)
        task_list.pack(fill="both", expand=True)
        win.update_idletasks()

        widgets = []
        for i in range(20):
            w = TaskItem(task_list.inner_frame, cfg, task_id=str(i), text=f"Task {i}")
            task_list.add_widget(w)
            widgets.append(w)
        task_list.repack()
        # A full update: the canvas only reports its view once it has its real height.
        win.update()

        assert task_list._scrollbar_visible is True
        assert task_list._scrollbar.winfo_manager() == "pack"

        for w in widgets:
            w.destroy()
        task_list.destroy()
    finally:
        win.destroy()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_more_below_hint_is_visible_against_the_background(root, tmp_path, theme):
    """Regression for #84: the hint took the (fully transparent) shadow_color,
    so it had the same colour as the list background in both themes."""
    cfg = default_config(tasks_file=tmp_path / "tasks.json", theme=theme)
    task_list = TaskListView(root, cfg)
    try:
        hint = task_list._bottom_shadow.cget("bg").lower()
        assert hint != cfg.colors.content_bg.lower()
    finally:
        task_list.destroy()


def test_more_below_hint_shows_only_while_rows_are_below(root, cfg):
    win = tk.Toplevel(root)
    try:
        win.geometry("320x150+0+0")
        task_list = TaskListView(win, cfg)
        task_list.pack(fill="both", expand=True)
        for i in range(20):
            task_list.add_widget(
                TaskItem(task_list.inner_frame, cfg, task_id=str(i), text=f"Task {i}")
            )
        task_list.repack()
        win.update()
        assert task_list._bottom_shadow.winfo_manager() == "place"

        task_list._canvas.yview_moveto(1.0)
        win.update()
        assert task_list._bottom_shadow.winfo_manager() == ""
    finally:
        win.destroy()


def test_scrollbar_stays_hidden_when_content_fits(root, cfg):
    win = tk.Toplevel(root)
    try:
        win.geometry("320x440+0+0")
        task_list = TaskListView(win, cfg)
        task_list.pack(fill="both", expand=True)
        win.update_idletasks()

        widgets = []
        for i in range(2):
            w = TaskItem(task_list.inner_frame, cfg, task_id=str(i), text=f"Task {i}")
            task_list.add_widget(w)
            widgets.append(w)
        task_list.repack()
        win.update_idletasks()

        assert task_list._scrollbar_visible is False

        for w in widgets:
            w.destroy()
        task_list.destroy()
    finally:
        win.destroy()


def test_scroll_increment_matches_task_row_height_to_prevent_split_rows(root, cfg):
    """yscrollincrement must equal a whole task row's footprint, so Tk's
    canvas can never leave a row rendered half-visible at the viewport
    edge (the last row used to be cut in half with no affordance)."""
    win = tk.Toplevel(root)
    try:
        win.geometry("320x150+0+0")
        task_list = TaskListView(win, cfg)
        task_list.pack(fill="both", expand=True)

        widgets = []
        for i in range(10):
            w = TaskItem(task_list.inner_frame, cfg, task_id=str(i), text=f"Task {i}")
            task_list.add_widget(w)
            widgets.append(w)
        task_list.repack()
        win.update_idletasks()

        expected = min(w.winfo_reqheight() for w in widgets) + 2 * cfg.spacing.xs
        assert int(task_list._canvas["yscrollincrement"]) == expected

        for w in widgets:
            w.destroy()
        task_list.destroy()
    finally:
        win.destroy()


# ── Keyboard navigation (#13) ─────────────────


def test_ensure_visible_scrolls_a_row_into_view(root, cfg):
    win = tk.Toplevel(root)
    try:
        win.geometry("320x150+0+0")
        task_list = TaskListView(win, cfg)
        task_list.pack(fill="both", expand=True)
        widgets = []
        for i in range(15):
            w = TaskItem(task_list.inner_frame, cfg, task_id=str(i), text=f"Task {i}")
            task_list.add_widget(w)
            widgets.append(w)
        task_list.repack()
        win.update()
        assert task_list._canvas.canvasy(0) == 0

        task_list.ensure_visible(widgets[-1])
        win.update()
        view_top = task_list._canvas.canvasy(0)
        view_bottom = view_top + task_list._canvas.winfo_height()
        last = widgets[-1]
        assert view_top > 0
        assert last.winfo_y() + last.winfo_height() <= view_bottom + 1

        task_list.ensure_visible(widgets[0])
        win.update()
        assert task_list._canvas.canvasy(0) <= widgets[0].winfo_y()
    finally:
        win.destroy()


# ── Section header hierarchy ──────────────────


def test_section_headers_are_bold_and_use_dedicated_color(root, tmp_path, cfg):
    """Regression for 'headers look like secondary body text': pending/
    completed section headers must render in font_section (bold) and in
    the dedicated section_header colour -- distinct from the plain
    text_secondary/font_footer '+N more' hint."""
    manager = TaskManager(tasks_file=str(tmp_path / "tasks.json"))
    task_a = manager.add_task("Pending A")
    task_b = manager.add_task("Done B", completed=True)

    task_list = TaskListView(root, cfg)
    widgets = []
    for t in (task_a, task_b):
        w = TaskItem(task_list.inner_frame, cfg, task_id=t.id, text=t.text, completed=t.completed)
        task_list.add_widget(w)
        widgets.append(w)
    task_list.repack()

    labels = [w for w in task_list.inner_frame.pack_slaves() if isinstance(w, tk.Label)]
    texts = {lbl.cget("text") for lbl in labels}
    assert "To do" in texts
    assert "Done" in texts
    for lbl in labels:
        assert lbl.cget("fg") == cfg.colors.section_header
        assert "bold" in str(lbl.cget("font"))

    for w in widgets:
        w.destroy()
    task_list.destroy()


def test_section_headers_show_the_strings_as_written(root, cfg):
    """No forced capitals (#137): config.json decides the case."""
    custom = dataclasses.replace(
        cfg,
        strings=dataclasses.replace(
            cfg.strings, section_pending="pendientes · {count}", section_completed="Hechas"
        ),
    )
    task_list = TaskListView(root, custom)
    try:
        for i, done in enumerate((False, True)):
            item = TaskItem(task_list.inner_frame, custom, task_id=str(i), text="t", completed=done)
            task_list.add_widget(item)
        task_list.repack()

        texts = [
            w.cget("text") for w in task_list.inner_frame.pack_slaves() if isinstance(w, tk.Label)
        ]
        assert texts == ["pendientes · 1", "Hechas"]
    finally:
        task_list.destroy()


def test_empty_state_hint_wraps_to_the_list_width(root, cfg):
    """A long hint in a narrow window wraps instead of being cut off (#136)."""
    long_hint = " ".join(["Nothing to do yet, type a task in the field above."] * 3)
    custom = dataclasses.replace(
        cfg, strings=dataclasses.replace(cfg.strings, empty_state=long_hint)
    )
    win = tk.Toplevel(root)
    win.geometry("200x300+0+0")
    task_list = TaskListView(win, custom)
    task_list.pack(fill="both", expand=True)
    try:
        task_list.update_canvas_width(200)
        task_list.repack()
        win.update()
        label = task_list._empty_label
        wrap = int(label.cget("wraplength"))
        assert 0 < wrap <= 200 - 2 * custom.spacing.xl
        assert label.winfo_reqwidth() <= 200
        one_line = tk.Label(
            win, text="x", font=custom.fonts.empty_hint, pady=custom.spacing.xxl
        ).winfo_reqheight()
        assert label.winfo_reqheight() > one_line

        task_list.update_canvas_width(400)
        assert int(label.cget("wraplength")) == 400 - 2 * custom.spacing.xl
    finally:
        win.destroy()


def test_more_hidden_indicator_keeps_plain_style_not_header_style(root, cfg):
    """The 'Show N more' link is a meta note, not a structural separator --
    it must stay lowercase and use link_color/font_footer, not the bold
    uppercase section_header treatment."""
    cfg = cfg.with_settings(max_visible_tasks=3)
    task_list = TaskListView(root, cfg)
    widgets = []
    for i in range(5):
        w = TaskItem(task_list.inner_frame, cfg, task_id=str(i), text=f"Task {i}")
        task_list.add_widget(w)
        widgets.append(w)

    try:
        task_list.repack()
        more_label = next(
            w
            for w in task_list.inner_frame.pack_slaves()
            if isinstance(w, tk.Label) and "more" in w.cget("text")
        )
        assert more_label.cget("text") == cfg.string("more_hidden", count=2)
        assert more_label.cget("fg") == cfg.colors.link_color
        assert "bold" not in str(more_label.cget("font"))
    finally:
        for w in widgets:
            w.destroy()
        task_list.destroy()


# ── "Show N more" is actionable (#12) ─────────


@pytest.fixture
def capped_list(root, monkeypatch, cfg):
    """A TaskListView with 8 tasks and max_visible_tasks=3."""
    cfg = cfg.with_settings(max_visible_tasks=3)
    task_list = TaskListView(root, cfg)
    widgets = []
    for i in range(8):
        w = TaskItem(task_list.inner_frame, cfg, task_id=str(i), text=f"Task {i}")
        task_list.add_widget(w)
        widgets.append(w)
    task_list.repack()
    yield task_list, widgets
    task_list.destroy()


def _show_more_link(task_list):
    links = [
        w
        for w in task_list.inner_frame.pack_slaves()
        if isinstance(w, tk.Label) and w.cget("cursor") == "hand2"
    ]
    return links[0] if links else None


def _packed_ids(widgets):
    return [w.task_id for w in widgets if w.winfo_manager()]


def test_show_more_link_names_the_next_page_and_the_total(capped_list, cfg):
    task_list, widgets = capped_list
    link = _show_more_link(task_list)
    assert link is not None
    assert link.cget("text") == cfg.string("more_hidden_paged", count=3, hidden=5)
    assert _packed_ids(widgets) == ["0", "1", "2"]


def test_clicking_show_more_reveals_one_page_at_a_time(capped_list, cfg):
    task_list, widgets = capped_list

    link = _show_more_link(task_list)
    assert link is not None
    # Lay the list out first, as Tk does before a real click can reach the link.
    link.update_idletasks()
    link.event_generate("<Button-1>")
    assert _packed_ids(widgets) == ["0", "1", "2", "3", "4", "5"]
    link = _show_more_link(task_list)
    assert link is not None
    assert link.cget("text") == cfg.string("more_hidden", count=2)

    link.event_generate("<Button-1>")
    assert _packed_ids(widgets) == [str(i) for i in range(8)]
    assert _show_more_link(task_list) is None


def test_show_more_works_from_the_keyboard(capped_list):
    task_list, _ = capped_list
    link = _show_more_link(task_list)
    assert link is not None
    assert int(link.cget("takefocus")) == 1
    assert link.bind("<Return>")
    assert link.bind("<space>")


def test_revealed_rows_stay_visible_after_a_repack(capped_list):
    """Adding/toggling a task repacks the list: it must not collapse again."""
    task_list, widgets = capped_list
    task_list.show_more()
    task_list.repack()
    assert len(_packed_ids(widgets)) == 6


def test_link_color_is_validated_against_the_list_background():

    assert ("link_color", "content_bg", 4.5) in _CONTRAST_PAIRS


# ── Scrolling over a row ─────────────────────


def test_wheel_over_any_part_of_a_row_scrolls_the_list(root, cfg):
    """TaskItem.bind_scroll routes the wheel from every child widget, including
    the content frame around the text, which the list used to miss."""
    task_list = TaskListView(root, cfg)
    item = TaskItem(task_list.inner_frame, cfg, task_id="1", text="Task")
    task_list.add_widget(item)
    parts = (item, item._card_canvas, item._content, item._label, item._check, item._delete_btn)
    try:
        for part in parts:
            for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                assert part.bind(sequence), (part, sequence)
    finally:
        task_list.destroy()


# ── Incremental repack (#25) ──────────────────


def _list_with(root, cfg, count, completed=()):
    task_list = TaskListView(root, cfg)
    widgets = []
    for i in range(count):
        w = TaskItem(
            task_list.inner_frame, cfg, task_id=str(i), text=f"Task {i}", completed=i in completed
        )
        task_list.add_widget(w)
        widgets.append(w)
    task_list.repack()
    return task_list, widgets


def _packed_rows(task_list):
    """Task rows in the order they are packed (what the user sees, top to bottom)."""
    return [w for w in task_list.inner_frame.pack_slaves() if isinstance(w, TaskItem)]


def _spy_pack(widgets):
    """Record which widgets get packed (moved) from now on."""
    calls = []
    for w in widgets:
        real = w.pack

        def spy(*args, _w=w, _real=real, **kwargs):
            calls.append(_w.task_id)
            _real(*args, **kwargs)

        w.pack = spy
    return calls


def test_repack_reuses_section_headers_and_updates_their_counts(root, cfg):
    # The default titles have no count (#141); a "{count}" in config.json still works.
    cfg = dataclasses.replace(
        cfg,
        strings=dataclasses.replace(
            cfg.strings, section_pending="To do ({count})", section_completed="Done ({count})"
        ),
    )
    task_list, widgets = _list_with(root, cfg, 3, completed={2})
    try:
        children = set(task_list.inner_frame.winfo_children())
        widgets[0].completed_var.set(True)
        task_list.repack()

        assert set(task_list.inner_frame.winfo_children()) == children
        texts = [
            w.cget("text") for w in task_list.inner_frame.pack_slaves() if isinstance(w, tk.Label)
        ]
        assert texts == ["To do (1)", "Done (2)"]
        assert _packed_rows(task_list) == [widgets[1], widgets[0], widgets[2]]
    finally:
        task_list.destroy()


def test_a_swap_moves_only_one_row(root, cfg):
    task_list, widgets = _list_with(root, cfg, 6)
    try:
        calls = _spy_pack(widgets)
        task_list.sync_order(["0", "1", "3", "2", "4", "5"])
        task_list.repack()

        assert calls == ["3"]
        assert [w.task_id for w in _packed_rows(task_list)] == ["0", "1", "3", "2", "4", "5"]
    finally:
        task_list.destroy()


def test_an_unchanged_repack_packs_nothing(root, cfg):
    task_list, widgets = _list_with(root, cfg, 4, completed={1})
    try:
        calls = _spy_pack(widgets)
        task_list.repack()
        assert calls == []
    finally:
        task_list.destroy()


@pytest.mark.parametrize("group_completed", [True, False])
def test_packing_follows_the_visual_order_through_any_sequence_of_changes(
    root, cfg, group_completed
):
    """Random adds, deletes, toggles and moves: after each repack the rows on
    screen are exactly the visual order, capped, with the headers in place."""
    rng = random.Random(25)
    cfg = cfg.with_settings(group_completed=group_completed, max_visible_tasks=5)
    task_list, _ = _list_with(root, cfg, 4)
    next_id = 4
    try:
        for _ in range(120):
            widgets = task_list.task_widgets
            op = rng.choice(["add", "delete", "toggle", "move"] if widgets else ["add"])
            if op == "add":
                w = TaskItem(task_list.inner_frame, cfg, task_id=str(next_id), text="t")
                next_id += 1
                task_list.add_widget(w, index=rng.randint(0, len(widgets)))
            elif op == "delete":
                task_list.remove_widget(rng.choice(widgets))
            elif op == "toggle":
                var = rng.choice(widgets).completed_var
                var.set(not var.get())
            else:
                ids = [w.task_id for w in widgets]
                ids.insert(rng.randint(0, len(ids) - 1), ids.pop(rng.randrange(len(ids))))
                task_list.sync_order(ids)
            task_list.repack()

            visible = task_list.visual_order()[: 5 + task_list._extra_visible]
            assert _packed_rows(task_list) == visible
            slaves = task_list.inner_frame.pack_slaves()
            if not task_list.task_widgets:
                assert slaves == [task_list._empty_label]
                continue
            assert slaves[-1] is task_list._spacer
            if group_completed:
                pending = [w for w in task_list.task_widgets if not w.completed_var.get()]
                if pending:
                    assert slaves[0] is task_list._pending_header
                if len(pending) < len(task_list.task_widgets):
                    header = slaves.index(task_list._completed_header)
                    assert all(
                        not w.completed_var.get()
                        for w in slaves[:header]
                        if isinstance(w, TaskItem)
                    )
    finally:
        task_list.destroy()


# ── Lazy rows (#26) ───────────────────────────


def test_rows_past_the_cap_are_built_only_when_shown(root, cfg):
    cfg = cfg.with_settings(max_visible_tasks=3)
    task_list = TaskListView(root, cfg)
    built = []

    def factory(i):
        def create():
            built.append(str(i))
            return TaskItem(task_list.inner_frame, cfg, task_id=str(i), text=f"Task {i}")

        return create

    try:
        for i in range(8):
            task_list.add_lazy(str(i), False, factory(i))
        assert built == []

        task_list.repack()
        assert built == ["0", "1", "2"]
        assert len(task_list.visual_order()) == 8
        link = _show_more_link(task_list)
        assert link is not None
        assert link.cget("text") == cfg.string("more_hidden_paged", count=3, hidden=5)

        task_list.show_more()
        assert built == ["0", "1", "2", "3", "4", "5"]
        assert [w.task_id for w in _packed_rows(task_list)] == ["0", "1", "2", "3", "4", "5"]
    finally:
        task_list.destroy()


def test_a_lazy_row_keeps_its_group_and_can_be_removed(root, cfg):
    cfg = cfg.with_settings(max_visible_tasks=2)
    task_list = TaskListView(root, cfg)

    def create(i, done):
        return lambda: TaskItem(
            task_list.inner_frame, cfg, task_id=str(i), text="t", completed=done
        )

    try:
        for i, done in enumerate([True, False, False, True]):
            task_list.add_lazy(str(i), done, create(i, done))
        task_list.repack()

        # Pending first: the two pending rows are the ones built and shown.
        assert [r.task_id for r in task_list.visual_order()] == ["1", "2", "0", "3"]
        assert [w.task_id for w in task_list.task_widgets] == ["1", "2"]

        task_list.remove_task("3")  # never built
        task_list.repack()
        assert len(task_list.visual_order()) == 3
        link = _show_more_link(task_list)
        assert link is not None
        assert link.cget("text") == cfg.string("more_hidden", count=1)
    finally:
        task_list.destroy()


def test_remove_tasks_removes_built_and_lazy_rows_in_one_call(root, cfg):
    task_list = TaskListView(root, cfg.with_settings(max_visible_tasks=2, group_completed=False))
    try:
        built = []

        def create(i):
            def build():
                built.append(TaskItem(task_list.inner_frame, cfg, task_id=str(i), text="t"))
                return built[-1]

            return build

        for i in range(4):
            task_list.add_lazy(str(i), False, create(i))
        task_list.repack()
        assert [w.task_id for w in task_list.task_widgets] == ["0", "1"]

        task_list.remove_tasks(["0", "3"])
        assert [r.task_id for r in task_list.visual_order()] == ["1", "2"]
        assert not built[0].winfo_exists()
    finally:
        task_list.destroy()


# ── Only the rows near the view are laid out (#122) ──

WORDS = [
    "alpha",
    "beta",
    "gamma",
    "delta",
    "epsilon",
    "zeta",
    "eta",
    "theta",
    "iota",
    "kappa",
    "lambda",
    "mu",
]


def _mixed_text(i):
    """Short and wrapping texts, so the rows have different heights."""
    return " ".join(WORDS[: (i * 7) % 12 + 1]) * (1 + i % 3)


def _long_list(root, cfg, count, height=300):
    win = tk.Toplevel(root)
    win.geometry(f"320x{height}+0+0")
    task_list = TaskListView(win, cfg.with_settings(max_visible_tasks=count))
    task_list.pack(fill="both", expand=True)
    built = []

    def create(i, done):
        def build():
            built.append(str(i))
            return TaskItem(
                task_list.inner_frame, cfg, task_id=str(i), text=_mixed_text(i), completed=done
            )

        return build

    for i in range(count):
        done = i % 4 == 0
        task_list.add_lazy(str(i), done, create(i, done), text=_mixed_text(i))
    task_list.repack()
    win.update()
    return win, task_list, built


def _assert_rows_where_the_layout_put_them(task_list):
    """Each laid-out row sits exactly where the spacers above it left room for."""
    pady = task_list._cfg.spacing.xs
    for row in task_list.packed_order():
        top, height = task_list._row_spans[row.task_id]
        assert (row.winfo_y() - pady, row.winfo_height() + 2 * pady) == (top, height), row.task_id


def test_a_long_list_builds_only_the_rows_near_the_view(root, cfg):
    win, task_list, built = _long_list(root, cfg, 200)
    try:
        assert 0 < len(built) < 30
        # Before the window shows, the default height stands in for the view's.
        assert {r.task_id for r in task_list.packed_order()} <= set(built)
        # The spacers give the list its full height, so the scrollbar covers every task.
        bottom = max(top + height for top, height in task_list._row_spans.values())
        assert task_list.inner_frame.winfo_height() > bottom
        assert len(task_list._row_spans) == 200
        _assert_rows_where_the_layout_put_them(task_list)
    finally:
        win.destroy()


def test_scrolling_builds_rows_without_moving_the_others(root, cfg):
    win, task_list, built = _long_list(root, cfg, 120)
    try:
        for _ in range(60):
            task_list._canvas.yview_scroll(2, "units")
            win.update()
            _assert_rows_where_the_layout_put_them(task_list)
        task_list._canvas.yview_moveto(1.0)
        win.update()
        _assert_rows_where_the_layout_put_them(task_list)
        assert task_list.shown_order()[-1].task_id in built
        # Rows that left the view are unpacked, not destroyed.
        assert len(task_list.packed_order()) < 30 < len(task_list.task_widgets)
    finally:
        win.destroy()


def test_resizing_keeps_the_spacers_in_step_with_the_rows(root, cfg):
    win, task_list, _ = _long_list(root, cfg, 120)
    try:
        task_list._canvas.yview_moveto(0.5)
        win.update()
        for width in (260, 420, 320):
            win.geometry(f"{width}x300+0+0")
            task_list.update_canvas_width(width)
            win.update()
            _assert_rows_where_the_layout_put_them(task_list)
    finally:
        win.destroy()


def test_ensure_visible_builds_and_shows_a_row_far_below(root, cfg):
    win, task_list, built = _long_list(root, cfg, 150)
    try:
        far = task_list.shown_order()[140]
        assert far.task_id not in built

        widget = task_list.ensure_visible(far)
        win.update()

        assert isinstance(widget, TaskItem)
        assert widget.task_id == far.task_id
        view_top = int(task_list._canvas.canvasy(0))
        assert view_top <= widget.winfo_y()
        assert (
            widget.winfo_y() + widget.winfo_height() <= view_top + task_list._canvas.winfo_height()
        )
        _assert_rows_where_the_layout_put_them(task_list)
    finally:
        win.destroy()


def test_an_unchanged_view_does_not_lay_out_the_list_again(root, cfg):
    win, task_list, _ = _long_list(root, cfg, 50)
    try:
        calls = []
        original = task_list._refresh_window

        def counted() -> None:
            calls.append(1)
            original()

        task_list._refresh_window = counted
        for _ in range(3):
            win.update()
        assert calls == []
    finally:
        win.destroy()
