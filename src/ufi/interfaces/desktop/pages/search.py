"""One box: type what you remember about the file."""

from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QHeaderView, QLineEdit, QWidget

from ufi.app.usage_commands import human
from ufi.application.extraction import Extraction, Report
from ufi.application.search import Hit, Search, parse
from ufi.interfaces.desktop.pages.base import Page, SelectionBar, add_file_menu
from ufi.interfaces.desktop.widgets import (
    Card,
    FileList,
    button,
    clear,
    label,
    plural,
    row,
    shown,
    when,
)

if TYPE_CHECKING:
    from ufi.interfaces.desktop.window import MainWindow

_EXAMPLES = ("videos larger than 500 MB", "photos from 2023", "pdf in Downloads",
             "documents not changed for 2 years", "big files")  # fmt: skip


class SearchPage(Page):
    title = "Search"
    subtitle = "Describe the file in everyday words: a name, a kind, a size or a date."

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window)
        self._asked = 0
        self.box = QLineEdit()
        self.box.setProperty("role", "search")
        self.box.setPlaceholderText('Try "holiday photos from 2023" or "budget"')
        self.box.setAccessibleName("Search your files")
        self.box.setClearButtonEnabled(True)
        self._typing = QTimer(self)
        self._typing.setSingleShot(True)
        self._typing.setInterval(250)
        self._typing.timeout.connect(self.search)
        self.box.textChanged.connect(lambda _: self._typing.start())
        self.box.returnPressed.connect(self.search)
        self.body.addWidget(self.box)
        examples: list[QWidget] = [
            button(e, lambda e=e: self.box.setText(e), "quiet") for e in _EXAMPLES
        ]
        # Two rows, so that nothing is cut off in a small window.
        self.body.addLayout(row(label("Examples:", "dim"), *examples[:3], None, spacing=4))
        self.body.addLayout(row(*examples[3:], None, spacing=4))
        self.chips = QHBoxLayout()
        self.body.addLayout(self.chips)

        card = Card()
        card.body.setContentsMargins(10, 10, 10, 10)
        self.files = FileList(["File", "Size", "Last changed", "Found in"])
        add_file_menu(self.files, window)
        header = self.files.header()
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        header.resizeSection(3, 200)
        card.body.addWidget(self.files)
        self.body.addWidget(card, 1)

        self.read = button("Read inside documents", self.read_contents)
        self.read.setToolTip("Lets search find words written inside text, Office and PDF files. "
                             "It stays on this computer.")  # fmt: skip
        hint = label("To search the words inside documents, read them once:", "dim")
        self.body.addLayout(row(hint, self.read, None))
        self.bar = SelectionBar("Move to Bin…", self._bin)
        self.bar.watch(self.files)
        self.body.addWidget(self.bar)

    def refresh(self) -> None:
        self.read.setEnabled(self.window_.root is not None)
        self.box.setFocus()
        self.search()

    def search(self) -> None:
        self._typing.stop()
        query = parse(self.box.text())
        self._asked += 1
        asked = self._asked

        def load(db: Any, stop: Any) -> list[Hit]:
            return Search(db).run(query, 500)

        def show(hits: list[Hit]) -> None:
            if asked != self._asked:
                return  # the person has typed more since
            clear(self.chips)
            if not query.empty:
                self.chips.addWidget(label("Looking for:", "dim"))
                for part in query.understood[:8]:
                    self.chips.addWidget(label(part, "chip"))
                self.chips.addStretch()
                found = plural(len(hits), "file") if len(hits) < 500 else "first 500"
                self.chips.addWidget(label(found, "dim"))
            self.files.blockSignals(True)
            self.files.clear()
            for hit in hits:
                where = {"content": " ".join(hit.snippet.split()), "name": "name", "filters": ""}
                self.files.add([shown(hit.path), human(hit.size), when(hit.mtime_ns),
                                shown(where[hit.matched])[:60]], hit.path, hit.size)  # fmt: skip
            self.files.blockSignals(False)
            self.files.ticked_changed.emit()

        self.window_.tasks.run(load, show)

    def read_contents(self) -> None:
        root = self.window_.root
        if root is None:
            return
        path = root.path

        def work(db: Any, stop: Any) -> Report:
            return Extraction(db).run(path, stop)

        def done(report: Report) -> None:
            stopped = "" if report.complete else " Stopped early; run again to continue."
            self.window_.toast(
                f"Read {plural(report.processed, 'file')}; {report.skipped:,} were already "
                f"read.{stopped}")  # fmt: skip
            self.search()

        self.window_.start_job("Reading inside documents", work, done)

    def _bin(self) -> None:
        self.window_.move_to_bin(
            [path for path, _ in self.files.ticked()], after=lambda _: self.search()
        )
