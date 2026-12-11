# Experiment 3: core without the GUI

**Run:** 2026-12-11, `uv run pytest tests/test_scan.py` in `prototypes/`.

**Result:** 5 tests pass. `ufiproto.scan` scans a folder and finds exact duplicates, and
importing it in a fresh process loads no PySide6 module.

Covered: unreadable folders are reported and the scan continues; symlinks and named pipes are
not followed or opened; a filename that is not valid UTF-8 can be shown and sent as JSON.

**Conclusion:** the core can be built and tested with no GUI installed in the import path.
This does not yet prove the layering holds as the code grows; Phase 1 should keep an import
check in its test suite.
