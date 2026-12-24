"""Everything UFI changed, what an assistant proposed, and the way back."""

from typing import TYPE_CHECKING, Any

from ufi.app import services
from ufi.app.usage_commands import human
from ufi.application.actions import Action, Item
from ufi.interfaces.desktop.pages.base import Page
from ufi.interfaces.desktop.widgets import Card, button, clear, label, plural, row, shown

if TYPE_CHECKING:
    from ufi.interfaces.desktop.window import MainWindow

_STATUS = {
    "proposed": "Waiting for your approval", "applying": "Interrupted", "done": "✓ Done",
    "partial": "! Partly done", "failed": "✗ Nothing moved", "undone": "↩ Undone",
    "rejected": "Declined",
}  # fmt: skip


class HistoryPage(Page):
    title = "History"
    subtitle = "Every change UFI made, with a way back. Requests from assistants wait here."

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window, scroll=True)

    def refresh(self) -> None:
        context = self.window_.context

        def load(db: Any, stop: Any) -> list[tuple[Action, list[Item]]]:
            actions = services.actions(context, db)
            found = [a for a in actions.history(50) if not (
                a.status == "rejected" and a.source == "you")]  # fmt: skip
            return [(a, actions.items(a.id)) for a in found]

        self.window_.tasks.run(load, self._show)

    def _show(self, found: list[tuple[Action, list[Item]]]) -> None:
        clear(self.body)
        if not found:
            card = Card("Nothing has been changed yet")
            card.body.addWidget(label(
                "When you move files to the Bin or organize a folder, it is listed here and "
                "can be undone.", "dim", wrap=True))  # fmt: skip
            self.body.addWidget(card)
        found.sort(key=lambda pair: (pair[0].status != "proposed", -pair[0].id))
        for action, items in found:
            who = " · asked by an assistant" if action.source == "assistant" else ""
            card = Card(spacing=6)
            card.body.addLayout(row(label(action.title, "heading", wrap=True), None,
                                    label(_STATUS[action.status], "chip")))  # fmt: skip
            where = "to the Bin" if action.kind == "trash" else "to new folders"
            card.body.addWidget(label(
                f"{plural(action.count, 'file')} {where} · {human(action.size)} · "
                f"{action.created_at[:16]} UTC{who}", "dim", wrap=True))  # fmt: skip
            for item in items[: 8 if action.status == "proposed" else 3]:
                note = f" — {item.error}" if item.error else ""
                card.body.addWidget(label(shown(item.source) + note, "dim", wrap=True))
            if len(items) > 3:
                card.body.addWidget(button(
                    f"Show all {len(items)} files",
                    lambda a=action, i=items: self._details(a, i), "quiet"))  # fmt: skip
            buttons = []
            if action.status == "proposed":
                buttons = [button("Decline", lambda a=action: self.window_.decline(a.id)),
                           button("Review and approve…",
                                  lambda a=action, i=items: self._approve(a, i),
                                  "primary")]  # fmt: skip
            elif action.status in ("done", "partial", "applying"):
                buttons = [button("Undo", lambda a=action: self.window_.undo(a.id))]
            if buttons:
                card.body.addLayout(row(None, *buttons))
            self.body.addWidget(card)
        self.body.addStretch()

    def _details(self, action: Action, items: list[Item]) -> None:
        self.window_.ask(action.title, "Files in this change:",
                         [shown(i.source) + (f" — {i.error}" if i.error else "") for i in items],
                         "Close", lambda: None)  # fmt: skip

    def _approve(self, action: Action, items: list[Item]) -> None:
        where = "moved to the Bin" if action.kind == "trash" else "moved"
        self.window_.ask(
            "Approve this change?",
            f"“{action.title}” — {plural(action.count, 'file')} ({human(action.size)}) will be "
            f"{where}. Check the list; you can undo afterwards.",
            [shown(i.source) + (f"  (keeping {shown(i.keep)})" if i.keep else "") for i in items],
            "Approve", lambda: self.window_.apply_change(action.id))  # fmt: skip
