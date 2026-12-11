#!/bin/sh
# Build dist/<qt>/ufi/ with the "current" or "legacy" Qt set. Run from the repository root.
set -eu
qt=${1:?usage: build.sh current|legacy}
# Hand the output back to the owner of the folder when run as root in a container.
trap 'if [ "$(id -u)" = 0 ]; then chown -R "$(stat -c %u:%g .)" dist build 2>/dev/null || true; fi' EXIT
uv sync --locked --no-editable --extra "$qt"
uv run --no-sync pyinstaller --noconfirm --clean --onedir --name ufi --collect-data ufi \
    --distpath "dist/$qt" --workpath "build/$qt" --specpath "build/$qt" packaging/entry.py
# Use the system's C++ runtime: an older bundled copy stops newer graphics drivers loading.
rm -f "dist/$qt/ufi/_internal/libstdc++.so.6" "dist/$qt/ufi/_internal/libgcc_s.so.1"
