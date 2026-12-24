"""A Model Context Protocol server over standard input and output.

Only the tools part of the protocol, which needs no extra packages and opens no network
port. The permission level is read again for every request, so turning access off in the
window takes effect at once.
"""

import json
import logging
import sys
from typing import Any, TextIO

from ufi import __version__, capabilities
from ufi.app.bootstrap import AppContext
from ufi.app.config import load_config
from ufi.domain.errors import UfiError

log = logging.getLogger("ufi.mcp")

_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
_MAX_LINE = 2_000_000


class _Refused(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


def _access(context: AppContext) -> str:
    try:
        return load_config(context.paths.config_dir / "config.toml")[0].agent_access
    except UfiError:
        return "off"


def _handle(context: AppContext, method: str, params: dict[str, Any]) -> dict[str, Any]:
    if method == "initialize":
        wanted = params.get("protocolVersion")
        return {
            "protocolVersion": wanted if wanted in _VERSIONS else _VERSIONS[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "ufi", "version": __version__},
            "instructions": "Tools for understanding the person's files. Nothing here can "
            "change a file: changes are only proposed, for the person to approve in UFI.",
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {
            "tools": [
                {
                    "name": c.name,
                    "description": c.description,
                    "inputSchema": c.schema,
                    "annotations": {"readOnlyHint": not c.proposes, "destructiveHint": False},
                }
                for c in capabilities.allowed(_access(context))
            ]
        }
    if method == "tools/call":
        name, arguments = params.get("name"), params.get("arguments") or {}
        if not isinstance(name, str) or not isinstance(arguments, dict):
            raise _Refused(-32602, "a tool name and an object of arguments are needed")
        log.info("assistant called %s", name)
        try:
            result = capabilities.call(context, name, arguments, _access(context))
        except UfiError as error:
            return _text(f"{error.code}: {error}", True)
        except Exception as error:  # one failed tool must not stop the server
            log.exception("tool %s failed", name)
            return _text(f"error: {type(error).__name__}", True)
        return _text(json.dumps(result), False)
    raise _Refused(-32601, f"unknown method {method}")


def _text(text: str, failed: bool) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": failed}


def _reply(context: AppContext, line: str) -> dict[str, Any] | None:
    identifier: Any = None
    try:
        if len(line) > _MAX_LINE:
            raise _Refused(-32600, "request too large")
        try:
            message = json.loads(line)
        except (ValueError, RecursionError):
            raise _Refused(-32700, "not valid JSON") from None
        if not isinstance(message, dict):
            raise _Refused(-32600, "not a request")
        identifier = message.get("id")
        method, params = message.get("method"), message.get("params") or {}
        if not isinstance(method, str) or not isinstance(params, dict):
            raise _Refused(-32600, "not a request")
        if "id" not in message:
            return None  # a notification needs no answer
        return {"jsonrpc": "2.0", "id": identifier, "result": _handle(context, method, params)}
    except _Refused as error:
        return {
            "jsonrpc": "2.0",
            "id": identifier,
            "error": {"code": error.code, "message": str(error)},
        }


def serve(context: AppContext, source: TextIO | None = None, out: TextIO | None = None) -> int:
    source, out = source or sys.stdin, out or sys.stdout
    while line := source.readline(_MAX_LINE + 2):
        if line.strip():
            reply = _reply(context, line)
            if reply is not None:
                out.write(json.dumps(reply) + "\n")
                out.flush()
    return 0
