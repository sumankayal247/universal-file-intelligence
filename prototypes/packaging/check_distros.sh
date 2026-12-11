#!/bin/sh
# Check each build under a virtual X11 display in clean containers. Run from prototypes/
# after Dockerfile.build has produced dist/.
set -u
for image in ${*:-debian:10 debian:11 debian:12 ubuntu:20.04 ubuntu:22.04 ubuntu:24.04 fedora:latest}; do
    docker run --rm -v "$PWD/dist:/dist:ro" -v "$PWD/packaging/inside_check.sh:/check.sh:ro" \
        "$image" sh /check.sh 2>&1 | sed "s/^/$image: /"
done
