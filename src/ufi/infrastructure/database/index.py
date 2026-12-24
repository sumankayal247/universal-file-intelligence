"""Storage for the file index, scan jobs and the queue of folders still to read."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from ufi.domain.models import ScanStatus
from ufi.infrastructure.filesystem import Entry


@contextmanager
def transaction(db: sqlite3.Connection) -> Iterator[None]:
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def root_id(db: sqlite3.Connection, path: bytes) -> int:
    db.execute("INSERT OR IGNORE INTO scan_roots (path) VALUES (?)", (path,))
    return int(db.execute("SELECT id FROM scan_roots WHERE path = ?", (path,)).fetchone()[0])


def create_job(db: sqlite3.Connection, root: int, path: bytes, cross_mounts: bool) -> int:
    cursor = db.execute(
        "INSERT INTO scan_jobs (root_id, status, created_at, cross_mounts)"
        " VALUES (?, ?, datetime('now'), ?)",
        (root, ScanStatus.PENDING, int(cross_mounts)),
    )
    job = int(cursor.lastrowid or 0)
    push(db, job, path)
    return job


def job(db: sqlite3.Connection, job_id: int) -> tuple[int, bytes, ScanStatus, bool] | None:
    row = db.execute(
        "SELECT j.root_id, r.path, j.status, j.cross_mounts FROM scan_jobs j"
        " JOIN scan_roots r ON r.id = j.root_id WHERE j.id = ?",
        (job_id,),
    ).fetchone()
    return None if row is None else (row[0], bytes(row[1]), ScanStatus(row[2]), bool(row[3]))


def job_ids(db: sqlite3.Connection) -> list[int]:
    return [row[0] for row in db.execute("SELECT id FROM scan_jobs ORDER BY id DESC")]


def set_status(db: sqlite3.Connection, job_id: int, status: ScanStatus) -> None:
    """Change an unfinished job; a finished or cancelled one is never rewritten."""
    finished = status in (ScanStatus.COMPLETED, ScanStatus.CANCELLED, ScanStatus.FAILED)
    cursor = db.execute(
        "UPDATE scan_jobs SET status = ?,"
        " finished_at = CASE WHEN ? THEN datetime('now') END"
        " WHERE id = ? AND status IN ('pending', 'running', 'paused')",
        (status, finished, job_id),
    )
    if finished and cursor.rowcount:
        db.execute("DELETE FROM scan_queue WHERE job_id = ?", (job_id,))
        db.execute("DELETE FROM scan_visited WHERE job_id = ?", (job_id,))


def cancel_unfinished(db: sqlite3.Connection, root: int) -> None:
    rows = db.execute(
        "SELECT id FROM scan_jobs WHERE root_id = ? AND status IN ('pending', 'running', 'paused')",
        (root,),
    ).fetchall()
    for (job_id,) in rows:
        set_status(db, job_id, ScanStatus.CANCELLED)


def push(db: sqlite3.Connection, job_id: int, path: bytes) -> None:
    db.execute("INSERT OR IGNORE INTO scan_queue (job_id, path) VALUES (?, ?)", (job_id, path))


def next_folder(db: sqlite3.Connection, job_id: int) -> bytes | None:
    row = db.execute(
        "SELECT path FROM scan_queue WHERE job_id = ? ORDER BY seq LIMIT 1", (job_id,)
    ).fetchone()
    return None if row is None else bytes(row[0])


def pop(db: sqlite3.Connection, job_id: int, path: bytes) -> None:
    db.execute("DELETE FROM scan_queue WHERE job_id = ? AND path = ?", (job_id, path))


def first_visit(db: sqlite3.Connection, job_id: int, dev: int, ino: int) -> bool:
    cursor = db.execute(
        "INSERT OR IGNORE INTO scan_visited VALUES (?, ?, ?)", (job_id, str(dev), str(ino))
    )
    return cursor.rowcount == 1


def add_error(db: sqlite3.Connection, job_id: int, path: bytes, reason: str) -> None:
    db.execute("INSERT INTO scan_errors VALUES (?, ?, ?)", (job_id, path, reason))


def errors(db: sqlite3.Connection, job_id: int) -> list[tuple[bytes, str]]:
    rows = db.execute("SELECT path, reason FROM scan_errors WHERE job_id = ?", (job_id,))
    return [(bytes(path), reason) for path, reason in rows]


def remove_below(db: sqlite3.Connection, root: int, folder: bytes) -> int:
    """Forget everything under folder, by parent links rather than by matching text."""
    before = db.total_changes  # rowcount is -1 for statements that start with WITH
    db.execute(
        "WITH RECURSIVE gone(path) AS ("
        " SELECT path FROM entries WHERE root_id = :root AND parent = :folder"
        " UNION ALL SELECT e.path FROM entries e JOIN gone g"
        " ON e.root_id = :root AND e.parent = g.path)"
        " DELETE FROM entries WHERE root_id = :root AND path IN (SELECT path FROM gone)",
        {"root": root, "folder": folder},
    )
    return db.total_changes - before


def apply_listing(
    db: sqlite3.Connection,
    job_id: int,
    root: int,
    folder: bytes,
    listing: list[tuple[Entry, bool]],
) -> None:
    """Make the entries directly under folder match a complete listing of it.

    Each item is an entry and whether its modification time is unreliable.
    """
    added = changed = removed = 0
    known = {
        bytes(row[0]): row[1:]
        for row in db.execute(
            "SELECT path, kind, size, mtime_ns, ino FROM entries WHERE root_id = ? AND parent = ?",
            (root, folder),
        )
    }
    for entry, suspect in listing:
        before = known.pop(entry.path, None)
        now = (entry.kind, entry.size, entry.mtime_ns, str(entry.ino))
        if before is None:
            added += 1
        elif before[0] != entry.kind:
            changed += 1
            removed += remove_below(db, root, entry.path)
        elif entry.kind != "dir" and before != now:
            # A folder's own time changes whenever its contents do, so it is not counted.
            changed += 1
        db.execute(
            "INSERT OR REPLACE INTO entries VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                root,
                entry.path,
                folder,
                entry.name,
                entry.kind,
                entry.size,
                entry.mtime_ns,
                int(suspect),
                str(entry.dev),
                str(entry.ino),
                int(entry.hidden),
                job_id,
            ),
        )
    for path in known:
        removed += remove_below(db, root, path)
        db.execute("DELETE FROM entries WHERE root_id = ? AND path = ?", (root, path))
        removed += 1
    count(db, job_id, added, changed, removed)


def count(db: sqlite3.Connection, job_id: int, added: int, changed: int, removed: int) -> None:
    db.execute(
        "UPDATE scan_jobs SET added = added + ?, changed = changed + ?, removed = removed + ?"
        " WHERE id = ?",
        (added, changed, removed, job_id),
    )


def totals(db: sqlite3.Connection, job_id: int, root: int) -> tuple[int, int, int, int, int, int]:
    """files, folders, added, changed, removed, errors"""
    files, folders = db.execute(
        "SELECT count(*) FILTER (WHERE kind = 'file'), count(*) FILTER (WHERE kind = 'dir')"
        " FROM entries WHERE root_id = ?",
        (root,),
    ).fetchone()
    added, changed, removed = db.execute(
        "SELECT added, changed, removed FROM scan_jobs WHERE id = ?", (job_id,)
    ).fetchone()
    problems = db.execute(
        "SELECT count(*) FROM scan_errors WHERE job_id = ?", (job_id,)
    ).fetchone()[0]
    return files, folders, added, changed, removed, problems


def forget_root(db: sqlite3.Connection, root: int) -> None:
    """Remove everything recorded about one scanned folder. The caller holds a transaction."""
    jobs = "(SELECT id FROM scan_jobs WHERE root_id = ?)"
    for table in ("scan_queue", "scan_visited", "scan_errors"):
        db.execute(f"DELETE FROM {table} WHERE job_id IN {jobs}", (root,))
    db.execute(
        "DELETE FROM snapshot_categories WHERE snapshot_id IN"
        " (SELECT id FROM snapshots WHERE root_id = ?)",
        (root,),
    )
    for table in ("snapshots", "dir_totals", "file_hashes", "file_info", "file_text", "entries",
                  "scan_jobs"):  # fmt: skip
        db.execute(f"DELETE FROM {table} WHERE root_id = ?", (root,))
    db.execute("DELETE FROM scan_roots WHERE id = ?", (root,))
