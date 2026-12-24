"""The ufi command."""

import argparse
import io
import logging
import sqlite3
import sys
from pathlib import Path

from ufi import __version__
from ufi.app import (
    duplicate_commands,
    extract_commands,
    file_commands,
    scan_commands,
    usage_commands,
)
from ufi.app.bootstrap import AppContext, start
from ufi.domain.errors import (
    DatabaseError,
    DisplayError,
    FolderError,
    QtMissingError,
    UfiError,
)
from ufi.platform import get_paths, has_display


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--pdf-worker"]:  # how a packaged build starts its separate PDF reader
        from ufi.infrastructure.extractors import pdf_worker

        pdf_worker.main(int(argv[1]))
        return 0
    parser = argparse.ArgumentParser(prog="ufi", description="Universal File Intelligence")
    parser.add_argument("--version", action="version", version=__version__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="start without a window and report")
    mode.add_argument("--smoke-window", action="store_true", help="open the window and quit")
    commands = parser.add_subparsers(dest="command")
    scan_commands.add_parsers(commands)
    usage_commands.add_parser(commands)
    duplicate_commands.add_parser(commands)
    extract_commands.add_parsers(commands)
    file_commands.add_parsers(commands)
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")
    try:
        needs_window = args.command is None and not args.check
        if needs_window and not has_display():
            raise DisplayError("no graphical session found; use ufi --check without one")
        try:
            home = Path.home()
        except RuntimeError as error:
            raise FolderError(f"cannot find the home folder: {error}") from None
        context = start(get_paths(home=home), home, verify=args.check)
        try:
            for warning in context.warnings:
                print(f"warning: {warning}", file=sys.stderr)
            if args.check:
                return _report(context)
            if args.command in ("inspect", "extract"):
                return extract_commands.run(context, args)
            if args.command in file_commands.COMMANDS:
                return file_commands.run(context, args)
            if args.command == "duplicates":
                return duplicate_commands.run(context, args)
            if args.command == "usage":
                return usage_commands.run(context, args)
            if args.command is not None:
                return scan_commands.run(context, args)
            return _window(context, args.smoke_window)
        finally:
            context.close()
    except KeyboardInterrupt:
        return 130
    except UfiError as error:
        return _failed(error)
    except sqlite3.Error as error:  # busy for too long, disk full and the like
        return _failed(DatabaseError(f"the database could not be used: {error}"))


def _failed(error: UfiError) -> int:
    logging.getLogger("ufi.app").error("%s: %s", error.code, error)
    print(f"error[{error.code}]: {error}", file=sys.stderr)
    return 1


def _report(context: AppContext) -> int:
    print(f"ok settings {context.paths.config_dir}")
    print(f"ok database {context.paths.data_dir / 'ufi.db'}")
    print(f"ok log {context.log_path}")
    return 0


def _window(context: AppContext, smoke: bool) -> int:
    try:
        # Imported here so that everything else works without Qt.
        from ufi.interfaces import desktop
    except ImportError as error:
        raise QtMissingError(f"the window needs PySide6: {error}") from error
    return desktop.run(context, smoke)
