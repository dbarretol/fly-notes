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
