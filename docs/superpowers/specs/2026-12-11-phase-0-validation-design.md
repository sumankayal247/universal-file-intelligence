# Phase 0 design: product and technical validation

**Status:** Approved by the owner on 2026-12-11, with wider Linux compatibility added
**Date:** 2026-12-11

## Intent
UFI is for its owner and their local AI agent. Phase 0 tests the risky choices with small
experiments before any real application code is written, so that Phase 1 starts on measured
facts.

## Approaches
| Way | First result | Trade-off |
|---|---|---|
| A. Thin working slice first | A duplicate finder in a window, terminal and agent | Groundwork extended later |
| **B. Follow the project plan (chosen)** | Experiments, then foundations, then features | Most thorough; the app window arrives in Phase 10 |
| C. Agent first | Duplicate finder for the agent and terminal only | No window until later |

The owner chose B.

## Linux compatibility target
UFI should run on older and varied distributions, not only current Ubuntu.

- **Floor:** 64-bit x86 with glibc 2.28 or newer. By their base releases this includes Linux Mint 20
  and newer, antiX 19 and newer, Debian 10+, Ubuntu 20.04+ and Fedora 29+. These are targets
  until tested.
- **Qt version:** PySide6 6.9.x, the newest series published for glibc 2.28 (6.10 and later need
  2.34, checked on PyPI on 2026-12-11). Trade-off: it misses newer Qt fixes, so experiment 6
  checks its known security issues and experiment 2 notes what moving to a newer series would drop.
- **Build:** release builds are made on an old base system, because a build made on Ubuntu 24.04
  will not start on older ones. Python is bundled, so the distribution's Python does not matter.
- **Desktops:** X11 and Wayland, with no dependency on systemd or a particular desktop.
- **32-bit:** no window, since PySide6 publishes no 32-bit builds. A terminal and agent version is
  not promised; it can be looked at later.

## Scope
Linux only (D-017). Items that need Windows stay open in PROJECT_PLAN.md.

Non-goals: product features, a finished UI, installers, or any operation that moves, changes
or deletes a user's files. Experiments run only on generated test data.

## Experiments
Throwaway code goes in `prototypes/`. Results go in `docs/validation/`, one short report per
experiment: what was run, the numbers, the conclusion.

| # | Question | How it is answered |
|---|---|---|
| 1 | Does one build run across distributions? | Build on a Debian 11 or older base with bundled Python 3.12. Start it on this laptop and in clean containers: Debian 10, 11 and 12, Ubuntu 20.04, 22.04 and 24.04, and Fedora, including on a virtual X11 display. List any system libraries it still needs. |
| 2 | How big is a PySide6 app, and Widgets or QML? | Build the same small window both ways with PyInstaller. Measure installed size, compressed size, startup time and idle memory. Draw a treemap of 10,000 and 100,000 blocks in each. |
| 3 | Does the core work without the GUI? | A small scan-and-hash module, with a test that fails if it imports PySide6. |
| 4 | Does the MCP SDK work for a local agent? | One read-only tool over STDIO, called by the SDK's own client and by Claude Code. Check the server and SDK client in a container with networking off. |
| 5 | Unix socket or loopback HTTP for the local API? | Small Unix socket prototype and a written security comparison. |
| 6 | Are the dependencies acceptable? | Table of licence, last release, size and purpose, including transitive ones. |
| 7 | What do we measure performance against? | Record this laptop (Ryzen 3 7320U, 7 GB RAM, NVMe) and write a repeatable generator for 1,000 and 100,000 file datasets, kept outside git. |
| 8 | What did we decide? | Update DECISIONS.md. |

Widgets or QML is judged on the numbers from experiment 2 and on how well each can produce the
look in UX_AND_DESIGN.md. The size targets in PERFORMANCE_AND_PACKAGING.md are compared with
real figures; a miss is reported, not hidden.

## Constraints
- Install dependencies only into a project virtual environment.
- Run heavy builds one at a time and watch memory and temperature on this laptop.
- Core behavior stays offline.

Containers share this laptop's kernel and have no real desktop. Mint and antiX are listed as
verified only after the build has run on them in a virtual machine or on real hardware.

## Done when
Every experiment has a report, DECISIONS.md is updated, and Linux results are recorded in
PROJECT_PLAN.md. Boxes that also require Windows stay unticked. Phase 1 starts on the Linux
evidence.

## Left to the builder
Exact module layout inside `prototypes/`, measurement scripts and report formatting.
