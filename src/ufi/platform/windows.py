from collections.abc import Mapping
from pathlib import Path

from ufi.platform.paths import AppPaths


def paths(env: Mapping[str, str], home: Path) -> AppPaths:
    roaming = Path(env.get("APPDATA") or home / "AppData/Roaming")
    local = Path(env.get("LOCALAPPDATA") or home / "AppData/Local")
    return AppPaths(
        config_dir=roaming / "ufi",
        data_dir=local / "ufi",
        state_dir=local / "ufi" / "logs",
    )


def has_display(env: Mapping[str, str]) -> bool:
    return True
