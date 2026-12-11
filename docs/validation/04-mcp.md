# Experiment 4: MCP over STDIO

**Run:** 2026-12-11 with `mcp` 2.3.0, Python 3.12, one read-only tool
(`find_duplicate_files`) limited to an allowed root.

| Check | Result |
|---|---|
| SDK client, in process | 6 tests pass: tool list, results, refusal of `/etc`, `..` and an escaping symlink, non-UTF-8 names |
| SDK client over STDIO, 1,000 files | 108 groups; connect 0.64 s, call 0.26 s |
| Claude Code 2.1.341 | Called the tool and answered 108; the temporary server entry was removed afterwards |
| Offline, in a container with `--network none` (loopback only) | Same call over STDIO, 108 groups |

## Findings
- The 2.x SDK exposes `mcp.server.MCPServer` and `mcp.Client`; code written for 1.x names will
  not carry over unchanged. Pin the version.
- Only `ToolError` messages reach the agent clearly. Other exceptions become a generic
  "Error executing tool", so Phase 8 needs its error codes mapped to `ToolError`.
- The root check resolves the path, then scans it. A folder swapped for a link between those
  two moments is not caught. Phase 8 and 9 must close this, for example by opening folders
  without following links.
- STDIO needs no network port.

**Conclusion:** MCP over STDIO works for a local agent, and the server and SDK client work with
networking off.
