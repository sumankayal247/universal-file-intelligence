"""Changing files safely: plan, review, apply, undo.

Nothing is ever deleted. A file is either moved to the desktop's Bin or renamed to a new
place on the same drive, after checking it is still the file that was reviewed.
"""

import os
import sqlite3
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from ufi.application.storage import forget_totals
from ufi.domain.errors import ActionError, PlatformUnsupportedError
from ufi.infrastructure import fileops
from ufi.infrastructure.database import index
from ufi.infrastructure.filesystem import open_file
from ufi.infrastructure.hashing import exact
from ufi.platform import trash
from ufi.platform.locks import file_lock

MAX_ITEMS = 10_000
# Places that belong to the system. UFI will look at them but never change them.
_SYSTEM = tuple(
    os.fsencode(path)
    for path in (
        *("/bin", "/boot", "/dev", "/etc", "/lib", "/lib32", "/lib64"),
        *("/proc", "/sbin", "/sys", "/usr", "/var", "/opt"),
    )
)


@dataclass(frozen=True)
class Item:
    id: int
    source: Path
    target: Path | None
    keep: Path | None
    size: int
    status: str
    error: str | None


@dataclass(frozen=True)
class Action:
    id: int
    kind: str  # "trash" or "move"
    title: str
    source: str  # "you" or "assistant"
    status: str
    created_at: str
    count: int
    size: int


@dataclass(frozen=True)
class Refused:
    path: Path
    reason: str


@dataclass(frozen=True)
class Plan:
    action: Action | None  # None when nothing can be done
    items: list[Item]
    refused: list[Refused]


def _below(path: bytes, folder: bytes) -> bool:
    return path == folder or path.startswith(folder.rstrip(b"/") + b"/")


class Actions:
    def __init__(
        self,
        db: sqlite3.Connection,
        lock_dir: Path,
        home_bin: Path,
        protected: Sequence[Path | str] = (),
    ) -> None:
        self._db = db
        self._lock_dir = lock_dir
        self._home_bin = home_bin
        self._protected = [os.fsencode(os.path.realpath(path)) for path in protected]

    # Planning

    def plan_trash(
        self,
        paths: Sequence[Path | str],
        title: str,
        keep: dict[Path, Path] | None = None,
        source: str = "you",
    ) -> Plan:
        """Propose moving files to the Bin. keep names, for a duplicate, the copy to spare."""
        keep = keep or {}
        going = {os.fsencode(os.path.abspath(path)) for path in paths}
        entries: list[tuple[bytes, bytes, bytes | None, bytes | None, tuple[int, int, str, str]]]
        entries, refused = [], []
        for path in dict.fromkeys(os.fsencode(os.path.abspath(p)) for p in paths):
            shown = Path(os.fsdecode(path))
            try:
                root, identity = self._reviewable(path)
                spared = keep.get(shown)
                kept = None
                if spared is not None:
                    kept = os.fsencode(os.path.abspath(spared))
                    if kept in going:
                        raise OSError(1, "the copy to keep is also in the list")
                    other = os.lstat(kept)
                    if (str(other.st_dev), str(other.st_ino)) == identity[2:]:
                        raise OSError(1, "it is the same file as the one to keep")
                entries.append((root, path, None, kept, identity))
            except OSError as error:
                refused.append(Refused(shown, error.strerror or str(error)))
        return self._save("trash", title, source, entries, refused)

    def plan_move(
        self, moves: Sequence[tuple[Path | str, Path | str]], title: str, source: str = "you"
    ) -> Plan:
        """Propose moving files to new paths inside the same scanned folder."""
        entries, refused, taken = [], [], set()
        for old, new in moves:
            path = os.fsencode(os.path.abspath(old))
            target = os.fsencode(os.path.abspath(new))
            try:
                root, identity = self._reviewable(path)
                if not _below(target, root) or target == path:
                    raise OSError(1, "the destination must be inside the same scanned folder")
                if os.path.lexists(target) or target in taken:
                    raise OSError(1, "a file with that name is already there")
                if any(len(part) > 255 for part in target.split(b"/")) or len(target) > 4095:
                    raise OSError(1, "the new name is too long")
                taken.add(target)
                entries.append((root, path, target, None, identity))
            except OSError as error:
                refused.append(Refused(Path(os.fsdecode(path)), error.strerror or str(error)))
        return self._save("move", title, source, entries, refused)

    def _save(
        self,
        kind: str,
        title: str,
        source: str,
        entries: Sequence[tuple[bytes, bytes, bytes | None, bytes | None, tuple[object, ...]]],
        refused: list[Refused],
    ) -> Plan:
        if len(entries) > MAX_ITEMS:
            raise ActionError(f"that is more than {MAX_ITEMS} files at once; choose fewer")
        if not entries:
            return Plan(None, [], refused)
        with index.transaction(self._db):
            cursor = self._db.execute(
                "INSERT INTO actions (kind, title, source, status, created_at)"
                " VALUES (?, ?, ?, 'proposed', datetime('now'))",
                (kind, title[:200], source),
            )
            action_id = int(cursor.lastrowid or 0)
            self._db.executemany(
                "INSERT INTO action_items (action_id, root, src, dst, keep, size, mtime_ns,"
                " dev, ino, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'planned')",
                [(action_id, *entry[:4], *entry[4]) for entry in entries],
            )
        return Plan(self.get(action_id), self.items(action_id), refused)

    def _reviewable(self, path: bytes) -> tuple[bytes, tuple[int, int, str, str]]:
        """The scanned folder holding path and the file's identity, or why not."""
        row = self._db.execute(
            "SELECT r.path FROM entries e JOIN scan_roots r ON r.id = e.root_id"
            " WHERE e.path = ? AND e.kind = 'file' ORDER BY length(r.path) DESC LIMIT 1",
            (path,),
        ).fetchone()
        if row is None:
            raise OSError(1, "it is not a file that has been scanned")
        root = bytes(row[0])
        if any(_below(path, folder) for folder in _SYSTEM):
            raise OSError(1, "it belongs to the system")
        if any(_below(path, folder) for folder in self._protected):
            raise OSError(1, "it belongs to this app")
        if any(part.startswith(b".") for part in os.path.relpath(path, root).split(b"/")[:-1]):
            raise OSError(1, "it is inside a hidden app folder, which is left alone")
        with open_file(root, path) as handle:
            info = os.fstat(handle.fileno())
        if info.st_nlink > 1:
            raise OSError(1, "it has more than one name (a hard link)")
        return root, (info.st_size, info.st_mtime_ns, str(info.st_dev), str(info.st_ino))

    # Reading

    def get(self, action_id: int) -> Action:
        found = self._select("WHERE a.id = ?", (action_id,))
        if not found:
            raise ActionError(f"there is no change number {action_id}")
        return found[0]

    def history(self, limit: int = 100) -> list[Action]:
        return self._select("ORDER BY a.id DESC LIMIT ?", (limit,))

    def _select(self, tail: str, values: tuple[object, ...]) -> list[Action]:
        rows = self._db.execute(
            "SELECT a.id, a.kind, a.title, a.source, a.status, a.created_at,"
            " (SELECT count(*) FROM action_items i WHERE i.action_id = a.id),"
            " (SELECT coalesce(sum(size), 0) FROM action_items i WHERE i.action_id = a.id)"
            f" FROM actions a {tail}",
            values,
        )
        return [Action(*row) for row in rows]

    def items(self, action_id: int) -> list[Item]:
        rows = self._db.execute(
            "SELECT id, src, dst, keep, size, status, error FROM action_items"
            " WHERE action_id = ? ORDER BY id",
            (action_id,),
        )

        def path(raw: bytes | None) -> Path | None:
            return None if raw is None else Path(os.fsdecode(bytes(raw)))

        return [
            Item(i, Path(os.fsdecode(bytes(src))), path(dst), path(keep), size, status, error)
            for i, src, dst, keep, size, status, error in rows
        ]

    def roots(self, action_id: int) -> list[Path]:
        """Scanned folders touched by a change, which are worth scanning again."""
        rows = self._db.execute(
            "SELECT DISTINCT root FROM action_items WHERE action_id = ?", (action_id,)
        )
        return [Path(os.fsdecode(bytes(row[0]))) for row in rows]

    # Doing and undoing

    def reject(self, action_id: int) -> None:
        with self._exclusive():
            self._require(action_id, "proposed")
            self._finish(action_id, "rejected")

    def apply(self, action_id: int, should_stop: Callable[[], bool] = lambda: False) -> Action:
        """Carry out a proposed change. Each file is checked again just before it moves."""
        _require_linux()
        with self._exclusive():
            action = self._require(action_id, "proposed")
            self._db.execute("UPDATE actions SET status = 'applying' WHERE id = ?", (action_id,))
            rows = self._db.execute(
                "SELECT id, root, src, dst, keep, size, mtime_ns, dev, ino FROM action_items"
                " WHERE action_id = ? AND status = 'planned' ORDER BY id",
                (action_id,),
            ).fetchall()
            for item, root, src, dst, keep, *identity in rows:
                if should_stop():
                    break
                root, src = bytes(root), bytes(src)
                try:
                    expected = (identity[0], identity[1], identity[2], identity[3])
                    if keep is not None:
                        self._same_contents(root, src, bytes(keep))
                    if action.kind == "trash":
                        self._to_bin(item, root, src, expected)
                    else:
                        target = bytes(dst)
                        self._note(item, "moving", target)
                        fileops.make_folders(root, os.path.dirname(target))
                        fileops.move_file(root, src, root, target, expected)
                except OSError as error:
                    self._note(item, "failed", None, error.strerror or str(error))
                else:
                    self._note(item, "done")
                    self._forget(root, src)
            self._finish(action_id, self._outcome(action_id))
        return self.get(action_id)

    def _to_bin(
        self, item: int, root: bytes, src: bytes, expected: tuple[int, int, str, str]
    ) -> None:
        slot = trash.reserve(src, self._home_bin)
        # Written down before moving, so that a crash leaves a trail to the file.
        self._note(item, "moving", slot.target)
        try:
            fileops.move_file(root, src, trash.bin_base(slot.target), slot.target, expected)
        except OSError:
            os.unlink(slot.info)
            raise

    def _same_contents(self, root: bytes, src: bytes, keep: bytes) -> None:
        try:
            with open(keep, "rb", opener=_no_links) as kept, open_file(root, src) as going:
                first, second = os.fstat(kept.fileno()), os.fstat(going.fileno())
                if (first.st_dev, first.st_ino) == (second.st_dev, second.st_ino):
                    raise OSError(1, "it is the same file as the one to keep")
                if first.st_size != second.st_size or exact.full(kept) != exact.full(going):
                    raise OSError(1, "the copy to keep is no longer identical")
        except FileNotFoundError:
            raise OSError(1, "the copy to keep is gone") from None

    def undo(self, action_id: int) -> Action:
        """Put files back where they were. Never overwrites anything."""
        _require_linux()
        with self._exclusive():
            action = self.get(action_id)
            if action.status not in ("done", "partial", "applying"):
                raise ActionError("there is nothing to undo here")
            rows = self._db.execute(
                "SELECT id, root, src, dst, status FROM action_items WHERE action_id = ?"
                " AND status IN ('done', 'moving') ORDER BY id DESC",
                (action_id,),
            ).fetchall()
            left = 0
            for item, root, src, dst, status in rows:
                root, src, dst = bytes(root), bytes(src), bytes(dst)
                if status == "moving" and os.path.lexists(src):
                    self._note(item, "failed", None, "it was never moved")
                    continue
                binned = action.kind == "trash"
                try:
                    fileops.make_folders(root, os.path.dirname(src))
                    fileops.move_file(trash.bin_base(dst) if binned else root, dst, root, src)
                except OSError as error:
                    left += 1
                    reason = (
                        "it is no longer in the Bin"
                        if binned and isinstance(error, FileNotFoundError)
                        else error.strerror or str(error)
                    )
                    self._db.execute(
                        "UPDATE action_items SET error = ? WHERE id = ?", (reason, item)
                    )
                else:
                    self._note(item, "undone")
                    if binned:
                        Path(os.fsdecode(trash.record_for(dst))).unlink(missing_ok=True)
                    else:
                        self._forget(root, dst)
            self._finish(action_id, "partial" if left else "undone")
        return self.get(action_id)

    def recover(self) -> None:
        """Settle changes that a crash left half done."""
        try:
            lock = self._exclusive()
            lock.__enter__()
        except ActionError:
            return  # someone is making a change right now, so none has been abandoned
        try:
            for (action_id,) in self._db.execute(
                "SELECT id FROM actions WHERE status = 'applying'"
            ).fetchall():
                for item, src, dst in self._db.execute(
                    "SELECT id, src, dst FROM action_items WHERE action_id = ?"
                    " AND status = 'moving'",
                    (action_id,),
                ).fetchall():
                    moved = not os.path.lexists(bytes(src)) and os.path.lexists(bytes(dst))
                    self._note(
                        item,
                        "done" if moved else "failed",
                        None,
                        None if moved else "interrupted before it moved",
                    )
                self._finish(action_id, self._outcome(action_id))
        finally:
            lock.__exit__(None, None, None)

    # Helpers

    def _exclusive(self) -> "_Locked":
        self._lock_dir.mkdir(parents=True, exist_ok=True)
        return _Locked(self._lock_dir / "actions.lock")

    def _require(self, action_id: int, status: str) -> Action:
        action = self.get(action_id)
        if action.status != status:
            raise ActionError(f"change {action_id} is already {action.status}")
        return action

    def _note(
        self, item: int, status: str, dst: bytes | None = None, error: str | None = None
    ) -> None:
        self._db.execute(
            "UPDATE action_items SET status = ?, dst = coalesce(?, dst), error = ? WHERE id = ?",
            (status, dst, error, item),
        )

    def _outcome(self, action_id: int) -> str:
        done, other = self._db.execute(
            "SELECT count(*) FILTER (WHERE status = 'done'),"
            " count(*) FILTER (WHERE status != 'done') FROM action_items WHERE action_id = ?",
            (action_id,),
        ).fetchone()
        if not done:
            return "failed"
        return "partial" if other else "done"

    def _finish(self, action_id: int, status: str) -> None:
        self._db.execute(
            "UPDATE actions SET status = ?, finished_at = datetime('now') WHERE id = ?",
            (status, action_id),
        )

    def _forget(self, root: bytes, path: bytes) -> None:
        """Drop a moved file from the index, so it is not offered again."""
        with index.transaction(self._db):
            for (root_id,) in self._db.execute(
                "SELECT root_id FROM entries WHERE path = ?", (path,)
            ).fetchall():
                self._db.execute(
                    "DELETE FROM entries WHERE root_id = ? AND path = ?", (root_id, path)
                )
                for table in ("file_info", "file_text", "file_hashes"):
                    self._db.execute(
                        f"DELETE FROM {table} WHERE root_id = ? AND path = ?", (root_id, path)
                    )
                forget_totals(self._db, root_id)


class _Locked:
    """One change at a time, across the window, the command line and assistants."""

    def __init__(self, path: Path) -> None:
        self._lock = file_lock(path, wait=False)

    def __enter__(self) -> None:
        if not self._lock.__enter__():
            self._lock.__exit__(None, None, None)
            raise ActionError("another change is being made; try again in a moment")

    def __exit__(self, *error: object) -> None:
        self._lock.__exit__(None, None, None)


def _require_linux() -> None:
    if sys.platform != "linux":
        raise PlatformUnsupportedError("changing files is only supported on Linux so far")


def _no_links(path: str | bytes, flags: int) -> int:
    return os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK)
