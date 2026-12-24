#!/bin/sh
# Turn dist/<qt>/ufi/ into a .deb and a .tar.xz with its own installer.
set -eu
qt=${1:?usage: release.sh current|legacy}
version=$(sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml)
app=io.github.sumankayal247.ufi
suffix=$([ "$qt" = legacy ] && echo "-legacy" || echo "")
out=dist/release
work=build/$qt/release
rm -rf "$work"
mkdir -p "$out" "$work"

# The portable archive: the app, its desktop files and install.sh.
name=ufi-$version-linux-x86_64$suffix
tree=$work/$name
mkdir -p "$tree/share"
cp -a "dist/$qt/ufi" "$tree/app"
cp packaging/linux/$app.desktop packaging/linux/$app.svg packaging/linux/$app.metainfo.xml "$tree/share/"
cp packaging/linux/install.sh README.md LICENSE "$tree/"
chmod 755 "$tree/install.sh"
tar -C "$work" --owner=0 --group=0 -cJf "$out/$name.tar.xz" "$name"

# The Debian package, for Debian, Ubuntu, Mint and relatives.
if command -v dpkg-deb >/dev/null; then
    root=$work/deb
    mkdir -p "$root/DEBIAN" "$root/opt" "$root/usr/bin" "$root/usr/share/applications" \
        "$root/usr/share/icons/hicolor/scalable/apps" "$root/usr/share/metainfo" \
        "$root/usr/share/doc/ufi"
    cp -a "dist/$qt/ufi" "$root/opt/ufi"
    ln -s /opt/ufi/ufi "$root/usr/bin/ufi"
    cp packaging/linux/$app.desktop "$root/usr/share/applications/"
    cp packaging/linux/$app.svg "$root/usr/share/icons/hicolor/scalable/apps/"
    cp packaging/linux/$app.metainfo.xml "$root/usr/share/metainfo/"
    cp LICENSE "$root/usr/share/doc/ufi/copyright"
    size=$(du -sk "$root" | cut -f1)
    glibc=$([ "$qt" = legacy ] && echo 2.28 || echo 2.34)
    cat >"$root/DEBIAN/control" <<CONTROL
Package: ufi
Version: $version
Section: utils
Priority: optional
Architecture: amd64
Maintainer: sumankayal247 <noreply@github.com>
Installed-Size: $size
Depends: libc6 (>= $glibc), libstdc++6, libgl1, libegl1, libfontconfig1, libfreetype6, libdbus-1-3, libx11-6, libx11-xcb1, libxcb1, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-render-util0, libxcb-cursor0 | libxcb-util1, libxkbcommon0, libxkbcommon-x11-0
Recommends: libwayland-client0, libwayland-cursor0, libwayland-egl1
Homepage: https://github.com/sumankayal247/universal-file-intelligence
Description: See what fills your disk and tidy up safely
 Offline storage map, duplicate finder, plain-language search and folder organizer.
 Files move only after you approve, and every change can be undone.
CONTROL
    chmod -R u+rwX,go+rX,go-w "$root"
    dpkg-deb --root-owner-group -Zxz --build "$root" "$out/ufi_${version}_amd64$suffix.deb" >/dev/null
fi
(cd "$out" && sha256sum ./*.tar.xz ./*.deb 2>/dev/null >SHA256SUMS)
ls -l "$out"
