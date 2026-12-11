# Experiment 2: packaged size, and Widgets or QML

**Run:** 2026-12-11. PySide6 6.9.3, PyInstaller 6.22.3, one-folder builds on Ubuntu 24.04 (not
yet on the old build base). Same window in each: sidebar, folder tree, treemap, progress bar.

![Widgets](images/widgets.png)
![QML](images/qml.png)

## Size
| Build | Installed | `.tar.xz` download |
|---|---:|---:|
| Widgets, PyInstaller default | 178 MB | 48 MB |
| QML, PyInstaller default | 480 MB | 130 MB |
| Widgets, trimmed | 164 MB | 44 MB |
| QML, trimmed | 175 MB | 46 MB |

PyInstaller's default QML build includes the whole QtWebEngine browser (199 MB), which the
window does not use. `packaging/trim.py` removes unused Qt parts, including the SVG and PDF
image readers; both trimmed builds were
started again on Wayland and X11.

Against the targets: installed size misses the 150 MB aim and is within the 200 MB upper
target. Download is well within 100 MB. These builds do not yet include the MCP SDK or any
real features, so the final figures will be larger. Possible further savings, untried: the
32 MB ICU data library and the bundled GTK libraries.

## Speed and memory (trimmed builds, Wayland, median of 5, 10,000 blocks)
| | Widgets | QML |
|---|---:|---:|
| Process start to treemap on screen | 310 ms | 430 ms |
| Memory (resident, idle) | 85 MB | 193 MB |

At 100,000 blocks (one run each, trimmed): Widgets 0.94 s and 105 MB, QML 1.12 s and 213 MB.
Untrimmed, from source, median of 5: Widgets 0.85 s, QML 1.00 s.

**Limits:** startup is not a cold-disk start. The QML treemap is a painted item sharing the
Widgets drawing code, not one QML object per block. Redraw on resize, hover and scrolling were
not measured.

## Look
Both reproduce the layout in UX_AND_DESIGN.md section 11. Widgets needed a custom painter for
the size bars and a style sheet for rounded panels. QML gives animation, gradients and shadows
with less work.

## Recommendation: Qt Widgets
It uses less than half the memory, starts sooner and is a little smaller, which matters on the
older machines the compatibility target covers. The trade-off is more effort for animated or
layered visuals like the card-dashboard reference.

## Newer PySide6
6.10 and later need glibc 2.34. Moving to them would drop Debian 10 and 11, Ubuntu 20.04,
Mint 20 and antiX 19 and 21.
