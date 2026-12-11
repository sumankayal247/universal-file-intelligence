# Experiment 2: packaged size, and Widgets or QML

**Run:** 2026-12-11. PySide6 6.9.3, PyInstaller 6.22.3, one-folder builds made on AlmaLinux 8
(glibc 2.28) and measured on this Ubuntu 24.04 laptop. Same window in each: sidebar, folder
tree, treemap, progress bar.

![Widgets](images/widgets.png)
![QML](images/qml.png)

## Size
| Build | Installed | `.tar.xz` download |
|---|---:|---:|
| Widgets, PyInstaller default | 184 MB | 49 MB |
| QML, PyInstaller default | 480 MB | 128 MB |
| Widgets, trimmed | 171 MB | 45 MB |
| QML, trimmed | 175 MB | 45 MB |

PyInstaller's default QML build includes the whole QtWebEngine browser, which the window does
not use. `packaging/trim.py` removes unused Qt parts, including the SVG and PDF image readers.

Against the targets: installed size misses the 150 MB aim and is within the 200 MB upper
target. Download is well within 100 MB. These builds do not yet include the MCP SDK or any
real features, so the final figures will be larger. Possible further savings, untried: the ICU
data library and the bundled GTK libraries.

## Speed and memory (trimmed builds, Wayland)
| | Widgets | QML |
|---|---:|---:|
| Start to treemap, 10,000 blocks (median of 5) | 270 ms | 410 ms |
| Memory, 10,000 blocks | 88 MB | 196 MB |
| Start to treemap, 100,000 blocks (one run) | 800 ms | 940 ms |
| Memory, 100,000 blocks | 110 MB | 215 MB |

**Limits:** startup is not a cold-disk start. The two clocks stop at slightly different points
(Widgets when painting runs, QML when the frame is shown), which favours Widgets a little. The
QML treemap is a painted item sharing the Widgets drawing code, not one QML object per block.
Redraw on resize, hover and scrolling were not measured.

## Look
Both show the sidebar, folder tree with size bars, treemap and progress bar from
UX_AND_DESIGN.md section 11. Neither has the file-type legend or a light theme yet, and the
treemap shows type mostly by colour, which the design rules do not allow in the finished app.
Widgets needed a custom painter for the size bars and a style sheet for rounded panels. QML is
expected to make animation and shadows easier; the prototype did not test shadows.

## Recommendation: Qt Widgets
It uses less than half the memory, starts sooner and is a little smaller, which matters on the
older machines the compatibility target covers. The trade-off is more effort for animated or
layered visuals like the card-dashboard reference.

## Newer PySide6
6.10 and later need glibc 2.34. Moving to them would drop Debian 10 and 11, Ubuntu 20.04,
Mint 20 and antiX 19 and 21.
