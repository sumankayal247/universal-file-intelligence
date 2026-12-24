#!/bin/sh
# Build dist/<qt>/ufi/ with the "current" or "legacy" Qt set, then the release files in
# dist/release/. Run from the repository root.
set -eu
qt=${1:?usage: build.sh current|legacy}
# Hand the output back to the owner of the folder when run as root in a container.
trap 'if [ "$(id -u)" = 0 ]; then chown -R "$(stat -c %u:%g .)" dist build 2>/dev/null || true; fi' EXIT
uv sync --locked --no-editable --no-dev --group build --extra "$qt" --extra images --extra pdf
uv run --no-sync pyinstaller --noconfirm --clean --log-level WARN --onedir --name ufi \
    --collect-data ufi --collect-submodules pypdf \
    --distpath "dist/$qt" --workpath "build/$qt" --specpath "build/$qt" packaging/entry.py
# Use the system's C++ runtime: an older bundled copy stops newer graphics drivers loading.
rm -f "dist/$qt/ufi/_internal/libstdc++.so.6" "dist/$qt/ufi/_internal/libgcc_s.so.1"
uv run --no-sync python packaging/trim.py "dist/$qt/ufi"
uv run --no-sync python packaging/notices.py > "dist/$qt/ufi/THIRD_PARTY_NOTICES.txt"
cp LICENSE "dist/$qt/ufi/"
sh packaging/release.sh "$qt"
