"""Size-limited log file that writes the home folder as ~. File contents are never logged."""

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path, PurePath, PureWindowsPath

from ufi.app.config import Config


class _RedactHome(logging.Formatter):
    def __init__(self, home: PurePath) -> None:
        super().__init__("%(asctime)s %(levelname)s %(name)s: %(message)s")
        # A home of "/" or "." would match nearly every path, so redact nothing then.
        self._home = None
        if len(home.parts) > 1:
            # Either separator, doubled as in repr(); Windows also ignores letter case.
            anchor = re.escape(home.parts[0].rstrip("\\/"))
            rest = "".join(r"[\\/]+" + re.escape(part) for part in home.parts[1:])
            flags = re.IGNORECASE if isinstance(home, PureWindowsPath) else 0
            self._home = re.compile(anchor + rest + r"(?![\w.-])", flags)

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)  # includes any traceback
        return self._home.sub("~", text) if self._home else text


def setup_logging(state_dir: Path, config: Config, home: PurePath) -> Path:
    """Send the "ufi" logger to state_dir/ufi.log and return that path."""
    path = state_dir / "ufi.log"
    handler = RotatingFileHandler(
        path,
        maxBytes=config.log_max_bytes,
        backupCount=config.log_backups,
        encoding="utf-8",
        errors="backslashreplace",
    )
    handler.setFormatter(_RedactHome(home))
    logger = logging.getLogger("ufi")
    for old in list(logger.handlers):
        logger.removeHandler(old)
        old.close()
    logger.addHandler(handler)
    logger.setLevel(config.log_level)
    logger.propagate = False
    return path
