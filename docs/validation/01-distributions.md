# Experiment 1: one build across distributions

**Status: not finished. No distribution other than the development machine has been tested.**

**Run:** 2026-12-11. Builds were made and started on Ubuntu 24.04.5 (Wayland, and X11 under a
virtual display).

| System | Result |
|---|---|
| Ubuntu 24.04.5 (this laptop) | Both trimmed builds start |
| Debian 10, 11, 12, Ubuntu 20.04, 22.04, Fedora, clean containers | Not run: no Docker access |
| Linux Mint, antiX | Not verified: need a virtual machine or real hardware |

## Findings
- A build made on 24.04 needs `GLIBC_2.38`, so it will **not** start on Debian 12, Mint 21,
  Ubuntu 22.04 or anything older. Release builds must come from an old base.
- PySide6 6.9.3 is published for glibc 2.28, so the 2.28 floor is plausible but unproven.
- Libraries the build does not bundle, so the system must provide them: glibc, libGL, libEGL,
  libdrm, libxcb, libwayland-client, libwayland-cursor and libwayland-egl. This list comes from
  the 24.04 build and must be rechecked on the old-base build.

## To finish
With Docker access, from `prototypes/`: build with `packaging/Dockerfile.build` (usage in the
file), then run `packaging/check_distros.sh`. **Neither has been run yet**, so expect to fix them.
