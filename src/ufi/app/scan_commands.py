"""The "ufi scan" and "ufi scans" commands."""

import argparse
import logging
import signal
import sys
from types import FrameType
from typing import Any

from ufi.app.bootstrap import AppContext
from ufi.application.scanner import Scanner, Summary
from ufi.domain.errors import ScanError, ScanRootError
from ufi.domain.models import ScanStatus

log = logging.getLogger("ufi.scan")


def add_parsers(commands: Any) -> None:
    scan = commands.add_parser("scan", help="index a folder (read-only)")
    scan.add_argument("path", nargs="?", help="the folder to scan")
    scan.add_argument("--cross-mounts", action="store_true", help="also read mounted drives")
    which = scan.add_mutually_exclusive_group()
    which.add_argument("--resume", type=int, metavar="ID", help="continue a paused scan")
    which.add_argument("--cancel", type=int, metavar="ID", help="give up a scan")
    commands.add_parser("scans", help="list scans")


def run(context: AppContext, args: argparse.Namespace) -> int:
    own = (context.paths.config_dir, context.paths.data_dir, context.paths.state_dir)
    scanner = Scanner(
        context.db,
        context.paths.data_dir / "locks",
        excluded=[*context.config.scan_exclude, *(str(path) for path in own)],
        pause_ms=context.config.scan_pause_ms,
    )
    if args.command == "scan" and args.resume is not None and (args.path or args.cross_mounts):
        raise ScanError("--resume continues a scan as it was; give no folder or --cross-mounts")
    if args.command == "scans":
        for summary in scanner.jobs():
            print(_line(summary))
        return 0
    if args.cancel is not None:
        scanner.cancel(args.cancel)
        print(f"scan {args.cancel} cancelled")
        return 0
    if args.resume is not None:
        job = args.resume
    elif args.path:
        job = scanner.start(args.path, cross_mounts=args.cross_mounts)
    else:
        raise ScanRootError("name a folder to scan, or use --resume ID")
    return _scan(scanner, job)


def _scan(scanner: Scanner, job: int) -> int:
    stop = False

    def ask_to_stop(_signal: int, _frame: FrameType | None) -> None:
        nonlocal stop
        stop = True

    before = {
        number: signal.signal(number, ask_to_stop) for number in (signal.SIGINT, signal.SIGTERM)
    }
    try:
        log.info("scan %d started", job)
        summary = scanner.run(job, should_stop=lambda: stop)
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)
    log.info("scan %d %s", job, summary.status)
    print(_line(summary))
    problems = scanner.errors(job)
    for path, reason in problems[:5]:
        print(f"could not read {path.decode('utf-8', 'backslashreplace')}: {reason}")
    if len(problems) > 5:
        print(f"and {len(problems) - 5} more")
    if summary.status is ScanStatus.FAILED:
        return 1
    if summary.status is ScanStatus.PAUSED:
        print(f"paused; continue with: ufi scan --resume {job}", file=sys.stderr)
        return 130
    return 0


def _line(summary: Summary) -> str:
    root = str(summary.root).encode("utf-8", "surrogateescape").decode("utf-8", "backslashreplace")
    return (
        f"scan {summary.job_id} {summary.status}: {summary.files} files, "
        f"{summary.folders} folders, +{summary.added} ~{summary.changed} -{summary.removed}, "
        f"{summary.errors} errors: {root}"
    )
