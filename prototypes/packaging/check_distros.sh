#!/bin/sh
# Start each build under a virtual X11 display in clean containers. Run from prototypes/
# after Dockerfile.build has produced dist/. Not yet run.
set -u
DEBS="xvfb xauth libgl1 libegl1 libxkbcommon-x11-0 libfontconfig1 libdbus-1-3 libxcb-cursor0 \
libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 \
libxcb-xkb1 libwayland-client0 libwayland-cursor0 libwayland-egl1 libdrm2"
RPMS="xorg-x11-server-Xvfb xorg-x11-xauth libglvnd-egl libglvnd-glx libxkbcommon-x11 fontconfig \
dbus-libs libwayland-client libwayland-cursor libwayland-egl libdrm xcb-util-cursor xcb-util-wm \
xcb-util-image xcb-util-keysyms xcb-util-renderutil which"

for image in debian:10 debian:11 debian:12 ubuntu:20.04 ubuntu:22.04 ubuntu:24.04 fedora:latest; do
    case "$image" in
        debian:10) setup="sed -i 's/deb.debian.org/archive.debian.org/; /security\|updates/d' /etc/apt/sources.list && apt-get update && apt-get install -y $DEBS" ;;
        debian:* | ubuntu:*) setup="apt-get update && apt-get install -y $DEBS" ;;
        *) setup="dnf install -y $RPMS" ;;
    esac
    docker run --rm -v "$PWD/dist:/dist:ro" "$image" sh -c "
        ($setup) >/tmp/setup.log 2>&1 || { echo 'SETUP FAILED'; tail -3 /tmp/setup.log; exit 1; }
        for app in widgets-trim qml-trim; do
            if out=\$(QT_QPA_PLATFORM=xcb QT_DEBUG_PLUGINS=0 xvfb-run -a /dist/\$app/\${app%-trim} --blocks 400 --measure 2>&1); then
                echo \"PASS \$app\"
            else
                echo \"FAIL \$app\"; echo \"\$out\" | grep -iE 'error|cannot open|not found' | head -5
            fi
        done
    " 2>&1 | sed "s/^/$image: /"
done
