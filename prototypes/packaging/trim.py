"""Remove Qt parts the prototypes do not use from a PyInstaller folder. Usage: trim.py DIST_DIR"""
import shutil
import subprocess
import sys
from pathlib import Path

KEEP_QML = {"QtQml", "QtCore", "QtQuick"}
KEEP_QUICK = {"Controls", "Layouts", "Templates", "Window"}
KEEP_STYLES = {"Basic", "impl"}
KEEP_PLUGINS = {"platforms", "wayland-shell-integration", "wayland-graphics-integration-client",
                "wayland-decoration-client", "xcbglintegrations", "egldeviceintegrations",
                "imageformats", "platforminputcontexts"}


def only(folder: Path, keep: set[str]) -> None:
    if folder.is_dir():
        for child in folder.iterdir():
            if child.is_dir() and child.name not in keep:
                shutil.rmtree(child)


def needed(path: Path) -> set[str]:
    out = subprocess.run(["readelf", "-d", str(path)], capture_output=True, text=True).stdout
    return {line.split("[")[1].rstrip("]") for line in out.splitlines() if "(NEEDED)" in line}


def trim(dist: Path) -> None:
    qt = dist / "_internal/PySide6/Qt"
    for extra in ("translations", "resources", "libexec"):
        shutil.rmtree(qt / extra, ignore_errors=True)
    only(qt / "plugins", KEEP_PLUGINS)
    only(qt / "qml", KEEP_QML)
    only(qt / "qml/QtQuick", KEEP_QUICK)
    only(qt / "qml/QtQuick/Controls", KEEP_STYLES)
    # These image readers pull in QtSvg and QtPdf, which parse file content we never show.
    for name in ("libqsvg.so", "libqpdf.so"):
        (qt / "plugins/imageformats" / name).unlink(missing_ok=True)
    # Drop Qt libraries that nothing left in the folder links to, until none remain.
    while True:
        elves = [p for p in dist.rglob("*") if p.is_file() and not p.is_symlink()
                 and (".so" in p.name or p.parent == dist)]
        used = set().union(*(needed(p) for p in elves))
        unused = [p for p in (qt / "lib").glob("libQt6*.so*")
                  if p.name not in used and not p.name.startswith(("libQt6XcbQpa", "libQt6WaylandClient"))]
        if not unused:
            break
        for path in unused:
            path.unlink()
    # PyInstaller also keeps top-level links to Qt libraries.
    for link in (dist / "_internal").iterdir():
        if link.is_symlink() and not link.exists():
            link.unlink()


trim(Path(sys.argv[1]))
