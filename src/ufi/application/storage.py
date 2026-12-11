"""What is taking up space, answered from the index. Nothing here opens a file."""

import os
import shutil
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

from ufi.domain.categories import category, extension
from ufi.domain.errors import NotScannedError
from ufi.domain.models import ScanStatus
from ufi.infrastructure.database import index

__all__ = ["Storage", "category", "forget_totals", "record_snapshot"]

# A file that is a later name of an already counted file (a hard link).
# The index is named because SQLite otherwise walks every earlier path for each file.
_REPEAT = (
    "e.ino != '0' AND EXISTS (SELECT 1 FROM entries o INDEXED BY entries_by_file"
    " WHERE o.root_id = e.root_id"
    " AND o.dev = e.dev AND o.ino = e.ino AND o.kind = 'file' AND o.path < e.path)"
)


@dataclass(frozen=True)
class Item:
    name: str
    path: Path
    kind: str
    size: int
    files: int
    hard_link: bool = False


@dataclass(frozen=True)
class Listing:
    path: Path
    size: int
    files: int
    items: list[Item]
    smaller_count: int
    smaller_size: int
    scanned_at: str
    complete: bool


@dataclass(frozen=True)
class RootUsage:
    path: Path
    size: int
    files: int
    scanned_at: str
    complete: bool
    disk_total: int  # zero when the folder is not reachable now
    disk_used: int
    disk_free: int


@dataclass(frozen=True)
class FileSize:
    name: str
    path: Path
    size: int
    mtime_ns: int


@dataclass(frozen=True)
class OldFiles:
    files: list[FileSize]
    count: int
    size: int
    unreliable: int  # left out because their dates cannot be trusted


@dataclass(frozen=True)
class Point:
    taken_at: str
    size: int
    files: int


@dataclass(frozen=True)
class Growth:
    root: Path  # snapshots are taken of whole roots
    points: list[Point]
    changes: list[tuple[str, int]]  # category, bytes since the scan before


@dataclass(frozen=True)
class _Place:
    root_id: int
    root: bytes
    path: bytes
    scanned_at: str
    complete: bool


def forget_totals(db: sqlite3.Connection, root_id: int) -> None:
    db.execute("DELETE FROM dir_totals WHERE root_id = ?", (root_id,))


def build_totals(db: sqlite3.Connection, root_id: int, root: bytes) -> None:
    """Fill dir_totals for one root. The caller holds a transaction."""
    forget_totals(db, root_id)
    parents: dict[bytes, bytes] = {
        bytes(path): bytes(parent)
        for path, parent in db.execute(
            "SELECT path, parent FROM entries WHERE root_id = ? AND kind = 'dir'", (root_id,)
        )
    }
    totals = {path: [0, 0] for path in (root, *parents)}
    # Hard links: only the first path of a file carries its size.
    direct = db.execute(
        "SELECT parent, sum(CASE WHEN turn = 1 THEN size ELSE 0 END), count(*) FROM ("
        " SELECT parent, size, CASE WHEN ino = '0' THEN 1 ELSE"
        "  row_number() OVER (PARTITION BY dev, ino ORDER BY path) END AS turn"
        " FROM entries WHERE root_id = ? AND kind = 'file') GROUP BY parent",
        (root_id,),
    )
    for parent, size, files in direct:
        if bytes(parent) in totals:
            totals[bytes(parent)] = [size, files]
    # A child's path is longer than its parent's, so longest first adds bottom up.
    for path in sorted(parents, key=len, reverse=True):
        above = totals.get(parents[path])
        if above is not None:
            above[0] += totals[path][0]
            above[1] += totals[path][1]
    db.executemany(
        "INSERT INTO dir_totals VALUES (?, ?, ?, ?)",
        ((root_id, path, size, files) for path, (size, files) in totals.items()),
    )


def record_snapshot(db: sqlite3.Connection, root_id: int, root: bytes, job_id: int) -> None:
    """Total a finished scan and keep its figures for later comparison."""
    build_totals(db, root_id, root)
    size, files = db.execute(
        "SELECT size, files FROM dir_totals WHERE root_id = ? AND path = ?", (root_id, root)
    ).fetchone()
    cursor = db.execute(
        "INSERT INTO snapshots (root_id, job_id, taken_at, size, files)"
        " VALUES (?, ?, datetime('now'), ?, ?)",
        (root_id, job_id, size, files),
    )
    _register(db)
    db.execute(
        f"INSERT INTO snapshot_categories SELECT ?, ufi_category(e.name),"
        f" sum(CASE WHEN {_REPEAT} THEN 0 ELSE e.size END), count(*)"
        " FROM entries e WHERE e.root_id = ? AND e.kind = 'file' GROUP BY ufi_category(e.name)",
        (cursor.lastrowid, root_id),
    )


def _register(db: sqlite3.Connection) -> None:
    db.create_function("ufi_category", 1, category, deterministic=True)
    db.create_function("ufi_extension", 1, extension, deterministic=True)


def _inside(path: bytes) -> tuple[bytes, bytes]:
    """The range of paths strictly below path, compared as bytes."""
    prefix = path.rstrip(os.fsencode(os.sep))
    return prefix + os.fsencode(os.sep), prefix + bytes([ord(os.sep) + 1])


def _text(raw: bytes) -> str:
    return raw.decode("utf-8", "backslashreplace")


class Storage:
    def __init__(self, db: sqlite3.Connection) -> None:
        self._db = db
        _register(db)

    def roots(self) -> list[RootUsage]:
        found = []
        for (raw,) in self._db.execute("SELECT path FROM scan_roots ORDER BY path").fetchall():
            try:
                place = self._place(Path(os.fsdecode(bytes(raw))))
            except NotScannedError:
                continue
            size, files = self._total(place, place.path)
            try:
                disk = shutil.disk_usage(place.path)
                total, used, free = disk.total, disk.used, disk.free
            except OSError:
                total = used = free = 0
            found.append(
                RootUsage(
                    Path(os.fsdecode(place.path)),
                    size,
                    files,
                    place.scanned_at,
                    place.complete,
                    total,
                    used,
                    free,
                )
            )
        return found

    def children(self, path: Path | str, limit: int = 20, sort: str = "size") -> Listing:
        """What is directly inside a folder; entries beyond limit are summed together."""
        place = self._place(path)
        size, files = self._total(place, place.path)
        rows = self._db.execute(
            "SELECT e.name, e.path, e.kind,"
            f" CASE WHEN e.kind = 'file' AND NOT ({_REPEAT}) THEN e.size"
            "  ELSE coalesce(t.size, 0) END,"
            " CASE WHEN e.kind = 'file' THEN 1 ELSE coalesce(t.files, 0) END,"
            f" e.kind = 'file' AND {_REPEAT}"
            " FROM entries e LEFT JOIN dir_totals t ON t.root_id = e.root_id AND t.path = e.path"
            " WHERE e.root_id = ? AND e.parent = ?",
            (place.root_id, place.path),
        )
        items = [
            Item(_text(name), Path(os.fsdecode(p)), kind, bytes_, count, bool(repeat))
            for name, p, kind, bytes_, count, repeat in rows
        ]
        order = {
            "size": lambda item: (-item.size, item.name),
            "files": lambda item: (-item.files, item.name),
            "name": lambda item: (item.name,),
        }[sort]
        items.sort(key=order)
        shown, rest = items[:limit], items[limit:]
        return Listing(
            Path(os.fsdecode(place.path)),
            size,
            files,
            shown,
            len(rest),
            sum(item.size for item in rest),
            place.scanned_at,
            place.complete,
        )

    def largest(self, path: Path | str, limit: int = 20, kind: str | None = None) -> list[FileSize]:
        place = self._place(path)
        wanted = "" if kind is None else " AND ufi_category(e.name) = :kind"
        return self._files(place, f"{wanted} ORDER BY e.size DESC, e.path", limit, kind=kind)

    def types(
        self, path: Path | str
    ) -> tuple[list[tuple[str, int, int]], list[tuple[str, int, int]]]:
        """(category, bytes, files) and (extension, bytes, files), largest first."""
        place = self._place(path)
        low, high = _inside(place.path)

        def grouped(function: str) -> list[tuple[str, int, int]]:
            rows = self._db.execute(
                f"SELECT {function}(e.name), sum(CASE WHEN {_REPEAT} THEN 0 ELSE e.size END),"
                " count(*) FROM entries e WHERE e.root_id = ? AND e.kind = 'file'"
                f" AND e.path >= ? AND e.path < ? GROUP BY {function}(e.name)"
                " ORDER BY 2 DESC, 1",
                (place.root_id, low, high),
            )
            return [(name, size, count) for name, size, count in rows]

        return grouped("ufi_category"), grouped("ufi_extension")

    def old(self, path: Path | str, days: int, limit: int = 20) -> OldFiles:
        """Files whose contents have not changed for at least this many days."""
        place = self._place(path)
        cutoff = time.time_ns() - days * 86_400 * 10**9
        low, high = _inside(place.path)
        where = (
            f"e.root_id = ? AND e.kind = 'file' AND e.path >= ? AND e.path < ? AND NOT ({_REPEAT})"
        )
        count, size = self._db.execute(
            f"SELECT count(*), coalesce(sum(e.size), 0) FROM entries e WHERE {where}"
            " AND e.mtime_suspect = 0 AND e.mtime_ns < ?",
            (place.root_id, low, high, cutoff),
        ).fetchone()
        unreliable = self._db.execute(
            f"SELECT count(*) FROM entries e WHERE {where} AND e.mtime_suspect = 1",
            (place.root_id, low, high),
        ).fetchone()[0]
        files = self._files(
            place,
            " AND e.mtime_suspect = 0 AND e.mtime_ns < :cutoff ORDER BY e.size DESC, e.path",
            limit,
            cutoff=cutoff,
        )
        return OldFiles(files, count, size, unreliable)

    def growth(self, path: Path | str, limit: int = 20) -> Growth:
        """Figures from earlier finished scans of the root that holds path."""
        place = self._place(path)
        rows = self._db.execute(
            "SELECT id, taken_at, size, files FROM snapshots WHERE root_id = ?"
            " ORDER BY id DESC LIMIT ?",
            (place.root_id, limit),
        ).fetchall()
        points = [Point(taken, size, files) for _, taken, size, files in reversed(rows)]
        changes: list[tuple[str, int]] = []
        if len(rows) > 1:

            def sizes(snapshot: int) -> dict[str, int]:
                return dict(
                    self._db.execute(
                        "SELECT category, size FROM snapshot_categories WHERE snapshot_id = ?",
                        (snapshot,),
                    )
                )

            now, before = sizes(rows[0][0]), sizes(rows[1][0])
            changes = sorted(
                (
                    (name, now.get(name, 0) - before.get(name, 0))
                    for name in now.keys() | before.keys()
                    if now.get(name, 0) != before.get(name, 0)
                ),
                key=lambda change: -abs(change[1]),
            )
        return Growth(Path(os.fsdecode(place.root)), points, changes)

    def _files(self, place: _Place, tail: str, limit: int, **values: object) -> list[FileSize]:
        low, high = _inside(place.path)
        rows = self._db.execute(
            "SELECT e.name, e.path, e.size, e.mtime_ns FROM entries e"
            " WHERE e.root_id = :root AND e.kind = 'file' AND e.path >= :low AND e.path < :high"
            f" AND NOT ({_REPEAT}){tail} LIMIT :limit",
            {"root": place.root_id, "low": low, "high": high, "limit": limit, **values},
        )
        return [
            FileSize(_text(name), Path(os.fsdecode(p)), size, mtime)
            for name, p, size, mtime in rows
        ]

    def _total(self, place: _Place, folder: bytes) -> tuple[int, int]:
        query = "SELECT size, files FROM dir_totals WHERE root_id = ? AND path = ?"
        row = self._db.execute(query, (place.root_id, folder)).fetchone()
        if row is None:
            # Totals are missing after an unfinished scan; build them now.
            with index.transaction(self._db):
                build_totals(self._db, place.root_id, place.root)
            row = self._db.execute(query, (place.root_id, folder)).fetchone()
        return (0, 0) if row is None else (row[0], row[1])

    def _place(self, path: Path | str) -> _Place:
        """The scanned root that holds path, preferring the closest one."""
        wanted = os.path.expanduser(os.fspath(path))
        # The folder may be gone or on an unplugged drive, so resolve only what exists.
        target = os.fsencode(os.path.realpath(wanted))
        candidate = target
        unfinished: _Place | None = None
        while True:
            row = self._db.execute(
                "SELECT id FROM scan_roots WHERE path = ?", (candidate,)
            ).fetchone()
            if row is not None and (target == candidate or self._is_folder(row[0], target)):
                place, finished = self._describe(row[0], candidate, target)
                if finished:
                    return place
                unfinished = unfinished or place
            parent = os.path.dirname(candidate)
            if parent == candidate:
                break
            candidate = parent
        if unfinished is not None:
            return unfinished
        shown = _text(os.fsencode(wanted))
        if os.path.isfile(target):
            raise NotScannedError(f"{shown} is a file; name a folder")
        raise NotScannedError(f"{shown} has not been scanned")

    def _describe(self, root_id: int, root: bytes, target: bytes) -> tuple[_Place, bool]:
        """How current the figures for a root are, and whether any scan of it ever finished."""
        started, status, changes = self._db.execute(
            "SELECT created_at, status, added + changed + removed FROM scan_jobs"
            " WHERE root_id = ? ORDER BY id DESC LIMIT 1",
            (root_id,),
        ).fetchone()
        done = self._db.execute(
            "SELECT finished_at FROM scan_jobs WHERE root_id = ? AND status = ?"
            " ORDER BY id DESC LIMIT 1",
            (root_id, ScanStatus.COMPLETED),
        ).fetchone()
        if done is None:
            return _Place(root_id, root, target, started, False), False
        # A newer scan that has not altered anything leaves the finished figures valid.
        complete = status == ScanStatus.COMPLETED or not changes
        return _Place(root_id, root, target, done[0], complete), True

    def _is_folder(self, root_id: int, path: bytes) -> bool:
        row = self._db.execute(
            "SELECT 1 FROM entries WHERE root_id = ? AND path = ? AND kind = 'dir'",
            (root_id, path),
        ).fetchone()
        return row is not None
