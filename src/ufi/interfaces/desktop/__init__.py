"""The desktop window."""

import logging
import signal
import sys

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import QApplication

from ufi.app.bootstrap import AppContext

log = logging.getLogger("ufi.desktop")


def _icon() -> QIcon:
    """The app's mark, drawn here so that no image reader is needed."""
    from ufi.interfaces.desktop.widgets import draw_icon

    picture = QPixmap(128, 128)
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    fill = QLinearGradient(0, 0, 128, 128)
    fill.setColorAt(0, QColor("#7c6cff"))
    fill.setColorAt(1, QColor("#1d4ed8"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(fill)
    painter.drawRoundedRect(QRectF(4, 4, 120, 120), 30, 30)
    draw_icon(painter, "logo", QRectF(20, 20, 88, 88), QColor("#ffffff"), 1.5)
    painter.end()
    return QIcon(picture)


def create(context: AppContext) -> tuple[QApplication, "object"]:
    from ufi.interfaces.desktop import theme
    from ufi.interfaces.desktop.window import MainWindow

    existing = QApplication.instance()
    app = existing if isinstance(existing, QApplication) else QApplication(sys.argv[:1])
    app.setApplicationName("ufi")
    app.setApplicationDisplayName("Universal File Intelligence")
    app.setDesktopFileName("io.github.sumankayal247.ufi")
    app.setWindowIcon(_icon())
    theme.apply(app, context.config.theme)
    return app, MainWindow(context)


def run(context: AppContext, smoke: bool) -> int:
    from ufi.interfaces.desktop.window import MainWindow

    app, window = create(context)
    assert isinstance(window, MainWindow)
    for name in ("SIGINT", "SIGTERM"):
        signal.signal(getattr(signal, name), lambda *_: window.close())
    # Python only runs signal handlers when Qt hands control back to it.
    wake = QTimer()
    wake.timeout.connect(lambda: None)
    wake.start(200)
    window.show()

    def shown() -> None:
        log.info("window shown")
        if smoke:
            window.close()

    QTimer.singleShot(0, shown)
    code = int(app.exec())
    window.tasks.shutdown()
    return code
