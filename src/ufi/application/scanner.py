"""Scan chosen folders into the index, one folder per transaction. Read-only on disk."""

import contextlib
import os
import sqlite3
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from ufi.application.storage import forget_totals, record_snapshot
from ufi.domain.errors import ScanBusyError, ScanNotFoundError, ScanRootError, ScanStateError
from ufi.domain.models import ScanStatus
from ufi.infrastructure.database import index
from ufi.infrastructure.filesystem import Entry, read_folder, stat_entry
from ufi.platform.locks import file_lock

# Virtual filesystems and system areas that are never worth reading.
_SKIPPED_PATHS = ("/proc", "/sys", "/dev", "/run") if sys.platform == "linux" else ()
_SKIPPED_NAMES = (
    ("$Recycle.Bin", "System Volume Information")
    if sys.platform == "win32"
    else (".Trash", f".Trash-{os.getuid()}")  # already thrown away
)
_EARLIEST_NS = 315_532_800 * 10**9  # 1980-01-01


@dataclass(frozen=True)
class Summary:
    job_id: int
    root: Path
    status: ScanStatus
    files: int
    folders: int
    added: int
    changed: int
    removed: int
    errors: int


class Scanner:
    def __init__(
        self,
        db: sqlite3.Connection,
        lock_dir: Path,
        excluded: Sequence[str] = (),
        pause_ms: int = 0,
    ) -> None:
        """excluded holds folder names, or full paths if they contain a separator."""
        self._db = db
        self._lock_dir = lock_dir
        self._pause = pause_ms / 1000
        self._paths = {os.fsencode(path) for path in _SKIPPED_PATHS}
        self._names = {os.fsencode(name) for name in _SKIPPED_NAMES}
        for item in excluded:
            if os.sep in item or "/" in item or item.startswith("~"):
                self._paths.add(os.fsencode(os.path.realpath(os.path.expanduser(item))))
            else:
                self._names.add(os.fsencode(item))

    def start(self, root: Path | str, cross_mounts: bool = False) -> int:
        """Create a job for root. A link given as the root is resolved first."""
        real = os.path.realpath(os.path.expanduser(root))
        if not os.path.isdir(real):
            raise ScanRootError(f"not a folder that can be scanned: {_shown(os.fsencode(root))}")
        path = os.fsencode(real)
        with index.transaction(self._db):
            root_id = index.root_id(self._db, path)
        with file_lock(self._lock(root_id), wait=False) as free:
            if not free:
                raise ScanBusyError(f"a scan of {_shown(path)} is already running")
            with index.transaction(self._db):
                index.cancel_unfinished(self._db, root_id)
                return index.create_job(self._db, root_id, path, cross_mounts)

    def run(
        self,
        job_id: int,
        should_stop: Callable[[], bool] = lambda: False,
        progress: Callable[[Summary], None] | None = None,
    ) -> Summary:
        """Read queued folders until done, asked to stop, or cancelled."""
        root_id, root, _, cross_mounts = self._job(job_id)
        with file_lock(self._lock(root_id), wait=False) as free:
            if not free:
                raise ScanBusyError(f"a scan of {_shown(root)} is already running")
            status = self._job(job_id)[2]
            if status in (ScanStatus.COMPLETED, ScanStatus.CANCELLED, ScanStatus.FAILED):
                raise ScanStateError(f"scan {job_id} is {status} and cannot be resumed")
            index.set_status(self._db, job_id, ScanStatus.RUNNING)
            try:
                # The root was a real path when the scan began; a link on it now is new.
                if os.fsencode(os.path.realpath(root)) != root:
                    raise OSError(20, "it is now reached through a link")
                device = stat_entry(root).dev
            except OSError as error:
                index.set_status(self._db, job_id, ScanStatus.PAUSED)
                raise ScanRootError(f"cannot read {_shown(root)}: {error.strerror}") from None
            try:
                self._walk(
                    job_id, root, root_id, None if cross_mounts else device, should_stop, progress
                )
            except BaseException:
                # If the database is the trouble, keep the original error.
                with contextlib.suppress(sqlite3.Error):
                    index.set_status(self._db, job_id, ScanStatus.PAUSED)
                raise
        return self.summary(job_id)

    def cancel(self, job_id: int) -> None:
        with index.transaction(self._db):
            status = self._job(job_id)[2]
            if status in (ScanStatus.COMPLETED, ScanStatus.CANCELLED, ScanStatus.FAILED):
                raise ScanStateError(f"scan {job_id} is already {status}")
            index.set_status(self._db, job_id, ScanStatus.CANCELLED)

    def forget(self, root: Path | str) -> None:
        """Drop a scanned folder from the index. The files themselves are not touched."""
        path = os.fsencode(os.path.abspath(root))
        row = self._db.execute("SELECT id FROM scan_roots WHERE path = ?", (path,)).fetchone()
        if row is None:
            raise ScanRootError(f"{_shown(path)} is not in the list")
        root_id = row[0]
        with file_lock(self._lock(root_id), wait=False) as free:
            if not free:
                raise ScanBusyError(f"a scan of {_shown(path)} is running")
            with index.transaction(self._db):
                index.forget_root(self._db, root_id)

    def jobs(self) -> list[Summary]:
        return [self.summary(job_id) for job_id in index.job_ids(self._db)]

    def errors(self, job_id: int) -> list[tuple[bytes, str]]:
        return index.errors(self._db, job_id)

    def summary(self, job_id: int) -> Summary:
        root_id, root, status, _ = self._job(job_id)
        if status is ScanStatus.RUNNING:
            # If nobody holds the lock, the process that was scanning has died.
            with file_lock(self._lock(root_id), wait=False) as free:
                if free:
                    status = ScanStatus.PAUSED
        return Summary(
            job_id,
            Path(os.fsdecode(root)),
            status,
            *index.totals(self._db, job_id, root_id),
        )

    def _job(self, job_id: int) -> tuple[int, bytes, ScanStatus, bool]:
        found = index.job(self._db, job_id)
        if found is None:
            raise ScanNotFoundError(f"there is no scan {job_id}")
        return found

    def _lock(self, root_id: int) -> Path:
        self._lock_dir.mkdir(parents=True, exist_ok=True)
        return self._lock_dir / f"root-{root_id}.lock"

    def _walk(
        self,
        job_id: int,
        root: bytes,
        root_id: int,
        device: int | None,
        should_stop: Callable[[], bool],
        progress: Callable[[Summary], None] | None,
    ) -> None:
        while True:
            if self._job(job_id)[2] is ScanStatus.CANCELLED:
                return
            folder = index.next_folder(self._db, job_id)
            if folder is None:
                with index.transaction(self._db):
                    if self._job(job_id)[2] is ScanStatus.RUNNING:
                        record_snapshot(self._db, root_id, root, job_id)
                        index.set_status(self._db, job_id, ScanStatus.COMPLETED)
                return
            if should_stop():
                index.set_status(self._db, job_id, ScanStatus.PAUSED)
                return
            self._read_folder(job_id, root, root_id, folder, device)
            if progress:
                progress(self.summary(job_id))
            if self._pause:
                time.sleep(self._pause)

    def _read_folder(
        self, job_id: int, root: bytes, root_id: int, folder: bytes, device: int | None
    ) -> None:
        # Disk is read before the transaction, so the database is not locked while waiting.
        failure = None
        try:
            own, listing = read_folder(root, folder)
        except FileNotFoundError:
            # Gone since it was queued; the next scan removes it.
            with index.transaction(self._db):
                index.pop(self._db, job_id, folder)
            return
        except OSError as error:
            failure = error.strerror or str(error)

        with index.transaction(self._db):
            if self._job(job_id)[2] is ScanStatus.CANCELLED:
                return
            index.pop(self._db, job_id, folder)
            # Saved totals must never outlive a change to the index, even one made while
            # someone is looking at usage, so they go in the same transaction.
            forget_totals(self._db, root_id)
            if failure is not None:
                # What an earlier scan knew about this folder is left alone.
                index.add_error(self._db, job_id, folder, failure)
                if folder == root:
                    index.set_status(self._db, job_id, ScanStatus.FAILED)
                return
            if device is not None and own.dev != device:
                # Something was mounted here after the folder was queued.
                self._forget_below(job_id, root_id, folder)
                return
            # Some filesystems report no inode numbers; then a repeat cannot be detected.
            if own.ino and not index.first_visit(self._db, job_id, own.dev, own.ino):
                index.remove_below(self._db, root_id, folder)
                return
            latest = time.time_ns() + 86_400 * 10**9
            index.apply_listing(
                self._db,
                job_id,
                root_id,
                folder,
                [(e, not _EARLIEST_NS <= e.mtime_ns <= latest) for e in listing],
            )
            for entry in listing:
                if entry.kind != "dir":
                    continue
                if self._skipped(entry) or (device is not None and entry.dev != device):
                    self._forget_below(job_id, root_id, entry.path)
                else:
                    index.push(self._db, job_id, entry.path)

    def _forget_below(self, job_id: int, root_id: int, folder: bytes) -> None:
        index.count(self._db, job_id, 0, 0, index.remove_below(self._db, root_id, folder))

    def _skipped(self, entry: Entry) -> bool:
        return entry.path in self._paths or entry.name in self._names


def _shown(path: bytes) -> str:
    return path.decode("utf-8", "backslashreplace")
