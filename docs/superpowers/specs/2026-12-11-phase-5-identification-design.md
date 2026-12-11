# Phase 5 design: identification, metadata and content extraction

**Status:** Decided by the builder under the owner's standing go-ahead of 2026-12-11; open to review
**Date:** 2026-12-11

## Intent
Know what a file really is, whatever its name says, and pull out the facts and text that search
(Phase 6) needs. Every file is untrusted input.

## Approaches
| Way | What it means | Trade-off |
|---|---|---|
| libmagic and many parser libraries | Broad coverage | Native dependencies, bigger app, larger attack surface |
| **Own signature table and standard-library readers, with optional extras (chosen)** | Covers common formats | Fewer formats; each one is small and testable |
| Run external tools | Reuses mature programs | Needs them installed; harder to bound |

## Behaviour
- `ufi inspect FILE` shows the identified type, whether the extension disagrees, and metadata.
- `ufi extract PATH` reads scanned files below PATH and stores type, metadata and text. It skips
  files already done for the same size, times, identity and extractor version.
- **Identification:** leading bytes (and a look inside ZIP containers) for common image, audio,
  video, archive, document and program formats; otherwise "text" or "unknown". An extension that
  disagrees with the content is reported, never "fixed".
- **Metadata:** image size; WAV duration; archive entry count and unpacked size (listing only,
  nothing is unpacked to disk); Office and OpenDocument title and author.
- **Text:** plain text, Markdown and source files; DOCX, XLSX, PPTX, ODT, ODS, ODP; PDF only
  with the optional `pdf` extra (pypdf).
- **Limits:** read at most 20 MB of a file for text, at most 1 MB of text kept per file, at most
  50 MB and 2,000 entries unpacked from a container, a time budget per file. Over a limit means
  a stated status, not a failure of the run.
- **Safety:** nothing is executed; XML with a DTD is refused; encrypted files are marked so.
- Every result records the extractor and its version and a status: done, partial, too large,
  unsupported, encrypted, damaged or unreadable.

## Non-goals
OCR, audio or video tags beyond duration, repairing files, the window.

## Done when
A test corpus of valid, truncated, malformed and hostile samples (built by the tests) is handled
within the limits, and CI passes.

## Left to the builder
Format list details, table columns and output layout.
