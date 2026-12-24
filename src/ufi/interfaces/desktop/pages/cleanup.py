"""Files worth a second look, grouped by why."""

from typing import TYPE_CHECKING, Any

from PySide6.QtWidgets import QHBoxLayout

from ufi.app.usage_commands import human
from ufi.application.insights import Insight, insights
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


class CleanupPage(Page):
    title = "Clean up"
    subtitle = "Suggestions to review. Nothing is ticked for you, and nothing moves until you say."

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window)
        self.selected = ""
        self._found: list[Insight] = []
        self.tabs = QHBoxLayout()
        self.body.addLayout(self.tabs)
        self.reason = label("", "dim", wrap=True)
        self.tick_all = button("Tick all", lambda: self.files.tick_all(True), "quiet")
        self.untick = button("Untick all", lambda: self.files.tick_all(False), "quiet")
        line = row(self.reason, self.tick_all, self.untick)
        line.setStretch(0, 1)
        self.body.addLayout(line)
        card = Card()
        card.body.setContentsMargins(10, 10, 10, 10)
        self.files = FileList(["File", "Size", "Last changed"])
        add_file_menu(self.files, window)
        card.body.addWidget(self.files)
        self.body.addWidget(card, 1)
        self.bar = SelectionBar("Move to Bin…", self._bin)
        self.bar.watch(self.files)
        self.body.addWidget(self.bar)

    def select(self, key: str) -> None:
        self.selected = key
        self._fill()

    def refresh(self) -> None:
        def load(db: Any, stop: Any) -> list[Insight]:
            return insights(db, 500)

        self.window_.tasks.run(load, self._show)

    def _show(self, found: list[Insight]) -> None:
        self._found = found
        if self.selected not in {i.key for i in found}:
            self.selected = found[0].key if found else ""
        self._fill()

    def _fill(self) -> None:
        clear(self.tabs)
        current = None
        for insight in self._found:
            tab = button(f"{insight.title}\n{human(insight.size)} · {insight.count:,}",
                         lambda k=insight.key: self.select(k), "choice")  # fmt: skip
            tab.setCheckable(True)
            tab.setChecked(insight.key == self.selected)
            self.tabs.addWidget(tab)
            if insight.key == self.selected:
                current = insight
        self.tabs.addStretch()
        self.files.blockSignals(True)
        self.files.clear()
        if current:
            for file in current.files:
                self.files.add([shown(file.path), human(file.size), when(file.mtime_ns)],
                               file.path, file.size)  # fmt: skip
            more = current.count - len(current.files)
            extra = f" Showing the largest {len(current.files)}; {plural(more, 'more file')} " \
                    "not listed." if more else ""  # fmt: skip
            self.reason.setText(current.reason + extra)
        else:
            self.reason.setText(
                "Nothing to suggest. Look at a folder first, or you are already tidy.")  # fmt: skip
        self.files.blockSignals(False)
        self.files.ticked_changed.emit()
        self.tick_all.setEnabled(current is not None)
        self.untick.setEnabled(current is not None)

    def _bin(self) -> None:
        self.window_.move_to_bin([path for path, _ in self.files.ticked()])
