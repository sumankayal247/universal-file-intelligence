"""Messages drawn inside the window: a confirmation sheet and a passing notice."""

from collections.abc import Callable, Sequence

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QHBoxLayout, QPlainTextEdit, QVBoxLayout, QWidget

from ufi.interfaces.desktop.widgets import Card, button, label, row


class Sheet(QWidget):
    """A question in front of a dimmed window. Escape or clicking outside means no."""

    def __init__(
        self,
        window: QWidget,
        title: str,
        message: str,
        details: Sequence[str],
        yes: str,
        on_yes: Callable[[], object],
        on_no: Callable[[], object] | None = None,
    ) -> None:
        super().__init__(window)
        self._window, self._on_no = window, on_no
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.card = Card(strong=True, spacing=12)
        self.card.setFixedWidth(560)
        self.card.body.addWidget(label(title, "big", wrap=True))
        self.card.body.addWidget(label(message, wrap=True))
        if details:
            # Every line is there to read; nothing is approved unseen.
            listing = QPlainTextEdit("\n".join(details))
            listing.setReadOnly(True)
            listing.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
            listing.setTabChangesFocus(True)
            listing.setAccessibleName("Files concerned")
            listing.setFixedHeight(min(220, 22 * len(details) + 28))
            self.card.body.addWidget(listing)

        def accept() -> None:
            self.close_sheet()
            on_yes()

        self.no = button("Cancel", self.cancel)
        self.yes = button(yes, accept, "primary")
        self.card.body.addLayout(row(None, self.no, self.yes))

        outer = QVBoxLayout(self)
        middle = QHBoxLayout()
        middle.addStretch()
        middle.addWidget(self.card)
        middle.addStretch()
        outer.addStretch()
        outer.addLayout(middle)
        outer.addStretch()
        window.installEventFilter(self)
        self.setGeometry(window.rect())
        self.show()
        self.raise_()
        # The safe answer has the focus, so that a stray Enter changes nothing.
        self.no.setFocus()

    def close_sheet(self) -> None:
        self._window.removeEventFilter(self)
        self.hide()
        self.deleteLater()

    def cancel(self) -> None:
        self.close_sheet()
        if self._on_no:
            self._on_no()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Resize:
            self.setGeometry(self._window.rect())
        return False

    def paintEvent(self, event: QPaintEvent) -> None:
        QPainter(self).fillRect(self.rect(), QColor(5, 8, 20, 150))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self.card.geometry().contains(event.position().toPoint()):
            self.cancel()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.cancel()

    def focusNextPrevChild(self, next_child: bool) -> bool:
        # Keep Tab inside the question.
        other = self.yes if self.no.hasFocus() else self.no
        other.setFocus()
        return True


class Toast(Card):
    """A notice in the corner, with at most one thing to do about it."""

    def __init__(self, window: QWidget) -> None:
        super().__init__(strong=True)
        self.setParent(window)
        self._window = window
        self._text = label("", wrap=True)
        self._text.setMinimumWidth(280)
        self._action = button("", None, "primary")
        self._close = button("Dismiss", self.hide, "quiet")
        self._callback: Callable[[], object] | None = None
        self._action.clicked.connect(self._act)
        self.body.addWidget(self._text)
        self.body.addLayout(row(None, self._close, self._action))
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        window.installEventFilter(self)
        self.hide()

    def show_message(
        self, text: str, action: str = "", callback: Callable[[], object] | None = None
    ) -> None:
        self._text.setText(text)
        self._action.setVisible(bool(action))
        self._action.setText(action)
        self._callback = callback
        self.setFixedWidth(420)
        self.show()
        self.adjustSize()
        self._place()
        self.raise_()
        self._timer.start(15_000 if action else 8_000)

    def _act(self) -> None:
        self.hide()
        if self._callback:
            self._callback()

    def _place(self) -> None:
        parent = self._window
        self.move(parent.width() - self.width() - 24, parent.height() - self.height() - 24)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Resize and self.isVisible():
            self._place()
        return False
