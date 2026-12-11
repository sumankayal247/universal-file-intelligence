# Phase 4 design: duplicate and similarity intelligence

**Status:** Decided by the builder under the owner's standing go-ahead of 2026-12-11; open to review
**Date:** 2026-12-11

## Intent
Show which files are exact copies, and which images look alike, so the owner can decide what to
keep. UFI never chooses for them and never changes a file.

## Approaches to finding exact copies
| Way | What it means | Trade-off |
|---|---|---|
| Hash every file during the scan | Always ready | Reads the whole disk every time; slow scans |
| **Narrow, then hash on request (chosen)** | Same size, then same first and last block, then full hash | Reads only likely copies |
| Compare byte by byte | No hashes | Cannot reuse work between runs |

## Behaviour
- `ufi duplicates [PATH]` finds copies among everything scanned, or below PATH, across roots.
- Hashes are SHA-256, stored with the algorithm name and the size, time and file identity they
  were taken from. Any difference means the hash is stale and is taken again.
- A file that changes while being read is dropped from that run and reported.
- Hard links and the same file reached through two scanned roots are one file, not a copy.
- Empty files are left out. Links are never followed when opening.
- Groups are ordered by the space the extra copies use. Each group has a stable id (from its
  content hash). The output says which copy is oldest, and recommends nothing be removed
  without looking.
- Reading can be interrupted with Ctrl+C; finished hashes are kept.
- `ufi duplicates --similar-images [PATH]` groups pictures that look alike, with a stated
  confidence ("very likely", "possibly") from a perceptual hash. It is never called a duplicate.
  It needs the optional `images` extra (Pillow); without it the command says how to install it.
- Pictures are untrusted input: only common raster formats are opened, with limits on size.

## Video similarity
Not built. It needs FFmpeg or large decoders, which conflicts with the footprint target (D-012).

## Non-goals
Removing, moving or linking files (Phase 7), the window, other similarity (audio, documents).

## Done when
Exact results are reproducible and tested, including changed and vanished files; similarity shows
confidence and its limits; nothing writes to scanned folders; CI passes.

## Left to the builder
Table columns, block size, perceptual hash details and output layout.
