"""Per-user folders and capabilities of the system UFI runs on."""

import os
import sys
from collections.abc import Mapping
from pathlib import Path

from ufi.domain.errors import PlatformUnsupportedError
from ufi.platform import linux, windows
from ufi.platform.paths import AppPaths

__all__ = ["AppPaths", "get_paths", "has_display"]


def get_paths(
    system: str = sys.platform,
    env: Mapping[str, str] | None = None,
    home: Path | None = None,
) -> AppPaths:
    _require_supported(system)
    if system == "win32":
        return windows.paths(_environ(env), home or Path.home())
    return linux.paths(_environ(env), home or Path.home())


def has_display(system: str = sys.platform, env: Mapping[str, str] | None = None) -> bool:
    _require_supported(system)
    if system == "win32":
        return windows.has_display(_environ(env))
    return linux.has_display(_environ(env))


def _environ(env: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if env is None else env


def _require_supported(system: str) -> None:
    if system not in ("linux", "win32"):
        raise PlatformUnsupportedError(f"UFI does not support the system '{system}'")
