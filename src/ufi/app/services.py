"""Build the use cases with the user's settings, the same way for every interface."""

import logging
import os
import sqlite3
import sys
from pathlib import Path

from ufi.app.bootstrap import AppContext
from ufi.application.actions import Actions
from ufi.application.scanner import Scanner
from ufi.domain.errors import PlatformUnsupportedError, ScanError
from ufi.platform.trash import home_trash

log = logging.getLogger("ufi.app")


def scanner(context: AppContext, db: sqlite3.Connection | None = None) -> Scanner:
    own = (context.paths.config_dir, context.paths.data_dir, context.paths.state_dir)
    return Scanner(
        db or context.db,
        context.paths.data_dir / "locks",
        excluded=[
            *context.config.scan_exclude,
            *(str(path) for path in own),
            str(home_trash(os.environ, Path.home())),
        ],
        pause_ms=context.config.scan_pause_ms,
    )


def actions(context: AppContext, db: sqlite3.Connection | None = None) -> Actions:
    if sys.platform == "win32":
        raise PlatformUnsupportedError("changing files is not supported on Windows yet")
    own = (context.paths.config_dir, context.paths.data_dir, context.paths.state_dir)
    return Actions(
        db or context.db,
        context.paths.data_dir / "locks",
        home_trash(os.environ, Path.home()),
        protected=own,
    )


def rescan(context: AppContext, folders: list[Path], db: sqlite3.Connection | None = None) -> None:
    """Bring the index up to date after files were moved."""
    worker = scanner(context, db)
    for folder in folders:
        if not folder.is_dir():
            continue
        last = (
            (db or context.db)
            .execute(
                "SELECT j.cross_mounts FROM scan_jobs j JOIN scan_roots r ON r.id = j.root_id"
                " WHERE r.path = ? ORDER BY j.id DESC LIMIT 1",
                (os.fsencode(folder),),
            )
            .fetchone()
        )
        try:
            worker.run(worker.start(folder, cross_mounts=bool(last and last[0])))
        except ScanError as error:
            # The change itself is done; a running or later scan will bring the index up to date.
            log.warning("could not refresh %s: %s", folder, error)
