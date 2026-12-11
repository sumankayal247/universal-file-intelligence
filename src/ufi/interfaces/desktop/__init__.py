"""The desktop window."""

import logging
import signal
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMainWindow

from ufi.app.bootstrap import AppContext

log = logging.getLogger("ufi.desktop")


def run(context: AppContext, smoke: bool) -> int:
    app = QApplication(sys.argv[:1])
    for name in ("SIGINT", "SIGTERM"):
        signal.signal(getattr(signal, name), lambda *_: app.quit())
    # Python only runs signal handlers when Qt hands control back to it.
    wake = QTimer()
    wake.timeout.connect(lambda: None)
    wake.start(200)

    window = QMainWindow()
    window.setWindowTitle("Universal File Intelligence")
    window.resize(1000, 650)
    window.show()

    def shown() -> None:
        log.info("window shown")
        if smoke:
            app.quit()

    QTimer.singleShot(0, shown)
    return int(app.exec())
