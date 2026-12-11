# Phase 3 design: storage intelligence

**Status:** Decided by the builder under the owner's standing go-ahead of 2026-12-11; open to review
**Date:** 2026-12-11

## Intent
Answer "what is taking my space?" from the scan index, in the shape the owner described: main
folders first, then what is inside the one you pick (UX_AND_DESIGN.md section 11).

## Approaches
| Way | What it means | Trade-off |
|---|---|---|
| **Totals saved per folder after each scan (chosen)** | A pass over the index fills a folder-totals table | Instant drill-down; a short step after scanning |
| Add up on demand | A recursive query per click | Nothing to keep up to date; slow on large trees |

## Behaviour
- `ufi usage` lists scanned roots with their size, plus the disk's total, used and free space.
- `ufi usage PATH` shows what is directly inside PATH, largest first: size, share, file count.
  Many small items are folded into one "smaller items" line.
- `ufi usage PATH --largest` lists the largest files; `--types` totals by category and extension;
  `--old DAYS` lists files not changed for that long; `--growth` compares saved scans.
- Every answer says when the data was scanned, and says if that scan was incomplete.

## Rules
- Sizes are the files' apparent sizes. A file with several hard links counts once.
- Categories come from the extension only and are labelled so; Phase 5 identifies by content.
- "Old" means the modification time, never the access time; unreliable times are left out and
  counted. The output never calls a file safe to delete.
- Nested or overlapping roots are never added together.
- Queries read the index only and never open files.
- A snapshot (root size, file count, size per category) is saved after each completed scan.

## Non-goals
The window, duplicate detection, content identification, any file operation.

## Done when
Totals reconcile with the index in tests (including hard links and removals), large indexes stay
responsive in a measured test, command output is tested, and CI passes.

## Left to the builder
Table columns, category list and output layout.
