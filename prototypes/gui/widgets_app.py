"""Prototype window using Qt Widgets."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QSize, Qt  # noqa: E402
from PySide6.QtGui import QColor, QPainter, QPixmap  # noqa: E402
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QHeaderView, QLabel, QListWidget,  # noqa: E402
                               QMainWindow, QProgressBar, QPushButton, QSplitter,
                               QStyledItemDelegate, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                               QWidget)

from gui import common  # noqa: E402

STYLE = f"""
QWidget {{ background: {common.BG}; color: {common.TEXT}; font-size: 13px; }}
QListWidget, QTreeWidget {{ background: {common.PANEL}; border: none; border-radius: 10px; padding: 6px; }}
QListWidget::item {{ padding: 9px; border-radius: 6px; }}
QListWidget::item:selected {{ background: {common.ACCENT}; color: white; }}
QHeaderView::section {{ background: {common.PANEL}; color: {common.MUTED}; border: none; padding: 6px; }}
QProgressBar {{ background: {common.PANEL}; border: none; border-radius: 4px; max-height: 8px; }}
QProgressBar::chunk {{ background: {common.ACCENT}; border-radius: 4px; }}
QPushButton {{ background: {common.PANEL}; border: 1px solid #2a3445; border-radius: 6px; padding: 6px 18px; }}
"""


class SizeBar(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(110, 28)

    def paint(self, painter, option, index):
        share = index.data(Qt.UserRole)
        bar = option.rect.adjusted(4, 4, -4, -4)
        painter.fillRect(bar.x(), bar.y(), int(bar.width() * share / 100), bar.height(),
                         QColor(common.ACCENT).darker(150))
        painter.setPen(QColor(common.TEXT))
        painter.drawText(bar, Qt.AlignRight | Qt.AlignVCenter, f"{share}%")


class Treemap(QWidget):
    def __init__(self, items, ready):
        super().__init__()
        self.items, self.ready, self.cache = items, ready, None

    def paintEvent(self, _):
        ratio = self.devicePixelRatioF()
        if self.cache is None or self.cache.size() != self.size() * ratio:
            self.cache = QPixmap(self.size() * ratio)
            self.cache.setDevicePixelRatio(ratio)
            self.cache.fill(QColor(common.BG))
            painter = QPainter(self.cache)
            common.paint_treemap(painter, self.width(), self.height(), self.items)
            painter.end()
        QPainter(self).drawPixmap(0, 0, self.cache)
        if self.ready:
            ready, self.ready = self.ready, None
            ready()


def folder_tree() -> QTreeWidget:
    tree = QTreeWidget()
    tree.setHeaderLabels(["Folder", "Size"])
    tree.setItemDelegateForColumn(1, SizeBar(tree))
    parents = {}
    for name, depth, share in common.FOLDERS:
        item = QTreeWidgetItem([name])
        item.setData(1, Qt.UserRole, share)
        if depth:
            parents[depth - 1].addChild(item)
        else:
            tree.addTopLevelItem(item)
        parents[depth] = item
    tree.expandAll()
    tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
    tree.header().setStretchLastSection(False)
    tree.setColumnWidth(1, 110)
    tree.setIndentation(14)
    return tree


def main():
    args = common.arguments()
    app = QApplication(sys.argv[:1])
    app.setStyleSheet(STYLE)
    window = QMainWindow()
    window.setWindowTitle("UFI prototype (Widgets)")
    window.resize(1200, 760)

    sidebar = QListWidget()
    sidebar.addItems(common.SECTIONS)
    sidebar.setCurrentRow(1)
    sidebar.setFixedWidth(190)

    items = common.blocks(args.blocks)
    treemap = Treemap(items, lambda: common.after_first_paint(args, app, window.grab))
    split = QSplitter()
    split.addWidget(folder_tree())
    split.addWidget(treemap)
    split.setSizes([340, 600])

    status = QHBoxLayout()
    status.addWidget(QLabel("Scanning home"))
    progress = QProgressBar()
    progress.setValue(64)
    progress.setTextVisible(False)
    status.addWidget(progress, 1)
    status.addWidget(QLabel(f"64%   {args.blocks:,} files"))
    status.addWidget(QPushButton("Cancel"))

    right = QVBoxLayout()
    right.addWidget(split, 1)
    right.addLayout(status)
    central = QWidget()
    outer = QHBoxLayout(central)
    outer.addWidget(sidebar)
    outer.addLayout(right, 1)
    window.setCentralWidget(central)
    window.show()
    app.exec()


if __name__ == "__main__":
    main()
