from collections.abc import Mapping
from pathlib import Path

from ufi.platform.paths import AppPaths


def paths(env: Mapping[str, str], home: Path) -> AppPaths:
    def base(variable: str, default: str) -> Path:
        # The XDG specification says to ignore relative values.
        value = Path(env.get(variable, ""))
        return (value if value.is_absolute() else home / default) / "ufi"

    return AppPaths(
        config_dir=base("XDG_CONFIG_HOME", ".config"),
        data_dir=base("XDG_DATA_HOME", ".local/share"),
        state_dir=base("XDG_STATE_HOME", ".local/state"),
    )


def has_display(env: Mapping[str, str]) -> bool:
    if env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"):
        return True
    # Only these Qt platforms work without a display server.
    platform = env.get("QT_QPA_PLATFORM", "").split(":")[0]
    return platform in ("offscreen", "minimal", "vnc", "linuxfb", "eglfs")
