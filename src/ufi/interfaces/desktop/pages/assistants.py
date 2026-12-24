"""Let an AI agent on this computer help, on terms the person chooses."""

import json
import shutil
import sys
from typing import TYPE_CHECKING

from PySide6.QtGui import QGuiApplication

from ufi.interfaces.desktop.pages.base import Page
from ufi.interfaces.desktop.widgets import Card, button, label, row

if TYPE_CHECKING:
    from ufi.interfaces.desktop.window import MainWindow

_CHOICES = (
    ("off", "Off", "No assistant can see anything. This is the default."),
    ("read", "Look only",
     "It can search and see names, sizes, types and duplicates. Search results can include "
     "short extracts from documents you have had UFI read."),
    ("propose", "Look and suggest",
     "It can also suggest moving files to the Bin. Nothing moves until you approve it."),
)  # fmt: skip


def _command() -> list[str]:
    if getattr(sys, "frozen", False):
        return [shutil.which("ufi") or sys.executable, "mcp"]
    found = shutil.which("ufi")
    return [found, "mcp"] if found else [sys.executable, "-m", "ufi", "mcp"]


class AssistantsPage(Page):
    title = "Assistants"
    subtitle = (
        "Optional. Connect an AI agent that runs on your computer, using the Model Context "
        "Protocol. UFI itself contains no AI and sends nothing anywhere."
    )

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window, scroll=True)
        choice = Card("What may an assistant do?")
        self.buttons = {}
        for key, name, text in _CHOICES:
            option = button(f"{name}\n{text}", lambda k=key: self._choose(k), "choice")
            option.setCheckable(True)
            self.buttons[key] = option
            choice.body.addWidget(option)
        choice.body.addWidget(label(
            "An assistant may pass what it sees to the service that powers it. Check its "
            "privacy terms before you turn this on.", "dim", wrap=True))  # fmt: skip
        self.body.addWidget(choice)

        setup = Card("Connect your assistant")
        command = _command()
        self._json = json.dumps(
            {"mcpServers": {"ufi": {"command": command[0], "args": command[1:]}}}, indent=2
        )
        setup.body.addWidget(label("Add this to your assistant's MCP settings:", "dim"))
        setup.body.addWidget(label(self._json))
        setup.body.addLayout(row(None, button("Copy", self._copy, "primary")))
        self.body.addWidget(setup)
        self.body.addStretch()

    def refresh(self) -> None:
        for key, option in self.buttons.items():
            option.setChecked(key == self.window_.context.config.agent_access)

    def _choose(self, key: str) -> None:
        self.window_.save("agent_access", key)
        self.refresh()

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(self._json)
        self.window_.toast("Copied. Paste it into your assistant's settings.")
