"""Icons: header and delete buttons drawn with an icon font (#140)."""

import dataclasses

import pytest

from fly_notes.config.defaults import DEFAULT_CONFIG
from fly_notes.ui import icons
from fly_notes.ui.header import HeaderBar
from fly_notes.ui.icons import ICON_FAMILIES, ICON_GLYPHS, button_face, icon_family
from fly_notes.ui.task_item import TaskItem


@pytest.fixture
def installed(monkeypatch):
    """Pretend exactly these font families are installed."""

    def install(*families):
        monkeypatch.setattr(icons, "_families", frozenset(families))

    return install


def test_every_icon_stands_for_a_default_string():
    for key in ICON_GLYPHS:
        assert key in DEFAULT_CONFIG["strings"]


def test_delete_and_pin_states_have_their_own_icons():
    assert ICON_GLYPHS["btn_delete"] != ICON_GLYPHS["btn_close"]
    assert ICON_GLYPHS["btn_pin_on"] != ICON_GLYPHS["btn_pin_off"]


def test_prefers_fluent_icons_then_mdl2(root, installed):
    installed("Segoe UI", *ICON_FAMILIES)
    assert icon_family(root) == "Segoe Fluent Icons"
    installed("Segoe UI", "Segoe MDL2 Assets")
    assert icon_family(root) == "Segoe MDL2 Assets"
    installed("Segoe UI")
    assert icon_family(root) is None


def test_default_text_becomes_the_icon_at_the_text_size(root, cfg, installed):
    installed("Segoe Fluent Icons")
    text, font = button_face(cfg, root, "btn_close", ("Segoe UI", 10, "bold"))
    assert text == ICON_GLYPHS["btn_close"]
    assert font == ("Segoe Fluent Icons", 10)


def test_text_set_in_config_is_shown_as_written(root, cfg, installed):
    installed("Segoe Fluent Icons")
    custom = dataclasses.replace(cfg, strings=dataclasses.replace(cfg.strings, btn_close="X"))
    assert button_face(custom, root, "btn_close", ("Segoe UI", 10)) == ("X", ("Segoe UI", 10))


def test_without_an_icon_font_the_default_text_is_used(root, cfg, installed):
    installed("Segoe UI")
    text, font = button_face(cfg, root, "btn_pin_on", ("Segoe UI", 10))
    assert (text, font) == (cfg.strings.btn_pin_on, ("Segoe UI", 10))


def test_header_and_delete_buttons_use_the_icons(root, cfg, installed):
    installed("Segoe Fluent Icons")
    header = HeaderBar(root, cfg, on_close=lambda: None, on_minimize=lambda: None)
    item = TaskItem(root, cfg, task_id="1", text="Task")
    try:
        assert header._close_btn.cget("text") == ICON_GLYPHS["btn_close"]
        assert header._min_btn.cget("text") == ICON_GLYPHS["btn_minimize"]
        assert header.pin_text == ICON_GLYPHS["btn_pin_on"]
        header.set_pinned(False)
        assert header.pin_text == ICON_GLYPHS["btn_pin_off"]
        assert item._delete_btn.cget("text") == ICON_GLYPHS["btn_delete"]
        assert "Segoe Fluent Icons" in str(item._delete_btn.cget("font"))
    finally:
        header.destroy()
        item.destroy()
