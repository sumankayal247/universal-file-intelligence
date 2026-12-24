# Universal File Intelligence (UFI)

> See what fills your disk, find what you need, and tidy up without fear. Offline, on Linux.

![Home screen, dark theme](docs/images/dark-home.png)

**Status: 0.9.0, a release candidate for Linux.** The features below work and are tested
automatically. It has not yet been tried by non-technical users or on every distribution; see
[known limitations](CHANGELOG.md). Keep a backup of anything you cannot lose, as with any
file tool. Windows support has not been built.

## What you can do

| Screen | What it answers |
|---|---|
| **Home** | How full is the drive, and what kind of files fill it? |
| **Storage map** | Which folders are biggest? Click a box to step inside. |
| **Duplicates** | What do I have twice? One copy is always kept. |
| **Clean up** | Which big, old or left-over files deserve a look? |
| **Search** | "videos larger than 500 MB", "pdf in Downloads", words inside documents. |
| **Organize** | Sort a messy folder by kind or month, with a preview. |
| **History** | What did UFI change? Undo it. |
| **Assistants** | Let your own AI agent look, and suggest changes you approve. |

| | |
|---|---|
| ![Storage map](docs/images/dark-explore.png) | ![Duplicates](docs/images/dark-duplicates.png) |
| ![Confirm before moving](docs/images/dark-confirm.png) | ![Organize, light theme](docs/images/light-organize.png) |

## Safety promises

- Looking at files never changes them.
- Nothing is permanently deleted. Files go to your desktop's Bin or move to a new folder.
- You see the list and approve it first. Each file is checked again just before it moves.
- Nothing is overwritten, and every change can be undone from History while the files exist.
- No account, no telemetry, no network connections.

## Install

Download a package from the [releases page](https://github.com/sumankayal247/universal-file-intelligence/releases),
or build one (below). Files ending in `-legacy` are for older systems (glibc 2.28 to 2.33,
such as Debian 10/11 and Ubuntu 20.04); everyone else takes the normal one.

**Debian, Ubuntu, Mint:**

```bash
sudo apt install ./ufi_0.9.0_amd64.deb
```

**Any other distribution** (installs for you only; add `sudo` for everyone):

```bash
tar xf ufi-0.9.0-linux-x86_64.tar.xz
./ufi-0.9.0-linux-x86_64/install.sh
```

Then open **Universal File Intelligence** from your applications menu.
Remove it with `sudo apt remove ufi`, or `install.sh --uninstall`.

## Command line

```bash
ufi scan ~/Documents            # index a folder (read-only)
ufi usage ~/Documents           # what takes up space
ufi duplicates                  # identical files
ufi search "big videos before 2023"
ufi trash FILE...               # preview; add --yes to move to the Bin
ufi history                     # then: ufi undo NUMBER
```

## AI assistants (optional)

`ufi mcp` is a [Model Context Protocol](https://modelcontextprotocol.io) server over standard
input and output. It is **off until you allow it** on the Assistants screen. See
[agent integration](docs/AGENT_INTEGRATION.md).

```json
{"mcpServers": {"ufi": {"command": "ufi", "args": ["mcp"]}}}
```

## Build from source

Needs [uv](https://docs.astral.sh/uv/). Choose `current` (glibc 2.34+) or `legacy`.

```bash
uv sync --extra current --extra images --extra pdf
uv run ufi
```

```bash
docker build -f packaging/Dockerfile --build-arg BASE=almalinux:9 -t ufi-build .
docker run --rm -v "$PWD:/src" ufi-build packaging/build.sh current   # -> dist/release/
```

## Documentation

[Changelog](CHANGELOG.md) · [Project plan](docs/PROJECT_PLAN.md) ·
[Architecture](docs/ARCHITECTURE.md) · [Safety and security](docs/SAFETY_AND_SECURITY.md) ·
[Agent integration](docs/AGENT_INTEGRATION.md) · [Design](docs/UX_AND_DESIGN.md) ·
[Decisions](docs/DECISIONS.md) · [Market research](docs/MARKET_RESEARCH.md) ·
[Contributing](CONTRIBUTING.md)

## License

[Apache License 2.0](LICENSE). Packaged builds include Qt and PySide6 under the LGPL-3.0;
see `THIRD_PARTY_NOTICES.txt` inside the package.
