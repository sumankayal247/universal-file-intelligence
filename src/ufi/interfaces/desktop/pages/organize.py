"""Sort the loose files of one folder into subfolders, with a preview first."""

from pathlib import Path
from typing import TYPE_CHECKING, Any

from PySide6.QtWidgets import QComboBox, QFileDialog, QTreeWidgetItem

from ufi.app import services
from ufi.application import organize
from ufi.application.actions import Plan
from ufi.interfaces.desktop.pages.base import Page
from ufi.interfaces.desktop.widgets import Card, FileList, button, label, plural, row, shown

if TYPE_CHECKING:
    from ufi.interfaces.desktop.window import MainWindow


class OrganizePage(Page):
    title = "Organize"
    subtitle = (
        "Sort the loose files of one folder into subfolders. You see the plan first, and "
        "one click puts everything back."
    )

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window)
        self.folder: Path | None = None
        self._moves: list[tuple[Path, Path]] = []
        self.folder_label = label("", "heading")
        self.scheme = QComboBox()
        for key, text in organize.SCHEMES.items():
            self.scheme.addItem(text, key)
        self.scheme.setAccessibleName("How to sort")
        self.scheme.currentIndexChanged.connect(lambda _: self._preview())
        setup = Card()
        setup.body.addLayout(row(label("Folder:", "dim"), self.folder_label,
                                 button("Change…", self._choose), None,
                                 label("Sort:", "dim"), self.scheme))  # fmt: skip
        self.body.addWidget(setup)
        card = Card()
        card.body.setContentsMargins(10, 10, 10, 10)
        self.files = FileList(["What would move"], checkable=False)
        self.files.setRootIsDecorated(True)
        card.body.addWidget(self.files)
        self.body.addWidget(card, 1)
        self.status = label("", "dim", wrap=True)
        self.apply = button("Organize these files…", self._apply, "primary")
        footer = row(self.status, self.apply)
        footer.setStretch(0, 1)
        self.body.addLayout(footer)

    def refresh(self) -> None:
        root = self.window_.root
        if root is None:
            self.folder = None
        elif self.folder is None or not self.folder.is_relative_to(root.path):
            downloads = root.path / "Downloads"
            self.folder = downloads if downloads.is_dir() else root.path
        self._preview()

    def _choose(self) -> None:
        root = self.window_.root
        if root is None:
            self.window_.toast("Choose a folder to look at first (button on the left).")
            return
        chosen = QFileDialog.getExistingDirectory(self, "Folder to organize", str(root.path))
        if chosen:
            self.folder = Path(chosen)
            self._preview()

    def _preview(self) -> None:
        self.files.clear()
        self._moves = []
        self.apply.setEnabled(False)
        if self.folder is None:
            self.folder_label.setText("—")
            self.status.setText("Choose a folder to look at first (button on the left).")
            return
        folder, scheme = self.folder, self.scheme.currentData()
        self.folder_label.setText(shown(folder))

        def load(db: Any, stop: Any) -> list[tuple[Path, Path]]:
            return organize.suggest(db, folder, scheme)

        def show(moves: list[tuple[Path, Path]]) -> None:
            if (folder, scheme) != (self.folder, self.scheme.currentData()):
                return
            self.files.clear()
            self._moves = moves
            groups: dict[Path, list[tuple[Path, Path]]] = {}
            for old, new in moves:
                groups.setdefault(new.parent, []).append((old, new))
            for target, members in sorted(groups.items()):
                name = shown(target.relative_to(folder.resolve()))
                head = QTreeWidgetItem([f"{name}/  ←  {plural(len(members), 'file')}"])
                self.files.addTopLevelItem(head)
                for old, new in members[:500]:
                    renamed = f"  (as {shown(new.name)})" if new.name != old.name else ""
                    self.files.add([shown(old.name) + renamed], old, parent=head)
                head.setExpanded(len(groups) <= 4)
            self.apply.setEnabled(bool(moves))
            self.status.setText(
                f"{plural(len(moves), 'file')} would move. Folders and hidden files stay."
                if moves else "There are no loose files here to organize.")  # fmt: skip

        def failed(message: str) -> None:
            self.status.setText(message)

        self.window_.tasks.run(load, show, failed)

    def _apply(self) -> None:
        moves, folder = self._moves, self.folder
        if not moves or folder is None:
            return

        def plan(db: Any, stop: Any) -> Plan:
            actions = services.actions(self.window_.context, db)
            return actions.plan_move(moves, f"Organized {folder.name}")

        self.window_.tasks.run(plan, lambda result: self.window_.confirm_plan(
            result, "Organize these files?",
            f"Files move into subfolders of {shown(folder)}. You can undo this from History.",
            "Organize"))  # fmt: skip
