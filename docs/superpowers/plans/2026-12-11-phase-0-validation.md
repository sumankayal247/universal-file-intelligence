# Phase 0 Validation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Measure UFI's risky choices on Linux with small experiments and record the decisions.

**Architecture:** Throwaway code under `prototypes/`, one report per experiment under `docs/validation/`. A tiny GUI-free scan module is shared by the MCP, socket and window prototypes.

**Tech Stack:** Python 3.12 (managed by uv), PySide6==6.9.3, mcp==2.3.0, pyinstaller==6.22.3, pytest==9.2.0, Docker.

**Spec:** `docs/superpowers/specs/2026-12-11-phase-0-validation-design.md`

## Global Constraints

- Floor: 64-bit x86, glibc 2.28 or newer. No 32-bit build. X11 and Wayland, no systemd dependency.
- Linux only. Boxes in PROJECT_PLAN.md that need Windows stay unticked.
- No product features, installers, or operations that move, change or delete a user's files.
- Experiments run only on generated test data. Datasets are kept outside git.
- Dependencies go only into `prototypes/.venv`. Core behavior stays offline.
- Heavy builds run one at a time; check `free -h` and temperature before each.
- Commits are local, on branch `docs/pyside6-linux-first`; no push.

## Prerequisite (Tasks 3, 6)

This user cannot reach Docker (`permission denied` on its socket). The owner must grant access,
for example with `sudo usermod -aG docker $USER` and a new login. Membership of the `docker`
group is equivalent to root access, so this is the owner's step and decision. Tasks 1, 2, 4, 5
and 7 do not need it.

## Review Focus

1. A folder or file without read permission: listed in `errors`, scan finishes (Task 1).
2. Symlink loops, links leaving the root, named pipes: never followed or opened (Task 1).
3. A filename that is not valid UTF-8: reported escaped, no crash, valid JSON (Tasks 1, 3).
4. An agent asking for a path outside its allowed root, including via `..` or a symlink: refused (Task 3).
5. A distribution missing an X11 system library: the report names the library and package (Task 6).

---

### Task 1: Environment and GUI-free core (experiment 3)

**Files:**
- Create: `prototypes/pyproject.toml` (the pins above, `requires-python = "==3.12.*"`), `prototypes/uv.lock`
- Create: `prototypes/core/ufiproto/__init__.py`, `prototypes/core/ufiproto/scan.py`
- Create: `docs/validation/03-core-without-gui.md`
- Modify: `.gitignore` (create it: `.venv/`, `__pycache__/`, `build/`, `dist/`)
- Test: `prototypes/tests/test_scan.py`

**Interfaces:**
- Produces: `FileEntry(path: str, size: int)`, `ScanResult(files: list[FileEntry], errors: list[tuple[str, str]])`, `scan(root: Path) -> ScanResult`, `find_duplicates(files: list[FileEntry], errors: list[tuple[str, str]]) -> list[list[str]]`, `safe_name(path: str) -> str`.

- [ ] **Step 1:** Set up the project with `uv sync` (pytest `pythonpath = ["core", "."]`).
- [ ] **Step 2:** Write the failing tests, each building its files in `tmp_path`:
  - `test_duplicates_grouped`: `a`="same", `b`="same", `c`="diff" gives one group holding `a` and `b`.
  - `test_unreadable_dir_is_reported`: a `chmod 000` subfolder appears in `errors`; other files are still listed (skip if run as root).
  - `test_links_and_pipes_ignored`: with a self-loop symlink, a link to a file outside the root and an `os.mkfifo`, only the regular files are listed and the call returns.
  - `test_non_utf8_name`: for a file named `b"bad\xff"`, `json.dumps(safe_name(p)).encode("utf-8")` succeeds and the result contains `\\xff`.
  - `test_core_imports_no_gui`: in a subprocess, after `import ufiproto.scan`, no `sys.modules` key starts with `PySide6`.
- [ ] **Step 3:** `uv run pytest tests/test_scan.py -q` fails on the missing module.
- [ ] **Step 4:** Implement `scan.py`: `os.scandir` without following links, regular files only, size filter before SHA-256 read in 1 MiB chunks, `OSError` recorded and skipped.
- [ ] **Step 5:** The same command reports 5 passed. Write the report. Commit `feat(proto): GUI-free scan core`.

### Task 2: Datasets and baseline (experiment 7)

**Files:**
- Create: `prototypes/datasets/generate.py`, `docs/validation/07-baseline.md`
- Test: `prototypes/tests/test_generate.py`

**Interfaces:**
- Consumes: `scan`, `find_duplicates`.
- Produces: `generate(dest: Path, count: int, seed: int = 1) -> int` (returns bytes written); CLI `generate.py DEST COUNT`. About 10% of files are copies of earlier ones.

- [ ] **Step 1:** Write failing tests: `test_repeatable` (same seed, two folders: identical relative paths and hashes), `test_count_and_duplicates` (count 1000 gives 1000 files and at least 50 duplicate groups), `test_refuses_non_empty` (`pytest.raises(FileExistsError)`, existing file untouched).
- [ ] **Step 2:** Run them and see them fail; implement; see 3 passed.
- [ ] **Step 3:** Generate 1,000 and 100,000 files under `~/.cache/ufi-datasets/` and time `scan` plus `find_duplicates` three times each.
- [ ] **Step 4:** Report CPU, RAM, disk, OS, dataset sizes and timings, noting that later runs are warm-cache. Commit `feat(proto): test datasets and baseline`.

### Task 3: MCP over STDIO (experiment 4)

**Files:**
- Create: `prototypes/mcp_server/server.py`, `prototypes/mcp_server/client_check.py`, `docs/validation/04-mcp.md`
- Test: `prototypes/tests/test_mcp.py`

**Interfaces:**
- Consumes: Task 1 functions.
- Produces: `make_server(root: Path) -> mcp.server.MCPServer` with one tool `find_duplicate_files(path: str) -> dict` returning `{"groups": [[str]], "errors": [[str, str]]}`; run as `server.py --root DIR`.

- [ ] **Step 1:** Write failing tests using the in-process `mcp.Client(make_server(tmp_path))`: the tool list is exactly `["find_duplicate_files"]`; duplicates are returned; `path` values `/etc`, `<root>/..` and a symlink pointing outside give `is_error`; a non-UTF-8 name returns without error.
- [ ] **Step 2:** See them fail; implement (resolve the path and require it to be inside the resolved root; names through `safe_name`); see them pass.
- [ ] **Step 3:** `client_check.py` calls the server through `StdioServerParameters` on the 1,000 file dataset; it prints a non-zero group count.
- [ ] **Step 4:** Claude Code check: from a scratch folder, `claude mcp add ufi-proto -- <venv python> <server.py> --root <dataset>`, then `claude -p "List duplicate files with the ufi-proto tool" --allowedTools mcp__ufi-proto__find_duplicate_files`; then `claude mcp remove ufi-proto`. This sends the generated filenames to Claude, so use only the generated dataset.
- [ ] **Step 5:** (Needs Docker) run `client_check.py` in a container with `--network none`. Report all results, SDK version included. Commit `feat(proto): MCP stdio tool`.

### Task 4: Local API choice (experiment 5)

**Files:**
- Create: `prototypes/ipc/server.py`, `docs/validation/05-local-api.md`
- Test: `prototypes/tests/test_ipc.py`

**Interfaces:**
- Consumes: Task 1 functions.
- Produces: `serve(sock_path: Path, root: Path) -> socketserver.UnixStreamServer`; one JSON line in `{"op": "duplicates"}`, one JSON line out.

- [ ] **Step 1:** Write failing tests: round trip returns the groups; the socket's mode is `0o600`; an unknown `op` and a non-JSON line each return `{"error": ...}` and the server still answers the next request; a request line over 64 KiB is rejected.
- [ ] **Step 2:** See them fail; implement with the peer uid checked through `SO_PEERCRED`; see them pass.
- [ ] **Step 3:** Report comparing it with loopback HTTP: who can connect, authentication, browser-based attacks, Windows equivalent, extra dependencies, and a recommendation. Commit `feat(proto): unix socket api`.

### Task 5: Widgets against QML (experiment 2, part 1)

**Files:**
- Create: `prototypes/gui/treemap.py`, `prototypes/gui/widgets_app.py`, `prototypes/gui/qml_app.py`, `prototypes/gui/main.qml`
- Test: `prototypes/tests/test_treemap.py`

**Interfaces:**
- Produces: `layout(sizes: list[float], x: float, y: float, w: float, h: float) -> list[tuple[float, float, float, float]]` (squarified, input order kept). Both apps accept `--blocks N`, `--measure` (print `{"first_paint_ms": ..., "rss_mb": ...}` and exit) and `--screenshot FILE`.

- [ ] **Step 1:** Write failing tests: rectangle areas are proportional to sizes within 0.1%; all lie inside the bounds; no two overlap; `[]` gives `[]`; a zero size gives a zero-area rectangle.
- [ ] **Step 2:** See them fail; implement; see them pass.
- [ ] **Step 3:** Build the same window in each: left sidebar, folder tree with size bars, treemap, scan progress bar, per `docs/UX_AND_DESIGN.md` section 11. Block data is synthetic.
- [ ] **Step 4:** Run each with `--blocks 10000` and `--blocks 100000`, five times, and record medians. Take a screenshot of each and show both to the owner.
- [ ] **Step 5:** Commit `feat(proto): widgets and qml windows`. The report is written in Task 6.

### Task 6: Packaging and distributions (experiments 1 and 2) — needs Docker

**Files:**
- Create: `prototypes/packaging/Dockerfile.build` (base `almalinux:8`, glibc 2.28; Python from uv), `prototypes/packaging/build.sh`, `prototypes/packaging/check_distros.sh`
- Create: `docs/validation/01-distributions.md`, `docs/validation/02-packaging-and-ui.md`

**Interfaces:**
- Consumes: both apps and their `--measure` flag.
- Produces: `build.sh` writes `dist/widgets/` and `dist/qml/` (PyInstaller onedir, so Qt libraries stay replaceable as the LGPL requires).

- [ ] **Step 1:** Run `build.sh`; both folders start on this laptop with `--measure`.
- [ ] **Step 2:** Record installed size (`du -sb`), `.tar.xz` size, startup time and idle RSS, against 150 MB installed, 200 MB upper and 100 MB download.
- [ ] **Step 3:** `check_distros.sh` runs each build under Xvfb in `debian:10`, `debian:11`, `debian:12`, `ubuntu:20.04`, `ubuntu:22.04`, `ubuntu:24.04` and `fedora:latest`, printing PASS or the missing library. Debian 10 packages come from `archive.debian.org`.
- [ ] **Step 4:** Write both reports: results per image, required system packages, antiX and Mint marked "not verified" until run in a VM or on hardware, the Widgets or QML recommendation, and what moving to a newer PySide6 would drop.
- [ ] **Step 5:** Commit `feat(proto): packaging and distribution checks`.

### Task 7: Dependency audit and decisions (experiments 6 and 8)

**Files:**
- Create: `docs/validation/06-dependencies.md`
- Modify: `docs/DECISIONS.md`, `docs/PROJECT_PLAN.md`, `docs/PERFORMANCE_AND_PACKAGING.md`

- [ ] **Step 1:** List every package in `uv.lock`: purpose, licence, latest release date, installed size, whether it ships in the app.
- [ ] **Step 2:** Look up published security advisories for PySide6 and Qt 6.9.x and for each shipped package; link each source.
- [ ] **Step 3:** Add decisions to DECISIONS.md (Linux floor, Python version, UI toolkit, local API, MCP transport) with the report that supports each; update the matching open decisions.
- [ ] **Step 4:** In PROJECT_PLAN.md add the Linux result under each Phase 0 box, ticking only boxes that need no Windows work. Put measured sizes in PERFORMANCE_AND_PACKAGING.md.
- [ ] **Step 5:** `uv run pytest -q` passes in full. Commit `docs: record Phase 0 results`.
