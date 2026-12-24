"""The desktop's Bin, following the freedesktop.org Trash specification.

Files are only ever renamed into a Bin on their own drive, so the file manager shows
them, can restore them, and nothing is copied or lost on the way.
"""

import os
import stat
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote


@dataclass(frozen=True)
class Slot:
    """A reserved place in a Bin."""

    base: bytes  # an existing folder that the Bin is below
    target: bytes  # where the file goes, inside the Bin's "files"
    info: bytes  # the record that lets the desktop put it back


def home_trash(env: "os._Environ[str] | dict[str, str]", home: Path) -> Path:
    data = Path(env.get("XDG_DATA_HOME", ""))
    return (data if data.is_absolute() else home / ".local/share") / "Trash"


def _device_of_nearest(path: bytes) -> tuple[int, bytes]:
    while True:
        try:
            return os.lstat(path).st_dev, path
        except FileNotFoundError:
            path = os.path.dirname(path)


def _mount_top(path: bytes) -> bytes:
    device = os.lstat(path).st_dev
    current = os.path.dirname(path)
    while current != b"/" and os.lstat(os.path.dirname(current)).st_dev == device:
        current = os.path.dirname(current)
    return current


def _location(path: bytes, home_bin: bytes, uid: int) -> tuple[bytes, bytes, bytes | None]:
    """(existing folder to start from, Bin folder, mount top or None for the home Bin)."""
    device = os.lstat(path).st_dev
    home_device, existing = _device_of_nearest(home_bin)
    if device == home_device:
        return existing, home_bin, None
    top = _mount_top(path)
    shared = os.path.join(top, b".Trash")
    try:
        info = os.lstat(shared)
        if stat.S_ISDIR(info.st_mode) and info.st_mode & stat.S_ISVTX:
            return top, os.path.join(shared, str(uid).encode()), top
    except OSError:
        pass
    return top, os.path.join(top, b".Trash-" + str(uid).encode()), top


def reserve(path: bytes, home_bin: Path) -> Slot:
    """Choose a free name in the right Bin and write its record. Raises OSError."""
    from ufi.infrastructure.fileops import make_folders

    base, bin_, top = _location(path, os.fsencode(home_bin), os.getuid())
    files, records = os.path.join(bin_, b"files"), os.path.join(bin_, b"info")
    for folder in (files, records):
        make_folders(base, folder)
    stem, extension = os.path.splitext(os.path.basename(path))
    original = path if top is None else os.path.relpath(path, top)
    record = (
        f"[Trash Info]\nPath={quote(original, safe='/')}\n"
        f"DeletionDate={time.strftime('%Y-%m-%dT%H:%M:%S')}\n"
    )
    number = 1
    while True:
        suffix = b"" if number == 1 else b" %d" % number
        name = stem[: 200 - len(extension)] + suffix + extension
        info = os.path.join(records, name + b".trashinfo")
        target = os.path.join(files, name)
        number += 1
        if os.path.lexists(target):
            continue
        try:
            handle = os.open(info, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            continue
        with os.fdopen(handle, "w", encoding="ascii") as out:
            out.write(record)
        return Slot(base, target, info)


def record_for(target: bytes) -> bytes:
    """The record that belongs to a file in a Bin's "files" folder."""
    bin_ = os.path.dirname(os.path.dirname(target))
    return os.path.join(bin_, b"info", os.path.basename(target) + b".trashinfo")


def bin_base(target: bytes) -> bytes:
    """The folder a Bin is in, to start a link-free walk from."""
    return os.path.dirname(os.path.dirname(target))
