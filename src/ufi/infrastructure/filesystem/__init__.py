"""Read-only listing of one folder. Links are reported and never followed."""

import os
import stat
import sys
from dataclasses import dataclass

__all__ = ["Entry", "list_folder", "read_folder", "stat_entry"]


@dataclass(frozen=True)
class Entry:
    path: bytes
    name: bytes
    kind: str  # "file", "dir", "link" or "other"
    size: int
    mtime_ns: int
    dev: int
    ino: int
    hidden: bool


def stat_entry(path: bytes) -> Entry:
    return _entry(path, os.path.basename(path), os.lstat(path))


def list_folder(path: bytes) -> list[Entry]:
    """Everything directly inside path. Raises OSError if it cannot be read completely."""
    return read_folder(path, path)[1]


def read_folder(root: bytes, path: bytes) -> tuple[Entry, list[Entry]]:
    """The folder at path, at or below root, and everything directly inside it.

    No link or junction on the way down from root is followed, so a parent folder that
    was swapped for a link raises OSError instead of leading outside root.
    """
    below = os.path.relpath(path, root)
    parts = [] if below == b"." else below.split(os.fsencode(os.sep))
    if sys.platform == "win32":
        return _read_windows(root, path, parts)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    # Each step is opened from the folder before it, so nothing can be swapped underneath.
    folder = os.open(root, flags)
    try:
        for part in parts:
            deeper = os.open(part, flags, dir_fd=folder)
            os.close(folder)
            folder = deeper
        own = _entry(path, os.path.basename(path), os.fstat(folder))
        names = [os.fsencode(name) for name in os.listdir(folder)]
        return own, _entries(path, names, folder)
    finally:
        os.close(folder)


def _read_windows(root: bytes, path: bytes, parts: list[bytes]) -> tuple[Entry, list[Entry]]:
    def check() -> Entry:
        current = root
        for part in [None, *parts]:
            if part is not None:
                current = os.path.join(current, part)
            if _kind(os.lstat(current)) != "dir":
                raise NotADirectoryError(20, "not a folder, or reached through a link")
        return stat_entry(path)

    own = check()
    listing = _entries(path, [os.fsencode(name) for name in os.listdir(path)], None)
    check()  # still the same chain of real folders after reading it
    return own, listing


def _entries(path: bytes, names: list[bytes], folder: int | None) -> list[Entry]:
    entries = []
    for name in sorted(names):
        full = os.path.join(path, name)
        try:
            if folder is None:
                info = os.lstat(full)
            else:
                info = os.stat(name, dir_fd=folder, follow_symlinks=False)
        except FileNotFoundError:
            continue  # removed while we were reading
        entries.append(_entry(full, name, info))
    return entries


def _kind(info: os.stat_result) -> str:
    # Windows junctions are folders by mode; they behave like links.
    tag = getattr(info, "st_reparse_tag", 0)
    if stat.S_ISLNK(info.st_mode) or tag == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", None):
        return "link"
    if stat.S_ISDIR(info.st_mode):
        return "dir"
    return "file" if stat.S_ISREG(info.st_mode) else "other"


def _entry(path: bytes, name: bytes, info: os.stat_result) -> Entry:
    attributes = getattr(info, "st_file_attributes", 0)
    hidden = name.startswith(b".") or bool(attributes & getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 0))
    return Entry(
        path=path,
        name=name,
        kind=_kind(info),
        size=info.st_size,
        mtime_ns=info.st_mtime_ns,
        dev=info.st_dev,
        ino=info.st_ino,
        hidden=hidden,
    )
