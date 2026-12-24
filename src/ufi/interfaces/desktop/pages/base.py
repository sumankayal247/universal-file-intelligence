"""What every screen shares."""

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QMenu, QScrollArea, QVBoxLayout, QWidget

from ufi.app.usage_commands import human
from ufi.interfaces.desktop.widgets import Card, FileList, button, label, plural

if TYPE_CHECKING:
    from ufi.interfaces.desktop.window import MainWindow


def show_in_folder(path: Path) -> None:
    # Only the folder is opened: opening a file could run it.
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path if path.is_dir() else path.parent)))


class Page(QWidget):
    title = ""
    subtitle = ""

    def __init__(self, window: "MainWindow", scroll: bool = False) -> None:
        super().__init__()
        self.window_ = window
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        heading = QVBoxLayout()
        heading.setSpacing(2)
        heading.addWidget(label(self.title, "title"))
        heading.addWidget(label(self.subtitle, "dim", wrap=True))
        outer.addLayout(heading)
        inside = QWidget()
        self.body = QVBoxLayout(inside)
        self.body.setContentsMargins(0, 0, 6 if scroll else 0, 0)
        self.body.setSpacing(12)
        if scroll:
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            area.setWidget(inside)
            outer.addWidget(area, 1)
        else:
            outer.addWidget(inside, 1)

    def refresh(self) -> None:
        """Called whenever the screen is shown or the files have changed."""


class SelectionBar(Card):
    """What is ticked, and the one thing to do with it."""

    def __init__(self, action: str, on_action: Callable[[], object]) -> None:
        super().__init__()
        self.body.setContentsMargins(16, 8, 10, 8)
        self.text = label("Tick the files you want to move", "dim")
        self.button = button(action, on_action, "primary")
        self.button.setEnabled(False)
        line = QHBoxLayout()
        line.addWidget(self.text, 1)
        line.addWidget(self.button)
        self.body.addLayout(line)

    def watch(self, files: FileList) -> None:
        def update() -> None:
            chosen = files.ticked()
            self.button.setEnabled(bool(chosen))
            self.text.setText(
                f"{plural(len(chosen), 'file')} ticked · {human(sum(s for _, s in chosen))}"
                if chosen
                else "Tick the files you want to move"
            )

        files.ticked_changed.connect(update)
        update()


def add_file_menu(files: FileList, window: "MainWindow", can_bin: bool = True) -> None:
    """Right-click (or the Menu key) on a row."""
    files.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

    def show(point: QPoint) -> None:
        item = files.itemAt(point)
        if item is not None:
            files.setCurrentItem(item)
        path = files.current_path()
        if path is None:
            return
        menu = QMenu(files)
        menu.addAction("Show in folder", lambda: show_in_folder(path))
        menu.addAction("Copy location", lambda: QGuiApplication.clipboard().setText(str(path)))
        if can_bin:
            menu.addSeparator()
            menu.addAction("Move to Bin…", lambda: window.move_to_bin([path]))
        menu.exec(files.viewport().mapToGlobal(point))

    files.customContextMenuRequested.connect(show)

    def reveal(*_: object) -> None:
        if path := files.current_path():
            show_in_folder(path)

    files.itemDoubleClicked.connect(reveal)
