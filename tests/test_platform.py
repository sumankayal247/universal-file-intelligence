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


def test_linux_xdg_overrides():
    env = {"XDG_CONFIG_HOME": "/c", "XDG_DATA_HOME": "/d", "XDG_STATE_HOME": "relative"}
    paths = get_paths("linux", env, HOME)
    assert paths.config_dir == Path("/c/ufi")
    assert paths.data_dir == Path("/d/ufi")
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


@pytest.mark.parametrize("name", ["DISPLAY", "WAYLAND_DISPLAY", "QT_QPA_PLATFORM"])
def test_display(name):
    assert has_display("linux", {name: "x"})
    assert not has_display("linux", {name: ""})
    assert has_display("win32", {})
