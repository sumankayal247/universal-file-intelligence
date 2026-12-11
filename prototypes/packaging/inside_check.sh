#!/bin/sh
# Runs inside a clean container. Names the libraries a system lacks, then starts the builds.
export DEBIAN_FRONTEND=noninteractive
if command -v apt-get >/dev/null; then
    family=deb
    # Old releases: Debian 10 lives on the archive, and the 11 security pool returns 404.
    case "$(cut -d. -f1 /etc/debian_version)" in
        10) sed -i 's/deb.debian.org/archive.debian.org/; /security\|updates/d' /etc/apt/sources.list ;;
        11) sed -i '/security/d' /etc/apt/sources.list ;;
    esac
    apt-get update >/tmp/setup.log 2>&1
    install() { apt-get install -y --no-install-recommends "$@" >>/tmp/setup.log 2>&1; }
    install xvfb xauth
else
    family=rpm
    install() { dnf install -y "$@" >>/tmp/setup.log 2>&1; }
    install xorg-x11-server-Xvfb xorg-x11-xauth which
fi
command -v xvfb-run >/dev/null || { echo "SETUP FAILED"; tail -3 /tmp/setup.log; exit 1; }

# library, Debian/Ubuntu package, Fedora package
TABLE="
libstdc++.so.6 libstdc++6 libstdc++
libgcc_s.so.1 libgcc-s1 libgcc
libGL.so.1 libgl1 libglvnd-glx
libEGL.so.1 libegl1 libglvnd-egl
libdrm.so.2 libdrm2 libdrm
libxcb.so.1 libxcb1 libxcb
libwayland-client.so.0 libwayland-client0 libwayland-client
libwayland-cursor.so.0 libwayland-cursor0 libwayland-cursor
libwayland-egl.so.1 libwayland-egl1 libwayland-egl
libxcb-cursor.so.0 libxcb-cursor0 xcb-util-cursor
libxcb-icccm.so.4 libxcb-icccm4 xcb-util-wm
libxcb-image.so.0 libxcb-image0 xcb-util-image
libxcb-keysyms.so.1 libxcb-keysyms1 xcb-util-keysyms
libxcb-render-util.so.0 libxcb-render-util0 xcb-util-renderutil
libxkbcommon.so.0 libxkbcommon0 libxkbcommon
libxkbcommon-x11.so.0 libxkbcommon-x11-0 libxkbcommon-x11
libfontconfig.so.1 libfontconfig1 fontconfig
libfreetype.so.6 libfreetype6 freetype
libdbus-1.so.3 libdbus-1-3 dbus-libs
libX11.so.6 libx11-6 libX11
libX11-xcb.so.1 libx11-xcb1 libX11-xcb
"
package() {
    echo "$TABLE" | awk -v lib="$1" -v f="$family" '$1 == lib { print (f == "deb" ? $2 : $3) }'
}

for app in widgets-trim qml-trim; do
    root=/dist/$app/_internal
    missing=$(for file in "$root"/PySide6/Qt/plugins/platforms/libqxcb.so "$root"/PySide6/Qt/lib/*.so*; do
        LD_LIBRARY_PATH="$root:$root/PySide6/Qt/lib" ldd "$file"
    done 2>/dev/null | awk '/not found/ { print $1 }' | sort -u)
    for lib in $missing; do
        name=$(package "$lib")
        echo "$app needs $lib (package: ${name:-unknown})"
    done
done

# Install what the table knows, one at a time so one unknown name does not stop the rest.
for name in $(echo "$TABLE" | awk -v f="$family" 'NF { print (f == "deb" ? $2 : $3) }'); do
    install "$name" || echo "package not available: $name"
done

for app in widgets-trim qml-trim; do
    binary=/dist/$app/${app%-trim}
    if out=$(QT_QPA_PLATFORM=xcb QT_DEBUG_PLUGINS=1 timeout 60 xvfb-run -a "$binary" --blocks 400 --measure 2>&1); then
        echo "PASS $app $(echo "$out" | grep first_paint_ms)"
    else
        echo "FAIL $app (exit $?)"
        echo "$out" | grep -iE 'cannot open|not found|needed|could not load|error' | head -8
    fi
done
