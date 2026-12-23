"""Self-contained task-row widget with:
* Custom-drawn Canvas checkbox (consistent cross-platform)
* Hover-reveal delete button
* Distinct completed vs pending visual states
* Keyboard-accessible delete
* Inline text editing (double-click or F2)
* Keyboard focus with a visible focus ring (arrows, Space, Delete, Alt+arrows)
* Drag-and-drop callbacks
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass

from ..colors import blend_alpha_hex, is_transparent_hex
from ..config import AppConfig
from .checkbox import CustomCheckbox
from .drawing import (
    RoundedRect,
    draw_rounded_rect,
    move_rounded_rect,
    recolor_rounded_rect,
)
from .icons import button_face
from .inline_editor import InlineEditor

# Never wrap narrower than this, so a tiny window doesn't stack one word per line.
_MIN_WRAP_WIDTH = 60
# Room the drop shadow takes along the bottom and right edges of a card.
_SHADOW_PX = 2


def shadow_px(cfg: AppConfig) -> int:
    """How far the card's shadow sticks out; a fully transparent one gets no room."""
    return 0 if is_transparent_hex(cfg.colors.shadow_color) else _SHADOW_PX


def label_wrap_width(
    cfg: AppConfig, content_width: int, check_width: int, button_width: int
) -> int:
    """Width the task text wraps at, inside a content frame *content_width* wide.

    Room for the delete button is always reserved, so revealing it on hover
    never re-wraps the text.
    """
    reserved = (
        2 * cfg.settings.item_padding_x
        + check_width
        + cfg.spacing.md
        + button_width
        + cfg.spacing.sm
    )
    return max(_MIN_WRAP_WIDTH, content_width - reserved)


def card_height(cfg: AppConfig, label_height: int, check_height: int) -> int:
    """Height of a row's card around a label *label_height* tall.

    Both heights include the top padding ``first_line_offsets`` gives them.
    """
    content = max(label_height, check_height) + 2 * cfg.settings.item_padding_y
    return content + 2 * cfg.settings.border_radius + shadow_px(cfg)


@dataclass(frozen=True, slots=True)
class TextMetrics:
    """Where a task label's lines are: the line height and the label's inner padding."""

    line_height: int
    pad_x: int
    pad_y: int

    @classmethod
    def of(cls, label: tk.Label, font: object) -> TextMetrics:
        line = int(label.tk.call("font", "metrics", font, "-linespace"))
        # cget() can return a Tcl object for screen distances: let Tk turn them into pixels.
        border, pad_x, pad_y = (
            label.winfo_pixels(str(label.cget(option))) for option in ("bd", "padx", "pady")
        )
        return cls(line, border + pad_x, border + pad_y)

    def lines_in(self, label_height: int) -> int:
        """How many lines a label *label_height* tall holds."""
        return max(1, round((label_height - 2 * self.pad_y) / self.line_height))


def first_line_offsets(metrics: TextMetrics, check_size: int) -> tuple[int, int]:
    """Top padding of the checkbox and of the label (#139).

    Centres the checkbox on the label's first line, however many lines the
    task wraps to. A checkbox taller than the line moves the label down instead.
    """
    first_line = metrics.line_height + 2 * metrics.pad_y
    span = max(first_line, check_size)
    return (span - check_size) // 2, (span - first_line) // 2


class BoolValue:
    """``get()``/``set()`` holder with the same interface as ``tk.BooleanVar``.

    No widget is bound to the completed flag, so a Tcl variable isn't needed,
    and a plain attribute avoids tying each row's state to the Tcl interpreter.
    """

    __slots__ = ("_value",)

    def __init__(self, value: bool = False) -> None:
        self._value = bool(value)

    def get(self) -> bool:
        return self._value

    def set(self, value: bool) -> None:
        self._value = bool(value)


@dataclass(frozen=True, slots=True)
class RowCallbacks:
    """What a task row reports to its owner. Every callback is optional.

    The app builds one and shares it with every row, instead of passing eight
    callbacks to each ``TaskItem``.
    """

    on_status_change: Callable[[TaskItem], None] | None = None
    on_delete: Callable[[TaskItem], None] | None = None
    on_drag_start: Callable[[TaskItem, tk.Event], None] | None = None
    on_drag_do: Callable[[TaskItem, tk.Event], None] | None = None
    on_drag_stop: Callable[[TaskItem, tk.Event], None] | None = None
    # Returns the text that was stored, or None to keep the old text.
    on_text_change: Callable[[TaskItem, str], str | None] | None = None
    # Up/Down (-1/+1) to the adjacent row, and Alt+Up/Down to move the task.
    on_navigate: Callable[[TaskItem, int], None] | None = None
    on_move: Callable[[TaskItem, int], None] | None = None


_NO_CALLBACKS = RowCallbacks()


class TaskItem(tk.Frame):
    """One task row: custom checkbox │ label │ delete button.

    Exposes ``task_id`` and ``completed_var``. Its child widgets stay private;
    the list routes scrolling through them with ``bind_scroll``.
    """

    def __init__(
        self,
        master: tk.Misc,
        cfg: AppConfig,
        task_id: str,
        text: str,
        completed: bool = False,
        callbacks: RowCallbacks = _NO_CALLBACKS,
        **kwargs,
    ) -> None:
        self._cfg = cfg
        super().__init__(
            master,
            bg=self._cfg.colors.content_bg,
            highlightthickness=0,
            bd=0,
            **kwargs,
        )

        # Identity
        self.task_id: str = task_id
        self.task_text: str = text

        # Callbacks
        self._callbacks = callbacks

        # State
        self.completed_var = BoolValue(completed)
        self._is_hovered = False
        self._is_dragging = False
        self._drag_active = False
        self._has_focus = False
        self._delete_visible = False
        self._card_fill = (
            self._cfg.colors.item_bg_completed if completed else self._cfg.colors.item_bg
        )
        self._radius = self._cfg.settings.border_radius
        # A fully transparent shadow (both presets) is neither drawn nor given room.
        self._shadow_px = shadow_px(self._cfg)
        # shadow_color has an alpha channel Tk can't draw: flatten it once.
        self._shadow_fill = blend_alpha_hex(
            self._cfg.colors.shadow_color, self._cfg.colors.content_bg
        )
        # The canvas items of the shadow and the main card, and the size they were drawn at.
        self._shadow: RoundedRect | None = None
        self._card: RoundedRect | None = None
        self._card_size = (0, 0)

        # ── Card background (rounded rect + subtle drop shadow) ──
        # tk.Frame/tk.Label can't draw rounded corners natively, so the
        # visible "card" is drawn on a Canvas behind a content Frame that
        # is inset by _radius — the drawn corners are never covered by the
        # (square-cornered) content frame sitting on top of them.
        # The card canvas is also the row's keyboard focus target (Tab/arrows).
        self._card_canvas = tk.Canvas(
            self,
            bg=self._cfg.colors.content_bg,
            highlightthickness=0,
            bd=0,
            takefocus=1,
        )
        self._card_canvas.pack(fill="both", expand=True)
        self._card_canvas.bind("<Configure>", self._on_canvas_configure)

        self._content = tk.Frame(
            self._card_canvas,
            bg=self._card_fill,
            padx=self._cfg.settings.item_padding_x,
            pady=self._cfg.settings.item_padding_y,
        )
        self._content_win = self._card_canvas.create_window(
            self._radius,
            self._radius,
            window=self._content,
            anchor="nw",
        )

        # ── Custom Checkbox ─────────────────
        # Packed below, once the label tells where its first line is.
        self._check = CustomCheckbox(
            self._content,
            size=self._cfg.settings.checkbox_size,
            checked=completed,
            command=self._handle_status_change,
            bg=self._card_fill,
            check_color=self._cfg.colors.checkbox_check,
            border_color=self._cfg.colors.checkbox_border,
            hover_color=self._cfg.colors.checkbox_hover_bg,
            box_color=self._cfg.colors.checkbox_bg,
            mark_color=self._cfg.colors.checkbox_mark,
            round_box=self._cfg.settings.checkbox_round,
        )

        # ── Label ───────────────────────────
        self._label = tk.Label(
            self._content,
            text=text,
            fg=self._cfg.colors.text_primary,
            bg=self._card_fill,
            font=self._cfg.fonts.body,
            anchor="w",
            justify="left",
        )
        # The checkbox and the label line up on the label's first line (#139).
        self._metrics = TextMetrics.of(self._label, self._cfg.fonts.body)
        check_top, self._label_top = first_line_offsets(
            self._metrics, self._check.winfo_reqheight()
        )
        self._check_height = self._check.winfo_reqheight() + check_top
        self._check.pack(
            side="left", anchor="n", padx=(0, self._cfg.spacing.md), pady=(check_top, 0)
        )
        self._pack_main(self._label)
        # Set from the row's real width in ``_on_canvas_configure``; 0 = no wrap.
        self._wrap_width = 0
        # Inline editor, only while editing (see begin_edit).
        self._editor: InlineEditor | None = None

        # ── Delete button (hidden by default) ──
        # A trash can, not the ✕ that closes the app (#140).
        delete_text, delete_font = button_face(
            self._cfg, self, "btn_delete", self._cfg.fonts.footer
        )
        self._delete_btn = tk.Button(
            self._content,
            text=delete_text,
            command=self._handle_delete,
            bg=self._card_fill,
            fg=self._cfg.colors.text_secondary,
            bd=0,
            activebackground=self._cfg.colors.btn_danger_hover,
            activeforeground=self._cfg.colors.text_on_danger,
            cursor="hand2",
            font=delete_font,
            width=2,
            relief="flat",
            takefocus=True,
        )

        # ── Bindings ────────────────────────
        self._bind_hover()
        self._bind_drag()
        self._bind_keyboard()

        self._init_card_size()
        self._update_style()

    def _init_card_size(self) -> None:
        """Give the card canvas an initial size before its first <Configure>.

        Both values are placeholders: once the parent's geometry manager
        allocates the row's real width, ``_on_canvas_configure`` wraps the
        label to it and resizes the card to the wrapped text's height.

        The content frame's own requested size is still 1x1 here (Tk computes
        it at idle time), so it is added up from the children instead of
        flushing the app's idle queue once per row.
        """
        content_w = (
            self._check.winfo_reqwidth()
            + self._cfg.spacing.md
            + self._label.winfo_reqwidth()
            + 2 * self._cfg.settings.item_padding_x
        )
        content_h = self._content_req_height()
        span = 2 * self._radius + self._shadow_px
        self._card_canvas.config(width=content_w + span, height=content_h + span)
        self._card_canvas.itemconfigure(self._content_win, width=content_w)

    # ── Binding setup ────────────────────────

    def _bind_hover(self) -> None:
        # card_canvas covers essentially all of `self` visually (including
        # the card's padding margin), so it needs the same bindings for
        # hover to trigger anywhere within the row, not just over the label.
        for w in (self, self._card_canvas, self._label, self._check):
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)
        self._delete_btn.bind("<Enter>", self._on_delete_btn_enter)
        self._delete_btn.bind("<Leave>", self._on_delete_btn_leave)

    def _bind_drag(self) -> None:
        for w in (self, self._card_canvas, self._label):
            w.bind("<Button-1>", self._start_drag)
            w.bind("<B1-Motion>", self._do_drag)
            w.bind("<ButtonRelease-1>", self._stop_drag)

    def _bind_keyboard(self) -> None:
        self._delete_btn.bind("<Return>", lambda e: self._handle_delete())
        self._delete_btn.bind("<space>", lambda e: self._handle_delete())
        self._label.bind("<Double-Button-1>", lambda e: self.begin_edit())

        c = self._card_canvas
        c.bind("<FocusIn>", self._on_focus_in)
        c.bind("<FocusOut>", self._on_focus_out)
        c.bind("<Up>", lambda e: self._navigate(-1))
        c.bind("<Down>", lambda e: self._navigate(1))
        c.bind("<Alt-Up>", lambda e: self._move(-1))
        c.bind("<Alt-Down>", lambda e: self._move(1))
        c.bind("<space>", self._key_toggle)
        c.bind("<Delete>", self._key_delete)
        c.bind("<F2>", self._key_edit)
        c.bind("<Return>", self._key_edit)

    # ── Keyboard focus ───────────────────────

    @property
    def has_focus(self) -> bool:
        return self._has_focus

    def focus_row(self) -> None:
        """Give this row keyboard focus (shows the focus ring)."""
        self._card_canvas.focus_set()

    def toggle(self) -> None:
        """Flip completed, exactly like clicking the checkbox."""
        self._check.checked = not self._check.checked
        self._handle_status_change()

    def _on_focus_in(self, event: tk.Event | None = None) -> None:
        self._has_focus = True
        self._redraw_card()

    def _on_focus_out(self, event: tk.Event | None = None) -> None:
        self._has_focus = False
        self._redraw_card()

    def _navigate(self, delta: int) -> str:
        if self._callbacks.on_navigate:
            self._callbacks.on_navigate(self, delta)
        return "break"

    def _move(self, delta: int) -> str:
        if self._callbacks.on_move:
            self._callbacks.on_move(self, delta)
        return "break"

    def _key_toggle(self, event: tk.Event | None = None) -> str:
        self.toggle()
        return "break"

    def _key_delete(self, event: tk.Event | None = None) -> str:
        self._handle_delete()
        return "break"

    def _key_edit(self, event: tk.Event | None = None) -> str:
        self.begin_edit()
        return "break"

    # ── Inline edit ──────────────────────────

    @property
    def is_editing(self) -> bool:
        """Whether the inline editor is open (read by tests; the row tracks it itself)."""
        return self._editor is not None

    def begin_edit(self) -> None:
        """Swap the label for an editor holding the task text, selected and focused.

        The editor wraps the text like the label and is as tall, so the row
        keeps its height (#138). The delete button stays hidden meanwhile.
        """
        if self._editor is not None:
            return
        self._is_dragging = False
        self._hide_delete_btn()
        wrap = self._wrap_width or self._label_wrap_width(self._content.winfo_width())
        editor = InlineEditor(
            self._content,
            self._cfg,
            text=self.task_text,
            wrap_width=wrap,
            line_height=self._metrics.line_height,
            lines=self._metrics.lines_in(self._label.winfo_reqheight()),
            text_pad=(self._metrics.pad_x, self._metrics.pad_y),
            on_commit=self.commit_edit,
            on_cancel=self.cancel_edit,
            on_resize=self._fit_editor,
        )
        self._label.pack_forget()
        self._editor = editor
        self._pack_main(editor)
        self._fit_editor()
        editor.focus_text()

    def commit_edit(self) -> None:
        """Save the edited text through ``on_text_change``; empty or unchanged text cancels."""
        if self._editor is None:
            return
        new_text = self._editor.get()
        on_text_change = self._callbacks.on_text_change
        saved = on_text_change(self, new_text) if on_text_change else None
        if saved is not None:
            self.task_text = saved
            self._label.config(text=saved)
        self._close_editor()

    def cancel_edit(self) -> None:
        """Discard the edit and show the original text again."""
        if self._editor is not None:
            self._close_editor()

    def _close_editor(self) -> None:
        editor, self._editor = self._editor, None
        had_focus = editor is not None and editor.has_focus()
        if editor is not None:
            editor.destroy()
        self._pack_main(self._label)
        if had_focus:
            self.winfo_toplevel().focus_set()
        self._refit()
        if self._is_hovered:
            self._show_delete_btn()

    def _fit_editor(self) -> None:
        """Resize the card to the editor, which grows and shrinks with its text."""
        editor = self._editor
        if editor is None:
            return
        height = card_height(
            self._cfg, int(editor.cget("height")) + self._label_top, self._check_height
        )
        if height != int(self._card_canvas.cget("height")):
            self._card_canvas.config(height=height)

    def _pack_main(self, widget: tk.Widget) -> None:
        """Pack the label or editor, before the delete button when it shows (it stays last).

        The editor has a fixed width (the label's wrap width), so it doesn't fill the row.
        """
        widget.pack(
            side="left",
            anchor="nw",
            pady=(self._label_top, 0),
            fill="x" if widget is self._label else "none",
            expand=widget is self._label,
        )
        if self._delete_visible:
            widget.pack_configure(before=self._delete_btn)

    # ── Hover ────────────────────────────────

    def _on_enter(self, event: tk.Event | None = None) -> None:
        if self._is_dragging:
            return
        self._is_hovered = True
        self._show_delete_btn()
        if not self.completed_var.get():
            self.set_bg(self._cfg.colors.drag_highlight)
        self._card_canvas.config(cursor="hand2")

    def _on_leave(self, event: tk.Event | None = None) -> None:
        if self._is_dragging:
            return
        if self._pointer_still_inside():
            return
        self._is_hovered = False
        self._hide_delete_btn()
        self._apply_base_bg()
        self._card_canvas.config(cursor="")

    def _on_delete_btn_enter(self, event: tk.Event | None = None) -> None:
        self._is_hovered = True
        self._delete_btn.config(
            bg=self._cfg.colors.btn_danger_bg, fg=self._cfg.colors.text_on_danger
        )

    def _on_delete_btn_leave(self, event: tk.Event | None = None) -> None:
        bg = self._current_base_bg()
        self._delete_btn.config(bg=bg, fg=self._cfg.colors.text_secondary)
        if not self._pointer_still_inside():
            self._is_hovered = False
            self._hide_delete_btn()
            self._apply_base_bg()

    def _pointer_still_inside(self) -> bool:
        """Check if the mouse pointer is still within this row's widget tree."""
        try:
            x, y = self.winfo_pointerxy()
            return self.contains(self.winfo_containing(x, y))
        except tk.TclError:
            return False

    def bind_scroll(self, handler: Callable[[tk.Event], object]) -> None:
        """Send mouse-wheel events over any part of the row to *handler*.

        A child widget swallows wheel events, so each one is bound: the card,
        its content frame, the label, the checkbox and the delete button.
        """
        for widget in (
            self,
            self._card_canvas,
            self._content,
            self._label,
            self._check,
            self._delete_btn,
        ):
            for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                widget.bind(sequence, handler)

    def contains(self, widget: tk.Misc | None) -> bool:
        """True if *widget* is this row or one of its descendants.

        Compares Tk path names on a ``.`` boundary, so ``.!taskitem1`` does
        not claim ``.!taskitem10``'s children.
        """
        if widget is None:
            return False
        path, own = str(widget), str(self)
        return path == own or path.startswith(own + ".")

    @property
    def is_hovered(self) -> bool:
        return self._is_hovered

    def _show_delete_btn(self) -> None:
        if not self._delete_visible and self._editor is None:
            self._delete_btn.pack(side="right", padx=(self._cfg.spacing.sm, 0))
            self._delete_visible = True

    def _hide_delete_btn(self) -> None:
        if self._delete_visible:
            self._delete_btn.pack_forget()
            self._delete_visible = False

    # ── Status ───────────────────────────────

    def _handle_status_change(self) -> None:
        new_state = self._check.checked
        self.completed_var.set(new_state)
        self._update_style()
        if self._callbacks.on_status_change:
            self._callbacks.on_status_change(self)

    def _handle_delete(self) -> None:
        if self._callbacks.on_delete:
            self._callbacks.on_delete(self)

    def _update_style(self) -> None:
        completed = self.completed_var.get()
        if completed:
            self._label.config(font=self._cfg.fonts.body_strike, fg=self._cfg.colors.text_completed)
        else:
            self._label.config(font=self._cfg.fonts.body, fg=self._cfg.colors.text_primary)
        # Sync checkbox without triggering redundant redraws
        self._check.checked = completed
        self._apply_base_bg()

    def _current_base_bg(self) -> str:
        return (
            self._cfg.colors.item_bg_completed
            if self.completed_var.get()
            else self._cfg.colors.item_bg
        )

    def _apply_base_bg(self) -> None:
        self.set_bg(self._current_base_bg())

    # ── Drag ─────────────────────────────────

    def _start_drag(self, event: tk.Event) -> None:
        self._is_dragging = True
        if self._callbacks.on_drag_start:
            self._callbacks.on_drag_start(self, event)

    def _do_drag(self, event: tk.Event) -> None:
        if self._callbacks.on_drag_do:
            self._callbacks.on_drag_do(self, event)

    def _stop_drag(self, event: tk.Event) -> None:
        self._is_dragging = False
        if self._callbacks.on_drag_stop:
            self._callbacks.on_drag_stop(self, event)
        if not self._is_hovered:
            self._apply_base_bg()

    # ── Public helpers ───────────────────────

    def reset_bg(self) -> None:
        """Restore the row's own background: completed rows keep ``item_bg_completed``."""
        self._apply_base_bg()

    def set_drag_active(self, active: bool) -> None:
        self._drag_active = active
        self._redraw_card()

    def set_bg(self, color: str) -> None:
        """Propagate background colour to all child widgets in the row."""
        self._card_fill = color
        self._content.config(bg=color)
        self._label.config(bg=color)
        self._check.set_canvas_bg(color)
        if self._delete_visible and self._delete_btn.cget("bg") != self._cfg.colors.btn_danger_bg:
            self._delete_btn.config(bg=color)
        self._redraw_card()

    # ── Card canvas (rounded rect + shadow) ──

    def _on_canvas_configure(self, event: tk.Event) -> None:
        content_width = max(1, event.width - 2 * self._radius)
        self._card_canvas.itemconfigure(self._content_win, width=content_width)
        if self._apply_wrap(content_width):
            # The card's height changes: a new <Configure> follows and redraws it.
            return
        self._redraw_card(event.width, event.height)

    def _refit(self) -> None:
        """Re-wrap the label at the current width (after its text changed)."""
        width = self._card_canvas.winfo_width()
        if width <= 1:
            return
        self._wrap_width = 0
        if not self._apply_wrap(max(1, width - 2 * self._radius)):
            self._redraw_card()

    def _label_wrap_width(self, content_width: int) -> int:
        """Width available to the label inside a content frame *content_width* wide."""
        return label_wrap_width(
            self._cfg,
            content_width,
            self._check.winfo_reqwidth(),
            self._delete_btn.winfo_reqwidth(),
        )

    def _content_req_height(self) -> int:
        """Height the content frame needs, computed from its children.

        Used instead of update_idletasks() + winfo_reqheight(), which would
        flush every pending idle task in the app.
        """
        return (
            max(self._label.winfo_reqheight() + self._label_top, self._check_height)
            + 2 * self._cfg.settings.item_padding_y
        )

    def _apply_wrap(self, content_width: int) -> bool:
        """Wrap the label to *content_width*; return True if the card height changed."""
        wrap = self._label_wrap_width(content_width)
        if wrap == self._wrap_width:
            return False
        self._wrap_width = wrap
        self._label.config(wraplength=wrap)
        if self._editor is not None:
            # The window was resized while editing: the editor keeps its width
            # until it closes, and the card keeps fitting it.
            self._fit_editor()
            return False
        height = card_height(
            self._cfg, self._label.winfo_reqheight() + self._label_top, self._check_height
        )
        if height == int(self._card_canvas.cget("height")):
            return False
        self._card_canvas.config(height=height)
        return True

    def _resting_outline(self) -> str:
        """The card border, or the row's own fill when ``item_border`` matches ``item_bg``.

        A border the same colour as the card means "flat rows": following the
        fill keeps the row borderless while hover and drag change its colour.
        """
        colors = self._cfg.colors
        return self._card_fill if colors.item_border == colors.item_bg else colors.item_border

    def _redraw_card(self, width: int | None = None, height: int | None = None) -> None:
        w = width if width is not None else self._card_canvas.winfo_width()
        h = height if height is not None else self._card_canvas.winfo_height()
        if w <= 1 or h <= 1:
            return

        if self._drag_active:
            outline, outline_width = self._cfg.colors.drag_border, 2
        elif self._has_focus:
            outline, outline_width = self._cfg.colors.border_focus, 2
        else:
            outline, outline_width = self._resting_outline(), 1

        r = self._radius
        off = self._shadow_px
        if self._card is None:
            # Shadow: a solid rounded rect offset down-right, drawn first so the
            # main card (drawn on top, inset by `off`) leaves only a thin sliver
            # visible along the bottom/right edges — a cheap drop-shadow with no
            # real alpha compositing support in Tk.
            if off:
                self._shadow = draw_rounded_rect(
                    self._card_canvas,
                    off,
                    off,
                    w,
                    h,
                    r,
                    fill=self._shadow_fill,
                    outline=self._shadow_fill,
                    width=0,
                    tags=("card",),
                )
            self._card = draw_rounded_rect(
                self._card_canvas,
                0,
                0,
                w - off,
                h - off,
                r,
                fill=self._card_fill,
                outline=outline,
                width=outline_width,
                tags=("card",),
            )
            self._card_size = (w, h)
            return

        # A resize (every row, on every motion event while the window is being
        # resized) moves the existing items instead of recreating them.
        if self._card_size != (w, h):
            if self._shadow is not None:
                move_rounded_rect(self._card_canvas, self._shadow, off, off, w, h, r)
            move_rounded_rect(self._card_canvas, self._card, 0, 0, w - off, h - off, r)
            self._card_size = (w, h)
        # Hover, focus, drag and status changes only change the colours.
        recolor_rounded_rect(self._card_canvas, self._card, self._card_fill, outline, outline_width)


class RowHeights:
    """The height a ``TaskItem`` takes, worked out from its text without building it.

    The task list lays out only the rows near the view (#122) and stands in
    for the others with spacers of their height. A hidden label and delete
    button with the row's fonts give the same wrapped text height Tk gives
    the real row, so a row that is built while scrolling doesn't move the
    rows around it.
    """

    def __init__(self, master: tk.Misc, cfg: AppConfig) -> None:
        self._cfg = cfg
        # Never packed: Tk works out a label's requested size when it is configured.
        self._label = tk.Label(master, anchor="w", justify="left")
        text, font = button_face(cfg, master, "btn_delete", cfg.fonts.footer)
        button = tk.Button(
            master,
            text=text,
            font=font,
            width=2,
            bd=0,
            relief="flat",
        )
        self._button_width = button.winfo_reqwidth()
        button.destroy()
        self._check_size = cfg.settings.checkbox_size
        check_top, self._label_top = first_line_offsets(
            TextMetrics.of(self._label, cfg.fonts.body), self._check_size
        )
        self._check_height = self._check_size + check_top
        self._wrap = -1
        self._cache: dict[tuple[str, bool], int] = {}

    def card_height(self, text: str, completed: bool, row_width: int) -> int:
        """Height of the row of *text* once laid out *row_width* pixels wide."""
        content_width = max(1, row_width - 2 * self._cfg.settings.border_radius)
        wrap = label_wrap_width(self._cfg, content_width, self._check_size, self._button_width)
        if wrap != self._wrap:
            self._wrap = wrap
            self._cache.clear()
            self._label.config(wraplength=wrap)
        key = (text, completed)
        height = self._cache.get(key)
        if height is None:
            font = self._cfg.fonts.body_strike if completed else self._cfg.fonts.body
            self._label.config(text=text, font=font)
            height = card_height(
                self._cfg, self._label.winfo_reqheight() + self._label_top, self._check_height
            )
            self._cache[key] = height
        return height
