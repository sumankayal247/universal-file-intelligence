"""Remember hashes for as long as the file they came from is unchanged."""

import os
import sqlite3
import time
from collections.abc import Callable
from typing import BinaryIO

from ufi.infrastructure.filesystem import open_file


# A second write within the clock's resolution (2 s on camera cards) would leave size and
# times unchanged, so a hash of a file this new is not kept.
_TOO_FRESH_NS = 3 * 10**9


class FileChanged(OSError):
    pass


def _identity(info: os.stat_result) -> tuple[int, int, int, str, str]:
    return info.st_size, info.st_mtime_ns, info.st_ctime_ns, str(info.st_dev), str(info.st_ino)


def cached(
    db: sqlite3.Connection,
    root_id: int,
    root: bytes,
    path: bytes,
    algorithm: str,
    compute: Callable[[BinaryIO], str],
) -> tuple[str, os.stat_result]:
    """The stored hash if still valid, else a new one. Raises OSError if it cannot be trusted."""
    with open_file(root, path) as handle:
        before = os.fstat(handle.fileno())
        row = db.execute(
            "SELECT digest, size, mtime_ns, ctime_ns, dev, ino FROM file_hashes"
            " WHERE root_id = ? AND path = ? AND algorithm = ?",
            (root_id, path, algorithm),
        ).fetchone()
        if row is not None and tuple(row[1:]) == _identity(before):
            return row[0], before
        digest = compute(handle)
        if _identity(os.fstat(handle.fileno())) != _identity(before):
            raise FileChanged("changed while it was being read")
    if before.st_mtime_ns > time.time_ns() - _TOO_FRESH_NS:
        return digest, before
    db.execute(
        "INSERT OR REPLACE INTO file_hashes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (root_id, path, algorithm, digest, *_identity(before)),
    )
    return digest, before
