import os
import shutil
from dataclasses import replace

import pytest

from ufi.application import scanner as scanner_module
from ufi.application.scanner import Scanner
from ufi.domain.errors import ScanBusyError, ScanNotFoundError, ScanRootError, ScanStateError
from ufi.domain.models import ScanStatus
from ufi.infrastructure.database import open_database

posix_only = pytest.mark.skipif(os.name != "posix", reason="POSIX filesystem features")
not_root = pytest.mark.skipif(
    getattr(os, "geteuid", lambda: 1)() == 0, reason="root can read anything"
)


@pytest.fixture
def db(tmp_path):
    database = open_database(tmp_path / "ufi.db")
    yield database
    database.close()


@pytest.fixture
def scanner(db, tmp_path):
    return Scanner(db, tmp_path / "locks")


@pytest.fixture
def root(tmp_path):
    base = tmp_path / "root"
    (base / "a" / "deep").mkdir(parents=True)
    (base / "b").mkdir()
    (base / "a" / "one").write_text("1")
    (base / "a" / "deep" / "two").write_text("22")
    (base / "b" / "three").write_text("333")
    return base


def scan(scanner, root, **options):
    return scanner.run(scanner.start(root, **options))


def indexed(db, root):
    """Relative paths in the index for one root."""
    base = os.fsencode(os.path.realpath(root))
    rows = db.execute(
        "SELECT e.path FROM entries e JOIN scan_roots r ON r.id = e.root_id WHERE r.path = ?",
        (base,),
    )
    return sorted(os.fsdecode(os.path.relpath(path, base)).replace(os.sep, "/") for (path,) in rows)


def stop_after(folders):
    seen = []

    def should_stop():
        seen.append(None)
        return len(seen) > folders

    return should_stop


EVERYTHING = ["a", "a/deep", "a/deep/two", "a/one", "b", "b/three"]


def test_full_index(db, scanner, root):
    result = scan(scanner, root)
    assert indexed(db, root) == EVERYTHING
    assert result.status is ScanStatus.COMPLETED
    assert (result.files, result.folders, result.errors) == (3, 3, 0)
    assert (result.added, result.changed, result.removed) == (6, 0, 0)


def test_second_scan_reports_changes(db, scanner, root):
    scan(scanner, root)
    (root / "a" / "one").write_text("longer")
    shutil.rmtree(root / "a" / "deep")
    (root / "new").write_text("n")
    result = scan(scanner, root)
    assert (result.added, result.changed, result.removed) == (1, 1, 2)
    assert indexed(db, root) == ["a", "a/one", "b", "b/three", "new"]


def test_folder_replaced_by_a_file(db, scanner, root):
    scan(scanner, root)
    shutil.rmtree(root / "a")
    (root / "a").write_text("now a file")
    result = scan(scanner, root)
    assert indexed(db, root) == ["a", "b", "b/three"]
    assert (result.changed, result.removed) == (1, 3)


@posix_only
@not_root
def test_unreadable_folder_keeps_what_was_known(db, scanner, root):
    scan(scanner, root)
    (root / "a").chmod(0)
    try:
        result = scan(scanner, root)
    finally:
        (root / "a").chmod(0o700)
    assert indexed(db, root) == EVERYTHING
    assert (result.removed, result.errors) == (0, 1)
    assert scanner.errors(result.job_id)[0][0] == os.fsencode(os.path.realpath(root / "a"))


@posix_only
def test_links_are_not_followed(db, scanner, root, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret").write_text("x")
    (root / "out").symlink_to(outside)
    (root / "loop").symlink_to(root)
    scan(scanner, root)
    assert indexed(db, root) == sorted(EVERYTHING + ["out", "loop"])


@posix_only
def test_folder_swapped_for_a_link_after_queueing(db, scanner, root, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret").write_text("x")
    job = scanner.start(root)
    scanner.run(job, should_stop=stop_after(1))  # the root is listed, "a" and "b" are queued
    shutil.rmtree(root / "b")
    (root / "b").symlink_to(outside)
    scanner.run(job)
    assert "b/secret" not in indexed(db, root)


def test_excluded_names_and_paths(db, tmp_path, root):
    scanner = Scanner(db, tmp_path / "locks", excluded=["deep", str(root / "b")])
    scan(scanner, root)
    assert indexed(db, root) == ["a", "a/deep", "a/one", "b"]


def test_excluding_later_drops_what_was_inside(db, scanner, tmp_path, root):
    scan(scanner, root)
    result = scan(Scanner(db, tmp_path / "locks", excluded=["deep"]), root)
    assert indexed(db, root) == ["a", "a/deep", "a/one", "b", "b/three"]
    assert result.removed == 1


@pytest.mark.parametrize("cross, expected", [(False, ["m"]), (True, ["m", "m/inside"])])
def test_other_filesystems(db, scanner, tmp_path, monkeypatch, cross, expected):
    base = tmp_path / "mounted"
    (base / "m").mkdir(parents=True)
    (base / "m" / "inside").write_text("x")
    real = scanner_module.read_folder

    def as_mount(top, path):
        # Report "m" as living on another device, as a mount point would.
        own, listing = real(top, path)
        other = 1 if os.path.basename(path) == b"m" else 0
        listing = [replace(e, dev=e.dev + 1) if e.name == b"m" else e for e in listing]
        return replace(own, dev=own.dev + other), listing

    monkeypatch.setattr(scanner_module, "read_folder", as_mount)
    scan(scanner, base, cross_mounts=cross)
    assert indexed(db, base) == expected


def test_the_same_folder_is_read_once(db, scanner, root, monkeypatch):
    real = scanner_module.read_folder

    def bind_mounted(top, path):
        # "b" claims to be the very same folder as "a".
        own, listing = real(top, path)
        if os.path.basename(path) == b"b":
            own = real(top, os.path.join(os.path.dirname(path), b"a"))[0]
        return own, listing

    monkeypatch.setattr(scanner_module, "read_folder", bind_mounted)
    scan(scanner, root)
    assert "b/three" not in indexed(db, root)


def test_stop_and_resume(db, scanner, root):
    job = scanner.start(root)
    paused = scanner.run(job, should_stop=stop_after(1))
    assert paused.status is ScanStatus.PAUSED
    assert indexed(db, root) == ["a", "b"]
    done = scanner.run(job)
    assert done.status is ScanStatus.COMPLETED
    assert indexed(db, root) == EVERYTHING
    assert done.added == 6


def test_crash_in_the_middle_of_a_folder(db, scanner, root, monkeypatch):
    real = scanner_module.read_folder

    def crash(top, path):
        if path.endswith(b"a"):
            raise RuntimeError("power cut")
        return real(top, path)

    job = scanner.start(root)
    monkeypatch.setattr(scanner_module, "read_folder", crash)
    with pytest.raises(RuntimeError):
        scanner.run(job)
    monkeypatch.setattr(scanner_module, "read_folder", real)
    assert scanner.run(job).status is ScanStatus.COMPLETED
    assert indexed(db, root) == EVERYTHING


def test_a_dead_job_is_shown_as_paused(db, scanner, root):
    job = scanner.start(root)
    db.execute("UPDATE scan_jobs SET status = 'running' WHERE id = ?", (job,))
    assert scanner.jobs()[0].status is ScanStatus.PAUSED


def test_one_scan_of_a_root_at_a_time(db, scanner, root, tmp_path):
    other_db = open_database(tmp_path / "ufi.db")
    other = Scanner(other_db, tmp_path / "locks")
    refused = []

    def while_running(summary):
        with pytest.raises(ScanBusyError):
            other.start(root)
        with pytest.raises(ScanBusyError):
            other.run(summary.job_id)
        assert other.jobs()[0].status is ScanStatus.RUNNING
        refused.append(True)

    scanner.run(scanner.start(root), progress=while_running)
    other_db.close()
    assert refused


def test_cancel(db, scanner, root):
    job = scanner.start(root)

    def cancel_from_elsewhere(summary):
        scanner.cancel(summary.job_id)

    assert scanner.run(job, progress=cancel_from_elsewhere).status is ScanStatus.CANCELLED
    assert db.execute("SELECT count(*) FROM scan_queue").fetchone() == (0,)
    with pytest.raises(ScanStateError):
        scanner.run(job)


def test_a_new_scan_replaces_a_paused_one(scanner, root):
    old = scanner.start(root)
    scanner.run(old, should_stop=stop_after(1))
    scan(scanner, root)
    with pytest.raises(ScanStateError):
        scanner.run(old)


def test_unknown_job(scanner):
    with pytest.raises(ScanNotFoundError):
        scanner.run(99)
    with pytest.raises(ScanNotFoundError):
        scanner.cancel(99)


def test_bad_roots(scanner, tmp_path):
    (tmp_path / "file").write_text("x")
    for bad in (tmp_path / "missing", tmp_path / "file"):
        with pytest.raises(ScanRootError):
            scanner.start(bad)


@posix_only
def test_a_linked_root_is_resolved(db, scanner, root, tmp_path):
    (tmp_path / "shortcut").symlink_to(root)
    result = scan(scanner, tmp_path / "shortcut")
    assert str(result.root) == os.path.realpath(root)


def test_siblings_and_odd_characters(db, scanner, tmp_path):
    for name in ("100%_x", "100%_xy", "100ab_x"):
        (tmp_path / name / "sub").mkdir(parents=True)
        (tmp_path / name / "sub" / "f").write_text(name)
        scan(scanner, tmp_path / name)
    shutil.rmtree(tmp_path / "100%_x" / "sub")
    scan(scanner, tmp_path / "100%_x")
    assert indexed(db, tmp_path / "100%_x") == []
    assert indexed(db, tmp_path / "100%_xy") == ["sub", "sub/f"]
    assert indexed(db, tmp_path / "100ab_x") == ["sub", "sub/f"]


@posix_only
def test_undecodable_root_and_names(db, scanner, tmp_path):
    base = os.path.join(os.fsencode(tmp_path), b"r\xff")
    os.mkdir(base)
    with open(os.path.join(base, b"f\xfe"), "wb"):
        pass
    result = scan(scanner, os.fsdecode(base))
    assert result.files == 1


def test_unreliable_times_are_marked(db, scanner, root):
    os.utime(root / "a" / "one", (0, 0))
    scan(scanner, root)
    rows = db.execute("SELECT count(*) FROM entries WHERE mtime_suspect = 1").fetchone()
    assert rows == (1,)


def test_large_tree(db, scanner, tmp_path):
    base = tmp_path / "big"
    for folder in range(200):
        (base / str(folder)).mkdir(parents=True)
        for number in range(100):
            (base / str(folder) / str(number)).touch()
    result = scan(scanner, base)
    assert (result.files, result.folders) == (20000, 200)
    assert scan(scanner, base).added == 0


@posix_only
def test_parent_swapped_for_a_link_is_not_followed(db, scanner, tmp_path):
    base, outside = tmp_path / "base", tmp_path / "outside"
    (base / "a" / "x").mkdir(parents=True)
    (outside / "x").mkdir(parents=True)
    (outside / "x" / "SECRET").write_text("x")
    job = scanner.start(base)
    scanner.run(job, should_stop=stop_after(2))  # "a/x" is queued
    shutil.rmtree(base / "a")
    (base / "a").symlink_to(outside)
    result = scanner.run(job)
    assert "a/x/SECRET" not in indexed(db, base)
    assert result.errors == 1


def test_a_mount_that_appears_after_queueing_is_skipped(db, scanner, root, monkeypatch):
    real = scanner_module.read_folder

    def mounted_later(top, path):
        own, listing = real(top, path)
        if os.path.basename(path) == b"b":
            own = replace(own, dev=own.dev + 1)
        return own, listing

    monkeypatch.setattr(scanner_module, "read_folder", mounted_later)
    scan(scanner, root)
    assert "b/three" not in indexed(db, root)


def test_taking_the_next_folder_does_not_sort_the_queue(db):
    plan = " ".join(
        row[-1]
        for row in db.execute(
            "EXPLAIN QUERY PLAN SELECT path FROM scan_queue WHERE job_id = ? ORDER BY seq LIMIT 1",
            (1,),
        )
    )
    assert "TEMP B-TREE" not in plan and "INDEX" in plan


def test_cancel_just_before_completion_stays_cancelled(db, scanner, root, monkeypatch):
    real = scanner_module.index.next_folder

    def cancel_then_look(database, job_id):
        if real(database, job_id) is None:
            scanner.cancel(job_id)
        return real(database, job_id)

    monkeypatch.setattr(scanner_module.index, "next_folder", cancel_then_look)
    assert scan(scanner, root).status is ScanStatus.CANCELLED


def test_a_finished_scan_cannot_be_cancelled(scanner, root):
    done = scan(scanner, root)
    with pytest.raises(ScanStateError):
        scanner.cancel(done.job_id)
    assert scanner.summary(done.job_id).status is ScanStatus.COMPLETED


@posix_only
@not_root
def test_unreadable_root_fails_and_keeps_the_index(db, scanner, root):
    scan(scanner, root)
    root.chmod(0)
    try:
        result = scan(scanner, root)
    finally:
        root.chmod(0o700)
    assert result.status is ScanStatus.FAILED
    assert indexed(db, root) == EVERYTHING


def test_filesystems_without_inode_numbers(db, scanner, root, monkeypatch):
    real = scanner_module.read_folder

    def no_inodes(top, path):
        own, listing = real(top, path)
        return replace(own, ino=0), listing

    monkeypatch.setattr(scanner_module, "read_folder", no_inodes)
    scan(scanner, root)
    result = scan(scanner, root)
    assert indexed(db, root) == EVERYTHING
    assert result.removed == 0


def test_each_entry_records_the_scan_that_saw_it(db, scanner, root):
    scan(scanner, root)
    latest = scan(scanner, root).job_id
    assert db.execute("SELECT DISTINCT seen_job FROM entries").fetchall() == [(latest,)]
