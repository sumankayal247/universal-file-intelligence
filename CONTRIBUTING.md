# Contributing to UFI

Thank you for considering a contribution. UFI is currently a work in progress, and its architecture and requirements are still being validated.

## Before starting

- Read the README.
- Review docs/PROJECT_PLAN.md.
- Review docs/ARCHITECTURE.md.
- Check docs/DECISIONS.md for existing constraints.
- For major changes, open an issue or discussion describing the problem and proposed approach before implementation.

## Setup and checks

Install [uv](https://docs.astral.sh/uv/), then pick a Qt set: `current` for glibc 2.34 and newer
and for Windows, `legacy` for glibc 2.28 to 2.33.

    uv sync --extra current --extra images --extra pdf
    uv run ufi              # the window
    uv run ufi --check      # start and exit without a window
    uv run ufi scan ~/Documents          # index a folder (read-only); Ctrl+C pauses
    uv run ufi scan --resume 1           # continue; --cancel 1 gives it up
    uv run ufi scans                     # list scans
    uv run ufi duplicates                # identical files; --similar-images needs --extra images
    uv run ufi inspect FILE              # what a file really is
    uv run ufi extract ~/Documents       # type, metadata and text; PDF needs --extra pdf
    uv run ufi usage                     # scanned folders and disk space
    uv run ufi usage ~/Documents         # drill down; --largest --types --old 365 --growth
    uv run pytest -q
    uv run ruff format --check . && uv run ruff check . && uv run mypy

`ufi` keeps settings in `~/.config/ufi/config.toml`, the database in `~/.local/share/ufi/` and
logs in `~/.local/state/ufi/` (`%APPDATA%` and `%LOCALAPPDATA%` on Windows). Settings for scans:
`scan_exclude = ["node_modules", "~/private"]` and `scan_pause_ms = 5`.

Release-style builds and the distribution check need Docker; usage is at the top of
`packaging/Dockerfile`, followed by `packaging/check_distros.sh legacy` (or `current`).

## Engineering principles

- Keep the core engine independent of PySide6 and interface-specific frameworks.
- Route GUI, MCP, CLI, and API behavior through shared application capabilities.
- Preserve offline-first operation.
- Keep Windows and Linux behavior behind tested platform adapters.
- Prefer small, focused, reviewable changes.
- Avoid unrelated formatting or refactoring.
- Do not introduce heavyweight dependencies without measuring their impact and reviewing their licenses.
- Do not add bundled AI models to the base installation.
- Never bypass authorization, action planning, or audit requirements for convenience.
- Treat file contents and metadata as potentially sensitive and untrusted.

## Tests

Add or update tests for every behavior change. Include failure cases, permission errors, cancellation, and platform-specific behavior where relevant.

Before requesting review, run the relevant test suite, formatting/lint checks, and type/static checks. State clearly which checks were run and which could not be run.

## Documentation and roadmap

Update relevant documentation when behavior, architecture, tool schemas, permissions, dependencies, or user workflows change.

A task may be marked complete in PROJECT_PLAN.md only after its acceptance criteria pass. Partial implementations and placeholders must remain visibly incomplete.

## Pull requests

- Keep pull requests focused.
- Explain the problem, proposed solution, and trade-offs.
- Include tests and documentation updates.
- Include screenshots or recordings for user-visible changes when useful.
- Identify Windows/Linux test coverage.
- For major architectural work, use a draft pull request for early review before merging.
- Document new decisions in docs/DECISIONS.md.

## Security issues

Do not publish exploitable security details in a public issue before coordinating a responsible fix. Report security concerns privately to the repository owner until a disclosure process is established.
