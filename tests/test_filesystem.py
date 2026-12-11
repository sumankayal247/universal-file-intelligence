import os
import sys

import pytest

from ufi.infrastructure.filesystem import list_folder, stat_entry

posix_only = pytest.mark.skipif(os.name != "posix", reason="POSIX filesystem features")


def listing(path):
    return {entry.name: entry for entry in list_folder(os.fsencode(path))}


def test_kinds_and_sizes(tmp_path):
    (tmp_path / "file").write_text("abc")
    (tmp_path / "folder").mkdir()
    found = listing(tmp_path)
    assert (found[b"file"].kind, found[b"file"].size) == ("file", 3)
    assert found[b"folder"].kind == "dir"
    assert found[b"file"].path == os.fsencode(tmp_path / "file")
    assert found[b"file"].ino and found[b"file"].mtime_ns


@posix_only
def test_links_pipes_and_hidden(tmp_path):
    (tmp_path / "folder").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "folder")
    (tmp_path / ".secret").write_text("x")
    os.mkfifo(tmp_path / "pipe")
    found = listing(tmp_path)
    assert found[b"link"].kind == "link"
    assert found[b"pipe"].kind == "other"
    assert found[b".secret"].hidden and not found[b"folder"].hidden


@posix_only
def test_undecodable_name(tmp_path):
    with open(os.path.join(os.fsencode(tmp_path), b"bad\xff"), "wb"):
        pass
    entry = listing(tmp_path)[b"bad\xff"]
    assert stat_entry(entry.path).kind == "file"


@posix_only
def test_a_link_is_never_listed_through(tmp_path):
    (tmp_path / "folder").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "folder")
    with pytest.raises(OSError):
        list_folder(os.fsencode(tmp_path / "link"))


@posix_only
@pytest.mark.skipif(getattr(os, "geteuid", lambda: 1)() == 0, reason="root can read anything")
@pytest.mark.parametrize("mode", [0o000, 0o600, 0o400])
def test_folder_without_permission_raises(tmp_path, mode):
    folder = tmp_path / "locked"
    folder.mkdir()
    (folder / "inside").write_text("x")
    folder.chmod(mode)
    try:
        with pytest.raises(PermissionError):
            list_folder(os.fsencode(folder))
    finally:
        folder.chmod(0o700)


windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows features")


@windows_only
def test_junction_is_a_link_and_is_not_listed_through(tmp_path):
    import _winapi

    (tmp_path / "folder").mkdir()
    _winapi.CreateJunction(str(tmp_path / "folder"), str(tmp_path / "junction"))
    assert listing(tmp_path)[b"junction"].kind == "link"
    with pytest.raises(OSError):
        list_folder(os.fsencode(tmp_path / "junction"))


@windows_only
def test_hidden_attribute(tmp_path):
    import ctypes

    (tmp_path / "secret").write_text("x")
    assert ctypes.windll.kernel32.SetFileAttributesW(str(tmp_path / "secret"), 0x2)
    assert listing(tmp_path)[b"secret"].hidden
