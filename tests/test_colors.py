"""Hex colour parsing, alpha blending and contrast (fly_notes.colors)."""

import pytest

from fly_notes.colors import (
    blend_alpha_hex,
    contrast_ratio,
    hex_to_rgb,
    hex_to_rgba,
    is_hex_color,
    is_transparent_hex,
)


def testhex_to_rgb():
    assert hex_to_rgb("#FFFFFF") == (255, 255, 255)
    assert hex_to_rgb("#000000") == (0, 0, 0)
    assert hex_to_rgb("#FFF") == (255, 255, 255)
    assert hex_to_rgb("#FF0000AA") == (255, 0, 0)  # Alpha stripped
    with pytest.raises(ValueError, match="Cannot parse colour"):
        hex_to_rgb("invalid")
    with pytest.raises(ValueError, match="Cannot parse colour"):
        hex_to_rgb("#FFFF")


def testcontrast_ratio():
    # White on black should be 21:1
    assert contrast_ratio("#FFFFFF", "#000000") == pytest.approx(21.0)
    # White on white should be 1:1
    assert contrast_ratio("#FFFFFF", "#FFFFFF") == pytest.approx(1.0)


def testis_hex_color():
    assert is_hex_color("#FFF") is True
    assert is_hex_color("#FFFFFF") is True
    assert is_hex_color("#RRGGBBAA") is False
    assert is_hex_color("FFF") is False
    assert is_hex_color("#FG0000") is False


def test_blend_alpha_hex_flattens_alpha_onto_background():
    """shadow_color (#00000015, ~8% black) over a white background should
    land close to white, tinted slightly darker — not pure black and not
    unchanged."""
    result = blend_alpha_hex("#00000015", "#FFFFFF")
    r, g, b = int(result[1:3], 16), int(result[3:5], 16), int(result[5:7], 16)
    assert r == g == b
    assert 220 < r < 255  # slightly darkened, not unchanged, not black


def test_blend_alpha_hex_passes_through_opaque_colors():
    assert blend_alpha_hex("#B35C00", "#FFFFFF") == "#B35C00"


def test_hex_to_rgba_reads_the_alpha_channel():
    assert hex_to_rgba("#11223344") == (0x11, 0x22, 0x33, 0x44)
    assert hex_to_rgba("#112233") == (0x11, 0x22, 0x33, 255)
    with pytest.raises(ValueError, match="Cannot parse colour"):
        hex_to_rgba("#GG2233")


def test_blend_alpha_hex_spells_out_short_colors():
    """Regression for #114: a valid #RGB colour used to give the background back."""
    assert blend_alpha_hex("#F00", "#FFFFFF") == "#ff0000"


def test_blend_alpha_hex_gives_the_background_for_unreadable_colors():
    assert blend_alpha_hex("nonsense", "#FFFFFF") == "#FFFFFF"


@pytest.mark.parametrize(
    ("color", "transparent"),
    [
        ("#00000000", True),
        ("#FFFFFF00", True),
        ("#00000001", False),
        ("#000000", False),
        ("#FFF", False),
    ],
)
def test_is_transparent_hex(color, transparent):
    assert is_transparent_hex(color) is transparent
