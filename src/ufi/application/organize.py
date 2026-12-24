"""Suggest a tidier layout for the loose files in one folder. Only suggests."""

import os
import sqlite3
from datetime import datetime
from pathlib import Path

from ufi.domain.categories import category
from ufi.domain.errors import NotScannedError

SCHEMES = {"type": "By kind (Images, Documents, …)", "month": "By month (2026/2026-03)"}


def suggest(db: sqlite3.Connection, folder: Path | str, scheme: str) -> list[tuple[Path, Path]]:
    """(from, to) for each visible file directly in folder. Existing names are not reused."""
    if scheme not in SCHEMES:
        raise ValueError(scheme)
    real = os.fsencode(os.path.realpath(os.path.expanduser(folder)))
    rows = db.execute(
        "SELECT DISTINCT name, path, mtime_ns, mtime_suspect FROM entries"
        " WHERE parent = ? AND kind = 'file' AND hidden = 0 ORDER BY path",
        (real,),
    ).fetchall()
    known = db.execute(
        "SELECT 1 FROM scan_roots WHERE path = ? UNION SELECT 1 FROM entries"
        " WHERE path = ? AND kind = 'dir'",
        (real, real),
    ).fetchone()
    if known is None:
        raise NotScannedError(f"{os.fsdecode(real)} has not been scanned")
    moves, taken = [], set()
    for name, path, mtime_ns, suspect in rows:
        if scheme == "type":
            sub = category(bytes(name))
        elif suspect:
            continue  # a date that cannot be trusted should not decide where a file goes
        else:
            when = datetime.fromtimestamp(mtime_ns / 10**9)
            sub = f"{when.year}/{when:%Y-%m}"
        stem, extension = os.path.splitext(bytes(name))
        directory = os.path.join(real, os.fsencode(sub))
        target, number = os.path.join(directory, bytes(name)), 1
        while target in taken or os.path.lexists(target):
            number += 1
            target = os.path.join(directory, stem + b" (%d)" % number + extension)
        taken.add(target)
        moves.append((Path(os.fsdecode(bytes(path))), Path(os.fsdecode(target))))
    return moves
