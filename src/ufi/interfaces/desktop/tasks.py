"""Run slow work away from the window, each piece with its own database connection."""

import logging
import sqlite3
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot

from ufi.domain.errors import UfiError
from ufi.infrastructure.database import open_database

log = logging.getLogger("ufi.desktop")

Work = Callable[[sqlite3.Connection, Callable[[], bool]], Any]


class Tasks(QObject):
    _finished = Signal(object, object, object)  # callback, value, stop event

    def __init__(self, database: Path, on_error: Callable[[str], None]) -> None:
        super().__init__()
        self._database = database
        self._on_error = on_error
        self._running: dict[threading.Event, threading.Thread] = {}
        self._finished.connect(self._deliver)

    @property
    def busy(self) -> bool:
        return bool(self._running)

    def run(
        self,
        work: Work,
        done: Callable[[Any], None],
        failed: Callable[[str], None] | None = None,
    ) -> threading.Event:
        """Start work(db, should_stop); done(result) is called in the window's thread."""
        stop = threading.Event()

        def body() -> None:
            try:
                db = open_database(self._database)
                try:
                    value, callback = work(db, stop.is_set), done
                finally:
                    db.close()
            except UfiError as error:
                value, callback = str(error), failed or self._on_error
            except Exception as error:  # show it rather than leave the window waiting
                log.exception("background work failed")
                value, callback = f"Something went wrong: {error}", failed or self._on_error
            self._finished.emit(callback, value, stop)

        thread = threading.Thread(target=body, daemon=True)
        self._running[stop] = thread
        thread.start()
        return stop

    @Slot(object, object, object)
    def _deliver(self, callback: Callable[[Any], None], value: Any, stop: threading.Event) -> None:
        self._running.pop(stop, None)
        callback(value)

    def shutdown(self) -> None:
        for stop in self._running:
            stop.set()
        for thread in list(self._running.values()):
            thread.join(10)
