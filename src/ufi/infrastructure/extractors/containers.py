"""ZIP-based documents and archives, read within limits. Nothing is written to disk."""

import tarfile
import zipfile
from typing import BinaryIO, cast
from xml.parsers import expat

from ufi.infrastructure.extractors import limits


class TooLarge(Exception):
    pass


class Encrypted(Exception):
    pass


def open_zip(handle: BinaryIO) -> zipfile.ZipFile:
    """Check the size of the list of contents before zipfile loads it."""
    # zipfile's own reader of the end records, so that the figures checked here (including
    # the ZIP64 ones) are exactly the figures it will act on. Python is pinned to 3.12.
    record = zipfile._EndRecData(handle)  # type: ignore[attr-defined]
    if record is None:
        raise zipfile.BadZipFile("no list of contents")
    entries, size = record[4], record[5]
    if entries > limits.MAX_ENTRIES or size > limits.MAX_DIRECTORY:
        raise TooLarge(f"{entries} entries")
    handle.seek(0)
    archive = zipfile.ZipFile(handle)
    if len(archive.infolist()) > limits.MAX_ENTRIES:
        raise TooLarge("too many entries")
    return archive


def zip_kind(archive: zipfile.ZipFile) -> str:
    names = set(archive.namelist())
    for marker, kind in (
        ("word/document.xml", "docx"),
        ("xl/workbook.xml", "xlsx"),
        ("ppt/presentation.xml", "pptx"),
    ):
        if marker in names:
            return kind
    if "mimetype" in names:
        info = archive.getinfo("mimetype")
        if info.file_size < 200 and not info.flag_bits & 1:
            mimetype = archive.read(info).decode("ascii", "replace")
            for end, kind in (
                ("opendocument.text", "odt"),
                ("opendocument.spreadsheet", "ods"),
                ("opendocument.presentation", "odp"),
                ("epub+zip", "epub"),
            ):
                if mimetype.endswith(end):
                    return kind
    return "zip"


class Budget:
    """Counts what has been unpacked from one container."""

    def __init__(self) -> None:
        self.left = limits.MAX_UNPACKED

    def read(self, archive: zipfile.ZipFile, name: str) -> bytes:
        info = archive.getinfo(name)
        if info.flag_bits & 1:
            raise Encrypted
        with archive.open(info) as member:
            data = member.read(self.left + 1)
        if len(data) > self.left:
            raise TooLarge("unpacks to more than the limit")
        self.left -= len(data)
        return data


class _Enough(Exception):
    pass


def xml_text(data: bytes, only: tuple[str, ...] = ()) -> tuple[str, bool]:
    """Character data of an XML document and whether it was cut short.

    A document type declaration is refused, which rules out entity expansion.
    only restricts to the text of elements with these local names.
    """
    parts: list[str] = []
    length = 0
    inside = 0

    def refuse(*_: object) -> None:
        raise ValueError("XML with a document type declaration")

    def local(name: str) -> str:
        return name.rpartition(":")[2]

    def start(name: str, _attributes: object) -> None:
        nonlocal inside
        inside += local(name) in only

    def end(name: str) -> None:
        nonlocal inside
        inside -= local(name) in only
        if local(name) in ("p", "h", "si", "tr", "table-row"):
            collect("\n", forced=True)

    def collect(text: str, forced: bool = False) -> None:
        nonlocal length
        if only and not inside and not forced:
            return
        parts.append(text)
        length += len(text)
        if length > limits.MAX_TEXT:
            raise _Enough

    parser = expat.ParserCreate()
    parser.StartDoctypeDeclHandler = refuse
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = collect
    try:
        parser.Parse(data, True)
    except _Enough:
        return "".join(parts)[: limits.MAX_TEXT], True
    return "".join(parts), False


class _SmallReads:
    """tarfile loads long names and extension headers whole; refuse absurd ones."""

    def __init__(self, handle: BinaryIO) -> None:
        self.seek, self.tell = handle.seek, handle.tell
        self._handle = handle

    def read(self, size: int = -1) -> bytes:
        if not 0 <= size <= 1_000_000:
            raise TooLarge("a header larger than the limit")
        return self._handle.read(size)


def tar_summary(handle: BinaryIO) -> dict[str, int]:
    """Entries and unpacked size of an uncompressed tar, found by seeking between headers."""
    handle.seek(0)
    entries = size = 0
    with tarfile.open(fileobj=cast(BinaryIO, _SmallReads(handle)), mode="r:") as archive:
        while member := archive.next():
            entries += 1
            size += member.size
            if entries > limits.MAX_ENTRIES:
                raise TooLarge("too many entries")
    return {"entries": entries, "unpacked": size}
