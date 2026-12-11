"""The "ufi inspect" and "ufi extract" commands."""

import argparse
import sys
from typing import Any

from ufi.app.bootstrap import AppContext
from ufi.app.interrupt import interruptible
from ufi.application.extraction import Extraction, inspect_file
from ufi.application.storage import Storage


def add_parsers(commands: Any) -> None:
    inspect = commands.add_parser("inspect", help="what a file really is")
    inspect.add_argument("file")
    extract = commands.add_parser("extract", help="read scanned files for type, metadata and text")
    extract.add_argument("path", help="a scanned folder")


def run(context: AppContext, args: argparse.Namespace) -> int:
    if args.command == "inspect":
        result = inspect_file(args.file)
        print(f"type: {result.kind}")
        if result.extension_disagrees:
            print("note: the extension disagrees with the contents")
        for key, value in result.meta.items():
            print(f"{key}: {_printable(value)}")
        if result.status != "done":
            print(f"status: {result.status}")
        if result.text:
            print(f"text: {len(result.text)} characters")
        return 0

    Storage(context.db).children(args.path)  # says so if the folder was never scanned
    with interruptible() as should_stop:
        report = Extraction(context.db).run(args.path, should_stop)
    print(f"{report.processed} files read, {report.skipped} unchanged since last time")
    for status, count in sorted(report.statuses.items()):
        print(f"  {status}: {count}")
    if report.mismatched:
        print(f"  {report.mismatched} with a misleading extension")
    for path, reason in report.errors[:5]:
        print(f"could not read {_printable(path)}: {_printable(reason)}")
    if len(report.errors) > 5:
        print(f"and {len(report.errors) - 5} more that could not be read")
    if not report.complete:
        print("stopped early; run again to continue from here", file=sys.stderr)
        return 130
    return 0


def _printable(value: object) -> str:
    # Titles come from inside files; keep control characters off the terminal.
    return "".join(char if char.isprintable() else "?" for char in str(value))
