"""Colours and styles for the light and dark glass looks."""

from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QGuiApplication,
    QPainter,
    QPalette,
    QPen,
)
from PySide6.QtWidgets import QApplication, QProxyStyle, QStyle, QStyleOption, QWidget


@dataclass(frozen=True)
class Theme:
    dark: bool
    base: tuple[str, str]  # window gradient
    glows: tuple[str, str, str]  # soft colour behind the glass
    glass: tuple[int, int, int, int]
    glass_edge: tuple[int, int, int, int]
    text: str
    dim: str
    accent: str
    accent2: str
    on_accent: str
    field: str
    hover: str
    popup: str
    good: str
    warn: str


DARK = Theme(
    True, ("#0b0f1f", "#111a2e"), ("#6d4aff", "#0fb5d6", "#d6409f"),
    (255, 255, 255, 16), (255, 255, 255, 34),
    "#f2f4ff", "#a7afc9", "#7c6cff", "#38bdf8", "#ffffff",
    "rgba(255,255,255,18)", "rgba(255,255,255,26)", "#1a2038", "#4ade80", "#fbbf24",
)  # fmt: skip
LIGHT = Theme(
    False, ("#eef1fb", "#e4ecf7"), ("#a78bfa", "#67e8f9", "#f9a8d4"),
    (255, 255, 255, 165), (255, 255, 255, 235),
    "#171a2b", "#545c78", "#5b46e5", "#0284c7", "#ffffff",
    "rgba(255,255,255,200)", "rgba(91,70,229,28)", "#ffffff", "#15803d", "#a16207",
)  # fmt: skip

# Colours for kinds of file. Each is always shown beside its name, never alone.
KIND_COLORS = {
    "Video": "#8b5cf6", "Images": "#ec4899", "Audio": "#f59e0b", "Documents": "#3b82f6",
    "Archives": "#10b981", "Programs": "#ef4444", "Code": "#06b6d4", "Other": "#8b93a7",
    "Folder": "#6366f1",
}  # fmt: skip

# For neighbouring folders on the map; dark enough for white text.
FOLDER_COLORS = ("#6366f1", "#0e7490", "#a21caf", "#b45309", "#047857", "#be123c", "#1d4ed8")

current = DARK


def color(spec: str | tuple[int, int, int, int]) -> QColor:
    return QColor(*spec) if isinstance(spec, tuple) else QColor(spec)


def system_prefers_dark() -> bool:
    return QGuiApplication.styleHints().colorScheme() != Qt.ColorScheme.Light


class _Style(QProxyStyle):
    """Fusion, with tick boxes that stand out on glass in both themes."""

    def drawPrimitive(
        self,
        element: QStyle.PrimitiveElement,
        option: QStyleOption,
        painter: QPainter,
        widget: QWidget | None = None,
    ) -> None:
        kinds = QStyle.PrimitiveElement
        if element not in (kinds.PE_IndicatorCheckBox, kinds.PE_IndicatorItemViewItemCheck):
            super().drawPrimitive(element, option, painter, widget)
            return
        box_option: Any = option  # the older Qt type stubs omit these fields
        flags = box_option.state
        on = bool(flags & QStyle.StateFlag.State_On)
        side = min(box_option.rect.width(), box_option.rect.height(), 18)
        box = QRectF(0, 0, side - 2, side - 2)
        box.moveCenter(QRectF(box_option.rect).center())
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(current.accent if on else current.dim), 1.6))
        painter.setBrush(QColor(current.accent) if on else Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(box, 3, 3)
        if on:
            painter.setPen(QPen(QColor(current.on_accent), 2.2, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))  # fmt: skip
            w, h, x, y = box.width(), box.height(), box.x(), box.y()
            painter.drawPolyline([
                QPointF(x + w * 0.22, y + h * 0.52),
                QPointF(x + w * 0.43, y + h * 0.72),
                QPointF(x + w * 0.78, y + h * 0.3),
            ])  # fmt: skip
        painter.restore()


def apply(app: QApplication, choice: str) -> None:
    global current
    dark = system_prefers_dark() if choice == "system" else choice == "dark"
    current = DARK if dark else LIGHT
    t = current
    app.setStyle(_Style("Fusion"))
    families = set(QFontDatabase.families())
    for family in ("Inter", "Cantarell", "Noto Sans", "Ubuntu", "DejaVu Sans"):
        if family in families:
            font = QFont(family)
            font.setPointSizeF(10.5)
            app.setFont(font)
            break
    palette = QPalette()
    roles = QPalette.ColorRole
    for role, value in (
        (roles.Window, t.base[0]), (roles.WindowText, t.text), (roles.Base, t.popup),
        (roles.Text, t.text), (roles.Button, t.popup), (roles.ButtonText, t.text),
        (roles.Highlight, t.accent), (roles.HighlightedText, t.on_accent),
        (roles.ToolTipBase, t.popup), (roles.ToolTipText, t.text),
        (roles.PlaceholderText, t.dim),
    ):  # fmt: skip
        palette.setColor(role, QColor(value))
    app.setPalette(palette)
    app.setStyleSheet(_sheet(t))


def _sheet(t: Theme) -> str:
    edge = "rgba({},{},{},{})".format(*t.glass_edge)
    line = "rgba(255,255,255,30)" if t.dark else "rgba(23,26,43,26)"
    return f"""
QLabel {{ background: transparent; color: {t.text}; }}
QLabel[role="title"] {{ font-size: 22pt; font-weight: 700; }}
QLabel[role="heading"] {{ font-size: 13pt; font-weight: 650; }}
QLabel[role="big"] {{ font-size: 18pt; font-weight: 700; }}
QLabel[role="dim"] {{ color: {t.dim}; }}
QLabel[role="chip"] {{ background: {t.hover}; border: 1px solid {line}; border-radius: 11px;
    padding: 3px 10px; }}
QPushButton {{ background: {t.field}; color: {t.text}; border: 1px solid {line};
    border-radius: 11px; padding: 8px 16px; font-weight: 600; }}
QPushButton:hover {{ background: {t.hover}; border-color: {t.accent}; }}
QPushButton:focus {{ border: 2px solid {t.accent2}; padding: 7px 15px; }}
QPushButton:disabled {{ color: {t.dim}; border-color: {line}; background: transparent; }}
QPushButton[kind="primary"] {{ color: {t.on_accent}; border: 1px solid {
        edge if t.dark else t.accent
    }; background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {t.accent},
    stop:1 {"#2563eb" if t.dark else "#2563eb"}); }}
QPushButton[kind="primary"]:hover {{ border-color: {t.accent2}; }}
QPushButton[kind="primary"]:disabled {{ background: {t.field}; color: {t.dim}; }}
QPushButton[kind="quiet"] {{ background: transparent; border-color: transparent; }}
QPushButton[kind="quiet"]:hover {{ background: {t.hover}; }}
QPushButton[kind="nav"] {{ background: transparent; border: 1px solid transparent;
    text-align: left; padding: 10px 12px 10px 44px; font-weight: 550; }}
QPushButton[kind="nav"]:hover {{ background: {t.hover}; }}
QPushButton[kind="nav"]:checked {{ background: {t.hover}; border-color: {edge};
    font-weight: 700; }}
QPushButton[kind="nav"]:focus {{ border: 2px solid {t.accent2}; padding: 9px 11px 9px 43px; }}
QPushButton[kind="choice"] {{ text-align: left; padding: 14px 16px; font-weight: 500; }}
QPushButton[kind="choice"]:checked {{ border: 2px solid {t.accent}; background: {t.hover}; }}
QLineEdit, QComboBox {{ background: {t.field}; color: {t.text}; border: 1px solid {line};
    border-radius: 11px; padding: 8px 12px; min-height: 20px; }}
QLineEdit:focus, QComboBox:focus {{ border: 2px solid {t.accent2}; padding: 7px 11px; }}
QLineEdit[role="search"] {{ font-size: 14pt; padding: 12px 16px; }}
QComboBox QAbstractItemView {{ background: {t.popup}; color: {t.text};
    selection-background-color: {t.accent}; border: 1px solid {line}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QCheckBox, QRadioButton {{ background: transparent; color: {t.text}; spacing: 8px; }}
QTreeWidget {{ background: transparent; border: none; color: {t.text}; outline: 0;
    alternate-background-color: transparent; }}
QTreeWidget::item {{ padding: 6px 4px; border-bottom: 1px solid {line}; }}
QTreeWidget::item:hover {{ background: {t.hover}; }}
QTreeWidget::item:selected {{ background: {t.hover}; color: {t.text}; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: transparent; color: {t.dim}; border: none;
    border-bottom: 1px solid {line}; padding: 6px 4px; font-weight: 600; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle {{ background: {line}; border-radius: 4px; min-height: 36px;
    min-width: 36px; }}
QScrollBar::handle:hover {{ background: {t.accent}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QPlainTextEdit {{ background: transparent; color: {t.dim}; border: 1px solid {line};
    border-radius: 11px; padding: 6px; }}
QProgressBar {{ background: {t.field}; border: none; border-radius: 3px; max-height: 6px; }}
QProgressBar::chunk {{ background: {t.accent}; border-radius: 3px; }}
QToolTip {{ background: {t.popup}; color: {t.text}; border: 1px solid {line}; padding: 6px; }}
QMenu {{ background: {t.popup}; color: {t.text}; border: 1px solid {line}; padding: 6px; }}
QMenu::item {{ padding: 7px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {t.accent}; color: {t.on_accent}; }}
"""
