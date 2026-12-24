# UFI Project Plan

**Status:** Linux release candidate (0.9.0); release gates still open  
**Last updated:** 2026-12-24  
**Progress rule:** A phase is not complete merely because code exists. Its acceptance criteria and required tests must pass.

**Platform order:** Linux is built and tested first (D-017). Windows items stay open until they are done on Windows; a phase that needs both platforms is not complete before then.

## 1. Product goal

Build a professional, offline-first file intelligence suite for Windows and Linux. UFI must make storage understandable and manageable for everyday users while exposing the same core capabilities to local AI agents and developers.

## 2. Non-negotiable constraints

1. Core functionality works without internet, API keys, accounts, or a language model.
2. Windows and Linux are first-class targets, with platform-specific behavior isolated behind adapters.
3. GUI, MCP, CLI, and local API use the same core capability implementations.
4. Destructive operations are planned, reviewable, authorized, logged, and recoverable where possible.
5. The base application remains lean. AI models and heavyweight tools are optional.
6. Large scans are incremental, resumable, cancellable, and resource-aware.
7. No feature is labelled complete while it has placeholders, untested edge cases, or missing documentation.

## 3. Phase roadmap

Unticked items are not done. Windows items are all open.

### Phase 0 — Product and technical validation

**Status:** Linux experiments done; items needing Windows or Mint and antiX hardware stay open. Results are in `docs/validation/`.

- [ ] Confirm supported Windows versions and Linux distributions. *Linux floor 2.28 passes in Debian, Ubuntu and Fedora containers; Mint and antiX not verified; Windows open.*
- [ ] Prototype PySide6 packaging on Windows and Linux. *Linux done on an AlmaLinux 8 base.*
- [ ] Measure the bundled size of a minimal PySide6 application. *Linux: 171 MB installed, 45 MB download.*
- [x] Prototype the core engine without GUI imports.
- [ ] Validate MCP SDK transport choices and client compatibility. *STDIO works with the SDK client and Claude Code; also offline. HTTP not tested.*
- [x] Compare local IPC/API options and document security implications.
- [x] Audit candidate dependencies, licenses, and maintenance health. *Raised D-023.*
- [x] Define baseline hardware and performance test datasets.
- [x] Record high-impact decisions in DECISIONS.md.

**Acceptance:** High-risk architecture choices have evidence from prototypes; packaging and compatibility assumptions are measured.

### Phase 1 — Repository and application foundation

**Status:** Complete on Linux (2026-12-11). Windows is checked only on GitHub's Windows runner (tests and `ufi --check`), not on a real Windows PC.

- [x] Create application bootstrap and configuration system.
- [x] Create structured logging with privacy-conscious defaults.
- [x] Create platform detection and capability adapters.
- [x] Establish SQLite connection management, schema versioning, and migrations.
- [x] Define typed domain models and error taxonomy.
- [x] Set up formatting, linting, static checks, and test automation.
- [x] Add CI for supported Windows and Linux environments.
- [x] Add minimal startup and clean shutdown.

**Acceptance:** Clean checkout installs reproducibly; application starts and exits on both platforms; migrations and CI tests pass.

### Phase 2 — Filesystem abstraction and scanner

**Status:** Done on Linux (2026-12-11) except more than one worker. Mount boundaries are tested with simulated devices, not real mounts. Windows is checked only on GitHub's Windows runner.

- [x] Define a filesystem provider interface.
- [x] Implement Windows and Linux filesystem adapters.
- [x] Handle permissions, symlinks, junctions, mount points, hidden files, and inaccessible paths.
- [x] Define scan scopes, exclusions, and protected system locations.
- [x] Implement incremental scanning and change detection.
- [x] Persist scan jobs, checkpoints, and status.
- [x] Support pause, resume, cancel, and crash recovery.
- [ ] Add configurable worker and I/O limits. *I/O limit done (`scan_pause_ms`); one worker only, until measurements ask for more (D-024).*
- [x] Prevent recursive traversal loops and duplicate traversal.
- [x] Record scan provenance and timestamp reliability.

**Acceptance:** Tests cover permission failures, symlinks, mount boundaries, large trees, cancellation, interrupted scans, and recovery on both platforms.

### Phase 3 — Storage intelligence

**Status:** Done on Linux (2026-12-11), command line only: `ufi usage`. Treemap drawing belongs to Phase 10; the data it needs is ready. Windows is checked only on GitHub's Windows runner.

- [x] Aggregate bytes and file counts by drive, directory, category, and file type.
- [x] Identify largest files and folders.
- [x] Build treemap-ready data structures.
- [x] Detect old downloads and stale candidates without assuming access time is reliable.
- [x] Track storage snapshots and growth trends.
- [x] Add filters, sorting, and drill-down queries.
- [x] Ensure analysis does not copy file contents unnecessarily.

**Acceptance:** Aggregates reconcile with scanner data; large-directory analysis remains responsive; UI and CLI results agree.

### Phase 4 — Duplicate and similarity intelligence

**Status:** Done on Linux (2026-12-11), command line only: `ufi duplicates`. Video similarity was evaluated and left out (D-026). Windows is checked only on GitHub's Windows runner.

- [x] Apply cheap candidate filters before hashing, such as file size.
- [x] Implement chunked exact hashing with algorithm/version metadata.
- [x] Detect duplicates across approved scan roots.
- [x] Build stable duplicate groups and comparison details.
- [x] Implement perceptual image similarity as a confidence-based feature.
- [x] Evaluate video similarity as an optional, resource-intensive extension.
- [x] Handle changing files and hash invalidation safely.
- [x] Provide recommendations without automatically deleting candidates.

**Acceptance:** Exact duplicate results are reproducible and tested; similarity results show confidence and limitations; no action occurs without approval.

### Phase 5 — File identification, metadata, and content extraction

**Status:** Done on Linux (2026-12-11) except video and most audio metadata. Command line only: `ufi inspect` and `ufi extract`. PDF text needs the optional `pdf` extra, and on Windows its reader has no memory limit. Windows is checked only on GitHub's Windows runner.

- [x] Identify formats using signatures and validated parsers, not extensions alone.
- [x] Build an adapter model for metadata extractors.
- [ ] Extract image, audio, video, archive, and document metadata where supported. *Image size (PNG, JPEG, GIF, BMP), WAV length, ZIP and TAR contents and Office title and author are done; video details and other audio formats are not.*
- [x] Add text extraction for explicitly supported document formats.
- [x] Apply file-size, time, and memory limits to parsers.
- [x] Treat malformed and hostile files as untrusted input.
- [x] Store extractor versions and extraction status.
- [x] Make optional format handlers installable separately.

**Acceptance:** Fixture corpus covers valid, malformed, truncated, and adversarial files; extraction is bounded and does not execute file content.

### Phase 6 — Search and query intelligence

**Status:** Done on Linux except saved searches and semantic search.
- [x] Implement indexed metadata search.
- [x] Add SQLite FTS5 for extracted text.
- [x] Define a safe structured query model.
- [x] Parse common natural-language filters locally: size, type, dates, folders, duplicate status.
- [x] Explain parsed filters before executing ambiguous queries.
- [ ] Support saved searches and reusable filters.
- [ ] Design optional semantic search as a separate opt-in extension.

**Acceptance:** Query parsing has deterministic tests, unsupported requests fail clearly, and core search works offline without an LLM.

### Phase 7 — Organization and file operations

**Status:** Done on Linux for moving to the Bin and organizing (D-028). Crash recovery is tested by simulating an interrupted record, not by killing the process. No bulk rename.
- [x] Define a typed action-plan model.
- [x] Add dry-run previews for moves, renames, and supported cleanup actions.
- [x] Detect destination collisions and path-length constraints.
- [x] Verify source identity and state immediately before execution.
- [x] Implement staged operations and transaction journals.
- [ ] Implement quarantine with original-path manifests.
- [x] Implement supported undo and recovery.
- [x] Add bulk-operation limits and cancellation.
- [x] Require explicit approval according to action risk.

**Acceptance:** Fault-injection tests cover crashes and partial failures; no silent overwrite or permanent deletion; supported undo restores expected state.

### Phase 8 — MCP, CLI, and local API

**Status:** MCP and CLI done (D-029). No HTTP transport, local socket API or per-agent profiles.
- [x] Create a capability registry with typed input/output schemas.
- [x] Expose read-only MCP tools first.
- [ ] Add resource and prompt support only where useful and secure.
- [x] Add agent discovery and setup documentation.
- [ ] Add per-agent identity and permission profiles.
- [ ] Add local HTTP transport only with loopback binding and authentication.
- [x] Add CLI commands over the same capability layer.
- [ ] Add local API/IPC with explicit versioning.
- [x] Add approval handoff for mutating actions.
- [ ] Add contract tests proving interface parity with the core engine.

**Acceptance:** Independent MCP clients discover and use read-only tools offline; mutation tools obey GUI-equivalent permission and approval rules.

### Phase 9 — Safety, privacy, and security hardening

**Status:** Partly done: path, link and permission checks and tests are in; no formal external review.
- [ ] Complete threat model and security review.
- [x] Enforce path scope and canonicalization checks.
- [x] Prevent symlink/junction escape from approved roots.
- [ ] Add local API authentication and origin/host protections.
- [x] Add audit records for agent and human actions.
- [ ] Add redaction rules for logs and diagnostics.
- [ ] Validate archive extraction paths against traversal attacks.
- [x] Add database backup and recovery procedures.
- [ ] Test malicious filenames, parser inputs, and race conditions.
- [x] Document irreversible operations and limits of undo.

**Acceptance:** Security suite passes; high-risk findings are resolved or documented; agent actions are attributable and auditable.

### Phase 10 — Desktop UX

**Status:** Screens built and tested without a display and in a virtual X server. Accessibility and usability testing with people are open.
- [x] Implement navigation and responsive layouts.
- [x] Implement overview dashboard.
- [x] Implement storage explorer and treemap.
- [x] Implement duplicate review.
- [x] Implement file intelligence and search screens.
- [x] Implement action center and operation history.
- [ ] Implement Agent Center and permission management.
- [ ] Add light/dark themes, keyboard navigation, accessible contrast, and scalable typography.
- [x] Add empty, loading, error, permission-denied, and long-running states.
- [ ] Conduct usability testing with non-technical users.

**Acceptance:** Core flows are usable without documentation; keyboard and accessibility checks pass; UI does not freeze during scans or large queries.

### Phase 11 — Performance and packaging

**Status:** deb and tar.xz built and tested on a clean Ubuntu 24.04. Old-base builds run in CI. Windows open.
- [ ] Establish measured baseline for startup, idle RAM, scan throughput, and indexing.
- [x] Optimize packaging and remove unused Qt modules and dependencies.
- [x] Keep AI models out of the default installer.
- [x] Make FFmpeg and other heavyweight integrations optional where feasible.
- [ ] Build Windows installer and Linux packages.
- [x] Test install, upgrade, uninstall, and data preservation.
- [x] Test offline installation and first launch.
- [ ] Verify application size budgets using actual release artifacts.
- [x] Produce dependency and third-party license notices.

**Acceptance:** Release artifacts pass clean-machine installation tests; measured footprint and resource use are published; optional components do not silently download.

### Phase 12 — Release readiness

**Status:** Not complete: needs real-desktop, accessibility and usability testing and maintainer review.
- [ ] Complete end-to-end tests on Windows and Linux.
- [ ] Complete regression, accessibility, security, and performance suites.
- [ ] Verify documentation and CLI/MCP examples against the shipped build.
- [x] Prepare release notes, known limitations, and recovery guidance.
- [ ] Tag a release only after maintainer review.

**Acceptance:** No known release-blocking defects, no incomplete core flows, reproducible builds, and all release gates signed off.

## 4. Definition of done

A feature is complete only when all applicable conditions are true:

- [ ] Requirements and edge cases are documented.
- [ ] Implementation is complete; no placeholder or mock behavior remains.
- [ ] Unit and integration tests pass.
- [ ] Windows and Linux behavior is verified or limitations are documented.
- [ ] Failure, permission, cancellation, and recovery paths are tested.
- [ ] Performance and resource impact are measured.
- [ ] GUI, CLI, MCP, and API surfaces are updated where applicable.
- [ ] Security and privacy implications are reviewed.
- [ ] User and developer documentation is updated.
- [ ] Review confirms the feature is production-ready.

## 5. Change control

Keep this plan current. Do not mark partial work complete. For major architecture changes, document the proposal and open a reviewable pull request before merging. Prefer small, focused changes. Never weaken safety or offline requirements merely to meet a schedule or size target.
