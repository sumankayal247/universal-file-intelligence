"""Write the licences of everything that ships inside a build."""

from importlib import metadata

SHIPPED = ("PySide6", "PySide6_Essentials", "PySide6_Addons", "shiboken6", "pillow", "pypdf",
           "pyinstaller")  # fmt: skip

print("Universal File Intelligence includes the following third-party software.\n")
print("Qt and PySide6 are used under the LGPL-3.0. They are separate shared libraries in the")
print("_internal folder, which you may replace with your own builds. Source code:")
print("https://download.qt.io/official_releases/ and https://code.qt.io/")
print("Python is used under the PSF licence: https://docs.python.org/3/license.html\n")
for name in SHIPPED:
    try:
        dist = metadata.distribution(name)
    except metadata.PackageNotFoundError:
        continue
    licence = dist.metadata.get("License-Expression") or dist.metadata.get("License") or "see below"
    print(f"{'=' * 70}\n{dist.metadata['Name']} {dist.version}: {licence.splitlines()[0]}")
    for file in dist.files or []:
        if any(word in file.name.upper() for word in ("LICENSE", "LICENCE", "COPYING")):
            path = file.locate()
            if path.is_file() and file.suffix not in (".py", ".pyc"):
                print(f"\n--- {file.name}\n{path.read_text(errors='replace')}")
