"""Synthetic data, treemap painting and measurement shared by both windows."""
import argparse
import json
import os
import random

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient

from gui.treemap import layout

BG, PANEL, TEXT, MUTED, ACCENT = "#0f141c", "#171e29", "#e6ebf2", "#8a96a8", "#3d8bfd"
KINDS = [("Video", "#e5484d"), ("Images", "#f76b15"), ("Archives", "#ffc53d"),
         ("Apps", "#30a46c"), ("Documents", "#12a5bd"), ("Audio", "#3d8bfd"),
         ("Other", "#8e4ec6")]
SECTIONS = ["Overview", "Storage Explorer", "Duplicates", "Search", "Action Center",
            "Agent Center", "Settings"]
FOLDERS = [("home", 0, 100), ("Videos", 1, 38), ("Pictures", 1, 22), ("Downloads", 1, 17),
           ("installers", 2, 9), ("Projects", 1, 12), ("Documents", 1, 7), ("Music", 1, 4)]


def blocks(count: int, seed: int = 1) -> list[tuple[str, float, int]]:
    rng = random.Random(seed)
    sizes = sorted((rng.paretovariate(1.1) for _ in range(count)), reverse=True)
    return [(f"file-{i}", size, rng.randrange(len(KINDS))) for i, size in enumerate(sizes)]


def paint_treemap(painter, width: float, height: float, items) -> None:
    rects = layout([size for _, size, _ in items], 0, 0, width, height)
    font = QFont()
    font.setPixelSize(12)
    painter.setFont(font)
    for (name, _, kind), (x, y, w, h) in zip(items, rects):
        color = QColor(KINDS[kind][1])
        rect = QRectF(x, y, max(w - 1, 0.5), max(h - 1, 0.5))
        if w > 24 and h > 24:
            shade = QLinearGradient(rect.topLeft(), rect.bottomRight())
            shade.setColorAt(0, color.lighter(115))
            shade.setColorAt(1, color.darker(135))
            painter.fillRect(rect, shade)
        else:
            painter.fillRect(rect, color)
        if w > 70 and h > 34:
            painter.setPen(Qt.white)
            painter.drawText(rect.adjusted(6, 4, -4, -4), Qt.AlignTop | Qt.AlignLeft,
                             f"{name}\n{KINDS[kind][0]}")


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--blocks", type=int, default=2000)
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--screenshot")
    return parser.parse_args()


def _since_process_start_ms() -> float:
    with open("/proc/self/stat") as handle:
        started = int(handle.read().rsplit(")", 1)[1].split()[19])
    with open("/proc/uptime") as handle:
        uptime = float(handle.read().split()[0])
    return (uptime - started / os.sysconf("SC_CLK_TCK")) * 1000


def _rss_mb() -> float:
    with open("/proc/self/status") as handle:
        line = next(l for l in handle if l.startswith("VmRSS:"))
    return int(line.split()[1]) / 1024


def after_first_paint(args, app, grab):
    """Call once the treemap is on screen: print measurements or save a picture."""
    elapsed = _since_process_start_ms()

    def finish():
        if args.measure:
            print(json.dumps({"first_paint_ms": round(elapsed), "rss_mb": round(_rss_mb(), 1)}),
                  flush=True)
        if args.screenshot:
            grab().save(args.screenshot)
        if args.measure or args.screenshot:
            app.quit()

    QTimer.singleShot(1000, finish)
