import io
import struct
import zipfile

import pytest

from tests import samples
from ufi.infrastructure import extractors
from ufi.infrastructure.extractors import Result, containers, examine, limits


def run(data, name="file"):
    return examine(io.BytesIO(data), name)


@pytest.mark.parametrize(
    "data, kind",
    [
        (samples.png(), "png"),
        (samples.gif(), "gif"),
        (samples.jpeg(), "jpeg"),
        (samples.wav(), "wav"),
        (samples.docx(), "docx"),
        (samples.xlsx(), "xlsx"),
        (samples.pptx(), "pptx"),
        (samples.odt(), "odt"),
        (samples.zipped({"a.txt": "x"}), "zip"),
        (samples.tar({"a": b"x"}), "tar"),
        (samples.pdf(), "pdf"),
        (b"\x1f\x8b\x08\0rest", "gzip"),
        (b"7z\xbc\xaf\x27\x1c", "7z"),
        (b"\x7fELF\2\1\1", "elf"),
        (b"MZ\x90\0", "windows-program"),
        (b"\0\0\0\x20ftypisom\0\0\0\0", "mp4"),
        (b"ID3\3\0\0\0", "mp3"),
        (b"SQLite format 3\0", "sqlite"),
        (b"just some words\n", "text"),
        ("héllo wörld".encode("utf-16"), "text"),
        (b"", "empty"),
        (b"\0\1\2\3" * 40, "unknown"),
    ],
)
def test_identified_by_content(data, kind):
    assert run(data).kind == kind


@pytest.mark.parametrize(
    "data, name, disagrees",
    [
        (samples.png(), "photo.jpg", True),
        (samples.png(), "photo.PNG", False),
        (samples.jpeg(), "a.jpeg", False),
        (samples.zipped({"a": "x"}), "game.save", False),
        (samples.docx(), "essay.pdf", True),
        (b"words", "readme.jpg", True),
        (b"print(1)", "script.py", False),
        (samples.png(), "noextension", False),
    ],
)
def test_extension_disagreement(data, name, disagrees):
    assert run(data, name).extension_disagrees is disagrees


def test_metadata():
    assert run(samples.png()).meta == {"width": 3, "height": 2}
    assert run(samples.gif()).meta == {"width": 5, "height": 4}
    assert run(samples.jpeg()).meta == {"width": 7, "height": 6}
    assert run(samples.wav()).meta == {"seconds": 2.0}
    assert run(samples.zipped({"a": "12345", "b": "1"})).meta == {"entries": 2, "unpacked": 6}
    assert run(samples.tar({"a": b"123"})).meta == {"entries": 1, "unpacked": 3}
    assert run(samples.docx()).meta == {"title": "Plan", "author": "Asha"}


@pytest.mark.parametrize(
    "data, text",
    [
        (samples.docx(), "Quarterly report"),
        (samples.xlsx(), "Budget"),
        (samples.pptx(), "Slide words"),
        (samples.odt(), "Open words"),
        (b"plain notes", "plain notes"),
        ("caf\xe9".encode("utf-16"), "caf\xe9"),
        (samples.pdf(), "Hello PDF"),
    ],
)
def test_text(data, text):
    result = run(data)
    assert result.status == "done" and result.text.strip() == text


def test_hostile_xml_is_refused():
    bomb = (
        '<!DOCTYPE d [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;">]>'
        '<w:document xmlns:w="w"><w:t>&b;</w:t></w:document>'
    )
    for body in (bomb, bomb.encode("utf-16")):
        result = run(samples.zipped({"word/document.xml": body}))
        assert (result.status, result.text) == ("damaged", "")


def test_unpacking_is_bounded(monkeypatch):
    monkeypatch.setattr(limits, "MAX_UNPACKED", 1000)
    huge = samples.zipped({"word/document.xml": "<d>" + "a" * 100_000 + "</d>"})
    assert run(huge).status == "too_large"


def test_too_many_entries(monkeypatch):
    monkeypatch.setattr(limits, "MAX_ENTRIES", 10)
    many = samples.zipped({str(n): "" for n in range(50)})
    result = run(many)
    assert result.status == "too_large" and result.kind == "zip"


def test_text_is_capped(monkeypatch):
    monkeypatch.setattr(limits, "MAX_TEXT", 10)
    result = run(b"abcdefghij" * 5)
    assert (result.status, result.text) == ("partial", "abcdefghij")
    result = run(samples.docx("y" * 100))
    assert result.status == "partial" and len(result.text) == 10


def test_large_files_are_not_read_whole(monkeypatch):
    monkeypatch.setattr(limits, "MAX_READ", 100)
    assert run(samples.pdf()).status == "too_large"
    assert run(b"a" * 500).status == "partial"


def test_encrypted_member():
    data = bytearray(samples.docx())
    # Set the "encrypted" bit in every central directory entry.
    position = data.find(b"PK\x01\x02")
    while position != -1:
        data[position + 8] |= 1
        position = data.find(b"PK\x01\x02", position + 4)
    assert run(bytes(data)).status == "encrypted"


@pytest.mark.parametrize(
    "data",
    [
        samples.docx()[:80],
        samples.zipped({"word/document.xml": "<broken"}),
        samples.png()[:20],
        samples.jpeg()[:6],
        samples.wav()[:20],
        samples.tar({"a": b"x" * 2000})[:700],
        samples.pdf()[:60],
        b"PK\x03\x04 garbage",
    ],
)
def test_truncated_and_broken_files_never_raise(data):
    result = run(data)
    assert isinstance(result, Result) and result.status in ("done", "damaged", "partial")


def test_every_prefix_of_every_sample_is_handled():
    for data in (samples.png(), samples.jpeg(), samples.docx(), samples.tar({"a": b"x"})):
        for length in range(0, len(data), 7):
            run(data[:length])


def test_nothing_is_unpacked_to_disk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    run(samples.zipped({"../escape": "x", "/abs": "y"}, zipfile.ZIP_STORED))
    run(samples.tar({"../escape": b"x"}))
    assert list(tmp_path.iterdir()) == []


def test_pdf_worker_ignores_python_files_in_the_current_folder(tmp_path, monkeypatch):
    marker = tmp_path / "ran"
    for name in ("pypdf.py", "json.py", "logging.py"):
        (tmp_path / name).write_text(f"open({str(marker)!r}, 'w').close()\n")
    monkeypatch.chdir(tmp_path)
    result = run(samples.pdf())
    assert not marker.exists() and result.text.strip() == "Hello PDF"


def test_zip64_record_cannot_hide_the_entry_count(monkeypatch):
    data = bytearray(samples.zipped({str(n): "" for n in range(70_000)}, zipfile.ZIP_STORED))
    end = data.rfind(b"PK\x05\x06")
    struct.pack_into("<HHI", data, end + 8, 1, 1, 46)  # the short record now says "1 entry"
    monkeypatch.setattr(
        containers.zipfile, "ZipFile", lambda *_: pytest.fail("the whole list was loaded")
    )
    assert run(bytes(data)).status == "too_large"


def test_huge_tar_name_header_is_not_loaded():
    assert run(samples.tar({"n" * 2_000_000: b"x"})).status == "too_large"


def test_corrupt_bzip2_member_is_damaged_not_unreadable():
    data = bytearray(samples.zipped({"word/document.xml": "x" * 5000}, zipfile.ZIP_BZIP2))
    start = data.find(b"BZh")
    data[start + 10 : start + 20] = b"\xff" * 10
    assert run(bytes(data)).status == "damaged"


def test_a_real_read_error_is_still_raised():
    class Failing(io.BytesIO):
        def read(self, *_):
            raise OSError(5, "Input/output error")

    with pytest.raises(OSError):
        examine(Failing(b"x"), "file")


@pytest.mark.parametrize(
    "data, name",
    [
        (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 64, "Thumbs.db"),
        (b"\xff\xf3\x90\0" + b"\0" * 64, "voice.mp3"),
        (b"\xff\xfa\x90\0" + b"\0" * 64, "song.mp3"),
        (b"ID3\3\0\0\0", "song.flac"),
        (b"%!PS-Adobe-3.0\n", "logo.ai"),
        (b"\0\1\2\3" * 40, "old.mov"),
    ],
)
def test_common_files_are_not_called_misleading(data, name):
    assert run(data, name).extension_disagrees is False


@pytest.mark.parametrize("name", ["locked.docx", "locked.XLSX", "locked.pptx"])
def test_password_protected_office_files_are_encrypted(name):
    result = run(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 64, name)
    assert (result.status, result.extension_disagrees) == ("encrypted", False)


def test_results_that_depend_on_the_moment_are_marked_for_retry(monkeypatch):
    monkeypatch.setattr(limits, "SECONDS", 0)
    slow = run(samples.pdf())
    assert slow.retry and slow.status == "too_large"
    monkeypatch.setattr(extractors.importlib.util, "find_spec", lambda _: None)
    missing = run(samples.pdf())
    assert missing.retry and missing.status == "unsupported"
    assert not run(samples.docx()).retry
