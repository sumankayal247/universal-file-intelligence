"""Read scanned files for their type, metadata and text. Changes nothing on disk."""

import json
import os
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from ufi.domain.errors import UnreadableFileError
from ufi.infrastructure.database import index
from ufi.infrastructure.extractors import VERSION, Result, examine
from ufi.infrastructure.filesystem import open_file


@dataclass
class Report:
    processed: int = 0
    skipped: int = 0  # already done and unchanged
    mismatched: int = 0
    statuses: dict[str, int] = field(default_factory=dict)
    errors: list[tuple[Path, str]] = field(default_factory=list)
    complete: bool = True


def inspect_file(path: Path | str) -> Result:
    """Examine any one file, scanned or not. A link is not followed."""
    full = os.path.abspath(os.path.expanduser(os.fspath(path)))
    folder = os.fsencode(os.path.realpath(os.path.dirname(full)))
    target = os.path.join(folder, os.fsencode(os.path.basename(full)))
    try:
        with open_file(folder, target) as handle:
            return examine(handle, os.path.basename(full))
    except OSError as error:
        raise UnreadableFileError(f"cannot read {full}: {error.strerror or error}") from None


class Extraction:
    def __init__(self, db: sqlite3.Connection) -> None:
        self._db = db

    def run(
        self, below: Path | str | None = None, should_stop: Callable[[], bool] = lambda: False
    ) -> Report:
        report = Report()
        self._forget_gone()
        for root_id, root, path in self._files(below):
            if should_stop():
                report.complete = False
                break
            try:
                self._one(root_id, root, path, report)
            except FileNotFoundError:
                continue  # removed since the scan
            except OSError as error:
                shown = Path(os.fsdecode(path))
                report.errors.append((shown, error.strerror or str(error)))
        return report

    def _one(self, root_id: int, root: bytes, path: bytes, report: Report) -> None:
        with open_file(root, path) as handle:
            info = os.fstat(handle.fileno())
            identity = (
                info.st_size,
                info.st_mtime_ns,
                info.st_ctime_ns,
                str(info.st_dev),
                str(info.st_ino),
            )
            done = self._db.execute(
                "SELECT size, mtime_ns, ctime_ns, dev, ino FROM file_info"
                " WHERE root_id = ? AND path = ? AND version = ?",
                (root_id, path, VERSION),
            ).fetchone()
            if done == identity:
                report.skipped += 1
                return
            name = os.path.basename(path).decode("utf-8", "replace")
            result = examine(handle, name)
        report.processed += 1
        report.mismatched += result.extension_disagrees
        report.statuses[result.status] = report.statuses.get(result.status, 0) + 1
        # A lone surrogate from a hostile file cannot be stored as text.
        text = result.text.encode("utf-8", "replace").decode("utf-8")
        meta = json.dumps(result.meta)  # ASCII, so any string is safe
        with index.transaction(self._db):
            self._db.execute(
                "INSERT OR REPLACE INTO file_info VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    root_id,
                    path,
                    0 if result.retry else VERSION,  # 0 never counts as done
                    result.status,
                    result.kind,
                    int(result.extension_disagrees),
                    meta,
                    *identity,
                ),
            )
            self._db.execute(
                "DELETE FROM file_text WHERE root_id = ? AND path = ?", (root_id, path)
            )
            if text:
                self._db.execute(
                    "INSERT INTO file_text (root_id, path, content) VALUES (?, ?, ?)",
                    (root_id, path, text),
                )

    def _files(self, below: Path | str | None) -> list[tuple[int, bytes, bytes]]:
        where = ""
        values: tuple[bytes, ...] = ()
        if below is not None:
            target = os.fsencode(os.path.realpath(os.path.expanduser(below)))
            prefix = target.rstrip(os.fsencode(os.sep))
            where = " AND e.path >= ? AND e.path < ?"
            values = (prefix + os.fsencode(os.sep), prefix + bytes([ord(os.sep) + 1]))
        rows = self._db.execute(
            "SELECT e.root_id, r.path, e.path FROM entries e"
            " JOIN scan_roots r ON r.id = e.root_id"
            f" WHERE e.kind = 'file'{where} ORDER BY e.path",
            values,
        )
        return [(root_id, bytes(root), bytes(path)) for root_id, root, path in rows]

    def _forget_gone(self) -> None:
        for table in ("file_info", "file_text"):
            self._db.execute(
                f"DELETE FROM {table} WHERE NOT EXISTS (SELECT 1 FROM entries e"
                f" WHERE e.root_id = {table}.root_id AND e.path = {table}.path"
                " AND e.kind = 'file')"
            )
