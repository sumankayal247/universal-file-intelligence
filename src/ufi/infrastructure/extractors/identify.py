"""What a file is, judged by its leading bytes."""

import codecs

# kind -> extensions that agree with it
EXTENSIONS = {
    "png": "png",
    "jpeg": "jpg jpeg jpe jfif",
    "gif": "gif",
    "bmp": "bmp",
    "webp": "webp",
    "tiff": "tif tiff dng cr2 nef arw",
    "mp4": "mp4 m4v m4a mov 3gp heic heif avif",
    "matroska": "mkv webm mka",
    "avi": "avi",
    "wav": "wav",
    "mp3": "mp3 flac aac",  # an ID3 tag can precede other audio
    "flac": "flac",
    "ogg": "ogg oga ogv opus",
    "pdf": "pdf ai",
    "docx": "docx docm dotx",
    "xlsx": "xlsx xlsm xltx",
    "pptx": "pptx pptm potx ppsx",
    "odt": "odt ott",
    "ods": "ods ots",
    "odp": "odp otp",
    "epub": "epub",
    "legacy-office": "doc xls ppt msi msg",
    "gzip": "gz tgz svgz",
    "bzip2": "bz2 tbz2",
    "xz": "xz txz",
    "zstd": "zst tzst",
    "7z": "7z",
    "rar": "rar",
    "tar": "tar",
    "elf": "so bin elf o appimage",
    "windows-program": "exe dll sys scr",
    "sqlite": "db sqlite sqlite3",
}
# Extensions that promise a particular binary format.
KNOWN = {extension for listed in EXTENSIONS.values() for extension in listed.split()}
# Extensions that many unrelated programs use for their own files.
_GENERIC = {"db", "bin", "dat", "o", "sys", "ai"}

_PREFIXES = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpeg"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
    (b"BM", "bmp"),
    (b"II*\0", "tiff"),
    (b"MM\0*", "tiff"),
    (b"\x1a\x45\xdf\xa3", "matroska"),
    (b"ID3", "mp3"),
    (b"fLaC", "flac"),
    (b"OggS", "ogg"),
    (b"%PDF-", "pdf"),
    (b"PK\x03\x04", "zip"),
    (b"PK\x05\x06", "zip"),
    (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "legacy-office"),
    (b"\x1f\x8b", "gzip"),
    (b"BZh", "bzip2"),
    (b"\xfd7zXZ\0", "xz"),
    (b"\x28\xb5\x2f\xfd", "zstd"),
    (b"7z\xbc\xaf\x27\x1c", "7z"),
    (b"Rar!\x1a\x07", "rar"),
    (b"\x7fELF", "elf"),
    (b"MZ", "windows-program"),
    (b"SQLite format 3\0", "sqlite"),
)


def identify(head: bytes) -> str:
    """The kind of file that starts with head (pass at least 4 KiB if there is that much)."""
    if not head:
        return "empty"
    if head[:4] == b"RIFF":
        return {b"WAVE": "wav", b"AVI ": "avi", b"WEBP": "webp"}.get(head[8:12], "unknown")
    if head[4:8] == b"ftyp":
        return "mp4"
    # An MPEG layer III frame header; the UTF-16 mark FF FE does not match this.
    if len(head) > 1 and head[0] == 0xFF and head[1] & 0xE6 == 0xE2:
        return "mp3"
    for prefix, kind in _PREFIXES:
        if head.startswith(prefix):
            # "BM" and "MZ" are short enough to begin ordinary text.
            if kind in ("bmp", "windows-program") and encoding(head):
                break
            return kind
    if head[257:262] == b"ustar":
        return "tar"
    return "text" if encoding(head) else "unknown"


def encoding(head: bytes) -> str | None:
    """The text encoding of head, or None if it is not text."""
    if head.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return "utf-16"
    if b"\0" in head:
        return None
    try:
        # The sample may end in the middle of a character, which is not an error.
        text = codecs.getincrementaldecoder("utf-8-sig")().decode(head)
    except UnicodeDecodeError:
        return None
    control = sum(1 for char in text if char < " " and char not in "\t\n\r\f\x1b")
    return "utf-8-sig" if control <= len(text) // 100 else None


def disagrees(kind: str, name: str) -> bool:
    """Whether the name's extension promises something else than the content is."""
    stem, dot, extension = name.rpartition(".")
    if not dot or not stem:
        return False
    extension = extension.lower()
    # Containers are used under all sorts of extensions, and "unknown" may only mean a
    # variant we do not recognise.
    if extension in _GENERIC or kind in ("zip", "unknown", "empty"):
        return False
    if kind == "text":
        return extension in KNOWN  # words wearing a picture or document extension
    return extension not in EXTENSIONS.get(kind, "").split() and extension in KNOWN | {"zip", "txt"}
