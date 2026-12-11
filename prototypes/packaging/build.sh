#!/bin/sh
# Build both prototype windows as one-folder apps in dist/. Run from prototypes/.
set -eu
for app in widgets qml; do
    uv run pyinstaller --noconfirm --clean --onedir --name "$app" --paths . \
        --add-data "$PWD/gui/main.qml:." --distpath dist --workpath build --specpath build \
        "gui/${app}_app.py"
done

# Use the system's C++ runtime. A copy from the old build base is older than what newer
# graphics drivers need, and the QML window then cannot start.
for app in widgets qml; do
    rm -f "dist/$app/_internal/libstdc++.so.6" "dist/$app/_internal/libgcc_s.so.1"
done

# Trimmed copies without the Qt parts the prototypes do not use.
for app in widgets qml; do
    rm -rf "dist/$app-trim"
    cp -a "dist/$app" "dist/$app-trim"
    uv run python packaging/trim.py "dist/$app-trim"
done
