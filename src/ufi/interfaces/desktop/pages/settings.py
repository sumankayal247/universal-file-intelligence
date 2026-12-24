"""Look, folders and privacy."""

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QComboBox, QLineEdit

from ufi import __version__
from ufi.app.usage_commands import human
from ufi.interfaces.desktop.pages.base import Page
from ufi.interfaces.desktop.widgets import Card, button, clear, label, row, shown

if TYPE_CHECKING:
    from ufi.interfaces.desktop.window import MainWindow


class SettingsPage(Page):
    title = "Settings"
    subtitle = "Changes are saved as you make them."

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window, scroll=True)
        look = Card("Appearance")
        self.theme = QComboBox()
        for key, text in (("system", "Match my computer"), ("dark", "Dark"), ("light", "Light")):
            self.theme.addItem(text, key)
        self.theme.setAccessibleName("Theme")
        self.theme.activated.connect(lambda _: self.window_.set_theme(self.theme.currentData()))
        look.body.addLayout(row(label("Theme"), self.theme, None))
        self.body.addWidget(look)

        self.folders = Card("Folders UFI knows about")
        self.body.addWidget(self.folders)

        skip = Card("Folders to skip")
        skip.body.addWidget(label(
            "A folder name (node_modules) or a full path. Skipped folders are left out the "
            "next time you look.", "dim", wrap=True))  # fmt: skip
        self.skip = QLineEdit()
        self.skip.setPlaceholderText("node_modules")
        self.skip.setAccessibleName("Folder to skip")
        self.skip.returnPressed.connect(self._add_skip)
        skip.body.addLayout(row(self.skip, button("Add", self._add_skip)))
        self.skipped = Card()
        skip.body.addWidget(self.skipped)
        self.body.addWidget(skip)

        about = Card("Privacy and about")
        about.body.addWidget(label(
            "No account, no internet connection, no telemetry. The index of your files stays "
            "on this computer:", wrap=True))  # fmt: skip
        about.body.addWidget(label(shown(window.context.paths.data_dir), "dim"))
        about.body.addWidget(
            label(f"Universal File Intelligence {__version__} · Apache-2.0", "dim")
        )
        self.body.addWidget(about)
        self.body.addStretch()

    def refresh(self) -> None:
        config = self.window_.context.config
        self.theme.setCurrentIndex(self.theme.findData(config.theme))
        clear(self.folders.body)
        self.folders.body.addWidget(label("Folders UFI knows about", "heading"))
        if not self.window_.roots:
            self.folders.body.addWidget(label("None yet.", "dim"))
        for root in self.window_.roots:
            self.folders.body.addLayout(row(
                label(shown(root.path)), label(human(root.size), "dim"), None,
                button("Look again", lambda p=root.path: self.window_.scan(p)),
                button("Forget", lambda p=root.path: self.window_.forget(p), "quiet")))  # fmt: skip
        clear(self.skipped.body)
        self.skipped.setVisible(bool(config.scan_exclude))
        for name in config.scan_exclude:
            self.skipped.body.addLayout(row(
                label(shown(name)), None,
                button("Remove", lambda n=name: self._remove_skip(n), "quiet")))  # fmt: skip

    def _add_skip(self) -> None:
        name = self.skip.text().strip()
        current = list(self.window_.context.config.scan_exclude)
        if name and name not in current:
            self.window_.save("scan_exclude", [*current, name])
        self.skip.clear()
        self.refresh()

    def _remove_skip(self, name: str) -> None:
        current = self.window_.context.config.scan_exclude
        self.window_.save("scan_exclude", [n for n in current if n != name])
        self.refresh()
