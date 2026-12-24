"""The commands for searching, cleaning up, undoing and assistants."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ufi import capabilities
from ufi.app import services
from ufi.app.bootstrap import AppContext
from ufi.app.usage_commands import human
from ufi.application.actions import Plan
from ufi.application.search import Search, parse
from ufi.domain.errors import UsageError

COMMANDS = ("search", "trash", "history", "apply", "undo", "reject", "mcp", "call")


def add_parsers(commands: Any) -> None:
    search = commands.add_parser("search", help='e.g. "videos larger than 1 GB"')
    search.add_argument("words", nargs="+")
    search.add_argument("--limit", type=int, default=30)
    trash = commands.add_parser("trash", help="move scanned files to the Bin")
    trash.add_argument("files", nargs="+")
    trash.add_argument("--yes", action="store_true", help="do it; without this, only preview")
    commands.add_parser("history", help="changes made or waiting for approval")
    for name, text in (("apply", "approve a proposed change"), ("undo", "put files back"),
                       ("reject", "discard a proposed change")):  # fmt: skip
        commands.add_parser(name, help=text).add_argument("id", type=int)
    commands.add_parser("mcp", help="serve AI assistants over stdin and stdout")
    call = commands.add_parser("call", help="run one assistant tool and print JSON")
    call.add_argument("tool", nargs="?", help="leave out to list the tools")
    call.add_argument("arguments", nargs="?", default="{}", help="a JSON object")


def run(context: AppContext, args: argparse.Namespace) -> int:
    if args.command == "mcp":
        from ufi.interfaces import mcp

        return mcp.serve(context)
    if args.command == "call":
        return _call(context, args)
    if args.command == "search":
        return _search(context, args)
    actions = services.actions(context)
    actions.recover()
    if args.command == "history":
        for a in actions.history():
            who = " (assistant)" if a.source == "assistant" else ""
            print(f"{a.id:>4}  {a.status:<9} {a.count} files, {human(a.size)}  {a.title}{who}")
        return 0
    if args.command == "trash":
        plan = actions.plan_trash(args.files, "Moved to the Bin from the command line")
        _preview(plan)
        if plan.action is None:
            return 1
        if not args.yes:
            print(f"nothing moved yet; run: ufi apply {plan.action.id}")
            return 0
        identifier = plan.action.id
    else:
        identifier = args.id
    if args.command == "reject":
        actions.reject(identifier)
        print(f"change {identifier} discarded")
        return 0
    done = actions.undo(identifier) if args.command == "undo" else actions.apply(identifier)
    print(f"change {done.id}: {done.status}")
    for item in actions.items(done.id):
        if item.error:
            print(f"  {_shown(item.source)}: {item.error}", file=sys.stderr)
    services.rescan(context, actions.roots(done.id))
    return 0 if done.status in ("done", "undone") else 1


def _preview(plan: Plan) -> None:
    for item in plan.items:
        print(f"{human(item.size):>10}  {_shown(item.source)}")
    for refused in plan.refused:
        print(f"left alone: {_shown(refused.path)}: {refused.reason}", file=sys.stderr)


def _shown(path: Path) -> str:
    text = str(path).encode("utf-8", "surrogateescape").decode("utf-8", "backslashreplace")
    return "".join(c if c.isprintable() else "?" for c in text)


def _search(context: AppContext, args: argparse.Namespace) -> int:
    if not 1 <= args.limit <= 10_000:
        raise UsageError("--limit must be between 1 and 10000")
    query = parse(" ".join(args.words))
    if query.empty:
        raise UsageError("say what to look for")
    print("looking for: " + ", ".join(query.understood))
    hits = Search(context.db).run(query, args.limit)
    for hit in hits:
        note = f"  [{_printable(hit.snippet)}]" if hit.snippet else ""
        print(f"{human(hit.size):>10}  {_shown(hit.path)}{note}")
    print(f"{len(hits)} found" if hits else "nothing found (only scanned folders are searched)")
    return 0


def _printable(text: str) -> str:
    return "".join(c if c.isprintable() else "?" for c in " ".join(text.split()))


def _call(context: AppContext, args: argparse.Namespace) -> int:
    if args.tool is None:
        for c in capabilities.CAPABILITIES.values():
            print(f"{c.name}: {c.description}")
        return 0
    try:
        arguments = json.loads(args.arguments)
    except ValueError:
        raise UsageError("the arguments must be a JSON object") from None
    if not isinstance(arguments, dict):
        raise UsageError("the arguments must be a JSON object")
    # A person typing at their own terminal has the same rights as in the window.
    result = capabilities.call(context, args.tool, arguments, "propose")
    print(json.dumps(result, indent=2))
    return 0
