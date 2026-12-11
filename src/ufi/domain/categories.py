"""A rough category from the file name alone. Content identification comes in Phase 5."""

import os

_EXTENSIONS = {
    "Video": "mp4 mkv mov avi webm m4v mpg mpeg wmv flv",
    "Images": "jpg jpeg png gif bmp webp heic tif tiff svg raw cr2 nef psd",
    "Audio": "mp3 flac wav ogg m4a aac opus wma",
    "Documents": "pdf doc docx odt rtf txt md xls xlsx ods csv ppt pptx odp epub",
    "Archives": "zip tar gz bz2 xz zst 7z rar iso",
    "Programs": "exe msi deb rpm appimage apk jar so dll bin",
    "Code": "py js ts c h cpp hpp java rs go rb php sh html css json xml yaml yml toml sql",
}
_BY_EXTENSION = {
    f".{extension}": name for name, listed in _EXTENSIONS.items() for extension in listed.split()
}
CATEGORIES = (*_EXTENSIONS, "Other")


def extension(name: bytes) -> str:
    return os.path.splitext(name)[1].decode("utf-8", "backslashreplace").lower() or "(none)"


def category(name: bytes) -> str:
    return _BY_EXTENSION.get(extension(name), "Other")
