#!/bin/sh
# Install UFI for this user, or for everyone when run with sudo. "--uninstall" removes it.
# Your files, and UFI's index and settings, are never removed by this script.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
app=io.github.sumankayal247.ufi
if [ "$(id -u)" = 0 ]; then
    lib=/opt/ufi bin=/usr/local/bin share=/usr/local/share
else
    lib=$HOME/.local/lib/ufi bin=$HOME/.local/bin share=${XDG_DATA_HOME:-$HOME/.local/share}
fi

remove() {
    rm -rf "$lib"
    rm -f "$bin/ufi" "$share/applications/$app.desktop" \
        "$share/icons/hicolor/scalable/apps/$app.svg" "$share/metainfo/$app.metainfo.xml"
}

if [ "${1:-}" = "--uninstall" ]; then
    remove
    echo "UFI removed. Your files were not touched; settings remain in ~/.config/ufi and ~/.local/share/ufi."
    exit 0
fi

[ -x "$here/app/ufi" ] || { echo "run this from the unpacked UFI folder" >&2; exit 1; }
remove
mkdir -p "$lib" "$bin" "$share/applications" "$share/icons/hicolor/scalable/apps" "$share/metainfo"
cp -a "$here/app/." "$lib/"
ln -s "$lib/ufi" "$bin/ufi"
# The full path, so that the menu works even where ~/.local/bin is not on PATH.
sed "s|^Exec=ufi|Exec=\"$bin/ufi\"|" "$here/share/$app.desktop" >"$share/applications/$app.desktop"
cp "$here/share/$app.svg" "$share/icons/hicolor/scalable/apps/"
cp "$here/share/$app.metainfo.xml" "$share/metainfo/"
command -v update-desktop-database >/dev/null && update-desktop-database "$share/applications" 2>/dev/null || true
if "$bin/ufi" --check >/dev/null 2>&1; then
    echo "UFI installed. Open \"Universal File Intelligence\" from your applications menu, or run: $bin/ufi"
else
    echo "Installed, but the check failed; run \"$bin/ufi --check\" to see why." >&2
    exit 1
fi
