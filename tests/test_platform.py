from pathlib import Path

import pytest

from ufi.domain.errors import PlatformUnsupportedError
from ufi.platform import get_paths, has_display

HOME = Path("/h")


def test_linux_defaults():
    paths = get_paths("linux", {}, HOME)
    assert paths.config_dir == HOME / ".config/ufi"
    assert paths.data_dir == HOME / ".local/share/ufi"
    assert paths.state_dir == HOME / ".local/state/ufi"


def test_linux_xdg_overrides(tmp_path):
    # Built from tmp_path so that they count as absolute on Windows too.
    config, data = tmp_path / "c", tmp_path / "d"
    env = {
        "XDG_CONFIG_HOME": str(config),
        "XDG_DATA_HOME": str(data),
        "XDG_STATE_HOME": "relative",
    }
    paths = get_paths("linux", env, HOME)
    assert paths.config_dir == config / "ufi"
    assert paths.data_dir == data / "ufi"
    assert paths.state_dir == HOME / ".local/state/ufi"


def test_windows():
    paths = get_paths("win32", {"APPDATA": "/r", "LOCALAPPDATA": "/l"}, HOME)
    assert (paths.config_dir, paths.data_dir, paths.state_dir) == (
        Path("/r/ufi"),
        Path("/l/ufi"),
        Path("/l/ufi/logs"),
    )
    fallback = get_paths("win32", {}, HOME)
    assert fallback.config_dir == HOME / "AppData/Roaming/ufi"
    assert fallback.data_dir == HOME / "AppData/Local/ufi"


def test_unknown_system():
    with pytest.raises(PlatformUnsupportedError):
        get_paths("darwin", {}, HOME)


@pytest.mark.parametrize(
    "name, value",
    [("DISPLAY", ":0"), ("WAYLAND_DISPLAY", "w"), ("QT_QPA_PLATFORM", "offscreen")],
)
def test_display(name, value):
    assert has_display("linux", {name: value})
    assert not has_display("linux", {"QT_QPA_PLATFORM": "xcb"})
    assert not has_display("linux", {name: ""})
    assert has_display("win32", {})
