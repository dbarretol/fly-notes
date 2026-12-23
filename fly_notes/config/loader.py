"""Building the config: the defaults, the chosen theme and ``config.json`` merged and repaired."""

from __future__ import annotations

import copy
import json
import logging
import os
from pathlib import Path
from typing import Any

from ..paths import APP_PATHS, AppPaths
from .defaults import DEFAULT_CONFIG
from .model import AppConfig
from .themes import THEMES
from .validation import _SECTION_VALIDATORS, _validate_contrast, _validate_settings

logger = logging.getLogger(__name__)

# Valid keys per section, so unknown ones in config.json are reported and skipped.
_KNOWN_KEYS = {section: set(values) for section, values in DEFAULT_CONFIG.items()}

# Keys checked against each other once each is valid on its own: (section, lower, upper).
_CROSS_KEY_PAIRS = (
    ("settings", "min_width", "default_width"),
    ("settings", "min_height", "default_height"),
    ("transparency", "inactive", "active"),
)


def default_config(
    tasks_file: str | os.PathLike[str] | None = None, theme: str = "light"
) -> AppConfig:
    """The built-in defaults, without reading ``config.json``.

    *tasks_file* overrides ``settings.tasks_file`` (tests point it at a
    temporary folder); otherwise it is the default path for the data folder.
    *theme* picks the colour preset.
    """
    data = copy.deepcopy(DEFAULT_CONFIG)
    _apply_theme(data, theme)
    if tasks_file is not None:
        data["settings"]["tasks_file"] = str(tasks_file)
    return AppConfig.from_dict(data)


def load_config(
    config_file: Path = APP_PATHS.config_file,
    paths: AppPaths = APP_PATHS,
    problems: list[str] | None = None,
) -> AppConfig:
    """Read *config_file* over the defaults and validate the result.

    Unknown keys are ignored with a warning. An invalid value is replaced with
    its default and the rest of the file is kept; a pair of settings that
    contradict each other both go back to their defaults. If the file can't be
    parsed, or its root is not an object, every setting uses its default.
    Each problem is logged and, when *problems* is given, appended to it so
    the UI can show it. A relative ``tasks_file`` is taken from the data folder.
    """
    data = copy.deepcopy(DEFAULT_CONFIG)
    found: list[str] = []
    if not config_file.exists():
        logger.info("No user config at %s — using defaults", config_file)
    else:
        try:
            with open(config_file, encoding="utf-8") as fh:
                user_cfg = json.load(fh)
            if not isinstance(user_cfg, dict):
                raise TypeError(f"the root must be an object, got {type(user_cfg).__name__}")
        except (OSError, ValueError, TypeError) as exc:
            found.append(f"The file could not be read, so every setting uses its default: {exc}")
        else:
            data = _merge_user_config(user_cfg, found)
            logger.info("User config loaded from %s", config_file)
    for problem in found:
        logger.warning("Bad config value in %s: %s", config_file, problem)
    if problems is not None:
        problems.extend(found)
    _validate_contrast(data["colors"])

    settings = data["settings"]
    settings["tasks_file"] = str(paths.resolve_data_path(settings["tasks_file"]))
    logger.info("Data mode: %s — tasks file: %s", paths.mode, settings["tasks_file"])
    return AppConfig.from_dict(data)


def _merge_user_config(user_cfg: dict[str, Any], problems: list[str]) -> dict[str, Any]:
    """The defaults with *user_cfg* merged in, each invalid value put back to its default."""
    # The preset goes first, so colours set in the file override it.
    defaults = copy.deepcopy(DEFAULT_CONFIG)
    _apply_theme(defaults, _requested_theme(user_cfg))
    data = copy.deepcopy(defaults)
    sections: dict[str, Any] = {}
    for section, value in user_cfg.items():
        if section in data and not isinstance(value, dict):
            problems.append(f"{section}: must be an object like {{...}}, got {value!r}")
        else:
            sections[section] = value
    _deep_merge(data, sections)
    _repair_values(data, defaults, problems)
    return data


def _requested_theme(user_cfg: dict[str, Any]) -> str:
    """The theme the file asks for; an invalid one is reported by ``_repair_values``."""
    settings = user_cfg.get("settings")
    theme = settings.get("theme", "light") if isinstance(settings, dict) else "light"
    return theme if isinstance(theme, str) and theme in THEMES else "light"


def _apply_theme(data: dict[str, Any], theme: str) -> None:
    """Set the colours and ``settings.theme`` of *data* to the *theme* preset."""
    _validate_settings({"theme": theme})
    data["colors"].update(THEMES[theme])
    data["settings"]["theme"] = theme


def _repair_values(data: dict[str, Any], defaults: dict[str, Any], problems: list[str]) -> None:
    """Put each invalid value in *data* back to its value in *defaults*, noting why."""
    for section, validate in _SECTION_VALIDATORS.items():
        values = data[section]
        for key, value in values.items():
            try:
                validate({key: value})
            except ValueError as exc:
                problems.append(str(exc))
                values[key] = copy.deepcopy(defaults[section][key])
    for section, lower, upper in _CROSS_KEY_PAIRS:
        values = data[section]
        try:
            _SECTION_VALIDATORS[section]({lower: values[lower], upper: values[upper]})
        except ValueError as exc:
            problems.append(f"{exc}; both use their defaults")
            values[lower] = defaults[section][lower]
            values[upper] = defaults[section][upper]


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge *override* into *base*, ignoring unknown keys."""
    for key, value in override.items():
        if key not in base:
            logger.warning("Ignoring unknown config key: %r", key)
            continue
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            known = _KNOWN_KEYS.get(key)
            if known is not None:
                for unknown in set(value.keys()) - known:
                    logger.warning("Ignoring unknown config key: %s.%s", key, unknown)
                value = {k: v for k, v in value.items() if k in known}
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base
