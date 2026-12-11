# Phase 1 Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The `ufi` application starts and exits cleanly with settings, logs and a migrated database, tested on GitHub.

**Architecture:** `src/ufi/` with `domain` (no I/O), `platform` (per-user folders), `infrastructure/database`, `app` (settings, logs, bootstrap, command line) and `interfaces/desktop` (the only package that imports PySide6, loaded lazily).

**Tech Stack:** Python 3.12, uv 0.12.3 (`uv_build` backend), PySide6 6.12.1 (`current`) or 6.9.3 (`legacy`), pytest 9.2.0, ruff 0.17.7, mypy 2.4.1, pyinstaller 6.22.3, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-11-phase-1-foundation-design.md`

## Global Constraints

- Standard library for database, settings and logs. Runtime dependency: PySide6 only, through an extra.
- `current`: glibc 2.34 and newer, and Windows. `legacy`: glibc 2.28 to 2.33. The two extras conflict.
- Nothing outside `interfaces/desktop` imports PySide6.
- No code reads, moves or deletes the user's own files, apart from UFI's settings, logs and database.
- Tests use temporary folders only. Core behavior works offline.
- `src/` imports nothing from `prototypes/`, which stays unchanged.
- README keeps saying Windows support is in progress.
- Commits: no co-author, session or "Generated with" lines. Branch `feat/phase-1-foundation`.

## Review Focus

1. The window and an agent process start together on a new database: both succeed, migrations run once (Task 5).
2. A settings, data or log folder that cannot be written: one clear error with a code, no traceback (Task 6).
3. A database file that is damaged or not SQLite: reported, left unchanged (Task 5).
4. A packaged build that lacks the `.sql` migration files: caught by running the build's `--check` (Task 7).
5. Home set to `/` or unset: log redaction must not rewrite every slash (Task 4).

---

### Task 1: Package, tools, errors and types

**Files:**
- Create: `pyproject.toml`, `uv.lock`, `.python-version`, `src/ufi/__init__.py`, `src/ufi/domain/__init__.py`, `src/ufi/domain/errors.py`, `src/ufi/domain/models.py`
- Test: `tests/test_domain.py`

**Interfaces:**
- Produces: `ufi.__version__ = "0.1.0"`.
- `UfiError(message: str)` with class attribute `code`; subclasses `ConfigError` (`config_invalid`), `DatabaseError` (`database_error`), `SchemaTooNewError(DatabaseError)` (`schema_too_new`), `FolderError` (`folder_unavailable`), `DisplayError` (`no_display`), `QtMissingError` (`qt_missing`), `PlatformUnsupportedError` (`platform_unsupported`).
- `FileRecord(path: Path, size: int, modified_ns: int)` (frozen); `ScanStatus(StrEnum)`: `pending`, `running`, `paused`, `cancelled`, `completed`, `failed`; `ScanJob(id: int, root: Path, status: ScanStatus)` (frozen).

- [ ] **Step 1:** Write `pyproject.toml`: extras `current` and `legacy` with `[tool.uv] conflicts`, dev group with the pinned tools, `[project.scripts] ufi = "ufi.app.cli:main"`, ruff (line length 100), mypy `strict = true` over `src`. `uv sync --extra current` succeeds.
- [ ] **Step 2:** Write failing tests: `test_every_error_has_a_distinct_code` (walk `UfiError` subclasses; codes unique, non-empty; `str(error)` is the message) and `test_models_are_frozen` (assigning raises `FrozenInstanceError`).
- [ ] **Step 3:** `uv run pytest -q` fails on the missing modules.
- [ ] **Step 4:** Implement both modules.
- [ ] **Step 5:** `uv run pytest -q`, `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy` all pass. `uv sync --extra legacy` also resolves. Commit `feat: package, error codes and domain types`.

Ruff and mypy exclude `prototypes/`; pytest uses `testpaths = ["tests"]`. Every later task ends with the same four commands.

### Task 2: Per-user folders

**Files:**
- Create: `src/ufi/platform/__init__.py`, `src/ufi/platform/linux.py`, `src/ufi/platform/windows.py`
- Test: `tests/test_platform.py`

**Interfaces:**
- Produces: `AppPaths(config_dir: Path, data_dir: Path, state_dir: Path)` (frozen); `get_paths(system: str, env: Mapping[str, str], home: Path) -> AppPaths`; `has_display(system: str, env: Mapping[str, str]) -> bool`.

- [ ] **Step 1:** Write failing tests:
  - `test_linux_defaults`: `get_paths("linux", {}, h)` gives `h/.config/ufi`, `h/.local/share/ufi`, `h/.local/state/ufi`.
  - `test_linux_xdg_overrides`: absolute `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME` are used with `/ufi` added; a relative value is ignored.
  - `test_windows`: `APPDATA/ufi`, `LOCALAPPDATA/ufi`, `LOCALAPPDATA/ufi/logs`; without the variables, the same under `h/AppData/Roaming` and `h/AppData/Local`.
  - `test_unknown_system`: `get_paths("darwin", ...)` raises `PlatformUnsupportedError`.
  - `test_display`: Linux is true with `DISPLAY` or `WAYLAND_DISPLAY` or `QT_QPA_PLATFORM`, false with none; `win32` is true.
- [ ] **Step 2:** See them fail; implement; see them pass. Commit `feat: platform folders`.

### Task 3: Settings

**Files:**
- Create: `src/ufi/app/__init__.py`, `src/ufi/app/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `Config(log_level: str = "INFO", log_max_bytes: int = 1_000_000, log_backups: int = 3, theme: str = "system")` (frozen); `load_config(path: Path) -> tuple[Config, list[str]]` (the list holds warnings).

- [ ] **Step 1:** Write failing tests:
  - `test_missing_file_gives_defaults` (and creates nothing).
  - `test_values_are_read` from keys named as the fields.
  - `test_unknown_key_warns` and is otherwise ignored.
  - `test_broken_toml`: `ConfigError` naming the file and the line; file bytes unchanged.
  - `test_wrong_values` (parametrized): `log_level = "LOUD"`, `log_max_bytes = 0`, `log_max_bytes = true`, `log_backups = -1`, `theme = "pink"` each raise `ConfigError` naming the key. Themes: `system`, `light`, `dark`.
  - `test_not_utf8` and `test_path_is_a_directory` raise `ConfigError`.
- [ ] **Step 2:** See them fail; implement with `tomllib`; see them pass. Commit `feat: settings`.

### Task 4: Logs

**Files:**
- Create: `src/ufi/app/logs.py`
- Test: `tests/test_logs.py`

**Interfaces:**
- Consumes: `Config`.
- Produces: `setup_logging(state_dir: Path, config: Config, home: Path) -> Path` (the log file, `state_dir/ufi.log`), configuring the `ufi` logger; calling it again replaces its handler.

- [ ] **Step 1:** Write failing tests:
  - `test_home_is_redacted` in a message, in an argument and in an exception traceback: `~/x` appears, the home path does not.
  - `test_sibling_not_redacted`: home `/home/al` leaves `/home/alice/x` alone.
  - `test_root_home_not_redacted`: home `/` leaves `/etc/x` unchanged.
  - `test_rotation`: with `log_max_bytes=200`, `log_backups=1`, many messages leave exactly `ufi.log` and `ufi.log.1`.
  - `test_called_twice_writes_once`.
  - `test_undecodable_name`: logging `os.fsdecode(b"bad\xff")` writes `bad\udcff` or `\xff` escapes and raises nothing.
- [ ] **Step 2:** See them fail; implement with `RotatingFileHandler(encoding="utf-8", errors="backslashreplace")` and a formatter that redacts the finished string; see them pass. Commit `feat: privacy-conscious logs`.

### Task 5: Database and migrations

**Files:**
- Create: `src/ufi/infrastructure/__init__.py`, `src/ufi/infrastructure/database/__init__.py`, `src/ufi/infrastructure/database/migrations/0001_scan_jobs.sql`
- Test: `tests/test_database.py`

**Interfaces:**
- Produces: `load_migrations() -> list[tuple[int, str]]`; `open_database(path: Path, migrations: list[tuple[int, str]] | None = None) -> sqlite3.Connection` with `isolation_level=None`, `foreign_keys=ON`, `busy_timeout=5000`.
- Schema 1: `schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT)`, `scan_roots(id, path TEXT NOT NULL UNIQUE)`, `scan_jobs(id, root_id REFERENCES scan_roots, status TEXT NOT NULL, created_at TEXT NOT NULL)`; `status` checked against the `ScanStatus` values.

- [ ] **Step 1:** Write failing tests:
  - `test_new_database_is_at_latest_version`; opening again applies nothing and makes no backup.
  - `test_upgrade_keeps_data_and_backs_up`: open with `[M1]`, insert a row, open with `[M1, M2]`: row present, version 2, `<name>.v1.bak` opens and is at version 1.
  - `test_failed_migration_rolls_back`: `M2` whose second statement is invalid raises `DatabaseError`; version stays 1 and the first statement's table does not exist.
  - `test_newer_database_refused`: `SchemaTooNewError`; file bytes unchanged.
  - `test_garbage_file_refused`: `DatabaseError`; bytes unchanged.
  - `test_foreign_keys_on`: inserting a job with a missing root raises `sqlite3.IntegrityError`.
  - `test_two_openers_at_once`: eight threads open a new path behind a `Barrier`; none raise; one row per version.
  - `test_bundled_migrations_are_numbered_from_one` without gaps.
- [ ] **Step 2:** See them fail.
- [ ] **Step 3:** Implement. For each migration: `BEGIN IMMEDIATE`, re-read the applied version, run the statements one at a time (split with `sqlite3.complete_statement`; `executescript` would commit early), record the version, `COMMIT`, `ROLLBACK` on error. Back up with `Connection.backup` before changing a database that already has a version. Read bundled files with `importlib.resources`.
- [ ] **Step 4:** See them pass. Commit `feat: database with migrations`.

### Task 6: Start, stop and the empty window

**Files:**
- Create: `src/ufi/app/bootstrap.py`, `src/ufi/app/cli.py`, `src/ufi/__main__.py`, `src/ufi/interfaces/__init__.py`, `src/ufi/interfaces/desktop/__init__.py`, `tests/conftest.py`
- Test: `tests/test_app.py`

**Interfaces:**
- Consumes: Tasks 1 to 5.
- Produces: `AppContext(paths: AppPaths, config: Config, db: sqlite3.Connection, log_path: Path, warnings: list[str])` with `close()`; `start(paths: AppPaths, home: Path) -> AppContext` (folders made with mode `0o700`; database `data_dir/ufi.db`; settings `config_dir/config.toml`); `cli.main(argv: list[str] | None = None) -> int` with `--check`, `--version`, `--smoke-window` (show the window, then quit); `desktop.run(context: AppContext, smoke: bool) -> int`.

- [ ] **Step 1:** Add an autouse fixture in `conftest.py` pointing `HOME`, `XDG_*`, `APPDATA` and `LOCALAPPDATA` into `tmp_path`.
- [ ] **Step 2:** Write failing tests:
  - `test_check_creates_everything_and_returns_0`; the database and log exist inside `tmp_path`.
  - `test_version` prints `0.1.0`.
  - `test_broken_settings`: returns 1; stderr starts `error[config_invalid]:` with no `Traceback`.
  - `test_unwritable_data_folder` (a file where the folder should be): returns 1 with `error[folder_unavailable]:`.
  - `test_no_display`: Linux with no display variables returns 1 with `error[no_display]:` (never a Qt abort).
  - `test_window_smoke`: subprocess with `QT_QPA_PLATFORM=offscreen`, `--smoke-window`, exit 0.
  - `test_sigterm_closes_cleanly` (POSIX only): start `ufi` offscreen, wait for the log line `window shown`, send `SIGTERM`; exit 0 and the log ends with `stopped`.
  - `test_core_imports_no_gui`: a subprocess importing `ufi.app.cli`, `ufi.app.bootstrap`, `ufi.domain.models`, `ufi.infrastructure.database` and `ufi.platform` loads no `PySide6` module.
- [ ] **Step 3:** See them fail; implement. `cli` imports `interfaces.desktop` only when opening a window, turns `ImportError` for PySide6 into `QtMissingError`, and catches `UfiError` only. The desktop quits on `SIGINT` and `SIGTERM`, with a 200 ms `QTimer` so Python can run the handler.
- [ ] **Step 4:** All pass. `uv run ufi --check` exits 0 on this laptop. Commit `feat: start, check and empty window`.

### Task 7: Builds, GitHub runs and records

**Files:**
- Create: `packaging/entry.py`, `packaging/Dockerfile`, `packaging/build.sh`, `packaging/check_distros.sh`, `packaging/inside_check.sh`, `.github/workflows/ci.yml`, `.dockerignore`
- Modify: `README.md`, `CONTRIBUTING.md`, `docs/PROJECT_PLAN.md`

**Interfaces:**
- Consumes: `cli.main`, `--check`, `--smoke-window`.
- Produces: `packaging/build.sh current|legacy` writing `dist/<name>/ufi`.

- [ ] **Step 1:** Adapt the four packaging files from `prototypes/packaging/`: `Dockerfile` takes `ARG BASE` (`almalinux:8` for legacy, `almalinux:9` for current), `build.sh` uses `--collect-data ufi` and keeps removing the bundled `libstdc++` and `libgcc_s`. The check runs `ufi --check` and `ufi --smoke-window` in each image.
- [ ] **Step 2:** Build both locally and check: legacy on Debian 10, 11, 12, Ubuntu 20.04, 22.04, 24.04 and Fedora; current on Debian 12, Ubuntu 22.04, 24.04 and Fedora. Every line says PASS.
- [ ] **Step 3:** Write `ci.yml`, run on push and pull request, with `actions/checkout@v7` and `astral-sh/setup-uv@v10.4.2`, read-only `contents` permission: `checks` (Ubuntu, both extras: format, lint, types, tests offscreen), `windows` (current: tests and `ufi --check`), `build` (both extras: build and distribution check).
- [ ] **Step 4:** Document setup and run commands in CONTRIBUTING.md; update the README status table and PROJECT_PLAN Phase 1 boxes with what the evidence covers.
- [ ] **Step 5:** Commit `build: old-base builds and GitHub checks`. After the owner's push permission, push and confirm all three jobs pass; fix and repeat if not.
