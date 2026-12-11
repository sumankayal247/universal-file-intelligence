#!/bin/sh
# Build both prototype windows as one-folder apps in dist/. Run from prototypes/.
set -eu
for app in widgets qml; do
    uv run pyinstaller --noconfirm --clean --onedir --name "$app" --paths . \
        --add-data "$PWD/gui/main.qml:." --distpath dist --workpath build --specpath build \
        "gui/${app}_app.py"
done

# Trimmed copies without the Qt parts the prototypes do not use.
for app in widgets qml; do
    rm -rf "dist/$app-trim"
    cp -a "dist/$app" "dist/$app-trim"
    uv run python packaging/trim.py "dist/$app-trim"
done
