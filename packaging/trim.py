"""Remove Qt parts that UFI never uses from a build, to keep it small."""

import shutil
import subprocess
import sys
from pathlib import Path

# Image readers are removed on purpose: file contents never go to Qt's parsers.
# Libraries that only the GTK theme needed, removed once nothing links to them.
GTK = ("libgtk-3", "libgdk-3", "libgdk_pixbuf", "libatk", "libatspi", "libpango", "libcairo",
       "libharfbuzz", "libepoxy", "libpixman", "libdatrie", "libthai", "libfribidi",
       "libgraphite2")  # fmt: skip
UNUSED = (
    "translations",
    "resources",
    "libexec",
    "qml",
    "plugins/imageformats",
    "plugins/generic",
    "plugins/platformthemes/libqgtk3.so",  # drags in all of GTK
    "plugins/egldeviceintegrations",
    "plugins/platforminputcontexts/libqtvirtualkeyboardplugin.so",
    "plugins/platforms/libqvnc.so",
    "plugins/platforms/libqlinuxfb.so",
    "plugins/platforms/libqeglfs.so",
    "plugins/platforms/libqminimalegl.so",
    "plugins/platforms/libqvkkhrdisplay.so",
)


def needed(path: Path) -> set[str]:
    out = subprocess.run(["readelf", "-d", str(path)], capture_output=True, text=True, check=False)
    return {
        line.split("[")[1].rstrip("]") for line in out.stdout.splitlines() if "(NEEDED)" in line
    }


def main(build: Path) -> None:
    qt = build / "_internal/PySide6/Qt"
    for name in UNUSED:
        target = qt / name
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink(missing_ok=True)
    # Then drop Qt libraries that nothing left links to, until none remain.
    while True:
        binaries = [
            p
            for p in build.rglob("*")
            if p.is_file() and not p.is_symlink() and (".so" in p.name or p.parent == build)
        ]
        used = set().union(*(needed(p) for p in binaries))
        unused = [
            p
            for p in (qt / "lib").glob("libQt6*.so*")
            # These two are loaded by the platform plugins at run time.
            if p.name not in used and not p.name.startswith(("libQt6XcbQpa", "libQt6WaylandClient"))
        ]
        unused += [
            p
            for p in (build / "_internal").glob("*.so*")
            if p.name.startswith(GTK) and p.name not in used and not p.is_symlink()
        ]
        if not unused:
            break
        for path in unused:
            path.unlink()
    for link in (build / "_internal").iterdir():  # links that now point at nothing
        if link.is_symlink() and not link.exists():
            link.unlink()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
