"""Scrollable, grouped list of task rows."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Iterable
from typing import Any

from ..config import AppConfig
from .task_item import BoolValue, RowHeights, TaskItem

# Options of one ``pack()`` call.
PackOptions = dict[str, Any]

# Rows are laid out this far above and below the view, as a share of its height,
# so scrolling a little shows rows that are already there.
_BUFFER_SHARE = 0.5


class LazyRow:
    """A task whose row has not been built yet: enough to sort, count and measure it.

    ``create`` builds the real ``TaskItem`` the first time the row comes near the view.
    """

    __slots__ = ("completed_var", "create", "task_id", "task_text")

    def __init__(
        self, task_id: str, completed: bool, create: Callable[[], TaskItem], text: str = ""
    ) -> None:
        self.task_id = task_id
        self.completed_var = BoolValue(completed)
        self.create = create
        self.task_text = text


# One entry of the list: a built row or one still waiting to be shown.
Row = TaskItem | LazyRow
# One entry of the layout: a row, or a header, separator, link or spacer.
Entry = Row | tk.Widget


class TaskListView(tk.Frame):
    """Scrollable canvas hosting TaskItem widgets with optional grouping."""

    def __init__(self, master: tk.Misc, cfg: AppConfig, **kwargs: Any) -> None:
        self._cfg = cfg
        super().__init__(
            master,
            bg=self._cfg.colors.content_bg,
            highlightthickness=0,
            bd=0,
            **kwargs,
        )
        self._scrollbar_visible = False
        # Every task, in the model's order. Rows past the visible cap stay LazyRow.
        self._rows: list[Row] = []
        # Rows revealed past max_visible_tasks with "Show N more" (whole pages).
        self._extra_visible = 0
        # Only the rows near the view are packed; spacers stand in for the others (#122).
        self._row_heights = RowHeights(self, cfg)
        self._fillers: list[tk.Frame] = []
        # Top and height of each shown row in the inner frame, from the last layout.
        self._row_spans: dict[str, tuple[int, int]] = {}
        self._window_job: str | None = None
        # The last view the scrollbar was told about: an unchanged one needs no new layout.
        self._last_view: tuple[float, float] | None = None

        # Scrollbar
        self._scrollbar = tk.Scrollbar(
            self,
            orient="vertical",
            width=self._cfg.settings.scrollbar_width,
            troughcolor=self._cfg.colors.scrollbar_track,
            bg=self._cfg.colors.scrollbar_thumb,
            activebackground=self._cfg.colors.scrollbar_thumb,
            bd=0,
            highlightthickness=0,
            relief="flat",
        )

        # Canvas
        self._canvas = tk.Canvas(
            self,
            bg=self._cfg.colors.content_bg,
            highlightthickness=0,
            bd=0,
            yscrollcommand=self._scrollbar_set,
        )
        self._scrollbar.config(command=self._canvas.yview)

        # Inner frame
        self._inner = tk.Frame(
            self._canvas,
            bg=self._cfg.colors.content_bg,
            highlightthickness=0,
            bd=0,
        )

        self._canvas.pack(side="left", fill="both", expand=True)
        self._canvas_win_id = self._canvas.create_window(
            (0, 0),
            window=self._inner,
            anchor="nw",
            width=self._cfg.settings.default_width,
        )

        # "More content below" indicator — shown only while scrolled above
        # the bottom. It uses separator_color, not the card shadow: the themes
        # make shadow_color fully transparent, which would hide the strip.
        self._bottom_shadow = tk.Frame(
            self,
            bg=self._cfg.colors.separator_color,
            height=3,
            bd=0,
            highlightthickness=0,
        )
        self._bottom_shadow_visible = False

        # Empty state label
        self._empty_label = tk.Label(
            self._inner,
            text=self._cfg.string("empty_state"),
            fg=self._cfg.colors.empty_state_fg,
            bg=self._cfg.colors.content_bg,
            font=self._cfg.fonts.empty_hint,
            pady=self._cfg.spacing.xxl,
        )

        # Section headers, separator, "Show N more" link and bottom spacer are
        # created once and only re-packed (and re-labelled) by repack().
        self._pending_header = self._make_section_label()
        self._completed_header = self._make_section_label()
        self._separator = tk.Frame(
            self._inner,
            bg=self._cfg.colors.separator_color,
            height=self._cfg.settings.separator_height,
            bd=0,
        )
        self._more_link = self._make_show_more_link()
        self._spacer = tk.Frame(
            self._inner, bg=self._cfg.colors.content_bg, height=self._cfg.spacing.lg, bd=0
        )

        sp = self._cfg.spacing
        self._row_opts: PackOptions = {"fill": "x", "pady": sp.xs, "padx": sp.md}
        self._pack_opts: dict[tk.Widget, PackOptions] = {
            self._empty_label: {"fill": "x", "padx": sp.xl},
            self._pending_header: {"fill": "x", "padx": sp.xl, "pady": (sp.md, sp.xs)},
            self._separator: {"fill": "x", "padx": sp.xl, "pady": (sp.lg, sp.xs)},
            self._completed_header: {"fill": "x", "padx": sp.xl, "pady": (sp.xs, sp.xs)},
            self._more_link: {"anchor": "w", "padx": sp.xl, "pady": (sp.xs, sp.xs)},
            self._spacer: {"fill": "x"},
        }

        # Rows change height when their text re-wraps (e.g. on resize), so the
        # scroll region follows the inner frame's size instead of only repack().
        self._inner.bind("<Configure>", self._on_inner_configure)

        # A taller or narrower view needs other rows laid out.
        self._canvas.bind("<Configure>", lambda _e: self._schedule_window())

        # Mousewheel on canvas & inner frame
        for w in (self._canvas, self._inner):
            w.bind("<MouseWheel>", self._on_mousewheel)
            w.bind("<Button-4>", self._on_mousewheel)
            w.bind("<Button-5>", self._on_mousewheel)

    # ── Public API ───────────────────────────

    @property
    def task_widgets(self) -> list[TaskItem]:
        """The rows built so far, in insertion order (rows never shown are not built)."""
        return [r for r in self._rows if isinstance(r, TaskItem)]

    @property
    def row_count(self) -> int:
        """How many tasks the list holds, built or not."""
        return len(self._rows)

    def visual_order(self) -> list[Row]:
        """Return rows in the order they are rendered (hidden ones included, last).

        Mirrors ``_layout``: when grouping is
        enabled, pending widgets come first, then completed ones; each
        group otherwise keeps insertion order.
        """
        if self._cfg.settings.group_completed:
            pending = [r for r in self._rows if not r.completed_var.get()]
            completed = [r for r in self._rows if r.completed_var.get()]
            return pending + completed
        return list(self._rows)

    def sync_order(self, task_ids: list[str]) -> None:
        """Reorder the insertion-order list to match the model's *task_ids*.

        A reorder moves a task within the model (pop + insert), which with
        grouping can jump over tasks of the other group; swapping just the
        two widgets would leave the widget order out of step with the model.
        """
        position = {task_id: i for i, task_id in enumerate(task_ids)}
        self._rows.sort(key=lambda r: position.get(r.task_id, len(position)))

    def shown_order(self) -> list[Row]:
        """Rows inside the cap, top to bottom, whether laid out yet or not.

        Keyboard navigation walks this order, so it reaches rows far from the view.
        """
        visual = self.visual_order()
        return visual[: self._cfg.settings.max_visible_tasks + self._extra_visible]

    def packed_order(self) -> list[TaskItem]:
        """Rows laid out right now (the ones near the view), top to bottom."""
        return [r for r in self.visual_order() if isinstance(r, TaskItem) and r.winfo_manager()]

    def ensure_visible(self, row: Row) -> TaskItem | None:
        """Scroll just enough for *row* to be fully inside the view, and return its widget.

        A row far from the view is not laid out (or not built) yet: the view
        first jumps to where the layout puts it, which lays it out.
        """
        current = self._row_by_id(row.task_id)
        if current is None:
            return None
        if not (isinstance(current, TaskItem) and current.winfo_manager()):
            span = self._row_spans.get(current.task_id)
            if span is None:
                return None
            self._scroll_into_view(*span)
            self._refresh_window()
            current = self._row_by_id(row.task_id)
            if not isinstance(current, TaskItem):
                return None
        self._inner.update_idletasks()
        self._scroll_into_view(current.winfo_y(), current.winfo_height())
        # The view moved: lay out the rows around it before the next frame is drawn.
        self._refresh_window()
        return current

    def _scroll_into_view(self, top: int, height: int) -> None:
        """Scroll just enough for the span *top*..*top + height* of the inner frame to show."""
        self._inner.update_idletasks()
        total = self._inner.winfo_height()
        view_h = self._canvas.winfo_height()
        if total <= 0 or view_h <= 1:
            return
        bottom = top + height
        view_top = int(self._canvas.canvasy(0))
        # Tk rounds the view origin to the nearest yscrollincrement, so aim at a
        # multiple of it: down when scrolling up, up when scrolling down.
        step = max(1, int(self._canvas.cget("yscrollincrement")))
        if top < view_top:
            self._canvas.yview_moveto((top // step) * step / total)
        elif bottom > view_top + view_h:
            self._canvas.yview_moveto(-(-(bottom - view_h) // step) * step / total)

    def _row_by_id(self, task_id: str) -> Row | None:
        return next((r for r in self._rows if r.task_id == task_id), None)

    @property
    def inner_frame(self) -> tk.Frame:
        return self._inner

    def add_widget(self, widget: TaskItem, index: int | None = None) -> None:
        """Add *widget* at *index* of the insertion order (the end by default).

        The insertion order mirrors the TaskManager's list, so a restored task
        is inserted at its model index.
        """
        self._insert_row(widget, index)
        widget.bind_scroll(self._on_mousewheel)

    def add_lazy(
        self,
        task_id: str,
        completed: bool,
        create: Callable[[], TaskItem],
        index: int | None = None,
        text: str = "",
    ) -> None:
        """Add a task whose row is built by *create* only when it first comes near the view.

        A long list starts by building the rows that fit in the window; *text*
        gives the height of the others until they are built.
        """
        self._insert_row(LazyRow(task_id, completed, create, text), index)

    def _insert_row(self, row: Row, index: int | None) -> None:
        if index is None:
            self._rows.append(row)
        else:
            self._rows.insert(index, row)

    def remove_widget(self, widget: TaskItem) -> None:
        if widget in self._rows:
            self._rows.remove(widget)
        widget.destroy()

    def remove_task(self, task_id: str) -> None:
        """Remove a task's row, built or not."""
        self.remove_tasks([task_id])

    def remove_tasks(self, task_ids: Iterable[str]) -> None:
        """Remove the rows of *task_ids*, built or not, in one pass over the list."""
        doomed = set(task_ids)
        kept: list[Row] = []
        for row in self._rows:
            if row.task_id not in doomed:
                kept.append(row)
            elif isinstance(row, TaskItem):
                row.destroy()
        self._rows = kept

    def repack(self) -> None:
        """Bring the rendered rows in line with the task order, grouping and cap.

        Incremental: the structural widgets are reused, and only the widgets
        that are missing or out of place are packed, so a swap while dragging
        moves one row instead of re-laying out the whole list.
        """
        self._refresh_window()

    def update_canvas_width(self, width: int) -> None:
        """Resize the rows to *width*.

        Called on every motion event while the window is being resized, so it
        doesn't flush the layout: Tk lays out a burst of events once, and the
        inner frame's ``<Configure>`` updates the scroll region afterwards.
        The spacers of the rows not laid out get their new height once, at idle.
        """
        self._canvas.itemconfigure(self._canvas_win_id, width=width)
        self._schedule_window()

    def destroy(self) -> None:
        # A layout still waiting for idle would run on destroyed widgets.
        if self._window_job is not None:
            self.after_cancel(self._window_job)
            self._window_job = None
        super().destroy()

    def _schedule_window(self) -> None:
        """Lay out the rows around the view again once Tk is idle (after a scroll or resize)."""
        if self._window_job is None:
            self._window_job = self.after_idle(self._refresh_window)

    def _refresh_window(self) -> None:
        if self._window_job is not None:
            self.after_cancel(self._window_job)
            self._window_job = None
        self._apply_layout(self._windowed(self._layout()))
        self._update_scroll_region()

    # ── Private helpers ──────────────────────

    def show_more(self) -> None:
        """Reveal the next page (``max_visible_tasks`` rows) of hidden tasks."""
        self._extra_visible += self._cfg.settings.max_visible_tasks
        self.repack()

    def _show_more_text(self, hidden_count: int) -> str:
        page = min(hidden_count, self._cfg.settings.max_visible_tasks)
        if page < hidden_count:
            return self._cfg.string("more_hidden_paged", count=page, hidden=hidden_count)
        return self._cfg.string("more_hidden", count=page)

    def _make_show_more_link(self) -> tk.Label:
        """The "Show N more" link under the list, for rows past the cap.

        Deliberately not routed through _make_section_label: this is a
        meta hint, not a structural section separator, so it keeps the
        plain footer-sized link styling rather than the semibold
        section-header treatment.
        """
        link = tk.Label(
            self._inner,
            fg=self._cfg.colors.link_color,
            bg=self._cfg.colors.content_bg,
            font=self._cfg.fonts.footer,
            anchor="w",
            cursor="hand2",
            takefocus=True,
            highlightthickness=1,
            highlightbackground=self._cfg.colors.content_bg,
            highlightcolor=self._cfg.colors.border_focus,
        )
        underline = (*self._cfg.fonts.footer[:2], "underline")
        link.bind("<Button-1>", lambda _: self.show_more())
        link.bind("<Return>", lambda _: self.show_more())
        link.bind("<space>", lambda _: self.show_more())
        link.bind("<Enter>", lambda _: link.config(fg=self._cfg.colors.link_hover, font=underline))
        link.bind(
            "<Leave>",
            lambda _: link.config(fg=self._cfg.colors.link_color, font=self._cfg.fonts.footer),
        )
        link.bind("<MouseWheel>", self._on_mousewheel)
        return link

    def _built(self, row: LazyRow, index: int) -> TaskItem:
        """Build the TaskItem of the lazy *row*, at *index* of the insertion order."""
        widget = row.create()
        widget.completed_var.set(row.completed_var.get())
        widget.bind_scroll(self._on_mousewheel)
        self._rows[index] = widget
        return widget

    def _layout(self) -> list[Entry]:
        """Everything the inner frame shows, top to bottom, rows not built yet included.

        Rows past the cap (``max_visible_tasks`` across both groups, in the
        visual order, plus the pages revealed with "Show N more") are left
        out. Also updates the texts of the section headers and the "Show N
        more" link.
        """
        if not self._rows:
            return [self._empty_label]

        shown = self.shown_order()
        hidden_count = len(self._rows) - len(shown)
        shown_ids = {id(r) for r in shown}
        layout: list[Entry] = []
        if self._cfg.settings.group_completed:
            pending = [r for r in self._rows if not r.completed_var.get()]
            completed = [r for r in self._rows if r.completed_var.get()]
            if pending:
                self._set_text(
                    self._pending_header,
                    self._cfg.string("section_pending", count=len(pending)).upper(),
                )
                layout.append(self._pending_header)
                layout += [r for r in pending if id(r) in shown_ids]
            if completed:
                if pending:
                    layout.append(self._separator)
                self._set_text(
                    self._completed_header,
                    self._cfg.string("section_completed", count=len(completed)).upper(),
                )
                layout.append(self._completed_header)
                layout += [r for r in completed if id(r) in shown_ids]
        else:
            layout += shown

        if hidden_count:
            self._set_text(self._more_link, self._show_more_text(hidden_count))
            layout.append(self._more_link)
        layout.append(self._spacer)
        return layout

    def _windowed(self, layout: list[Entry]) -> list[tk.Widget]:
        """The widgets to pack for *layout*: the rows near the view, spacers for the rest.

        Rows that come near the view are built. The headers, separator and
        link are always packed: they are few and cheap.
        """
        view_top, view_height = self._viewport()
        buffer = int(view_height * _BUFFER_SHARE)
        low, high = view_top - buffer, view_top + view_height + buffer
        row_width = self._row_width()
        row_pady = 2 * self._cfg.spacing.xs

        widgets: list[tk.Widget] = []
        spans: dict[str, tuple[int, int]] = {}
        fillers = iter(self._fillers)
        gap = 0  # Height of the rows skipped since the last packed widget.
        positions: dict[int, int] = {}  # Where each row sits in self._rows, if one is built.

        def close_gap() -> None:
            nonlocal gap
            if gap:
                widgets.append(self._filler(next(fillers, None), gap))
                gap = 0

        y = 0
        for entry in layout:
            if not isinstance(entry, (TaskItem, LazyRow)):
                close_gap()
                widgets.append(entry)
                y += self._widget_height(entry)
                continue
            height = row_pady + self._row_heights.card_height(
                entry.task_text, entry.completed_var.get(), row_width
            )
            spans[entry.task_id] = (y, height)
            if y + height > low and y < high:
                close_gap()
                if isinstance(entry, LazyRow):
                    if not positions:
                        positions = {id(r): i for i, r in enumerate(self._rows)}
                    entry = self._built(entry, positions[id(entry)])
                widgets.append(entry)
            else:
                gap += height
            y += height
        close_gap()
        self._row_spans = spans
        return widgets

    def _filler(self, filler: tk.Frame | None, height: int) -> tk.Frame:
        """A spacer *height* tall standing in for rows not laid out: *filler*, or a new one."""
        if filler is None:
            filler = tk.Frame(self._inner, bg=self._cfg.colors.content_bg, bd=0, height=height)
            filler.bind("<MouseWheel>", self._on_mousewheel)
            self._fillers.append(filler)
            self._pack_opts[filler] = {"fill": "x"}
        elif int(filler.cget("height")) != height:
            filler.config(height=height)
        return filler

    def _viewport(self) -> tuple[int, int]:
        """Top and height of the view, in inner-frame pixels.

        Before the window is shown the canvas is 1 px tall, so the default
        window height stands in for it.
        """
        height = self._canvas.winfo_height()
        if height <= 1:
            height = self._cfg.settings.default_height
        return int(self._canvas.canvasy(0)), height

    def _row_width(self) -> int:
        """Width of a row: the inner frame's width less the rows' side padding."""
        inner_width = int(float(self._canvas.itemcget(self._canvas_win_id, "width")))
        return inner_width - 2 * self._cfg.spacing.md

    def _widget_height(self, widget: tk.Widget) -> int:
        """Height a header, separator, link or spacer takes, with its padding."""
        pady = self._pack_opts.get(widget, {}).get("pady", 0)
        top, bottom = pady if isinstance(pady, tuple) else (pady, pady)
        return widget.winfo_reqheight() + top + bottom

    def _apply_layout(self, layout: list[tk.Widget]) -> None:
        """Pack *layout* in order, touching only what differs from the current packing."""
        wanted = set(layout)
        current = []
        for w in self._inner.pack_slaves():
            if w in wanted:
                current.append(w)
            else:
                w.pack_forget()

        for i, w in enumerate(layout):
            if i < len(current) and current[i] is w:
                continue
            if w in current:
                current.remove(w)
            opts = self._pack_opts.get(w, self._row_opts)
            if i > 0:
                w.pack(**opts, after=layout[i - 1])
            elif current:
                w.pack(**opts, before=current[0])
            else:
                w.pack(**opts)
            current.insert(i, w)

    @staticmethod
    def _set_text(label: tk.Label, text: str) -> None:
        """Change *label*'s text only when it differs (a change re-lays out the label)."""
        if label.cget("text") != text:
            label.config(text=text)

    def _make_section_label(self) -> tk.Label:
        # Small uppercase semibold text in the muted section_header colour: it
        # labels the group without competing with the task text or the header.
        return tk.Label(
            self._inner,
            fg=self._cfg.colors.section_header,
            bg=self._cfg.colors.content_bg,
            font=self._cfg.fonts.section,
            anchor="w",
        )

    def _update_scroll_region(self) -> None:
        bbox = self._canvas.bbox("all")
        if bbox:
            region = " ".join(map(str, bbox))
            # Setting the same region again still makes the canvas report its view.
            if self._canvas.cget("scrollregion") != region:
                self._canvas.config(scrollregion=bbox)
        self._sync_scroll_increment()

    def _on_inner_configure(self, event: tk.Event | None = None) -> None:
        self._update_scroll_region()

    def _sync_scroll_increment(self) -> None:
        """Scroll in steps of one single-line task row.

        Tk's canvas constrains the visible y-origin to multiples of
        ``yscrollincrement`` for every scroll source (wheel, scrollbar
        drag/click). Rows whose text wraps are taller, so the step is the
        *shortest* row: a wheel notch never jumps past more than one row,
        and lists of single-line tasks still scroll by exactly one row.
        """
        built = self.task_widgets
        if not built:
            self._canvas.config(yscrollincrement=1)
            return
        row_height = min(w.winfo_reqheight() for w in built) + 2 * self._cfg.spacing.xs
        self._canvas.config(yscrollincrement=max(1, row_height))

    def _scrollbar_set(self, first: float | str, last: float | str) -> None:
        self._scrollbar.set(first, last)
        first_f, last_f = float(first), float(last)
        if (first_f, last_f) != self._last_view:
            # The view moved or the list changed size: other rows may now be near the view.
            self._last_view = (first_f, last_f)
            self._schedule_window()
        if self._canvas.winfo_height() <= 1:
            # Not laid out yet: every list looks too long for a 1 px view. The canvas
            # reports its view again once it has its real height.
            return
        needs_scroll = not (first_f <= 0.0 and last_f >= 1.0)
        if needs_scroll and not self._scrollbar_visible:
            self._scrollbar.pack(side="right", fill="y")
            self._scrollbar_visible = True
        elif not needs_scroll and self._scrollbar_visible:
            self._scrollbar.pack_forget()
            self._scrollbar_visible = False

        show_shadow = needs_scroll and last_f < 0.999
        if show_shadow and not self._bottom_shadow_visible:
            self._bottom_shadow.place(relx=0, rely=1.0, relwidth=1.0, anchor="sw")
            self._bottom_shadow_visible = True
        elif not show_shadow and self._bottom_shadow_visible:
            self._bottom_shadow.place_forget()
            self._bottom_shadow_visible = False

    def _on_mousewheel(self, event: tk.Event) -> None:
        if event.num == 4:
            delta = -1
        elif event.num == 5:
            delta = 1
        else:
            delta = int(-1 * (event.delta / 120))
        self._canvas.yview_scroll(delta, "units")


# ─────────────────────────────────────────────
# Main application controller
