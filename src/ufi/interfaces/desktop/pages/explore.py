"""The map: one folder at a time, boxes sized by what they hold."""

from pathlib import Path
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import QHBoxLayout, QMenu, QSplitter

from ufi.app.usage_commands import human
from ufi.application.storage import Item, Listing, Storage
from ufi.domain.categories import category
from ufi.interfaces.desktop.pages.base import Page, SelectionBar, add_file_menu, show_in_folder
from ufi.interfaces.desktop.widgets import (
    Card,
    FileList,
    Treemap,
    button,
    clear,
    label,
    plural,
    row,
    shown,
)

if TYPE_CHECKING:
    from ufi.interfaces.desktop.window import MainWindow


def _kind(item: Item) -> str:
    return "Folder" if item.kind == "dir" else category(item.name.encode("utf-8", "replace"))


class ExplorePage(Page):
    title = "Storage map"
    subtitle = "Bigger box, more space. Click a folder to step inside it."

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window)
        self.folder: Path | None = None
        self._items: list[Item] = []
        self.path_bar = QHBoxLayout()
        self.path_bar.setSpacing(2)
        self.summary = label("", "dim")
        self.back = button("← Back", self.up)
        self.body.addLayout(row(self.back, self.path_bar, None, self.summary))

        self.map = Treemap()
        self.map.opened.connect(self._open)
        self.map.up.connect(self.up)
        self.map.menu.connect(self._menu)
        map_card = Card()
        map_card.body.setContentsMargins(10, 10, 10, 10)
        map_card.body.addWidget(self.map)

        self.files = FileList(["Name", "Size", "Kind"])
        add_file_menu(self.files, window)
        self.files.itemClicked.connect(self._clicked)
        self.files.itemActivated.connect(lambda item, _: self._enter(item))
        list_card = Card()
        list_card.body.setContentsMargins(10, 10, 10, 10)
        list_card.body.addWidget(self.files)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setStyleSheet("QSplitter { background: transparent; }")
        split.setHandleWidth(12)
        split.addWidget(map_card)
        split.addWidget(list_card)
        split.setSizes([620, 400])
        self.body.addWidget(split, 1)
        self.bar = SelectionBar("Move to Bin…", self._bin_ticked)
        self.bar.watch(self.files)
        self.body.addWidget(self.bar)

    def open_folder(self, folder: Path) -> None:
        self.folder = folder
        self.refresh()

    def refresh(self) -> None:
        root = self.window_.root
        if root is None:
            self.folder = None
            self.map.set([])
            self.files.clear()
            self.summary.setText("Choose a folder to look at first (button on the left).")
            clear(self.path_bar)
            self.back.setEnabled(False)
            return
        if self.folder is None or not self.folder.is_relative_to(root.path):
            self.folder = root.path
        wanted = self.folder

        def load(db: Any, stop: Any) -> Listing:
            return Storage(db).children(wanted, 200)

        def gone(message: str) -> None:
            if wanted != root.path:
                self.open_folder(root.path)
            else:
                self.window_.toast(message)

        self.window_.tasks.run(load, self._show, gone)

    def _show(self, listing: Listing) -> None:
        root = self.window_.root
        if root is None or self.folder is None or listing.path != self.folder.resolve():
            return  # an answer for a folder the person has already left
        self._items = listing.items
        self.back.setEnabled(self.folder != root.path)
        clear(self.path_bar)
        chain = [root.path]
        for part in self.folder.relative_to(root.path).parts:
            chain.append(chain[-1] / part)
        for index, folder in enumerate(chain[-4:]):
            name = shown(folder) if folder == root.path else shown(folder.name)
            if index:
                self.path_bar.addWidget(label("›", "dim"))
            self.path_bar.addWidget(button(name, lambda f=folder: self.open_folder(f), "quiet"))
        self.summary.setText(f"{human(listing.size)} · {plural(listing.files, 'file')}")

        boxes = [(i.name, i.size, _kind(i), i.kind == "dir") for i in listing.items[:40]]
        rest = sum(i.size for i in listing.items[40:]) + listing.smaller_size
        if rest:
            boxes.append(("Smaller items", rest, "Other", False))
        self.map.set(boxes)

        self.files.blockSignals(True)
        self.files.clear()
        for item in listing.items:
            is_folder = item.kind == "dir"
            entry = self.files.add(
                [shown(item.name) + ("/" if is_folder else ""), human(item.size), _kind(item)],
                item.path, item.size)  # fmt: skip
            if item.kind != "file":
                # Only single files are moved from here, never a whole folder by one tick.
                entry.setData(0, Qt.ItemDataRole.CheckStateRole, None)
        if listing.smaller_count:
            self.files.add([plural(listing.smaller_count, "smaller item"),
                            human(listing.smaller_size), ""], None)  # fmt: skip
        self.files.blockSignals(False)
        self.files.ticked_changed.emit()

    def _clicked(self, entry: Any, column: int) -> None:
        if column:  # the first column holds the tick box
            self._enter(entry)

    def _enter(self, entry: Any) -> None:
        value = entry.data(0, Qt.ItemDataRole.UserRole)
        item = next((i for i in self._items if str(i.path) == value), None)
        if item and item.kind == "dir":
            self.open_folder(item.path)

    def _open(self, index: int) -> None:
        if index < len(self._items[:40]) and self._items[index].kind == "dir":
            self.open_folder(self._items[index].path)

    def _menu(self, index: int, point: QPointF) -> None:
        if index >= len(self._items[:40]):
            return
        item = self._items[index]
        menu = QMenu(self)
        if item.kind == "dir":
            menu.addAction("Look inside", lambda: self.open_folder(item.path))
        menu.addAction("Show in folder", lambda: show_in_folder(item.path))
        if item.kind == "file":
            menu.addSeparator()
            menu.addAction("Move to Bin…", lambda: self.window_.move_to_bin([item.path]))
        menu.exec(point.toPoint())

    def up(self) -> None:
        root = self.window_.root
        if root and self.folder and self.folder != root.path:
            self.open_folder(self.folder.parent)

    def _bin_ticked(self) -> None:
        self.window_.move_to_bin([path for path, _ in self.files.ticked()])
