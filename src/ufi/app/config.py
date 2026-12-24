"""User settings from a TOML file. The file is only ever read."""

import json
import os
import tempfile
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

from ufi.domain.errors import ConfigError


@dataclass(frozen=True)
class Config:
    log_level: str = "INFO"
    log_max_bytes: int = 1_000_000
    log_backups: int = 3
    theme: str = "system"
    scan_exclude: tuple[str, ...] = ()  # folder names, or full paths
    scan_pause_ms: int = 0
    agent_access: str = "off"  # what AI assistants may do: off, read or propose


# The window saves its own choices here, so that a hand-written config.toml is never rewritten.
PREFERENCES = "preferences.json"


def _whole(minimum: int) -> Callable[[Any], bool]:
    # bool is a subclass of int, so compare the type exactly.
    return lambda value: type(value) is int and value >= minimum


def _one_of(*choices: str) -> Callable[[Any], bool]:
    return lambda value: isinstance(value, str) and value in choices


def _texts(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) and item for item in value)


_RULES: dict[str, tuple[Callable[[Any], bool], str]] = {
    "log_level": (_one_of("DEBUG", "INFO", "WARNING", "ERROR"), "DEBUG, INFO, WARNING or ERROR"),
    "log_max_bytes": (_whole(1), "a whole number of at least 1"),
    "log_backups": (_whole(0), "a whole number, 0 or more"),
    "theme": (_one_of("system", "light", "dark"), "system, light or dark"),
    "scan_exclude": (_texts, "a list of folder names or paths"),
    "scan_pause_ms": (_whole(0), "a whole number, 0 or more"),
    "agent_access": (_one_of("off", "read", "propose"), "off, read or propose"),
}


def load_config(path: Path) -> tuple[Config, list[str]]:
    """Return the settings and any warnings. A missing file means defaults."""
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        data = {}
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ConfigError(f"cannot read {path}: {error}") from error

    known = {field.name for field in fields(Config)}
    warnings = [f"{path}: unknown setting '{key}' ignored" for key in data if key not in known]
    values = {key: value for key, value in data.items() if key in known}
    for key, value in values.items():
        accepts, expected = _RULES[key]
        if not accepts(value):
            raise ConfigError(f"{path}: {key} must be {expected}")
    for key, value in _preferences(path.with_name(PREFERENCES), warnings).items():
        if key in _RULES and _RULES[key][0](value):
            values[key] = value
    if "scan_exclude" in values:
        values["scan_exclude"] = tuple(values["scan_exclude"])
    return Config(**values), warnings


def _preferences(path: Path, warnings: list[str]) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        warnings.append(f"{path}: unreadable, so these saved choices are ignored")
        return {}
    return data if isinstance(data, dict) else {}


def save_preference(config_dir: Path, key: str, value: Any) -> None:
    """Remember one choice made in the window. The file is replaced in one step."""
    accepts, expected = _RULES[key]
    if not accepts(value):
        raise ConfigError(f"{key} must be {expected}")
    path = config_dir / PREFERENCES
    data = _preferences(path, [])
    data[key] = value
    handle, temporary = tempfile.mkstemp(dir=config_dir, suffix=".tmp")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(data, out, indent=2)
    os.replace(temporary, path)
