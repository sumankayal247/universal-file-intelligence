"""Start and stop the parts every interface needs."""

import logging
import sqlite3
import tempfile
from dataclasses import dataclass
from pathlib import Path

from ufi import __version__
from ufi.app.config import Config, load_config
from ufi.app.logs import setup_logging
from ufi.domain.errors import FolderError
from ufi.infrastructure.database import open_database
from ufi.platform import AppPaths

log = logging.getLogger("ufi.app")


@dataclass
class AppContext:
    paths: AppPaths
    config: Config
    db: sqlite3.Connection
    log_path: Path
    warnings: list[str]

    def close(self) -> None:
        self.db.close()
        log.info("stopped")


def start(paths: AppPaths, home: Path, *, verify: bool = False) -> AppContext:
    try:
        for folder in (paths.config_dir, paths.data_dir, paths.state_dir):
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            # An existing folder may be read-only; find out now, not at the first write.
            with tempfile.TemporaryFile(dir=folder):
                pass
        config, warnings = load_config(paths.config_dir / "config.toml")
        log_path = setup_logging(paths.state_dir, config, home)
    except OSError as error:
        raise FolderError(f"cannot use {folder}: {error.strerror}") from error
    log.info("starting %s", __version__)
    for warning in warnings:
        log.warning(warning)
    db = open_database(paths.data_dir / "ufi.db", verify=verify)
    return AppContext(paths, config, db, log_path, warnings)
