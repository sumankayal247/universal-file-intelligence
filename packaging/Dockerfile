# Release builds are made on an old base so that they also start on older distributions.
# legacy: BASE=almalinux:8 (glibc 2.28). current: BASE=almalinux:9 (glibc 2.34).
#   docker build -f packaging/Dockerfile --build-arg BASE=almalinux:8 -t ufi-build-legacy .
#   docker run --rm -v "$PWD:/src" ufi-build-legacy packaging/build.sh legacy
ARG BASE=almalinux:8
FROM ${BASE}
RUN dnf install -y binutils tar xz findutils libglvnd-egl libglvnd-glx libxkbcommon-x11 \
    fontconfig dbus-libs libwayland-client libwayland-cursor libwayland-egl libdrm libxcb \
    xcb-util-wm xcb-util-image xcb-util-keysyms xcb-util-renderutil
# Qt 6.5+ needs this on X11 and old distributions lack it, so it is bundled into the build.
# dpkg is for writing the .deb.
RUN dnf install -y epel-release && dnf install -y xcb-util-cursor dpkg
RUN curl -LsSf https://astral.sh/uv/0.12.3/install.sh | env UV_INSTALL_DIR=/usr/local/bin sh
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_PYTHON_PREFERENCE=only-managed
WORKDIR /src
