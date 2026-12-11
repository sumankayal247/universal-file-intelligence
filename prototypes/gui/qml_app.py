"""Prototype window using QML, with the treemap painted from Python."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType  # noqa: E402
from PySide6.QtQuick import QQuickPaintedItem  # noqa: E402

from gui import common  # noqa: E402

state = {"items": [], "ready": None}


class Treemap(QQuickPaintedItem):
    def paint(self, painter):
        common.paint_treemap(painter, self.width(), self.height(), state["items"])
        state["painted"] = True


def main():
    args = common.arguments()
    app = QGuiApplication(sys.argv[:1])
    state["items"] = common.blocks(args.blocks)
    qmlRegisterType(Treemap, "Ufi", 1, 0, "Treemap")
    engine = QQmlApplicationEngine()
    context = engine.rootContext()
    context.setContextProperty("theme", {"bg": common.BG, "panel": common.PANEL,
                                         "text": common.TEXT, "accent": common.ACCENT})
    context.setContextProperty("sections", common.SECTIONS)
    context.setContextProperty("folders", [{"name": n, "depth": d, "share": s}
                                           for n, d, s in common.FOLDERS])
    context.setContextProperty("fileCount", f"{args.blocks:,}")
    engine.load(str(Path(__file__).with_name("main.qml")))
    if not engine.rootObjects():
        sys.exit("QML failed to load")
    window = engine.rootObjects()[0]

    def swapped():
        if state.pop("painted", False):
            window.frameSwapped.disconnect(swapped)
            common.after_first_paint(args, app, window.grabWindow)

    window.frameSwapped.connect(swapped)
    app.exec()


if __name__ == "__main__":
    main()
