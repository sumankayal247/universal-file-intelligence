import os
import shutil

import pytest

from ufi.application.duplicates import Duplicates
from ufi.application.scanner import Scanner
from ufi.infrastructure.database import open_database
from ufi.infrastructure.hashing import exact

posix_only = pytest.mark.skipif(os.name != "posix", reason="POSIX filesystem features")


@pytest.fixture
def db(tmp_path):
    database = open_database(tmp_path / "ufi.db")
    yield database
    database.close()


@pytest.fixture
def scan(db, tmp_path):
    scanner = Scanner(db, tmp_path / "locks")
    return lambda path: scanner.run(scanner.start(path))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


@pytest.fixture
def root(tmp_path):
    base = tmp_path / "root"
    big = os.urandom(300_000)
    write(base / "a" / "photo", big)
    write(base / "b" / "photo copy", big)
    # Same size, same first and last block, different middle.
    write(base / "b" / "near", big[:150_000] + bytes([big[150_000] ^ 1]) + big[150_001:])
    write(base / "a" / "x", b"small")
    write(base / "b" / "y", b"small")
    write(base / "a" / "other", b"unique!")
    write(base / "a" / "empty1", b"")
    write(base / "a" / "empty2", b"")
    return base


def names(report):
    return [sorted(file.path.name for file in group.files) for group in report.groups]


EXPECTED = [["photo", "photo copy"], ["x", "y"]]


def test_exact_groups_ordered_by_wasted_space(db, scan, root):
    scan(root)
    report = Duplicates(db).find()
    assert names(report) == EXPECTED
    assert [group.wasted for group in report.groups] == [300_000, 5]
    assert report.changed == [] and report.errors == [] and report.complete


def test_results_are_reproducible_and_hashes_reused(db, scan, root, monkeypatch):
    scan(root)
    first = Duplicates(db).find()
    monkeypatch.setattr(exact, "_read_all", lambda *_: pytest.fail("read again"))
    second = Duplicates(db).find()
    assert [g.id for g in second.groups] == [g.id for g in first.groups]
    rows = db.execute("SELECT DISTINCT algorithm FROM file_hashes ORDER BY 1").fetchall()
    assert rows == [("edges-64k",), ("sha256",)]


def test_a_changed_file_is_hashed_again(db, scan, root):
    scan(root)
    Duplicates(db).find()
    data = bytearray((root / "b" / "photo copy").read_bytes())
    data[200_000] ^= 1
    (root / "b" / "photo copy").write_bytes(bytes(data))  # same size
    assert names(Duplicates(db).find()) == [["x", "y"]]


def test_vanished_and_unscanned_changes(db, scan, root):
    scan(root)
    (root / "b" / "y").unlink()
    (root / "b" / "photo copy").write_bytes(b"shorter now")
    report = Duplicates(db).find()
    assert report.groups == [] and len(report.errors) <= 2


def test_change_while_reading_is_reported(db, scan, root, monkeypatch):
    scan(root)
    real = exact._read_all

    def edit_during_read(handle, digest):
        real(handle, digest)
        if os.fstat(handle.fileno()).st_size == 5:
            with open(root / "a" / "x", "ab") as growing:
                growing.write(b"!")

    monkeypatch.setattr(exact, "_read_all", edit_during_read)
    report = Duplicates(db).find()
    assert names(report) == [["photo", "photo copy"]]
    assert [p.name for p in report.changed] == ["x"]


@posix_only
def test_hard_links_and_nested_roots_are_one_file(db, scan, tmp_path):
    base = tmp_path / "h"
    write(base / "sub" / "one", b"data" * 100)
    os.link(base / "sub" / "one", base / "second-name")
    scan(base)
    scan(base / "sub")
    assert Duplicates(db).find().groups == []


@posix_only
def test_a_folder_swapped_for_a_link_is_not_read(db, scan, tmp_path):
    base, outside = tmp_path / "base", tmp_path / "outside"
    write(base / "in" / "f", b"same")
    write(base / "g", b"same")
    write(outside / "f", b"same")
    scan(base)
    shutil.rmtree(base / "in")
    (base / "in").symlink_to(outside)
    report = Duplicates(db).find()
    assert report.groups == [] and len(report.errors) == 1


def test_scope_and_minimum_size(db, scan, root):
    scan(root)
    assert names(Duplicates(db).find(root / "b")) == []
    assert names(Duplicates(db).find(min_size=100)) == [["photo", "photo copy"]]


def test_across_separately_scanned_roots(db, scan, tmp_path):
    write(tmp_path / "one" / "f", b"copy me")
    write(tmp_path / "two" / "g", b"copy me")
    scan(tmp_path / "one")
    scan(tmp_path / "two")
    assert names(Duplicates(db).find()) == [["f", "g"]]


def test_oldest_copy_is_named(db, scan, root):
    os.utime(root / "b" / "y", (1_000_000_000, 1_000_000_000))
    scan(root)
    group = Duplicates(db).find().groups[1]
    assert group.oldest.name == "y"


def test_stopping_keeps_finished_hashes(db, scan, root):
    scan(root)
    calls = []
    report = Duplicates(db).find(should_stop=lambda: calls.append(1) or len(calls) > 3)
    assert not report.complete
    assert db.execute("SELECT count(*) FROM file_hashes").fetchone()[0] >= 1
    assert names(Duplicates(db).find()) == EXPECTED


def test_nothing_in_the_scanned_folder_changes(db, scan, root):
    def snapshot():
        return {
            str(p): (p.stat().st_mtime_ns, p.stat().st_size, p.stat().st_mode)
            for p in root.rglob("*")
        }

    before = snapshot()
    scan(root)
    Duplicates(db).find()
    assert snapshot() == before
