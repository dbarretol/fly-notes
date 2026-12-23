"""CustomCheckbox: the canvas-drawn checkbox."""

import pytest

from fly_notes.ui.checkbox import CustomCheckbox


def _box(root, *, box_color: str = "#FFFCE6", round_box: bool = False) -> CustomCheckbox:
    return CustomCheckbox(
        root,
        bg="#FFFFFF",
        check_color="#3E8E4F",
        border_color="#B3A055",
        hover_color="#E4F2D2",
        box_color=box_color,
        mark_color="#FFFFFF",
        round_box=round_box,
    )


def test_checkbox_box_uses_checkbox_bg(root):
    box = _box(root, box_color="#123456")
    fills = {box.itemcget(i, "fill") for i in box.find_all()}
    assert "#123456" in fills
    box.destroy()


def test_round_checkbox_draws_a_circle(root):
    box = _box(root, round_box=True)
    kinds = {box.type(i) for i in box.find_all()}
    assert "oval" in kinds
    assert "arc" not in kinds
    box.destroy()


def test_square_checkbox_draws_rounded_corners(root):
    box = _box(root, round_box=False)
    kinds = {box.type(i) for i in box.find_all()}
    assert "arc" in kinds
    assert "oval" not in kinds
    box.destroy()


def test_colours_have_no_built_in_defaults(root):
    # The old defaults were the retired orange palette; the caller must pass the theme.
    with pytest.raises(TypeError):
        CustomCheckbox(root)  # pyright: ignore[reportCallIssue]


def _mark_states(box):
    return {box.itemcget(i, "state") for i in box.find_all() if box.type(i) == "line"}


@pytest.mark.parametrize("round_box", [False, True])
def test_hover_and_toggle_recolour_the_same_items(root, round_box):
    box = _box(root, round_box=round_box)
    try:
        items = box.find_all()
        assert _mark_states(box) == {"hidden"}

        box._on_enter()
        fills = {box.itemcget(i, "fill") for i in items}
        assert "#E4F2D2" in fills
        box._on_leave()
        box._on_click()
        assert "#3E8E4F" in {box.itemcget(i, "fill") for i in items}
        assert _mark_states(box) == {"normal"}

        assert box.find_all() == items
    finally:
        box.destroy()


def test_unchecking_hides_the_mark(root):
    box = _box(root)
    try:
        box.checked = True
        box.checked = False
        assert _mark_states(box) == {"hidden"}
        assert "#FFFCE6" in {box.itemcget(i, "fill") for i in box.find_all()}
    finally:
        box.destroy()
