import copy
import dataclasses
import json
import logging
import typing

import pytest

from fly_notes import config as config_module
from fly_notes.colors import contrast_ratio
from fly_notes.config import (
    DARK_COLORS,
    DEFAULT_CONFIG,
    THEMES,
    Colors,
    Fonts,
    Settings,
    Shortcuts,
    Spacing,
    Strings,
    Transparency,
    default_config,
    load_config,
)
from fly_notes.config.loader import _deep_merge
from fly_notes.config.validation import (
    _BOOL_SETTINGS,
    _CONTRAST_PAIRS,
    _NON_NEGATIVE_INT_SETTINGS,
    _POSITIVE_INT_SETTINGS,
    _validate_colors,
    _validate_fonts,
    _validate_settings,
    _validate_shortcuts,
    _validate_spacing,
    _validate_strings,
    _validate_structure,
    _validate_transparency,
)
from fly_notes.paths import AppPaths


def test_validate_colors():
    _validate_colors({"bg": "#FFFFFF"})
    with pytest.raises(ValueError, match=r"colors\.bg"):
        _validate_colors({"bg": "red"})


def test_validate_transparency():
    _validate_transparency({"active": 1.0, "inactive": 0.5})
    with pytest.raises(ValueError, match=r"transparency\.active"):
        _validate_transparency({"active": 1.1})
    with pytest.raises(ValueError, match=r"transparency\.active"):
        _validate_transparency({"active": -0.1})


def test_validate_settings():
    _validate_settings({"default_width": 100, "confirm_delete": True})
    with pytest.raises(ValueError, match=r"settings\.default_width"):
        _validate_settings({"default_width": -1})
    with pytest.raises(ValueError, match=r"settings\.confirm_delete"):
        _validate_settings({"confirm_delete": "yes"})
    with pytest.raises(ValueError, match=r"settings\.always_on_top"):
        _validate_settings({"always_on_top": 1})
    with pytest.raises(ValueError, match=r"settings\.inactive_fade_delay_ms"):
        _validate_settings({"inactive_fade_delay_ms": -5})


def test_every_config_section_is_a_typed_dataclass_with_the_default_keys(cfg):
    for section, defaults in DEFAULT_CONFIG.items():
        typed = getattr(cfg, section)
        assert dataclasses.is_dataclass(typed)
        assert {f.name for f in dataclasses.fields(typed)} == set(defaults), section


def test_default_config_values_and_types(cfg):
    assert cfg.colors.header_bg == DEFAULT_CONFIG["colors"]["header_bg"]
    assert cfg.spacing.md == DEFAULT_CONFIG["spacing"]["md"]
    assert cfg.fonts.header == tuple(DEFAULT_CONFIG["fonts"]["header"])
    assert cfg.settings.default_width == DEFAULT_CONFIG["settings"]["default_width"]
    assert cfg.transparency.active == DEFAULT_CONFIG["transparency"]["active"]
    assert isinstance(cfg.transparency.active, float)
    assert cfg.shortcuts.close == DEFAULT_CONFIG["shortcuts"]["close"]

    with pytest.raises(AttributeError):
        _ = cfg.colors.non_existent_colour


def test_config_is_immutable(cfg):
    with pytest.raises(dataclasses.FrozenInstanceError):
        cfg.settings.default_width = 1  # type: ignore[misc]
    changed = cfg.with_settings(max_visible_tasks=3)
    assert changed.settings.max_visible_tasks == 3
    assert cfg.settings.max_visible_tasks == DEFAULT_CONFIG["settings"]["max_visible_tasks"]
    assert changed.colors is cfg.colors


def test_default_config_uses_the_given_tasks_file(cfg, tmp_path):
    assert cfg.settings.tasks_file == str(tmp_path / "tasks.json")


def test_config_string(cfg):
    assert cfg.string("app_title") == DEFAULT_CONFIG["strings"]["app_title"]
    assert cfg.string("badge_format", done=2, total=5) == "2 of 5 done"
    # A missing key comes back as the key itself
    assert cfg.string("missing_key") == "missing_key"


def test_config_string_survives_a_broken_user_template(cfg):
    broken = dataclasses.replace(
        cfg, strings=dataclasses.replace(cfg.strings, badge_format="{oops} done")
    )
    assert broken.string("badge_format", done=1, total=2) == "{oops} done"


def test_importing_the_module_reads_no_config_file():
    # The old module-level ``config = Config()`` read config.json at import time.
    assert not hasattr(config_module, "config")
    assert not hasattr(config_module, "Config")


# ── load_config ──────────────────────────────


def _paths(tmp_path):
    return AppPaths(mode="source", data_dir=tmp_path, assets_dir=tmp_path)


def _write(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_load_config_without_a_file_uses_the_defaults(tmp_path):
    cfg = load_config(tmp_path / "config.json", _paths(tmp_path))
    assert cfg.colors == default_config().colors
    assert cfg.settings.tasks_file == DEFAULT_CONFIG["settings"]["tasks_file"]


def test_load_config_merges_user_values_over_the_defaults(tmp_path):
    config_file = _write(
        tmp_path / "config.json",
        {"settings": {"default_width": 400}, "colors": {"header_bg": "#123456"}},
    )
    cfg = load_config(config_file, _paths(tmp_path))
    assert cfg.settings.default_width == 400
    assert cfg.colors.header_bg == "#123456"
    assert cfg.settings.default_height == DEFAULT_CONFIG["settings"]["default_height"]


def test_load_config_ignores_unknown_keys(tmp_path, caplog):
    config_file = _write(
        tmp_path / "config.json", {"nope": 1, "settings": {"typo_width": 5, "min_width": 250}}
    )
    with caplog.at_level(logging.WARNING, logger="fly_notes.config"):
        cfg = load_config(config_file, _paths(tmp_path))
    assert cfg.settings.min_width == 250
    assert not hasattr(cfg.settings, "typo_width")
    assert "nope" in caplog.text
    assert "settings.typo_width" in caplog.text


@pytest.mark.parametrize("content", ["not json", "[1, 2]", '"dark"'])
def test_load_config_falls_back_to_the_defaults_on_an_unreadable_file(tmp_path, content):
    config_file = tmp_path / "config.json"
    config_file.write_text(content, encoding="utf-8")
    problems = []
    cfg = load_config(config_file, _paths(tmp_path), problems)
    assert cfg.colors == default_config().colors
    assert cfg.settings == default_config(cfg.settings.tasks_file).settings
    assert len(problems) == 1
    assert "could not be read" in problems[0]


def test_one_bad_value_keeps_the_theme_and_the_other_values(tmp_path):
    config_file = _write(
        tmp_path / "config.json",
        {
            "settings": {"theme": "dark", "default_width": "wide", "min_width": 250},
            "colors": {"header_bg": "#123456"},
        },
    )
    problems = []
    cfg = load_config(config_file, _paths(tmp_path), problems)
    assert cfg.settings.default_width == DEFAULT_CONFIG["settings"]["default_width"]
    assert cfg.settings.theme == "dark"
    assert cfg.settings.min_width == 250
    assert cfg.colors.header_bg == "#123456"
    assert cfg.colors.content_bg == DARK_COLORS["content_bg"]
    assert len(problems) == 1
    assert "settings.default_width" in problems[0]


def test_a_section_that_is_not_an_object_uses_its_defaults(tmp_path):
    config_file = _write(
        tmp_path / "config.json", {"colors": "dark", "settings": {"min_width": 250}}
    )
    problems = []
    cfg = load_config(config_file, _paths(tmp_path), problems)
    assert cfg.colors == default_config().colors
    assert cfg.settings.min_width == 250
    assert len(problems) == 1
    assert problems[0].startswith("colors:")


def test_every_bad_value_is_reported(tmp_path):
    config_file = _write(
        tmp_path / "config.json",
        {
            "spacing": {"md": -1},
            "fonts": {"body": ["Segoe UI", "big"]},
            "strings": {"undo_action": 5},
        },
    )
    problems = []
    load_config(config_file, _paths(tmp_path), problems)
    assert [p.split(":")[0] for p in problems] == [
        "spacing.md",
        "fonts.body",
        "strings.undo_action",
    ]


def test_load_config_resolves_a_relative_tasks_file_in_the_data_folder(tmp_path):
    config_file = _write(tmp_path / "config.json", {"settings": {"tasks_file": "my.json"}})
    cfg = load_config(config_file, _paths(tmp_path))
    assert cfg.settings.tasks_file == str(tmp_path / "my.json")


def test_deep_merge():
    base = {"a": {"b": 1, "c": 2}}
    override = {"a": {"b": 10}}
    _deep_merge(base, override)
    assert base["a"]["b"] == 10
    assert base["a"]["c"] == 2

    # Test ignore unknown
    base = {"a": 1}
    override = {"b": 2}
    _deep_merge(base, override)
    assert "b" not in base


# ── Validation gaps (#18) ─────────────────────


def test_the_defaults_pass_every_check():
    _validate_structure(copy.deepcopy(DEFAULT_CONFIG))


@pytest.mark.parametrize("key", ["default_width", "max_visible_tasks", "drag_threshold"])
@pytest.mark.parametrize("value", [0, -1, True, False, None, 1.5, "10"])
def test_positive_int_settings_reject_zero_bools_and_non_ints(key, value):
    with pytest.raises(ValueError, match=rf"settings\.{key}"):
        _validate_settings({key: value})


@pytest.mark.parametrize("key", ["item_padding_x", "border_radius", "inactive_fade_delay_ms"])
def test_zero_is_allowed_where_it_means_none(key):
    _validate_settings({key: 0})
    with pytest.raises(ValueError, match=rf"settings\.{key}"):
        _validate_settings({key: True})
    with pytest.raises(ValueError, match=rf"settings\.{key}"):
        _validate_settings({key: -1})


def test_bool_and_path_settings_reject_null():
    with pytest.raises(ValueError, match=r"settings\.group_completed"):
        _validate_settings({"group_completed": None})
    with pytest.raises(ValueError, match=r"settings\.checkbox_round"):
        _validate_settings({"checkbox_round": None})
    with pytest.raises(ValueError, match=r"settings\.tasks_file"):
        _validate_settings({"tasks_file": None})


@pytest.mark.parametrize("axis", ["width", "height"])
def test_min_size_must_not_exceed_default_size(axis):
    _validate_settings({f"min_{axis}": 200, f"default_{axis}": 200})
    with pytest.raises(ValueError, match=f"min_{axis}"):
        _validate_settings({f"min_{axis}": 201, f"default_{axis}": 200})


@pytest.mark.parametrize(
    "trans",
    [
        {"active": 0.8, "inactive": 0.9},  # inactive above active
        {"active": 1.0, "inactive": 0.0},  # an invisible window
        {"active": True, "inactive": 0.5},
    ],
)
def test_transparency_rejects_inverted_zero_and_bool_values(trans):
    with pytest.raises(ValueError, match=r"transparency\."):
        _validate_transparency(trans)


def test_inactive_may_equal_active():
    _validate_transparency({"active": 0.9, "inactive": 0.9})


@pytest.mark.parametrize("value", [-1, True, 2.5, None])
def test_spacing_must_be_non_negative_ints(value):
    _validate_spacing({"md": 0})
    with pytest.raises(ValueError, match=r"spacing\.md"):
        _validate_spacing({"md": value})


@pytest.mark.parametrize(
    "font",
    [
        ["Segoe UI", 10.5],
        ["Segoe UI", "10"],
        ["Segoe UI", True],
        ["Segoe UI", 0],
        ["", 10],
        [10, 10],
        ["Segoe UI", 10, 1],
    ],
)
def test_fonts_need_a_family_a_whole_size_and_string_styles(font):
    with pytest.raises(ValueError, match=r"fonts\.body"):
        _validate_fonts({"body": font})


def test_valid_fonts_include_pixel_sizes_and_styles():
    _validate_fonts({"body": ["Segoe UI", 11], "px": ["Segoe UI", -14, "bold", "italic"]})


@pytest.mark.parametrize("value", ["", "   ", None, 5])
def test_shortcuts_must_be_non_empty_strings(value):
    with pytest.raises(ValueError, match=r"shortcuts\.undo"):
        _validate_shortcuts({"undo": value})


def test_strings_must_be_text():
    with pytest.raises(ValueError, match=r"strings\.app_title"):
        _validate_strings({"app_title": 5})


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [
        ("settings", "max_visible_tasks", 0),
        ("fonts", "body", ["Segoe UI", "big"]),
        ("shortcuts", "undo", ""),
        ("colors", "header_bg", "yellow"),
        ("transparency", "active", 2),
    ],
)
def test_an_invalid_value_uses_its_default_and_keeps_the_rest(tmp_path, section, key, value):
    config_file = _write(tmp_path / "config.json", {section: {key: value}, "spacing": {"md": 3}})
    problems = []
    cfg = load_config(config_file, _paths(tmp_path), problems)
    expected = DEFAULT_CONFIG[section][key]
    assert getattr(getattr(cfg, section), key) == (
        tuple(expected) if section == "fonts" else expected
    )
    assert cfg.spacing.md == 3
    assert len(problems) == 1
    assert f"{section}.{key}" in problems[0]


@pytest.mark.parametrize(
    ("section", "pair", "other"),
    [
        ("settings", {"min_width": 500, "default_width": 400}, {"min_height": 120}),
        ("settings", {"min_height": 900, "default_height": 500}, {"min_width": 250}),
        ("transparency", {"inactive": 1.0, "active": 0.5}, {}),
    ],
)
def test_a_contradicting_pair_resets_both_keys(tmp_path, section, pair, other):
    config_file = _write(tmp_path / "config.json", {section: {**pair, **other}})
    problems = []
    cfg = load_config(config_file, _paths(tmp_path), problems)
    values = getattr(cfg, section)
    for key in pair:
        assert getattr(values, key) == DEFAULT_CONFIG[section][key], key
    for key, value in other.items():
        assert getattr(values, key) == value, key
    assert len(problems) == 1
    assert "both use their defaults" in problems[0]


def test_removed_animation_ms_is_ignored_not_an_error(tmp_path, caplog):
    config_file = _write(
        tmp_path / "config.json", {"settings": {"animation_ms": 150, "min_width": 250}}
    )
    with caplog.at_level(logging.WARNING, logger="fly_notes.config"):
        cfg = load_config(config_file, _paths(tmp_path))
    assert cfg.settings.min_width == 250
    assert "settings.animation_ms" in caplog.text


# ── Themes (#65) ──────────────────────────────


def test_every_theme_sets_every_colour_and_passes_the_contrast_checks():
    for name, colors in THEMES.items():
        assert set(colors) == set(DEFAULT_CONFIG["colors"]), name
        _validate_colors(colors)
        for fg, bg, minimum in _CONTRAST_PAIRS:
            assert contrast_ratio(colors[fg], colors[bg]) >= minimum, (name, fg, bg)


def test_light_is_the_default_theme(cfg):
    assert cfg.settings.theme == "light"
    assert dataclasses.asdict(cfg.colors) == DEFAULT_CONFIG["colors"]


def test_default_config_can_use_the_dark_theme():
    cfg = default_config(theme="dark")
    assert cfg.settings.theme == "dark"
    assert dataclasses.asdict(cfg.colors) == DARK_COLORS


def test_load_config_applies_the_dark_preset(tmp_path):
    config_file = _write(tmp_path / "config.json", {"settings": {"theme": "dark"}})
    cfg = load_config(config_file, _paths(tmp_path))
    assert cfg.settings.theme == "dark"
    assert dataclasses.asdict(cfg.colors) == DARK_COLORS


def test_colours_in_the_file_override_the_preset(tmp_path):
    config_file = _write(
        tmp_path / "config.json",
        {"settings": {"theme": "dark"}, "colors": {"header_bg": "#123456"}},
    )
    cfg = load_config(config_file, _paths(tmp_path))
    assert cfg.colors.header_bg == "#123456"
    assert cfg.colors.content_bg == DARK_COLORS["content_bg"]


@pytest.mark.parametrize("theme", ["Dark", "blue", "", None, 1, ["dark"]])
def test_an_unknown_theme_uses_light_and_keeps_the_rest(tmp_path, caplog, theme):
    config_file = _write(tmp_path / "config.json", {"settings": {"theme": theme, "min_width": 250}})
    with caplog.at_level(logging.WARNING, logger="fly_notes.config"):
        cfg = load_config(config_file, _paths(tmp_path))
    assert cfg.settings.theme == "light"
    assert dataclasses.asdict(cfg.colors) == DEFAULT_CONFIG["colors"]
    assert cfg.settings.min_width == 250
    assert "settings.theme" in caplog.text


# ── Font fallback (#77) ──────────────────────


def test_missing_variable_fonts_fall_back_to_segoe_ui(cfg):
    fonts = cfg.with_available_fonts({"Segoe UI", "Sitka Text"}).fonts
    assert fonts.footer == ("Segoe UI", 9)
    # The semibold family becomes Segoe UI bold.
    assert fonts.header == ("Segoe UI", 10, "bold")
    assert fonts.section == ("Segoe UI", 9, "bold")


def test_missing_sitka_falls_back_to_georgia(cfg):
    fonts = cfg.with_available_fonts({"Segoe UI Variable Text", "Georgia"}).fonts
    assert fonts.body == ("Georgia", 11)
    assert fonts.body_strike == ("Georgia", 11, "overstrike")
    assert fonts.empty_hint == ("Georgia", 10, "italic")


def test_installed_fonts_are_kept(cfg):
    installed = {"Sitka Text", "Segoe UI Variable Text", "Segoe UI Variable Text Semibold"}
    assert cfg.with_available_fonts(installed) is cfg


def test_fonts_without_a_fallback_are_kept(cfg):
    custom = dataclasses.replace(
        cfg, fonts=dataclasses.replace(cfg.fonts, body=("Comic Sans MS", 12))
    )
    assert custom.with_available_fonts(set()).fonts.body == ("Comic Sans MS", 12)


def test_load_config_rejects_eight_digit_color_outside_shadow(tmp_path, caplog):
    config_file = _write(tmp_path / "config.json", {"colors": {"content_bg": "#FFF8C580"}})
    with caplog.at_level(logging.WARNING, logger="fly_notes.config"):
        cfg = load_config(config_file, _paths(tmp_path))
    assert cfg.colors.content_bg == DEFAULT_CONFIG["colors"]["content_bg"]
    assert "colors.content_bg" in caplog.text


def test_shadow_color_keeps_its_eight_digit_alpha(tmp_path):
    config_file = _write(tmp_path / "config.json", {"colors": {"shadow_color": "#00000080"}})
    cfg = load_config(config_file, _paths(tmp_path))
    assert cfg.colors.shadow_color == "#00000080"


# ── One schema (#96) ───────────────────────────


@pytest.mark.parametrize(
    ("section", "model"),
    [
        ("colors", Colors),
        ("transparency", Transparency),
        ("spacing", Spacing),
        ("settings", Settings),
        ("fonts", Fonts),
        ("shortcuts", Shortcuts),
        ("strings", Strings),
    ],
)
def test_each_section_default_has_exactly_its_dataclass_fields(section, model):
    assert set(DEFAULT_CONFIG[section]) == {f.name for f in dataclasses.fields(model)}


def test_every_setting_is_checked_by_type():
    """Adding a setting to Settings without a check would let any value through."""
    hints = typing.get_type_hints(Settings)
    ints = set(_POSITIVE_INT_SETTINGS) | set(_NON_NEGATIVE_INT_SETTINGS)
    bools = set(_BOOL_SETTINGS)
    checked_apart = {"theme", "tasks_file"}
    assert not ints & bools
    for name, hint in hints.items():
        if name in checked_apart:
            assert hint is str, name
        elif hint is bool:
            assert name in bools, name
        else:
            assert hint is int, name
            assert name in ints, name
    assert ints | bools | checked_apart == set(hints)
