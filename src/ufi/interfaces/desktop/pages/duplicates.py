"""Identical files and look-alike pictures, with one copy of each always kept."""

from pathlib import Path
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import QCheckBox, QTreeWidgetItem

from ufi.app.usage_commands import human
from ufi.application.duplicates import Copy, Duplicates, Report
from ufi.infrastructure.hashing import images
from ufi.interfaces.desktop.pages.base import Page, SelectionBar, add_file_menu
from ufi.interfaces.desktop.thumbnails import SIDE, thumbnail
from ufi.interfaces.desktop.widgets import Card, FileList, button, label, plural, row, shown, when

if TYPE_CHECKING:
    from ufi.interfaces.desktop.window import MainWindow

_SHOWN_GROUPS = 200


class DuplicatesPage(Page):
    title = "Duplicates"
    subtitle = (
        "Find files you have more than once. The oldest copy of each is marked to keep; "
        "you decide about the rest."
    )

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window)
        self._groups: list[list[Path]] = []
        self._similar = False  # what the list on show holds, whatever the box says now
        self._below: Path | None = None
        self.pictures = QCheckBox("Find pictures that only look alike (slower)")
        if not images.available():
            self.pictures.setEnabled(False)
            self.pictures.setToolTip("This needs the optional Pillow package")
        self.start = button("Find duplicates", self.search, "primary")
        self.everything = button("Tick all extra copies", self._tick_extras)
        self.everything.hide()
        self.body.addLayout(row(self.start, self.pictures, None, self.everything))
        self.status = label("", "dim", wrap=True)
        self.body.addWidget(self.status)

        card = Card()
        card.body.setContentsMargins(10, 10, 10, 10)
        self.files = FileList(["Files", "Size", "Last changed"])
        self.files.setRootIsDecorated(True)
        self.files.setUniformRowHeights(False)
        self.files.setIconSize(QSize(SIDE // 2 + 12, SIDE // 2 + 12))
        add_file_menu(self.files, window, can_bin=False)
        card.body.addWidget(self.files)
        self.body.addWidget(card, 1)
        self.bar = SelectionBar("Move ticked to Bin…", self._bin)
        self.bar.watch(self.files)
        self.body.addWidget(self.bar)

    def refresh(self) -> None:
        root = self.window_.root
        self.start.setEnabled(root is not None)
        if self._below is not None and (root is None or root.path != self._below):
            self.files.clear()  # results for a folder no longer being looked at
            self._groups, self._below = [], None
            self.everything.hide()
            self.files.ticked_changed.emit()
        if root is None:
            self.status.setText("Choose a folder to look at first (button on the left).")
        elif not self._groups:
            self.status.setText(f"Will compare the files in {shown(root.path)}.")

    def search(self) -> None:
        root = self.window_.root
        if root is None:
            return
        similar, below = self.pictures.isChecked(), root.path

        def work(db: Any, stop: Any) -> tuple[Report, bool, dict[Path, Any]]:
            finder = Duplicates(db)
            if not similar:
                return finder.find(below, 1, stop), False, {}
            report = finder.similar_images(below, stop)
            previews: dict[Path, Any] = {}
            for group in report.groups[:_SHOWN_GROUPS]:
                for file in group.files:
                    if len(previews) < 600 and not stop():
                        previews[file.path] = thumbnail(file.path)
            return report, True, previews

        def done(result: tuple[Report, bool, dict[Path, Any]]) -> None:
            self._below = below
            self._show(result)

        self.window_.start_job("Comparing files", work, done)

    def _show(self, result: tuple[Report, bool, dict[Path, Any]]) -> None:
        report, similar, previews = result
        self.files.blockSignals(True)
        self.files.clear()
        self._groups, self._similar = [], similar
        for group in report.groups[:_SHOWN_GROUPS]:
            if similar:
                copies: list[Copy] = sorted(group.files, key=lambda f: -f.size)
                head = f"{plural(len(copies), 'picture')}, {group.confidence} alike"
                size = sum(f.size for f in copies)
            else:
                copies = sorted(group.files, key=lambda f: (f.path != group.oldest, str(f.path)))
                head = f"{len(copies)} identical copies of {shown(copies[0].path.name)}"
                size = group.wasted
            parent = QTreeWidgetItem([head, human(size) + ("" if similar else " extra"), ""])
            self.files.addTopLevelItem(parent)
            for number, copy in enumerate(copies):
                note = "" if similar or number else "   ← suggested to keep"
                item = self.files.add(
                    [shown(copy.path) + note, human(copy.size), when(copy.mtime_ns)],
                    copy.path, copy.size, parent=parent)  # fmt: skip
                if preview := previews.get(copy.path):
                    data, width, height = preview
                    picture = QImage(data, width, height, QImage.Format.Format_RGBA8888)
                    item.setIcon(0, QIcon(QPixmap.fromImage(picture.copy())))
            parent.setExpanded(True)
            self._groups.append([copy.path for copy in copies])
        self.files.blockSignals(False)
        self.files.ticked_changed.emit()
        self.everything.setVisible(bool(self._groups) and not similar)

        if not report.groups:
            text = "No duplicates found. " if not similar else "No look-alike pictures found. "
        elif similar:
            text = (f"{plural(len(report.groups), 'set')} of look-alike pictures. They are NOT "
                    "identical, so look before you move any. ")  # fmt: skip
        else:
            wasted = sum(group.wasted for group in report.groups)
            text = (
                f"{plural(len(report.groups), 'set')} of duplicates, {human(wasted)} taken by "
                "extra copies. A copy can still be needed by a program or project. "
            )
        if len(report.groups) > _SHOWN_GROUPS:
            text += f"Showing the {_SHOWN_GROUPS} largest. "
        if report.errors:
            text += f"{plural(len(report.errors), 'file')} could not be read. "
        if not report.complete:
            text += "Stopped early; run it again to continue."
        self.status.setText(text)

    def _tick_extras(self) -> None:
        self.files.blockSignals(True)
        for index in range(self.files.topLevelItemCount()):
            parent = self.files.topLevelItem(index)
            assert parent is not None
            for number in range(parent.childCount()):
                state = Qt.CheckState.Checked if number else Qt.CheckState.Unchecked
                child = parent.child(number)
                assert child is not None
                child.setCheckState(0, state)
        self.files.blockSignals(False)
        self.files.ticked_changed.emit()

    def _bin(self) -> None:
        chosen = {path for path, _ in self.files.ticked()}
        keep: dict[Path, Path] = {}
        for group in self._groups:
            spared = [path for path in group if path not in chosen]
            if not spared:
                self.window_.toast(
                    f"Leave at least one copy of {shown(group[0].name)} unticked, "
                    "so it is not lost."
                )
                return
            if not self._similar:
                keep.update({path: spared[0] for path in group if path in chosen})
        ordered = [path for group in self._groups for path in group if path in chosen]
        self.window_.move_to_bin(ordered, keep=keep, after=self._drop)

    def _drop(self, gone: set[Path]) -> None:
        """Take moved files out of the list without comparing everything again."""
        for index in reversed(range(self.files.topLevelItemCount())):
            parent = self.files.topLevelItem(index)
            assert parent is not None
            for number in reversed(range(parent.childCount())):
                child = parent.child(number)
                assert child is not None
                if Path(child.data(0, Qt.ItemDataRole.UserRole)) in gone:
                    parent.takeChild(number)
            if parent.childCount() < 2:
                self.files.takeTopLevelItem(index)
        self._groups = [left for g in self._groups
                        if len(left := [p for p in g if p not in gone]) > 1]  # fmt: skip
        self.files.ticked_changed.emit()
