# Phase 2 Scanner Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** `ufi scan` keeps a resumable, read-only index of chosen folders.

**Architecture:** `infrastructure/filesystem` lists one folder; `infrastructure/database/index.py` stores entries and the queue of folders still to read; `application/scanner.py` joins them, one folder per transaction; `app/cli.py` exposes it.

**Tech Stack:** Python 3.12 standard library, SQLite.

**Spec:** `docs/superpowers/specs/2026-12-11-phase-2-scanner-design.md`

## Global Constraints

- A scan only lists folders and calls `lstat`; it never follows links or opens files.
- Paths are stored as bytes (`os.fsencode`) and shown through `display_name`.
- The core imports no PySide6. Standard library only.
- Run tests only through `~/runs/shared/safe_render.sh`. No Docker builds on this laptop.
- Commits carry no co-author or session lines.

## Review Focus

1. A folder that becomes unreadable between two scans: its entries are kept, not reported removed.
2. The process is killed in the middle of a folder: resume reads that folder again, nothing doubles.
3. A root that contains `%` or `_`, or a sibling sharing its prefix: one root's scan never changes another's entries.
4. The root is missing, is a file, or is itself a link.
5. A folder replaced by a symlink after it was queued: not followed.

---

### Task 1: Listing a folder

**Files:** Create `src/ufi/infrastructure/filesystem/__init__.py`; Test `tests/test_filesystem.py`.

**Interfaces:** `Entry(path: bytes, name: bytes, kind: str, size: int, mtime_ns: int, dev: int, ino: int, hidden: bool)` with `kind` in `file`, `dir`, `link`, `other`; `list_folder(path: bytes) -> list[Entry]` (raises `OSError`; entries that vanish are left out); `stat_entry(path: bytes) -> Entry`.

Tests: kinds and sizes; a link to a folder is `link`; a FIFO is `other`; dot files are hidden; non-UTF-8 names round-trip; listing a symlink to a folder raises `OSError`. On Windows a junction (reparse point) is `link` and the hidden attribute counts.

### Task 2: Index and queue storage

**Files:** Create `migrations/0002_file_index.sql`, `src/ufi/infrastructure/database/index.py`; Test `tests/test_index.py`.

Schema 2: `entries(root_id, path BLOB, parent BLOB, name BLOB, kind, size, mtime_ns, mtime_suspect, dev, ino, hidden, seen_job)` unique on `(root_id, path)`, indexed on `(root_id, parent)`; `scan_queue(job_id, path BLOB, depth)` unique on `(job_id, path)`; `scan_visited(job_id, dev, ino)` unique; `scan_errors(job_id, path BLOB, reason)`; `scan_jobs` gains `cross_mounts`, `added`, `changed`, `removed`, `finished_at`.

Removal rule: after a folder is listed successfully, entries with that `parent` that are not in the listing are deleted with everything below them (found by `parent` walking, not by string prefix). A folder that fails to list changes nothing.

### Task 3: The scanner

**Files:** Create `src/ufi/application/__init__.py`, `src/ufi/application/scanner.py`; Test `tests/test_scanner.py`.

**Interfaces:** `Scanner(db, lock_dir: Path, excluded: list[str], pause_ms: int)`; `start(root: Path, cross_mounts: bool = False) -> int`; `run(job_id: int, should_stop: Callable[[], bool], progress: Callable[[Summary], None] | None = None) -> Summary`; `cancel(job_id: int) -> None`; `jobs() -> list[Summary]`. `Summary(job_id, root: Path, status: ScanStatus, files, folders, added, changed, removed, errors)`. A job holds `file_lock(lock_dir / f"root-{root_id}.lock", wait=False)` while running; `ScanBusyError` (`scan_busy`), `ScanNotFoundError` (`scan_not_found`), `ScanRootError` (`scan_root_invalid`).

Tests: full index; second scan counts added, changed, removed (including a removed subtree); unreadable folder keeps old entries; links not followed; excluded names and paths; another device skipped unless `cross_mounts` (device injected through a fake `list_folder`); same `(dev, ino)` read once; stop after N folders gives `paused`, resume finishes with the same index as an uninterrupted scan; an exception mid-folder leaves the folder queued; a `running` job whose lock is free is listed as `paused`; second concurrent run refused; cancel clears the queue; 20,000 entries; a root with `%`/`_` and its sibling.

### Task 4: Command line and settings

**Files:** Modify `app/config.py` (`scan_exclude: tuple[str, ...] = ()`, `scan_pause_ms: int = 0`), `app/cli.py`; Test `tests/test_cli_scan.py`.

Commands: `ufi scan PATH [--cross-mounts]`, `ufi scan --resume ID`, `ufi scan --cancel ID`, `ufi scans`. Ctrl+C or SIGTERM pauses and exits 130 after printing how to resume. UFI's own folders are always excluded. Names print through `display_name`.

### Task 5: Records

**Files:** `README.md`, `CONTRIBUTING.md`, `docs/PROJECT_PLAN.md`, `docs/DECISIONS.md` (D-024: scanner choices). Tick only what tests and CI show.
