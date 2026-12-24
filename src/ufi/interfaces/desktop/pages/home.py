"""The first screen: what is on the disk, and where to look next."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from PySide6.QtWidgets import QGridLayout, QVBoxLayout

from ufi.app.usage_commands import human
from ufi.application.insights import Insight, insights
from ufi.application.storage import Listing, RootUsage, Storage
from ufi.interfaces.desktop import theme
from ufi.interfaces.desktop.pages.base import Page
from ufi.interfaces.desktop.widgets import (
    Card,
    Dot,
    Ring,
    SegmentBar,
    button,
    clear,
    label,
    plural,
    row,
    shown,
)

if TYPE_CHECKING:
    from ufi.interfaces.desktop.window import MainWindow


@dataclass
class _Overview:
    root: RootUsage
    kinds: list[tuple[str, int, int]]
    top: Listing
    found: list[Insight]


class HomePage(Page):
    title = "Home"
    subtitle = "What is on your computer, at a glance. Everything stays on this machine."

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window, scroll=True)

    def refresh(self) -> None:
        root = self.window_.root
        if root is None:
            self._welcome()
            return
        wanted = root.path

        def load(db: Any, stop: Any) -> _Overview | None:
            storage = Storage(db)
            usage = next((r for r in storage.roots() if r.path == wanted), None)
            if usage is None:
                return None
            kinds, _ = storage.types(wanted)
            return _Overview(usage, kinds, storage.children(wanted, 6), insights(db, 1))

        self.window_.tasks.run(load, self._show)

    def _welcome(self) -> None:
        clear(self.body)
        card = Card(spacing=14)
        card.body.setContentsMargins(36, 32, 36, 32)
        card.body.addWidget(label("See what is filling your computer", "title", wrap=True))
        card.body.addWidget(label(
            "Choose a folder to look at. UFI only reads while looking: nothing is changed, "
            "moved or sent anywhere.", wrap=True))  # fmt: skip
        home = Path.home()
        choices = [button("Look at my Home folder", lambda: self.window_.scan(home), "primary")]
        for name in ("Downloads", "Documents", "Pictures"):
            folder = home / name
            if folder.is_dir():
                choices.append(button(name, lambda f=folder: self.window_.scan(f)))
        choices.append(button("Choose another folder…", self.window_.choose_folder))
        card.body.addLayout(row(*choices, None))
        self.body.addWidget(card)

        steps = QGridLayout()
        steps.setSpacing(12)
        for column, (head, text) in enumerate((
            ("1. Look", "A map shows which folders and files take the most room."),
            ("2. Review", "Find identical copies, old downloads and forgotten big files."),
            ("3. Tidy safely", "Files go to the Bin only when you say so, and you can undo."),
        )):  # fmt: skip
            step = Card(head)
            step.body.addWidget(label(text, "dim", wrap=True))
            step.body.addStretch()
            steps.addWidget(step, 0, column)
            steps.setColumnStretch(column, 1)
        self.body.addLayout(steps)
        self.body.addStretch()

    def _show(self, data: _Overview | None) -> None:
        if data is None:
            self._welcome()
            return
        clear(self.body)
        root = data.root
        grid = QGridLayout()
        grid.setSpacing(12)

        disk = Card("This drive")
        ring = Ring()
        ring.set(root.disk_used, root.disk_total)
        disk.body.addWidget(ring, 1)
        free = "This drive is not connected right now"
        if root.disk_total:
            free = f"{human(root.disk_free)} free of {human(root.disk_total)}"
        disk.body.addWidget(label(free, "dim", wrap=True))
        grid.addWidget(disk, 0, 0)

        kinds = Card(f"{shown(root.path)} · {human(root.size)} in {plural(root.files, 'file')}")
        bar = SegmentBar()
        bar.set([(name, size) for name, size, _ in data.kinds])
        kinds.body.addWidget(bar)
        legend = QGridLayout()
        legend.setHorizontalSpacing(18)
        for index, (name, size, count) in enumerate(data.kinds):
            dot = Dot(theme.KIND_COLORS.get(name, "#8b93a7"))
            amount = label(f"{human(size)} · {plural(count, 'file')}", "dim")
            line = row(dot, label(name), amount, None, spacing=7)
            legend.addLayout(line, index // 2, index % 2)
        kinds.body.addLayout(legend)
        kinds.body.addStretch()
        state = "" if root.complete else " The last look did not finish, so some may be missing."
        seen = label(f"Looked at {root.scanned_at[:16]} UTC.{state}", "dim", wrap=True)
        again = button("Look again", lambda: self.window_.scan(root.path))
        footer = row(seen, again)
        footer.setStretch(0, 1)
        kinds.body.addLayout(footer)
        grid.addWidget(kinds, 0, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 2)
        self.body.addLayout(grid)

        lower = QGridLayout()
        lower.setSpacing(12)
        biggest = Card("Where the space goes")
        for item in data.top.items:
            share = item.size / data.top.size if data.top.size else 0
            name = item.name + ("/" if item.kind == "dir" else "")
            open_ = button(name, lambda p=item.path, k=item.kind: self.window_.explore(
                p if k == "dir" else p.parent), "quiet")  # fmt: skip
            open_.setStyleSheet("text-align: left; padding: 4px 6px;")
            biggest.body.addLayout(row(open_, None, label(
                f"{human(item.size)} · {share:.0%}", "dim")))  # fmt: skip
        biggest.body.addStretch()
        biggest.body.addLayout(row(None, button("Open the map", lambda: self.window_.explore(
            root.path), "primary")))  # fmt: skip
        lower.addWidget(biggest, 0, 0)

        review = QVBoxLayout()
        review.setSpacing(12)
        copies = Card("Identical copies")
        copies.body.addWidget(label("Find files you have more than once.", "dim", wrap=True))
        copies.body.addLayout(row(None, button("Find duplicates", lambda: self.window_.go(
            "duplicates"))))  # fmt: skip
        review.addWidget(copies)
        for insight in data.found[:3]:
            card = Card(f"{insight.title} · {human(insight.size)}", spacing=6)
            why = f"{plural(insight.count, 'file')}. {insight.reason}"
            card.body.addWidget(label(why, "dim", wrap=True))
            card.body.addLayout(row(None, button("Review", lambda k=insight.key:
                                                 self.window_.review(k))))  # fmt: skip
            review.addWidget(card)
        review.addStretch()
        lower.addLayout(review, 0, 1)
        lower.setColumnStretch(0, 1)
        lower.setColumnStretch(1, 1)
        self.body.addLayout(lower)
        self.body.addStretch()
