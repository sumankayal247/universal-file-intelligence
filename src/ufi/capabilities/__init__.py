"""What an AI assistant or a script can ask UFI to do.

One registry, used by both the MCP server and "ufi call". Nothing here changes a file:
the strongest thing a caller can do is propose a change for the person to approve.
"""

import dataclasses
import os
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ufi.app import services
from ufi.app.bootstrap import AppContext
from ufi.application.duplicates import Duplicates
from ufi.application.extraction import inspect_file
from ufi.application.insights import insights
from ufi.application.search import Search, parse
from ufi.application.storage import Storage
from ufi.domain.errors import AccessError, NotScannedError, UsageError

Arguments = dict[str, Any]


@dataclass(frozen=True)
class Capability:
    name: str
    description: str
    properties: dict[str, Any]
    required: tuple[str, ...]
    handler: Callable[[AppContext, Arguments], Any]
    proposes: bool = False  # needs "propose" access rather than "read"

    @property
    def schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": self.properties,
            "required": list(self.required),
            "additionalProperties": False,
        }


def plain(value: Any) -> Any:
    """Make results safe to write as JSON."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: plain(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, Path):
        return os.fsencode(value).decode("utf-8", "backslashreplace")
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [plain(item) for item in value]
    return value


def _dated(files: list[Any]) -> list[Any]:
    result: list[Any] = plain(files)
    for item in result:
        stamp = item.pop("mtime_ns", None)
        if stamp is not None and 0 <= stamp < 2**62:
            item["changed"] = datetime.fromtimestamp(stamp / 10**9, UTC).date().isoformat()
    return result


def _folders(context: AppContext, arguments: Arguments) -> Any:
    return plain(Storage(context.db).roots())


def _browse(context: AppContext, arguments: Arguments) -> Any:
    return plain(Storage(context.db).children(arguments["path"], arguments.get("limit", 50)))


def _largest(context: AppContext, arguments: Arguments) -> Any:
    found = Storage(context.db).largest(arguments["path"], arguments.get("limit", 20))
    return _dated(found)


def _search(context: AppContext, arguments: Arguments) -> Any:
    query = parse(arguments["query"])
    hits = Search(context.db).run(query, arguments.get("limit", 50))
    return {"understood": query.understood, "results": _dated(hits)}


def _duplicates(context: AppContext, arguments: Arguments) -> Any:
    report = Duplicates(context.db).find(arguments.get("path"))
    limit = arguments.get("limit", 20)
    return {
        "groups": len(report.groups),
        "bytes_in_extra_copies": sum(group.wasted for group in report.groups),
        "largest": plain(report.groups[:limit]),
    }


def _suggestions(context: AppContext, arguments: Arguments) -> Any:
    return [
        {"title": i.title, "why": i.reason, "count": i.count, "bytes": i.size,
         "files": _dated(i.files)}
        for i in insights(context.db, arguments.get("limit", 20))
    ]  # fmt: skip


def _inspect(context: AppContext, arguments: Arguments) -> Any:
    real = os.path.realpath(os.path.expanduser(arguments["path"]))
    for root in Storage(context.db).roots():
        if real.startswith(str(root.path).rstrip("/") + "/"):
            result = plain(inspect_file(real))
            result.pop("text")
            return result
    raise NotScannedError("only files inside a scanned folder can be inspected")


def _propose(context: AppContext, arguments: Arguments) -> Any:
    keep = {Path(a): Path(b) for a, b in arguments.get("keep", {}).items()}
    plan = services.actions(context).plan_trash(
        arguments["paths"], arguments["reason"], keep, source="assistant"
    )
    return {
        "change": plain(plan.action),
        "refused": plain(plan.refused),
        "next_step": "Nothing has moved. Ask the person to review it under History in UFI.",
    }


def _history(context: AppContext, arguments: Arguments) -> Any:
    return plain(services.actions(context).history(arguments.get("limit", 20)))


_PATH = {"type": "string", "description": "A scanned folder, or a folder inside one"}
_LIMIT = {"type": "integer", "minimum": 1, "maximum": 500}

CAPABILITIES = {
    c.name: c
    for c in (
        Capability("list_scanned_folders", "Folders UFI has indexed, with sizes and disk space.",
                   {}, (), _folders),
        Capability("browse_folder", "What is directly inside a folder, largest first.",
                   {"path": _PATH, "limit": _LIMIT}, ("path",), _browse),
        Capability("largest_files", "The largest files below a folder.",
                   {"path": _PATH, "limit": _LIMIT}, ("path",), _largest),
        Capability("search_files",
                   'Find files with plain words, e.g. "videos larger than 1 GB before 2023".',
                   {"query": {"type": "string"}, "limit": _LIMIT}, ("query",), _search),
        Capability("find_duplicates", "Groups of byte-identical files. Reads file contents.",
                   {"path": _PATH, "limit": _LIMIT}, (), _duplicates),
        Capability("cleanup_suggestions",
                   "Files worth reviewing. None of them is known to be safe to remove.",
                   {"limit": _LIMIT}, (), _suggestions),
        Capability("inspect_file", "The real type and metadata of one scanned file.",
                   {"path": {"type": "string"}}, ("path",), _inspect),
        Capability("list_changes", "Changes proposed or made, newest first.",
                   {"limit": _LIMIT}, (), _history),
        Capability("propose_move_to_bin",
                   "Propose moving files to the Bin. The person must approve it in UFI.",
                   {"paths": {"type": "array", "items": {"type": "string"}, "minItems": 1,
                              "maxItems": 1000},
                    "reason": {"type": "string", "description": "Shown to the person"},
                    "keep": {"type": "object", "additionalProperties": {"type": "string"},
                             "description": "For duplicates: path to remove -> copy to keep"}},
                   ("paths", "reason"), _propose, proposes=True),
    )
}  # fmt: skip

_TYPES: dict[str, type[Any]] = {"string": str, "integer": int, "array": list, "object": dict}


def _check(capability: Capability, arguments: Arguments) -> None:
    for name in capability.required:
        if name not in arguments:
            raise UsageError(f"{capability.name} needs {name}")
    for name, value in arguments.items():
        rule: Any = capability.properties.get(name)
        if rule is None:
            raise UsageError(f"{capability.name} has no argument called {name}")
        if type(value) is not _TYPES[rule["type"]]:
            raise UsageError(f"{name} must be of type {rule['type']}")
        if rule["type"] == "integer" and not rule["minimum"] <= value <= rule["maximum"]:
            raise UsageError(f"{name} must be from {rule['minimum']} to {rule['maximum']}")
        if rule["type"] == "array" and not (
            rule["minItems"] <= len(value) <= rule["maxItems"]
            and all(isinstance(item, str) for item in value)
        ):
            raise UsageError(f"{name} must be a list of 1 to {rule['maxItems']} paths")
        if rule["type"] == "object" and not all(isinstance(item, str) for item in value.values()):
            raise UsageError(f"{name} must map paths to paths")


def allowed(access: str) -> list[Capability]:
    if access == "off":
        return []
    return [c for c in CAPABILITIES.values() if access == "propose" or not c.proposes]


def call(context: AppContext, name: str, arguments: Arguments, access: str) -> Any:
    if access == "off":
        raise AccessError("assistant access is off; the person can turn it on in UFI")
    capability = CAPABILITIES.get(name)
    if capability is None:
        raise UsageError(f"there is no tool called {name}")
    if capability not in allowed(access):
        raise AccessError("this needs permission to propose changes, which has not been given")
    _check(capability, arguments)
    return capability.handler(context, arguments)
