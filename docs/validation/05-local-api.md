# Experiment 5: local API, Unix socket or loopback HTTP

**Run:** 2026-12-11. Prototype in `prototypes/ipc/server.py`; 8 tests pass.

| Concern | Unix socket | Loopback HTTP |
|---|---|---|
| Who can connect | Only users the file permissions allow (mode 0600), peer user ID checked | Any local user or process that can reach the port |
| Authentication | Operating system identity | Needs a secret that must be created, stored and checked |
| Web pages in a browser | Cannot open it | Can send requests to it; needs Host and Origin checks |
| Windows | Needs a different transport (named pipe is the usual choice) | Works the same |
| Extra dependencies | None, standard library | A server framework, or the stdlib HTTP server |
| Client support | Any language with sockets | Widest, including browser tools |

**Recommendation:** Unix socket on Linux, with the transport behind an interface so Windows can
use a named pipe later. Add loopback HTTP only if a client needs it. This matches the default
of no network listener in SAFETY_AND_SECURITY.md.

**Limits of the prototype:** the refusal of another user ID was not exercised (that needs a
second account); the socket should live in a folder only the owner can enter
(`$XDG_RUNTIME_DIR`); there is no limit on how many clients connect at once.
