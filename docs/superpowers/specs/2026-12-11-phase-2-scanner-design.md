# Phase 2 design: filesystem abstraction and scanner

**Status:** Decided by the builder under the owner's standing go-ahead of 2026-12-11; open to review
**Date:** 2026-12-11

## Intent
Record what is in the folders the user chooses, accurately and safely, so that storage views,
duplicates and search (Phases 3 to 6) read from one index that people and agents share.

## Approaches
| Way | What it means | Trade-off |
|---|---|---|
| Walk in memory, save at the end | Simplest | An interrupted scan loses everything; memory grows with the tree |
| **One folder per transaction, with a saved queue (chosen)** | The queue of folders still to read lives in the database | Resume and crash recovery fall out naturally; more database writes |
| Parallel workers | Several folders at once | Faster on some disks, much harder to make correct; not measured as needed |

## Goals
1. `ufi scan PATH` indexes a folder; Ctrl+C pauses it; `ufi scan --resume ID` continues it.
2. A second scan updates the index and reports added, changed and removed entries.
3. Nothing a scan does changes, opens or follows anything in the scanned folders.

## Non-goals
Reading file contents, hashing, storage totals, a scan screen, MCP, watching for changes.

## Behaviour
- **Safety:** read-only. Only folder listings and `lstat`. Symlinks and Windows junctions are
  recorded and never followed.
- **Mounts:** a scan stays on the filesystem of its root. Other mounts are recorded and skipped;
  `--cross-mounts` includes them.
- **Loops:** a folder is read once per scan, identified by device and inode, so bind mounts
  cannot loop.
- **Always skipped:** `/proc`, `/sys`, `/dev`, `/run`, `$Recycle.Bin`, `System Volume
  Information`, and UFI's own folders. The setting `scan_exclude` adds more (full paths or
  folder names).
- **Hidden files:** included and marked.
- **Errors:** a folder that cannot be read is listed with its reason and the scan continues.
  Entries under it keep what an earlier scan knew; they are never reported removed.
- **Names:** paths are stored as bytes, so names that are not valid UTF-8 survive.
- **Time:** modification times are stored in nanoseconds. A time before 1980 or more than a day
  in the future is marked unreliable. Access times are not stored.
- **Interrupted scans:** a job whose process died is shown as paused and can be resumed.
- **One at a time:** a second scan of the same root is refused while one is running.
- **Limits:** one folder at a time; the setting `scan_pause_ms` sleeps between folders to spare
  the disk. Parallel workers wait until measurements ask for them.

## Constraints
Standard library only; the core imports no Qt; Linux verified, Windows tested only by CI.

## Done when
Tests cover permission failures, symlinks, mount boundaries, a large tree, cancellation, an
interrupted scan and recovery; CI passes; PROJECT_PLAN.md records what Windows evidence covers.

## Left to the builder
Table columns, module names and output format.
