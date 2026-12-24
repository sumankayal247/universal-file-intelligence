"""The main window: navigation, long-running work and every change to files."""

from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from PySide6.QtCore import QTimer
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QMainWindow,
    QProgressBar,
    QStackedWidget,
    QVBoxLayout,
)

from ufi.app import services
from ufi.app.bootstrap import AppContext
from ufi.app.config import save_preference
from ufi.app.usage_commands import human
from ufi.application.actions import Action, Plan
from ufi.application.storage import RootUsage, Storage
from ufi.domain.errors import UfiError
from ufi.domain.models import ScanStatus
from ufi.interfaces.desktop import theme
from ufi.interfaces.desktop.dialogs import Sheet, Toast
from ufi.interfaces.desktop.pages.assistants import AssistantsPage
from ufi.interfaces.desktop.pages.base import Page
from ufi.interfaces.desktop.pages.cleanup import CleanupPage
from ufi.interfaces.desktop.pages.duplicates import DuplicatesPage
from ufi.interfaces.desktop.pages.explore import ExplorePage
from ufi.interfaces.desktop.pages.history import HistoryPage
from ufi.interfaces.desktop.pages.home import HomePage
from ufi.interfaces.desktop.pages.organize import OrganizePage
from ufi.interfaces.desktop.pages.search import SearchPage
from ufi.interfaces.desktop.pages.settings import SettingsPage
from ufi.interfaces.desktop.tasks import Tasks, Work
from ufi.interfaces.desktop.widgets import (
    Backdrop,
    Card,
    Logo,
    NavButton,
    button,
    label,
    plural,
    row,
    shown,
)

# key, name in the sidebar, icon, explanation, screen
_PAGES: tuple[tuple[str, str, str, str, type[Page]], ...] = (
    ("home", "Home", "home", "Overview of your disk", HomePage),
    ("explore", "Storage map", "map", "See what takes up space", ExplorePage),
    ("duplicates", "Duplicates", "copies", "Files you have more than once", DuplicatesPage),
    ("cleanup", "Clean up", "broom", "Old and large files to review", CleanupPage),
    ("search", "Search", "search", "Find a file (Ctrl+F)", SearchPage),
    ("organize", "Organize", "folders", "Sort a folder into subfolders", OrganizePage),
    ("history", "History", "history", "Changes made, and undo", HistoryPage),
    ("assistants", "Assistants", "spark", "Connect an AI agent", AssistantsPage),
    ("settings", "Settings", "gear", "Appearance and folders", SettingsPage),
)


class MainWindow(QMainWindow):
    def __init__(self, context: AppContext) -> None:
        super().__init__()
        self.context = context
        self.roots: list[RootUsage] = []
        self.tasks = Tasks(context.paths.data_dir / "ufi.db", self.toast)
        self._job: Any = None  # the stop switch of the long job on show
        self._folders_done = 0
        self.setWindowTitle("Universal File Intelligence")
        self.resize(1200, 780)
        self.setMinimumSize(960, 640)

        self.backdrop = Backdrop()
        self.setCentralWidget(self.backdrop)
        outer = QHBoxLayout(self.backdrop)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.setSpacing(16)

        side = Card(spacing=4)
        side.setFixedWidth(212)
        side.body.setContentsMargins(10, 14, 10, 12)
        side.body.addLayout(row(Logo(), label("UFI", "big"), None))
        side.body.addSpacing(12)
        self.nav: dict[str, NavButton] = {}
        self.pages: dict[str, Page] = {}
        self.stack = QStackedWidget()
        for number, (key, name, icon, tip, _) in enumerate(_PAGES, start=1):
            entry = NavButton(name, icon, f"{tip} · Ctrl+{number}")
            entry.clicked.connect(self._opener(key))
            side.body.addWidget(entry)
            self.nav[key] = entry
            self._shortcut(f"Ctrl+{number}", self._opener(key))
        side.body.addStretch()
        side.body.addWidget(label("Looking at", "dim"))
        self.picker = QComboBox()
        self.picker.setAccessibleName("Folder being looked at")
        self.picker.setMinimumContentsLength(10)
        self.picker.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.picker.activated.connect(lambda _: self.refresh_page())
        side.body.addWidget(self.picker)
        add = button("+ Scan a folder…", self.choose_folder, "primary")
        add.setToolTip("Look at another folder (Ctrl+O)")
        side.body.addWidget(add)
        outer.addWidget(side)

        column = QVBoxLayout()
        column.setSpacing(12)
        for key, _, _, _, kind in _PAGES:
            page = kind(self)
            self.pages[key] = page
            self.stack.addWidget(page)
        column.addWidget(self.stack, 1)
        self.job_card = Card(spacing=6)
        self.job_text = label("")
        bar = QProgressBar()
        bar.setRange(0, 0)
        bar.setTextVisible(False)
        self.job_card.body.addLayout(row(self.job_text, None, button("Stop", self.stop_job)))
        self.job_card.body.addWidget(bar)
        self.job_card.hide()
        column.addWidget(self.job_card)
        outer.addLayout(column, 1)

        self.toaster = Toast(self)
        self._shortcut("Ctrl+F", lambda: self.go("search"))
        self._shortcut("Ctrl+O", self.choose_folder)
        self._shortcut("F5", self.refresh_page)
        self._shortcut("Ctrl+Q", self.close)

        self._tick = QTimer(self)
        self._tick.timeout.connect(self._progress)
        self._watch = QTimer(self)  # notices requests made by an assistant
        self._watch.timeout.connect(self._count_proposals)
        self._watch.start(4000)

        services.actions(context).recover()
        self.current = "home"
        self.nav["home"].setChecked(True)
        self.reload_roots()
        self._count_proposals()

    def _opener(self, key: str) -> Callable[[], None]:
        return lambda: self.go(key)

    def _shortcut(self, keys: str, call: Callable[[], object]) -> None:
        action = QAction(self)
        action.setShortcut(QKeySequence(keys))
        action.triggered.connect(lambda _=False: call())
        self.addAction(action)

    # Navigation

    @property
    def root(self) -> RootUsage | None:
        wanted = self.picker.currentData()
        return next((r for r in self.roots if str(r.path) == wanted), None)

    def go(self, key: str) -> None:
        self.current = key
        self.nav[key].setChecked(True)
        self.stack.setCurrentWidget(self.pages[key])
        self.refresh_page()

    def refresh_page(self) -> None:
        self.pages[self.current].refresh()

    def explore(self, folder: Path) -> None:
        page = self.pages["explore"]
        assert isinstance(page, ExplorePage)
        page.folder = folder
        self.go("explore")

    def review(self, key: str) -> None:
        page = self.pages["cleanup"]
        assert isinstance(page, CleanupPage)
        page.selected = key
        self.go("cleanup")

    def reload_roots(self, select: str | None = None) -> None:
        """Read the list of scanned folders, then redraw the screen on show."""
        select = select or self.picker.currentData()

        def load(db: Any, stop: Any) -> list[RootUsage]:
            return Storage(db).roots()

        def show(roots: list[RootUsage]) -> None:
            self.roots = roots
            self.picker.clear()
            for root in roots:
                self.picker.addItem(shown(root.path), str(root.path))
            index = self.picker.findData(select)
            if index < 0 and roots:
                home = str(Path.home())
                index = max(0, self.picker.findData(home))
            self.picker.setCurrentIndex(index)
            self.picker.setEnabled(bool(roots))
            self.refresh_page()

        self.tasks.run(load, show)

    # Messages

    def toast(
        self, text: str, action: str = "", callback: Callable[[], object] | None = None
    ) -> None:
        self.toaster.show_message(text, action, callback)

    def ask(
        self,
        title: str,
        message: str,
        details: Sequence[str],
        yes: str,
        on_yes: Callable[[], object],
        on_no: Callable[[], object] | None = None,
    ) -> Sheet:
        return Sheet(self, title, message, details, yes, on_yes, on_no)

    # Long jobs, one at a time

    def start_job(self, what: str, work: Work, done: Callable[[Any], None]) -> bool:
        if self._job is not None:
            self.toast("Please wait for the current job to finish, or press Stop.")
            return False

        def finished(result: Any) -> None:
            self._end_job()
            done(result)

        def failed(message: str) -> None:
            self._end_job()
            self.toast(message)

        self._job_name = what
        self._folders_done = 0
        self.job_text.setText(f"{what}…")
        self.job_card.show()
        self._job = self.tasks.run(work, finished, failed)
        self._tick.start(500)
        return True

    def stop_job(self) -> None:
        if self._job is not None:
            self._job.set()
            self.job_text.setText("Stopping…")

    def _end_job(self) -> None:
        self._job = None
        self._tick.stop()
        self.job_card.hide()

    def _progress(self) -> None:
        if self._job is not None and not self._job.is_set() and self._folders_done:
            self.job_text.setText(
                f"{self._job_name}… {plural(self._folders_done, 'folder')} so far"
            )

    # Looking at folders

    def choose_folder(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Choose a folder to look at",
                                                  str(Path.home()))  # fmt: skip
        if chosen:
            self.scan(Path(chosen))

    def scan(self, folder: Path) -> None:
        context = self.context

        def work(db: Any, stop: Callable[[], bool]) -> tuple[str, ScanStatus, int]:
            scanner = services.scanner(context, db)
            job = scanner.start(folder)

            def should_stop() -> bool:
                self._folders_done += 1  # asked once before each folder
                return stop()

            summary = scanner.run(job, should_stop=should_stop)
            return str(summary.root), summary.status, summary.errors

        def done(result: tuple[str, ScanStatus, int]) -> None:
            root, status, errors = result
            if status is ScanStatus.FAILED:
                self.toast(f"UFI could not read {shown(root)}. Check that you may open it.")
            elif status is ScanStatus.PAUSED:
                self.toast("Stopped. What was read so far is shown.")
            else:
                skipped = f" {plural(errors, 'folder')} could not be opened." if errors else ""
                self.toast(f"Finished looking at {shown(root)}.{skipped}")
            self.reload_roots(root)

        self.start_job(f"Looking through {shown(folder)}", work, done)

    def forget(self, root: Path) -> None:
        def work() -> None:
            try:
                services.scanner(self.context).forget(root)
            except UfiError as error:
                self.toast(str(error))
            self.reload_roots()

        self.ask("Forget this folder?",
                 f"UFI removes what it knows about {shown(root)}. Your files are not touched.",
                 [], "Forget", work)  # fmt: skip

    # Changing files: always plan, show, then do

    def move_to_bin(
        self,
        paths: Sequence[Path],
        keep: dict[Path, Path] | None = None,
        after: Callable[[set[Path]], object] | None = None,
    ) -> None:
        if not paths:
            return
        context, chosen = self.context, list(paths)
        title = (f"Moved {shown(chosen[0].name)} to the Bin" if len(chosen) == 1
                 else f"Moved {len(chosen)} files to the Bin")  # fmt: skip

        def plan(db: Any, stop: Any) -> Plan:
            return services.actions(context, db).plan_trash(chosen, title, keep)

        def show(result: Plan) -> None:
            self.confirm_plan(
                result, "Move to the Bin?",
                "The files go to your computer's Bin. They are not deleted, and you can undo. "
                "Space is freed only when you empty the Bin.",
                "Move to Bin", after)  # fmt: skip

        self.tasks.run(plan, show)

    def confirm_plan(
        self,
        plan: Plan,
        title: str,
        message: str,
        yes: str,
        after: Callable[[set[Path]], object] | None = None,
    ) -> None:
        refused = [f"Left alone: {shown(r.path)} — {r.reason}" for r in plan.refused]
        action = plan.action
        if action is None:
            self.ask("Nothing can be moved", "UFI leaves these files where they are:", refused,
                     "OK", lambda: None)  # fmt: skip
            return
        lines = [*refused, *(shown(item.source) for item in plan.items)]
        summary = f"{plural(action.count, 'file')} · {human(action.size)}. {message}"
        self.ask(title, summary, lines, yes,
                 lambda: self.apply_change(action.id, after),
                 lambda: self.decline(action.id, quiet=True))  # fmt: skip

    def apply_change(
        self, identifier: int, after: Callable[[set[Path]], object] | None = None
    ) -> None:
        context = self.context

        def work(db: Any, stop: Callable[[], bool]) -> tuple[Action, set[Path], list[str]]:
            actions = services.actions(context, db)
            done = actions.apply(identifier, stop)
            items = actions.items(identifier)
            if done.kind == "move":
                services.rescan(context, actions.roots(identifier), db)
            gone = {i.source for i in items if i.status == "done"}
            return done, gone, [i.error for i in items if i.error]

        def finished(result: tuple[Action, set[Path], list[str]]) -> None:
            done, gone, errors = result
            if not gone:
                self.toast(f"Nothing moved: {errors[0] if errors else 'stopped'}.")
            else:
                left = f" {len(errors)} left alone: {errors[0]}." if errors else ""
                where = " to the Bin" if done.kind == "trash" else ""
                self.toast(f"Moved {plural(len(gone), 'file')}{where}.{left}", "Undo",
                           lambda: self.undo(identifier))  # fmt: skip
            if after:
                after(gone)
            self.reload_roots()
            self._count_proposals()

        self.start_job("Moving files", work, finished)

    def undo(self, identifier: int) -> None:
        context = self.context

        def work(db: Any, stop: Any) -> Action:
            actions = services.actions(context, db)
            done = actions.undo(identifier)
            services.rescan(context, actions.roots(identifier), db)
            return done

        def finished(done: Action) -> None:
            self.toast("Everything is back where it was." if done.status == "undone" else
                       "Some files could not be put back. History shows why.")  # fmt: skip
            self.reload_roots()

        self.start_job("Putting files back", work, finished)

    def decline(self, identifier: int, quiet: bool = False) -> None:
        try:
            services.actions(self.context).reject(identifier)
        except UfiError as error:
            self.toast(str(error))
        if not quiet:
            self.refresh_page()
        self._count_proposals()

    def _count_proposals(self) -> None:
        def load(db: Any, stop: Any) -> int:
            query = ("SELECT count(*) FROM actions WHERE status = 'proposed'"
                     " AND source = 'assistant'")  # fmt: skip
            return int(db.execute(query).fetchone()[0])

        def show(count: int) -> None:
            entry = self.nav["history"]
            if count > entry.badge:
                self.toast("An assistant is asking for your approval.", "Review",
                           lambda: self.go("history"))  # fmt: skip
                if self.current == "history":
                    self.refresh_page()
            entry.badge = count
            entry.update()

        self.tasks.run(load, show)

    # Settings

    def save(self, key: str, value: Any) -> None:
        try:
            save_preference(self.context.paths.config_dir, key, value)
        except (UfiError, OSError) as error:
            self.toast(f"Could not save that: {error}")
            return
        stored = tuple(value) if isinstance(value, list) else value
        changed: dict[str, Any] = {key: stored}
        self.context.config = replace(self.context.config, **changed)

    def set_theme(self, choice: str) -> None:
        self.save("theme", choice)
        app = QApplication.instance()
        assert isinstance(app, QApplication)
        theme.apply(app, choice)
        self.backdrop.refresh()
        self.update()

    def closeEvent(self, event: QCloseEvent) -> None:
        self._watch.stop()
        self._tick.stop()
        self.tasks.shutdown()
        event.accept()
