"""The glass building blocks: backdrop, cards, icons, rings, bars, treemap and lists."""

from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QRadialGradient,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QPushButton,
    QSizePolicy,
    QToolTip,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ufi.app.usage_commands import human
from ufi.interfaces.desktop import theme


def shown(path: Path | str) -> str:
    """A path as readable text, with the home folder written as ~."""
    text = str(path).encode("utf-8", "surrogateescape").decode("utf-8", "replace")
    home = str(Path.home())
    if text == home or text.startswith(home + "/"):
        text = "~" + text[len(home) :]
    return "".join(c if c.isprintable() else "�" for c in text)


def when(mtime_ns: int) -> str:
    try:
        return datetime.fromtimestamp(mtime_ns / 10**9).strftime("%d %b %Y")
    except (OverflowError, OSError, ValueError):
        return "unknown date"


def plural(count: int, word: str) -> str:
    return f"{count:,} {word}{'' if count == 1 else 's'}"


def label(text: str, role: str = "", wrap: bool = False) -> QLabel:
    widget = QLabel()
    # Names come from the disk and from inside files; never read them as rich text.
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setText(text)
    if role:
        widget.setProperty("role", role)
    widget.setWordWrap(wrap)
    return widget


def button(text: str, on_click: Callable[..., object] | None = None, kind: str = "") -> QPushButton:
    widget = QPushButton(text.replace("&", "&&"))
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    if kind:
        widget.setProperty("kind", kind)
    if on_click:
        widget.clicked.connect(lambda _=False: on_click())
    return widget


def row(*items: QWidget | QLayout | None, spacing: int = 10) -> QHBoxLayout:
    """Widgets side by side; None pushes what follows to the far end."""
    layout = QHBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    for item in items:
        if item is None:
            layout.addStretch()
        elif isinstance(item, QLayout):
            layout.addLayout(item)
        else:
            layout.addWidget(item)
    return layout


def clear(layout: QLayout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        assert item is not None
        if widget := item.widget():
            widget.hide()
            widget.deleteLater()
        elif inner := item.layout():
            clear(inner)


class Backdrop(QWidget):
    """The window's background: a gradient with soft colour for the glass to sit on."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._cache = QPixmap()

    def refresh(self) -> None:
        self._cache = QPixmap()
        self.update()

    def resizeEvent(self, event: QResizeEvent) -> None:
        self._cache = QPixmap()

    def paintEvent(self, event: QPaintEvent) -> None:
        if self._cache.size() != self.size():
            self._cache = QPixmap(self.size())
            painter = QPainter(self._cache)
            t, w, h = theme.current, self.width(), self.height()
            gradient = QLinearGradient(0, 0, w, h)
            gradient.setColorAt(0, QColor(t.base[0]))
            gradient.setColorAt(1, QColor(t.base[1]))
            painter.fillRect(self.rect(), gradient)
            spots = ((0.08, 0.05, 0.55), (0.95, 0.2, 0.5), (0.6, 1.05, 0.6))
            for tint, (x, y, size) in zip(t.glows, spots, strict=True):
                glow = QRadialGradient(QPointF(w * x, h * y), max(w, h) * size)
                inner, outer = QColor(tint), QColor(tint)
                inner.setAlpha(105 if t.dark else 120)
                outer.setAlpha(0)
                glow.setColorAt(0, inner)
                glow.setColorAt(1, outer)
                painter.fillRect(self.rect(), glow)
            painter.end()
        QPainter(self).drawPixmap(0, 0, self._cache)


def paint_glass(painter: QPainter, rect: QRectF, radius: float = 18, strong: bool = False) -> None:
    t = theme.current
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
    fill = theme.color(t.glass)
    if strong:
        fill = QColor(t.popup)
        fill.setAlpha(244)
    painter.fillPath(path, fill)
    sheen = QLinearGradient(rect.topLeft(), rect.bottomRight())
    bright = theme.color(t.glass_edge)
    faint = QColor(bright)
    faint.setAlpha(max(8, bright.alpha() // 4))
    sheen.setColorAt(0, bright)
    sheen.setColorAt(0.5, faint)
    sheen.setColorAt(1, bright if not t.dark else faint)
    painter.setPen(QPen(sheen, 1))
    painter.drawPath(path)


class Card(QFrame):
    """A frosted panel."""

    def __init__(self, title: str = "", strong: bool = False, spacing: int = 10) -> None:
        super().__init__()
        self._strong = strong
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(18, 16, 18, 16)
        self.body.setSpacing(spacing)
        if title:
            self.body.addWidget(label(title, "heading"))

    def paintEvent(self, event: QPaintEvent) -> None:
        paint_glass(QPainter(self), QRectF(self.rect()), strong=self._strong)


def icon_path(name: str) -> QPainterPath:
    """Line icons drawn on a 20 by 20 grid, so that no image files are needed."""
    p = QPainterPath()

    def line(*points: tuple[float, float]) -> None:
        p.moveTo(*points[0])
        for point in points[1:]:
            p.lineTo(*point)

    if name == "home":
        line((3, 9), (10, 3), (17, 9))
        line((5, 8), (5, 17), (15, 17), (15, 8))
        line((8.5, 17), (8.5, 12), (11.5, 12), (11.5, 17))
    elif name == "map":
        for rect in ((3, 3, 7, 14), (12, 3, 5, 6), (12, 11, 5, 6)):
            p.addRoundedRect(QRectF(*rect), 1.5, 1.5)
    elif name == "copies":
        p.addRoundedRect(QRectF(3, 6, 10, 11), 2, 2)
        line((7, 6), (7, 3), (17, 3), (17, 14), (13, 14))
    elif name == "broom":
        line((16, 3), (10, 9))
        line((7, 8), (12, 13), (8, 17), (3, 12), (7, 8))
        line((5, 14), (8, 11))
    elif name == "search":
        p.addEllipse(QRectF(3, 3, 10, 10))
        line((11.5, 11.5), (17, 17))
    elif name == "folders":
        line((3, 16), (3, 5), (8, 5), (10, 7), (17, 7), (17, 16), (3, 16))
        line((7, 11.5), (13, 11.5))
    elif name == "history":
        p.addEllipse(QRectF(3, 3, 14, 14))
        line((10, 6), (10, 10), (13, 12))
    elif name == "spark":
        line((10, 2), (12, 8), (18, 10), (12, 12), (10, 18), (8, 12), (2, 10), (8, 8), (10, 2))
    elif name == "gear":
        p.addEllipse(QRectF(7, 7, 6, 6))
        for a, b in (((10, 2), (10, 5)), ((10, 15), (10, 18)), ((2, 10), (5, 10)),
                     ((15, 10), (18, 10)), ((4.5, 4.5), (6.5, 6.5)), ((13.5, 13.5), (15.5, 15.5)),
                     ((15.5, 4.5), (13.5, 6.5)), ((6.5, 13.5), (4.5, 15.5))):  # fmt: skip
            line(a, b)
    elif name == "logo":
        line((10, 2), (17, 6), (17, 14), (10, 18), (3, 14), (3, 6), (10, 2))
        line((3, 6), (10, 10), (17, 6))
        line((10, 10), (10, 18))
    return p


def draw_icon(painter: QPainter, name: str, rect: QRectF, tint: QColor, width: float = 1.6) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(rect.topLeft())
    painter.scale(rect.width() / 20, rect.height() / 20)
    painter.setPen(QPen(tint, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                        Qt.PenJoinStyle.RoundJoin))  # fmt: skip
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(icon_path(name))
    painter.restore()


class NavButton(QPushButton):
    def __init__(self, text: str, icon: str, tip: str) -> None:
        super().__init__(text)
        self._icon, self.badge = icon, 0
        self.setProperty("kind", "nav")
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tip)
        self.setMinimumHeight(40)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        t = theme.current
        painter = QPainter(self)
        tint = QColor(t.accent2 if self.isChecked() else t.dim)
        draw_icon(painter, self._icon, QRectF(14, (self.height() - 18) / 2, 18, 18), tint)
        if self.badge:
            box = QRectF(self.width() - 32, (self.height() - 20) / 2, 22, 20)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(t.accent))
            painter.drawRoundedRect(box, 10, 10)
            painter.setPen(QColor(t.on_accent))
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, str(min(self.badge, 99)))


class Logo(QWidget):
    def __init__(self, size: int = 30) -> None:
        super().__init__()
        self.setFixedSize(size, size)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        draw_icon(painter, "logo", QRectF(self.rect()), QColor(theme.current.accent2), 1.4)


class Ring(QWidget):
    """How full a disk is, with the figure written in the middle."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(150, 150)
        self._used = 0.0

    def set(self, used: int, total: int) -> None:
        self._used = used / total if total else 0.0
        self.setAccessibleName(f"disk {self._used:.0%} full")
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        t = theme.current
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height()) - 18
        box = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)
        track = QColor(t.dim)
        track.setAlpha(55)
        painter.setPen(QPen(track, 13, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawEllipse(box)
        tint = QColor(t.warn if self._used > 0.9 else t.accent)
        painter.setPen(QPen(tint, 13, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(box, 90 * 16, -int(self._used * 360 * 16))
        painter.setPen(QColor(t.text))
        font = painter.font()
        font.setPointSizeF(19)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(box.adjusted(0, -10, 0, -10), Qt.AlignmentFlag.AlignCenter,
                         f"{self._used:.0%}")  # fmt: skip
        font.setPointSizeF(9.5)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor(t.dim))
        painter.drawText(box.adjusted(0, 34, 0, 34), Qt.AlignmentFlag.AlignCenter, "full")


class SegmentBar(QWidget):
    """One bar split by kind; the legend beside it names every part."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(16)
        self._parts: list[tuple[str, int]] = []

    def set(self, parts: Sequence[tuple[str, int]]) -> None:
        self._parts = [(name, size) for name, size in parts if size > 0]
        self.setAccessibleName(", ".join(f"{n} {human(s)}" for n, s in self._parts))
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 8, 8)
        painter.setClipPath(clip)
        total = sum(size for _, size in self._parts) or 1
        x = 0.0
        for name, size in self._parts:
            width = self.width() * size / total
            painter.fillRect(QRectF(x, 0, max(width - 1.5, 1), self.height()),
                             QColor(theme.KIND_COLORS.get(name, "#8b93a7")))  # fmt: skip
            x += width


class Dot(QWidget):
    def __init__(self, tint: str) -> None:
        super().__init__()
        self._tint = tint
        self.setFixedSize(10, 10)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self._tint))
        painter.drawEllipse(self.rect())


def squarify(values: Sequence[float], rect: QRectF) -> list[QRectF]:
    """Rectangles with areas in proportion to values (largest first), as square as they fit."""
    result: list[QRectF] = []
    total = sum(values)
    if total <= 0 or rect.width() <= 0 or rect.height() <= 0:
        return [QRectF() for _ in values]
    areas = [v * rect.width() * rect.height() / total for v in values]
    free = QRectF(rect)
    start = 0

    def worst(group: list[float], side: float) -> float:
        total_area = sum(group)
        thick = total_area / side
        return max(max(thick / (a / thick), (a / thick) / thick) for a in group if a > 0)

    while start < len(areas):
        side = min(free.width(), free.height())
        if side <= 0 or areas[start] <= 0:
            result.extend(QRectF() for _ in areas[start:])
            break
        end = start + 1
        while (
            end < len(areas)
            and areas[end] > 0
            and worst(areas[start : end + 1], side) <= worst(areas[start:end], side)
        ):
            end += 1
        group = areas[start:end]
        thick = sum(group) / side
        offset = 0.0
        for area in group:
            length = area / thick
            if free.width() >= free.height():
                result.append(QRectF(free.x(), free.y() + offset, thick, length))
            else:
                result.append(QRectF(free.x() + offset, free.y(), length, thick))
            offset += length
        if free.width() >= free.height():
            free.setLeft(free.left() + thick)
        else:
            free.setTop(free.top() + thick)
        start = end
    return result


class Treemap(QWidget):
    """One folder as boxes sized by what they hold. Click a folder to step inside."""

    opened = Signal(int)
    up = Signal()
    menu = Signal(int, QPointF)

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(320, 260)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Map of the folder. Arrow keys choose a box, Enter opens it.")
        self._items: list[tuple[str, int, str, bool]] = []  # name, size, kind, is folder
        self._rects: list[QRectF] = []
        self._hover = -1

    def set(self, items: list[tuple[str, int, str, bool]]) -> None:
        self._items, self._hover = items, -1
        self._layout()
        self.update()

    def _layout(self) -> None:
        self._rects = squarify([item[1] for item in self._items], QRectF(self.rect()))

    def resizeEvent(self, event: QResizeEvent) -> None:
        self._layout()

    def _at(self, point: QPointF) -> int:
        return next((i for i, r in enumerate(self._rects) if r.contains(point)), -1)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        index = self._at(event.position())
        if index != self._hover:
            self._hover = index
            self.setCursor(Qt.CursorShape.PointingHandCursor if index >= 0
                           else Qt.CursorShape.ArrowCursor)  # fmt: skip
            self.update()
        if index >= 0:
            name, size, _, folder = self._items[index]
            hint = "Click to look inside" if folder else "Right-click for choices"
            QToolTip.showText(event.globalPosition().toPoint(),
                              f"{name}\n{human(size)}\n{hint}", self)  # fmt: skip

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        index = self._at(event.position())
        if index < 0:
            return
        if event.button() == Qt.MouseButton.RightButton:
            self.menu.emit(index, event.globalPosition())
        elif event.button() == Qt.MouseButton.LeftButton:
            self.opened.emit(index)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Right, Qt.Key.Key_Down, Qt.Key.Key_Left, Qt.Key.Key_Up):
            step = 1 if key in (Qt.Key.Key_Right, Qt.Key.Key_Down) else -1
            if self._items:
                self._hover = (self._hover + step) % len(self._items)
                self.update()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self._hover >= 0:
            self.opened.emit(self._hover)
        elif key == Qt.Key.Key_Backspace:
            self.up.emit()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not any(item[1] for item in self._items):
            painter.setPen(QColor(theme.current.dim))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Nothing to show here")
            return
        metrics = painter.fontMetrics()
        for index, ((name, size, kind, folder), box) in enumerate(
            zip(self._items, self._rects, strict=True)
        ):
            inner = box.adjusted(2, 2, -2, -2)
            if inner.width() < 2 or inner.height() < 2:
                continue
            tint = QColor(theme.KIND_COLORS.get(kind, "#8b93a7"))
            if folder:  # neighbours differ, so that folders are easy to tell apart
                tint = QColor(theme.FOLDER_COLORS[index % len(theme.FOLDER_COLORS)])
            fill = QLinearGradient(inner.topLeft(), inner.bottomRight())
            top, bottom = QColor(tint), QColor(tint.darker(135))
            top.setAlpha(245 if index == self._hover else 205)
            bottom.setAlpha(235 if index == self._hover else 190)
            fill.setColorAt(0, top)
            fill.setColorAt(1, bottom)
            painter.setBrush(fill)
            painter.setPen(QPen(QColor(255, 255, 255, 220 if index == self._hover else 60),
                                2 if index == self._hover else 1))  # fmt: skip
            painter.drawRoundedRect(inner, 9, 9)
            if inner.width() > 56 and inner.height() > 24:
                painter.setPen(QColor("#ffffff"))
                text = inner.adjusted(9, 6, -7, -4)
                title = name + ("/" if folder else "")
                title = metrics.elidedText(title, Qt.TextElideMode.ElideMiddle, int(text.width()))
                painter.drawText(text, Qt.AlignmentFlag.AlignTop, title)
                if inner.height() > 44:
                    second = human(size) + ("" if folder or kind == "Folder" else f" · {kind}")
                    painter.drawText(text.adjusted(0, metrics.height() + 2, 0, 0),
                                     Qt.AlignmentFlag.AlignTop,
                                     metrics.elidedText(second, Qt.TextElideMode.ElideRight,
                                                        int(text.width())))  # fmt: skip


class FileList(QTreeWidget):
    """Rows of files with tick boxes. ticked() gives the paths the person has chosen."""

    ticked_changed = Signal()

    def __init__(self, columns: Sequence[str], checkable: bool = True) -> None:
        super().__init__()
        self.checkable = checkable
        self.setHeaderLabels(list(columns))
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.setMinimumHeight(180)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        header = self.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1, len(columns)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self.itemChanged.connect(lambda *_: self.ticked_changed.emit())

    def add(
        self,
        texts: Sequence[str],
        path: Path | None,
        size: int = 0,
        ticked: bool = False,
        parent: QTreeWidgetItem | None = None,
    ) -> QTreeWidgetItem:
        item = QTreeWidgetItem(list(texts))
        item.setData(0, Qt.ItemDataRole.UserRole, str(path) if path else None)
        item.setData(0, Qt.ItemDataRole.UserRole + 1, size)
        for column, text in enumerate(texts):
            item.setToolTip(column, text)
        if self.checkable and path is not None:
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            state = Qt.CheckState.Checked if ticked else Qt.CheckState.Unchecked
            item.setCheckState(0, state)
        if parent is None:
            self.addTopLevelItem(item)
        else:
            parent.addChild(item)
        return item

    def _items(self) -> list[QTreeWidgetItem]:
        found, waiting = [], [self.invisibleRootItem()]
        while waiting:
            node = waiting.pop()
            for i in range(node.childCount()):
                child = node.child(i)
                assert child is not None
                found.append(child)
                waiting.append(child)
        return found

    def ticked(self) -> list[tuple[Path, int]]:
        return [
            (Path(item.data(0, Qt.ItemDataRole.UserRole)),
             item.data(0, Qt.ItemDataRole.UserRole + 1))
            for item in self._items()
            if item.data(0, Qt.ItemDataRole.UserRole)
            and item.checkState(0) == Qt.CheckState.Checked
        ]  # fmt: skip

    def tick_all(self, on: bool) -> None:
        state = Qt.CheckState.Checked if on else Qt.CheckState.Unchecked
        self.blockSignals(True)
        for item in self._items():
            if item.data(0, Qt.ItemDataRole.UserRole):
                item.setCheckState(0, state)
        self.blockSignals(False)
        self.ticked_changed.emit()

    def current_path(self) -> Path | None:
        item = self.currentItem()
        value = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        return Path(value) if value else None

    def sizeHint(self) -> QSize:
        return QSize(400, 320)
