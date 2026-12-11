# Phase 1 design: repository and application foundation

**Status:** Approved by the owner on 2026-12-11
**Date:** 2026-12-11

## Intent
Give UFI the base that every later feature sits on, so that the owner and their local AI agent
get the same behaviour from one core. Phase 1 adds no file-management features.

## Approaches
| Way | What it means | Trade-off |
|---|---|---|
| **A. Standard library (proposed)** | `dataclasses`, `sqlite3` with numbered SQL files, `tomllib`, `logging` | Some code of our own; fewest dependencies and the smallest app |
| B. Libraries | SQLAlchemy with Alembic, pydantic settings, structlog | Less code; a bigger app, which already misses the 150 MB aim |

Proposed: A, because size is a stated goal and Phase 1 needs little from any of these.

## Goals
1. A clean checkout installs the same versions every time.
2. The app starts and exits cleanly, with a window and without one.
3. Settings, logs and the database live in the right per-user folders and survive upgrades.
4. Every change is tested automatically on GitHub.

## Non-goals
Scanning, duplicates, search, the MCP server, the real interface design and installers.
`prototypes/` stays as it is and the application imports nothing from it.

## Parts
- **Layout:** `src/ufi/` with `app`, `domain`, `infrastructure` and `platform`, as in
  ARCHITECTURE.md. A folder is created only when it has real code.
- **Python and Qt:** Python 3.12, uv and one lock file. Two selectable Qt sets (D-023):
  `current` (PySide6 6.11.3 or newer, glibc 2.34 and newer, also used on Windows) and `legacy`
  (PySide6 6.9.3, glibc 2.28 to 2.33). The `current` set has not been tried yet.
- **Start and stop:** `ufi` opens an empty window; `ufi --check` starts everything without a
  window, reports problems and exits with 0 or 1. Interrupting it closes the database cleanly.
- **Settings:** a TOML file in the user's configuration folder. A missing file means defaults.
  A broken file is reported with the line, and is never overwritten.
- **Logs:** a size-limited rotating file. The home folder is written as `~`; file contents are
  never logged.
- **Database:** SQLite with foreign keys and numbered migrations, each in one transaction. A
  copy is made before migrating. A database from a newer UFI is refused, not changed.
- **Platform adapters:** one interface for per-user folders and capabilities, with Linux and
  Windows versions.
- **Types and errors:** only what Phase 1 and Phase 2 use, with a stable code on every error so
  that the agent interface can report it.
- **Quality:** ruff for format and lint, mypy for types, pytest. A test fails if the core
  imports PySide6.

## Automated tests on GitHub
- Linux: lint, types and tests with both Qt sets; build on the old base and run the
  distribution check.
- Windows: tests and `ufi --check`. This gives early warning only. The README keeps saying
  Windows support is in progress until someone has used it on a real Windows machine.

## Constraints
- Works offline; installing and testing may download packages.
- Linux floor and two builds as in D-018 and D-023.
- No command in Phase 1 reads, moves or deletes the user's own files, apart from UFI's own
  settings, logs and database.
- Tests use temporary folders, never the real per-user folders.

## Done when
A clean checkout installs and passes on Linux with both Qt sets, `ufi` and `ufi --check` start
and exit, a database from the previous schema version migrates in a test, and the GitHub runs
pass. PROJECT_PLAN.md is updated, with Windows items ticked only where the evidence covers them.

## Left to the builder
Module names inside the layout, table columns, log format and the workflow file layout.
