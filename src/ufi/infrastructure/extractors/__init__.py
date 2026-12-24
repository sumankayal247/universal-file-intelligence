"""Identify a file and take metadata and text from it. Every file is untrusted input."""

import importlib.util
import json
import struct
import subprocess
import sys
import wave
import zipfile
from dataclasses import dataclass, field
from typing import BinaryIO

from ufi.infrastructure.extractors import containers, limits
from ufi.infrastructure.extractors.identify import disagrees, encoding, identify

__all__ = ["VERSION", "Result", "examine", "limits"]

VERSION = 1  # raise when results would change, so that files are read again
_NEW_OFFICE = (".docx", ".docm", ".xlsx", ".xlsm", ".pptx", ".pptm")


@dataclass
class Result:
    kind: str
    status: str = "done"
    meta: dict[str, object] = field(default_factory=dict)
    text: str = ""
    extension_disagrees: bool = False
    retry: bool = False  # the outcome depended on the moment, not only on the file


def examine(handle: BinaryIO, name: str, want_text: bool = True) -> Result:
    """Look at an open file. Problems with the file become a status, never an exception."""
    handle.seek(0)
    head = handle.read(8192)
    result = Result(identify(head))
    try:
        _details(handle, head, result, want_text)
    except containers.TooLarge:
        result.status, result.text = "too_large", ""
    except containers.Encrypted:
        result.status, result.text = "encrypted", ""
    except MemoryError:
        result.status, result.text = "too_large", ""
    except OSError as error:
        if error.errno is not None:
            raise  # the file could not be read, which is not the same as being broken
        result.status, result.text = "damaged", ""  # a decompressor rejecting its input
    except Exception:  # decoders of hostile data can raise almost anything
        result.status, result.text = "damaged", ""
    protected = result.kind == "legacy-office" and name.lower().endswith(_NEW_OFFICE)
    if protected:  # a password-protected Office file is stored in the old container
        result.status = "encrypted"
    result.extension_disagrees = not protected and disagrees(result.kind, name)
    return result


def _details(handle: BinaryIO, head: bytes, result: Result, want_text: bool) -> None:
    kind = result.kind
    if kind == "png":
        width, height = struct.unpack_from(">II", head, 16)
        result.meta = {"width": width, "height": height}
    elif kind == "gif":
        width, height = struct.unpack_from("<HH", head, 6)
        result.meta = {"width": width, "height": height}
    elif kind == "bmp":
        width, height = struct.unpack_from("<ii", head, 18)
        result.meta = {"width": width, "height": abs(height)}
    elif kind == "jpeg":
        result.meta = _jpeg_size(handle)
    elif kind == "wav":
        handle.seek(0)
        with wave.open(handle, "rb") as sound:
            result.meta = {"seconds": round(sound.getnframes() / sound.getframerate(), 2)}
    elif kind == "tar":
        result.meta = dict(containers.tar_summary(handle))
    elif kind == "zip":
        _zip(handle, result, want_text)
    elif kind == "text" and want_text:
        _plain_text(handle, head, result)
    elif kind == "pdf" and want_text:
        _pdf(handle, result)


def _jpeg_size(handle: BinaryIO) -> dict[str, object]:
    handle.seek(2)
    for _ in range(200):  # segments before the frame header
        marker, code, length = struct.unpack(">BBH", handle.read(4))
        if marker != 0xFF or length < 2:
            break
        if 0xC0 <= code <= 0xCF and code not in (0xC4, 0xC8, 0xCC):
            _, height, width = struct.unpack(">BHH", handle.read(5))
            return {"width": width, "height": height}
        handle.seek(length - 2, 1)
    raise ValueError("no frame header")


def _zip(handle: BinaryIO, result: Result, want_text: bool) -> None:
    with containers.open_zip(handle) as archive:
        result.kind = containers.zip_kind(archive)
        if result.kind == "zip":
            members = archive.infolist()
            result.meta = {
                "entries": len(members),
                "unpacked": sum(member.file_size for member in members),
            }
            return
        budget = containers.Budget()
        names = archive.namelist()
        if result.kind in ("docx", "xlsx", "pptx"):
            _properties(archive, budget, names, "docProps/core.xml", result)
            parts = {
                "docx": ["word/document.xml"],
                "xlsx": ["xl/sharedStrings.xml"],
                "pptx": sorted(n for n in names if n.startswith("ppt/slides/slide")),
            }[result.kind]
            only: tuple[str, ...] = ("t",)
        elif result.kind in ("odt", "ods", "odp"):
            _properties(archive, budget, names, "meta.xml", result)
            parts, only = ["content.xml"], ()
        else:
            return
        if not want_text:
            return
        for part in parts:
            if part not in names or not part.endswith(".xml"):
                continue
            text, cut = containers.xml_text(budget.read(archive, part), only)
            result.text = (result.text + text)[: limits.MAX_TEXT]
            if cut or len(result.text) >= limits.MAX_TEXT:
                result.status = "partial"
                return


def _properties(
    archive: zipfile.ZipFile,
    budget: containers.Budget,
    names: list[str],
    part: str,
    result: Result,
) -> None:
    if part not in names:
        return
    data = budget.read(archive, part)
    for key, element in (("title", "title"), ("author", "creator")):
        value = containers.xml_text(data, (element,))[0].strip()
        if value:
            result.meta[key] = value[:500]


def _plain_text(handle: BinaryIO, head: bytes, result: Result) -> None:
    handle.seek(0)
    data = handle.read(limits.MAX_READ + 1)
    text = data[: limits.MAX_READ].decode(encoding(head) or "utf-8", "replace")
    if len(data) > limits.MAX_READ or len(text) > limits.MAX_TEXT:
        result.status = "partial"
    result.text = text[: limits.MAX_TEXT]


def _pdf(handle: BinaryIO, result: Result) -> None:
    if importlib.util.find_spec("pypdf") is None:
        result.status, result.retry = "unsupported", True
        return
    handle.seek(0)
    data = handle.read(limits.MAX_READ + 1)
    if len(data) > limits.MAX_READ:
        raise containers.TooLarge("PDF larger than the limit")
    try:
        # A packaged build is its own reader. From source, run isolated (-I): nothing in the
        # current folder or the environment is imported.
        if getattr(sys, "frozen", False):
            command = [sys.executable, "--pdf-worker"]
        else:
            command = [sys.executable, "-I", "-m", "ufi.infrastructure.extractors.pdf_worker"]
        done = subprocess.run(
            [*command, str(limits.MAX_TEXT)],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=limits.SECONDS,
            # So that Ctrl+C reaches us, which stops between files, and not the reader.
            start_new_session=sys.platform != "win32",
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
        answer = json.loads(done.stdout)
        result.status, result.text = answer["status"], answer["text"]
    except subprocess.TimeoutExpired:
        result.status, result.retry = "too_large", True
    except (ValueError, KeyError):
        result.status, result.retry = "damaged", True  # the reader died; look again later
