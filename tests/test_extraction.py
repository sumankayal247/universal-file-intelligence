import os

import pytest

from tests import samples
from ufi.app import cli
from ufi.application import extraction as extraction_module
from ufi.application.extraction import Extraction
from ufi.application.scanner import Scanner
from ufi.infrastructure import extractors
from ufi.infrastructure.database import open_database

posix_only = pytest.mark.skipif(os.name != "posix", reason="POSIX filesystem features")


@pytest.fixture
def db(tmp_path):
    database = open_database(tmp_path / "ufi.db")
    yield database
    database.close()


def scan(db, tmp_path, path):
    scanner = Scanner(db, tmp_path / "locks")
    scanner.run(scanner.start(path))


@pytest.fixture
def root(tmp_path):
    base = tmp_path / "docs"
    (base / "sub").mkdir(parents=True)
    (base / "plan.docx").write_bytes(samples.docx())
    (base / "sub" / "notes.txt").write_text("remember the milk")
    (base / "sub" / "fake.jpg").write_bytes(samples.png())
    (base / "broken.docx").write_bytes(samples.docx()[:60])
    for number, path in enumerate(sorted(p for p in base.rglob("*") if p.is_file())):
        os.utime(path, (1_600_000_000 + number,) * 2)
    return base


def stored(db, name):
    return db.execute(
        "SELECT i.kind, i.status, i.mismatch, t.content FROM file_info i"
        " LEFT JOIN file_text t ON t.root_id = i.root_id AND t.path = i.path"
        " WHERE CAST(i.path AS TEXT) LIKE ?",
        (f"%{name}",),
    ).fetchone()


def test_extract_stores_type_metadata_and_text(db, tmp_path, root):
    scan(db, tmp_path, root)
    report = Extraction(db).run()
    assert report.processed == 4 and report.complete
    assert report.statuses == {"done": 3, "damaged": 1}
    assert stored(db, "notes.txt") == ("text", "done", 0, "remember the milk")
    assert stored(db, "fake.jpg") == ("png", "done", 1, None)
    assert stored(db, "plan.docx")[3].strip() == "Quarterly report"


def test_unchanged_files_are_not_read_again(db, tmp_path, root):
    scan(db, tmp_path, root)
    Extraction(db).run()
    again = Extraction(db).run()
    assert (again.processed, again.skipped) == (0, 4)


def test_changed_files_and_new_extractor_versions_are_redone(db, tmp_path, root, monkeypatch):
    scan(db, tmp_path, root)
    Extraction(db).run()
    (root / "sub" / "notes.txt").write_text("buy bread instead")
    assert Extraction(db).run().processed == 1
    assert stored(db, "notes.txt")[3] == "buy bread instead"
    monkeypatch.setattr(extraction_module, "VERSION", 999)
    assert Extraction(db).run().processed == 4


def test_scope_stop_and_forgetting(db, tmp_path, root):
    scan(db, tmp_path, root)
    assert Extraction(db).run(root / "sub").processed == 2
    calls = []
    stopped = Extraction(db).run(should_stop=lambda: calls.append(1) or len(calls) > 1)
    assert not stopped.complete and stopped.processed == 1
    Extraction(db).run()
    (root / "sub" / "notes.txt").unlink()
    scan(db, tmp_path, root)
    Extraction(db).run()
    assert stored(db, "notes.txt") is None
    assert db.execute("SELECT count(*) FROM file_text").fetchone() == (1,)


@posix_only
def test_links_swapped_in_after_the_scan_are_not_read(db, tmp_path, root):
    outside = tmp_path / "outside.txt"
    outside.write_text("secret")
    scan(db, tmp_path, root)
    (root / "sub" / "notes.txt").unlink()
    (root / "sub" / "notes.txt").symlink_to(outside)
    report = Extraction(db).run()
    assert len(report.errors) == 1
    assert db.execute("SELECT count(*) FROM file_text WHERE content = 'secret'").fetchone() == (0,)


def test_inspect_command(tmp_path, capsys):
    (tmp_path / "fake.jpg").write_bytes(samples.png())
    assert cli.main(["inspect", str(tmp_path / "fake.jpg")]) == 0
    out = capsys.readouterr().out
    assert "png" in out and "width: 3" in out and "extension disagrees" in out


@pytest.mark.parametrize("name", ["missing", "."])
def test_inspect_errors(tmp_path, capsys, name):
    assert cli.main(["inspect", str(tmp_path / name)]) == 1
    assert capsys.readouterr().err.startswith("error[unreadable_file]:")


@posix_only
def test_inspect_does_not_follow_a_link(tmp_path, capsys):
    (tmp_path / "target").write_text("x")
    (tmp_path / "link").symlink_to(tmp_path / "target")
    assert cli.main(["inspect", str(tmp_path / "link")]) == 1
    assert capsys.readouterr().err.startswith("error[unreadable_file]:")


def test_extract_command(root, capsys):
    assert cli.main(["scan", str(root)]) == 0
    capsys.readouterr()
    assert cli.main(["extract", str(root)]) == 0
    out = capsys.readouterr().out
    assert "4 files read" in out and "damaged: 1" in out
    assert "1 with a misleading extension" in out


def test_extract_needs_a_scan(tmp_path, capsys):
    assert cli.main(["extract", str(tmp_path)]) == 1
    assert capsys.readouterr().err.startswith("error[not_scanned]:")


def test_a_result_that_should_be_retried_is_read_again(db, tmp_path, root, monkeypatch):
    (root / "paper.pdf").write_bytes(samples.pdf())
    os.utime(root / "paper.pdf", (1_600_000_100,) * 2)
    scan(db, tmp_path, root)
    monkeypatch.setattr(extractors.importlib.util, "find_spec", lambda _: None)
    Extraction(db).run()
    assert stored(db, "paper.pdf")[1] == "unsupported"
    monkeypatch.undo()
    again = Extraction(db).run()
    assert again.processed == 1
    assert stored(db, "paper.pdf")[3].strip() == "Hello PDF"


@posix_only
def test_odd_names_are_shown_safely(db, tmp_path, capsys):
    base = tmp_path / "odd"
    base.mkdir()
    (base / "bad\x1b[31m").write_text("x")
    assert cli.main(["scan", str(base)]) == 0
    (base / "bad\x1b[31m").chmod(0)
    capsys.readouterr()
    try:
        assert cli.main(["extract", str(base)]) == 0
    finally:
        (base / "bad\x1b[31m").chmod(0o600)
    assert "\x1b" not in capsys.readouterr().out
