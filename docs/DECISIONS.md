# Decision Log

This file records decisions and constraints established during product planning. Decisions may be revised, but changes must include a reason and impact assessment.

## D-001 — Product identity
**Status:** Accepted  
**Decision:** Project name is Universal File Intelligence (UFI). Repository: sumankayal247/universal-file-intelligence.

## D-002 — Target operating systems
**Status:** Accepted  
**Decision:** Windows and Linux are first-class targets.  
**Implication:** Platform-specific filesystem, path, permissions, trash, volume, packaging, and monitoring behavior must be isolated behind adapters and tested on both systems.

## D-003 — Offline-first product
**Status:** Accepted  
**Decision:** Core functionality must work offline, without API keys, cloud accounts, or an installed language model.  
**Implication:** Local rules, signatures, hashing, metadata, SQLite, and local search form the baseline. No mandatory remote AI dependency.

## D-004 — External AI-agent compatibility
**Status:** Accepted  
**Decision:** UFI should be controllable by a user's own local AI agent. MCP is the primary planned integration. CLI and a local programmatic interface are additional surfaces.  
**Implication:** Agent integration is a core architectural requirement, not a late add-on.

## D-005 — Shared capability engine
**Status:** Accepted  
**Decision:** GUI, MCP, CLI, and API must use the same core application services and capability registry.  
**Implication:** Do not duplicate business logic in interface adapters.

## D-006 — Agent permissions
**Status:** Accepted  
**Decision:** Agents must not receive unrestricted operating-system access. Read-only is the default. Mutating operations use scoped permissions, action plans, and approval requirements.  
**Implication:** No arbitrary shell or Python execution through UFI agent tools.

## D-007 — Product scope
**Status:** Accepted  
**Decision:** Build a full-featured professional file intelligence suite, not merely a lightweight disk cleaner or conventional file explorer.  
**Implication:** Storage analysis, duplicates, classification, search, organization, integrity, archives, agent integration, and safety are planned product areas.

## D-008 — Human-friendly UI
**Status:** Accepted  
**Decision:** The application must have a polished, approachable UI suitable for non-technical users while retaining advanced controls. Light/dark themes, accessible design, and review-first workflows are desired.

## D-009 — Technology direction
**Status:** Proposed, pending prototype validation  
**Decision:** Python + PySide6 desktop (see D-016); modular Python core; SQLite and FTS5; MCP Python SDK; optional FastAPI/local IPC; platform adapters.  
**Implication:** Do not treat every proposed library as final until dependency, packaging, and cross-platform tests are complete.

## D-010 — Application footprint
**Status:** Accepted as target, not guarantee  
**Decision:** Aim for a core installed footprint around 150 MB, with 200 MB as the preferred upper target. Aim for installer/package downloads around 100 MB where practical.  
**Implication:** Measure real builds, trim unused dependencies, keep models out of the base install, and make heavyweight features optional. Never sacrifice safety or correctness to hit the number.

## D-011 — AI model distribution
**Status:** Accepted  
**Decision:** Bundle no AI models in the default installer.  
**Implication:** Core features must not rely on a model. Optional local models may be user-installed separately.

## D-012 — Video and heavyweight processing
**Status:** Proposed  
**Decision:** Treat FFmpeg and video similarity as optional capabilities unless prototypes show an acceptable footprint and licensing/distribution path.

## D-013 — Safe file operations
**Status:** Accepted  
**Decision:** No silent destructive cleanup. Use previews, explicit approval, audit history, quarantine, and undo where technically possible.  
**Implication:** Never promise every operation is reversible; make limitations visible.

## D-014 — Work-in-progress transparency
**Status:** Accepted  
**Decision:** Repository and documentation must clearly state that the project is in planning/WIP until implementation and release gates are complete. Planned features must not be described as implemented.

## D-015 — Project license
**Status:** Accepted
**Decision:** Use Apache License 2.0 (SPDX: Apache-2.0) for the project. The license permits reuse, modification, redistribution, and commercial use subject to its conditions, and includes an express contributor patent grant. Third-party dependencies retain their own licenses and notices. See LICENSE.

## D-016 — Qt binding
**Status:** Accepted (2026-12-11)
**Decision:** Use PySide6, the official Qt for Python binding, instead of the originally proposed PyQt6.
**Reason:** PyQt6 is licensed GPL-3.0 or commercially, so releases bundling it would have to follow GPL terms unless a commercial licence were bought, which does not fit the Apache 2.0 choice (D-015). PySide6 is also available under LGPL-3.0.
**Implication:** Releases must meet the LGPL obligations: include the licence and notices, and let users replace the Qt and PySide6 libraries. Check this when choosing a packaging format.

## D-017 — Linux first
**Status:** Accepted (2026-12-11)
**Decision:** Build and fully test Linux first. Windows remains a target (D-002) and is marked as in progress until it is built and tested.
**Reason:** A Linux machine is available for development and testing; a Windows machine is not.
**Implication:** Keep platform-specific code behind adapters from the start. Do not claim Windows support. Windows items in acceptance criteria stay open.

## D-018 — Linux compatibility floor
**Status:** Target accepted by the owner (older and varied distributions); floor tested in containers, not yet on Mint or antiX
**Decision:** 64-bit x86 with glibc 2.28 or newer; release builds made on an old base; no 32-bit window.
**Evidence:** validation/01-distributions.md. Old-base builds start on Debian 10 to 12, Ubuntu 20.04 to 24.04 and Fedora.

## D-019 — Python version
**Status:** Proposed
**Decision:** Python 3.12, bundled with the application, managed with uv and a lock file.

## D-020 — Desktop toolkit
**Status:** Accepted by the owner (2026-12-11)
**Decision:** Qt Widgets rather than QML.
**Evidence:** validation/02-packaging-and-ui.md: less than half the memory and a faster start.

## D-021 — Local API transport
**Status:** Proposed
**Decision:** Unix socket on Linux behind a transport interface; no network listener by default.
**Evidence:** validation/05-local-api.md.

## D-022 — MCP transport and SDK
**Status:** Proposed
**Decision:** STDIO first, with `mcp` pinned to 2.3.0.
**Evidence:** validation/04-mcp.md.

## D-023 — Qt version against compatibility
**Status:** Accepted by the owner (2026-12-11): option (c)
**Problem:** PySide6 6.9.3 is published for glibc 2.28 but has published Qt flaws with no further free fixes; patched 6.11.3 needs glibc 2.34.
**Options:** (a) one build on 6.9.3; (b) one build on 6.11.3 or newer, dropping Debian 10 and 11, Ubuntu 20.04, Mint 20 and antiX 19 and 21; (c) a current build for glibc 2.34 and newer, plus a legacy build on 6.9.3 whose unfixed flaws are stated.
**Decision:** (c). Two builds from the same code: a current one on a patched PySide6 (6.11.3 or newer) for glibc 2.34 and newer, and a legacy one on 6.9.3 for glibc 2.28 to 2.33, with its unfixed flaws stated. The current build has not been tried yet.
**Evidence:** validation/06-dependencies.md.

## D-024 — Scanner behaviour
**Status:** Decided by the builder under the owner's standing go-ahead (2026-12-11); open to review
**Decision:** One folder per database transaction with a saved queue; single threaded. Links and junctions are never followed; a link given as the scan root is resolved. A scan stays on the root's filesystem unless asked. A folder is read once per scan by device and inode. Paths are stored as bytes. Starting a new scan of a root cancels its paused one. A scan that cannot read its root is marked failed and keeps the earlier index. Nested roots are indexed separately, so totals across roots must not simply be added.
**Evidence:** specs/2026-12-11-phase-2-scanner-design.md and tests/test_scanner.py.

## D-025 — Storage figures
**Status:** Decided by the builder under the owner's standing go-ahead (2026-12-11); open to review
**Decision:** Apparent sizes in decimal units; a hard-linked file counts once, on its first path; categories from extensions until Phase 5; folder totals rebuilt after each scan with a saved snapshot; "old" uses modification time only.
**Evidence:** specs/2026-12-11-phase-3-storage-design.md, tests/test_storage.py.

## D-026 — Duplicates and similar pictures
**Status:** Decided by the builder under the owner's standing go-ahead (2026-12-11); open to review
**Decision:** Exact copies: same size, then first and last 64 KiB, then SHA-256; hashes reused while size, times and identity match. Similar pictures: difference hash, "very likely" within 4 bits and "possibly" within 10; Pillow is an optional `images` extra, not in the default build (release packaging decides in Phase 11). Video similarity is not built (D-012).
**Evidence:** specs/2026-12-11-phase-4-duplicates-design.md, tests/test_duplicates.py, tests/test_similar.py.

## D-027 — Identification and extraction
**Status:** Decided by the builder under the owner's standing go-ahead (2026-12-11); open to review
**Decision:** Our own signature table and standard-library readers, no libmagic. Fixed limits on bytes read, unpacked, kept and entries listed; XML with a document type is refused; nothing is unpacked to disk. PDF text needs the optional `pdf` extra (pypdf) and runs in a separate process with time and memory limits; it is not available in packaged builds yet. **Known gap:** on Windows the PDF reader has a time limit but no memory limit. Extracted text is stored in the local database.
**Evidence:** specs/2026-12-11-phase-5-identification-design.md, tests/test_extractors.py, tests/test_extraction.py.

## D-028 — Changing files
**Status:** Decided by the builder while finishing the Linux release (2026-12-24); open to review
**Decision:** Only single regular files are changed, by a no-overwrite rename on the same drive: into the freedesktop.org Bin, or within the scanned folder. No permanent deletion. Plan, review, apply, with identity rechecked and, for duplicates, the kept copy re-hashed. Hidden folders, system locations, hard-linked files and folders are refused. This replaces a separate quarantine: the desktop Bin is already understood and restorable.
**Evidence:** application/actions.py, tests/test_actions.py.

## D-029 — Assistant access
**Status:** Decided by the builder (2026-12-24); open to review. Supersedes D-022's SDK choice.
**Decision:** A small STDIO MCP server (tools only) written on the standard library, avoiding the SDK's web stack. Access is off by default, then "look only" or "look and suggest"; no tool applies a change. One level for all assistants; per-agent profiles, HTTP and a local socket API are not built.
**Evidence:** checked with the official `mcp` 2.3.0 client on 2026-12-24; tests/test_agents.py.

## D-030 — Look and release packaging
**Status:** Decided by the builder (2026-12-24); open to review
**Decision:** The glass look is painted by the app (gradient, soft colour, translucent panels), so it needs no compositor support. Release builds include Pillow and pypdf, drop the GTK theme plugin, and ship as `.deb` and `.tar.xz`. Flatpak, AppImage and RPM are not built.
**Evidence:** tests/test_desktop.py, packaging/. A local current build was 151 MB installed, 44 MB download.

## Open decisions

- Minimum supported Windows versions. Mint and antiX verification (D-018).
- MCP SDK version, transports, and client compatibility matrix.
- Persistent local service versus on-demand process lifecycle.
- Exact database schema and file identity model.
- Filesystem event strategy on Windows and Linux.
- Supported document, archive, image, audio, and video formats.
- Quarantine location and operating-system trash integration.
- Final installer formats and code-signing strategy.
- Whether external contributions need a separate contributor agreement.
