#!/bin/sh
# Start the build from build.sh in clean containers. Usage: check_distros.sh current|legacy
set -eu
qt=${1:?usage: check_distros.sh current|legacy}
case "$qt" in
    legacy) images="debian:10 debian:11 debian:12 ubuntu:20.04 ubuntu:22.04 ubuntu:24.04 fedora:latest" ;;
    current) images="debian:12 ubuntu:22.04 ubuntu:24.04 fedora:latest" ;;
    *) echo "unknown Qt set: $qt" >&2; exit 2 ;;
esac
failed=0
for image in $images; do
    if output=$(docker run --rm -v "$PWD/dist/$qt:/dist:ro" \
        -v "$PWD/packaging/inside_check.sh:/check.sh:ro" "$image" sh /check.sh 2>&1); then
        echo "$image: PASS"
    else
        echo "$image: FAIL"
        failed=1
    fi
    echo "$output" | grep -E '^(needs|package not available|SETUP|FAILED|error)' |
        sed "s/^/$image:   /" || true
done
exit "$failed"
