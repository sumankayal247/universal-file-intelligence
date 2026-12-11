# Experiment 1: one build across distributions

**Run:** 2026-12-11. Built in `packaging/Dockerfile.build` (AlmaLinux 8, bundled Python 3.12),
checked with `packaging/check_distros.sh`. The build needs glibc 2.28.

## Results
Clean containers, X11 on a virtual display, trimmed builds. Each run started the app, drew the
window with 400 blocks and exited.

| System | Widgets | QML |
|---|---|---|
| Debian 10, 11, 12 | pass | pass |
| Ubuntu 20.04, 22.04, 24.04 | pass | pass |
| Fedora (`latest` on the run date) | pass | pass |
| Ubuntu 24.04.5, this laptop, real Wayland desktop | pass | pass |
| Linux Mint, antiX | **not verified** | **not verified** |

Containers share this laptop's kernel and have no real desktop or graphics driver. Mint and
antiX need a virtual machine or real hardware before they can be listed as supported.

Test fixes needed: Debian 10 packages come from `archive.debian.org`; Debian 11's security pool
returned 404, so that source is skipped.

## Libraries the system must provide
A container with only the virtual display installed lacked these. The check installs them
before starting the apps. Desktop installs normally have them; that was not checked.

| Library | Debian / Ubuntu | Fedora |
|---|---|---|
| libEGL.so.1 | libegl1 | libglvnd-egl |
| libwayland-client.so.0 | libwayland-client0 | libwayland-client |
| libwayland-cursor.so.0 | libwayland-cursor0 | libwayland-cursor |
| libwayland-egl.so.1 | libwayland-egl1 | libwayland-egl |

The check also installs the other packages in the table inside `packaging/inside_check.sh`.
Some of them may be needed without appearing above, because `ldd` was only run on the Qt
libraries and the X11 platform plugin.

## Problems found and fixed
- **QML could not start on this laptop** when the build carried the old base system's
  `libstdc++`: the newer graphics driver could not load, and the app aborted. The build now
  uses the system's `libstdc++` and `libgcc_s`.
- **`libxcb-cursor`**, which Qt 6.5 and later needs on X11, is not in the AlmaLinux 8 default
  packages. The build image now takes it from EPEL and bundles it.
- A build made on Ubuntu 24.04 needs glibc 2.38, so release builds must come from an old base.

A harmless `Fontconfig warning` about `reset-dirs` appears on Ubuntu 24.04, where the bundled
older fontconfig reads a newer configuration file.
