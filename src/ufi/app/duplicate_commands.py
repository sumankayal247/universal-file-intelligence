"""The "ufi duplicates" command."""

import argparse
import signal
import sys
from collections.abc import Callable
from types import FrameType
from typing import Any

from ufi.app.bootstrap import AppContext
from ufi.app.usage_commands import human
from ufi.application.duplicates import Duplicates, Report
from ufi.application.storage import Storage
from ufi.domain.errors import UsageError


def add_parser(commands: Any) -> None:
    parser = commands.add_parser("duplicates", help="identical files among those scanned")
    parser.add_argument("path", nargs="?", help="only look below this scanned folder")
    parser.add_argument("--similar-images", action="store_true", help="pictures that look alike")
    parser.add_argument("--min-size", type=int, default=1, help="ignore smaller files (bytes)")
    parser.add_argument("--limit", type=int, default=20, help="groups to show (default 20)")


def run(context: AppContext, args: argparse.Namespace) -> int:
    if not 1 <= args.limit <= 1_000_000:
        raise UsageError("--limit must be between 1 and 1000000")
    if not 0 <= args.min_size <= 2**62:
        raise UsageError("--min-size is a number of bytes, 0 or more")
    if args.path is not None:
        Storage(context.db).children(args.path)  # says so if the folder was never scanned
    duplicates = Duplicates(context.db)
    with _interruptible() as should_stop:
        if args.similar_images:
            report = duplicates.similar_images(args.path, should_stop)
        else:
            report = duplicates.find(args.path, args.min_size, should_stop)

    if args.similar_images:
        _similar(report, args.limit)
    else:
        _exact(report, args.limit)
    for path in report.changed[:5]:
        print(f"left out, it changed while being read: {path}")
    if len(report.changed) > 5:
        print(f"and {len(report.changed) - 5} more that changed")
    for path, reason in report.errors[:5]:
        print(f"could not read {path}: {reason}")
    if len(report.errors) > 5:
        print(f"and {len(report.errors) - 5} more that could not be read")
    if not report.complete:
        print("stopped early; run again to continue from here", file=sys.stderr)
        return 130
    return 0


class _interruptible:
    """Turn Ctrl+C and SIGTERM into a question the long loop can ask."""

    def __enter__(self) -> Callable[[], bool]:
        self._stop = False
        self._before = {
            number: signal.signal(number, self._ask) for number in (signal.SIGINT, signal.SIGTERM)
        }
        return lambda: self._stop

    def _ask(self, _signal: int, _frame: FrameType | None) -> None:
        self._stop = True

    def __exit__(self, *_: object) -> None:
        for number, handler in self._before.items():
            signal.signal(number, handler)


def _exact(report: Report, limit: int) -> None:
    wasted = sum(group.wasted for group in report.groups)
    word = "group" if len(report.groups) == 1 else "groups"
    print(f"{len(report.groups)} {word}, {human(wasted)} taken by extra copies")
    for group in report.groups[:limit]:
        print(f"\n{group.id}  {len(group.files)} identical files of {human(group.size)}")
        for file in group.files:
            print(f"    {file.path}{'  (oldest)' if file.path == group.oldest else ''}")
    _remainder(report, limit)
    if report.groups:
        print("\nIdentical contents do not make a copy unneeded: check before removing any.")


def _similar(report: Report, limit: int) -> None:
    print(f"{len(report.groups)} sets of pictures that look alike (they are not identical files)")
    for group in report.groups[:limit]:
        print(f"\n{group.confidence} alike:")
        for file in group.files:
            print(f"    {human(file.size):>10}  {file.path}")
    _remainder(report, limit)


def _remainder(report: Report, limit: int) -> None:
    more = len(report.groups) - limit
    if more > 0:
        print(f"\n{more} more {'group' if more == 1 else 'groups'}; use --limit to see them")
