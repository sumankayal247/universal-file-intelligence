import os
import shutil
import time

import pytest

from ufi.application.scanner import Scanner
from ufi.application.storage import Storage, category
from ufi.domain.errors import NotScannedError
from ufi.infrastructure.database import open_database

DAY = 86_400


@pytest.fixture
def db(tmp_path):
    database = open_database(tmp_path / "ufi.db")
    yield database
    database.close()


@pytest.fixture
def scanner(db, tmp_path):
    return Scanner(db, tmp_path / "locks")


def write(path, size, age_days=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    if age_days:
        then = time.time() - age_days * DAY
        os.utime(path, (then, then))


@pytest.fixture
def root(tmp_path):
    base = tmp_path / "home"
    write(base / "Videos" / "trip.mp4", 5000, age_days=400)
    write(base / "Videos" / "old" / "clip.MKV", 3000)
    write(base / "Documents" / "notes.txt", 100)
    write(base / "Documents" / "report.pdf", 900, age_days=800)
    write(base / "readme", 10)
    return base


def scan(scanner, path):
    return scanner.run(scanner.start(path))


def rows(listing):
    return [(item.name, item.kind, item.size, item.files) for item in listing.items]


def test_main_folders_first(db, scanner, root):
    scan(scanner, root)
    listing = Storage(db).children(root)
    assert listing.size == 9010 and listing.files == 5 and listing.complete
    assert rows(listing) == [
        ("Videos", "dir", 8000, 2),
        ("Documents", "dir", 1000, 2),
        ("readme", "file", 10, 1),
    ]


def test_drill_down_and_smaller_items(db, scanner, root):
    scan(scanner, root)
    listing = Storage(db).children(root / "Videos", limit=1)
    assert rows(listing) == [("trip.mp4", "file", 5000, 1)]
    assert (listing.smaller_count, listing.smaller_size) == (1, 3000)


def test_sorting(db, scanner, root):
    scan(scanner, root)
    names = [item.name for item in Storage(db).children(root, sort="name").items]
    assert names == ["Documents", "Videos", "readme"]


@pytest.mark.skipif(os.name != "posix", reason="hard links")
def test_hard_links_count_once(db, scanner, root):
    os.link(root / "Videos" / "trip.mp4", root / "Documents" / "same.mp4")
    scan(scanner, root)
    storage = Storage(db)
    assert storage.children(root).size == 9010
    items = storage.children(root / "Documents").items + storage.children(root / "Videos").items
    twins = [item for item in items if item.name in ("same.mp4", "trip.mp4")]
    assert sorted(item.size for item in twins) == [0, 5000]
    assert [item.hard_link for item in twins if item.size == 0] == [True]
    assert [f.name for f in storage.largest(root, limit=2)] != ["same.mp4", "trip.mp4"]


def test_totals_follow_removals(db, scanner, root):
    scan(scanner, root)
    shutil.rmtree(root / "Videos")
    scan(scanner, root)
    assert Storage(db).children(root).size == 1010


def test_unfinished_scan_is_labelled_and_totalled(db, scanner, root):
    scan(scanner, root)
    job = scanner.start(root)
    calls = []
    scanner.run(job, should_stop=lambda: calls.append(1) or len(calls) > 1)
    listing = Storage(db).children(root)
    assert not listing.complete and listing.size == 9010


def test_largest_and_category_filter(db, scanner, root):
    scan(scanner, root)
    storage = Storage(db)
    assert [f.name for f in storage.largest(root, limit=3)] == [
        "trip.mp4",
        "clip.MKV",
        "report.pdf",
    ]
    only = storage.largest(root, kind="Documents")
    assert [f.name for f in only] == ["report.pdf", "notes.txt"]
    assert [f.name for f in storage.largest(root / "Documents", limit=1)] == ["report.pdf"]


def test_types(db, scanner, root):
    scan(scanner, root)
    categories, extensions = Storage(db).types(root)
    assert categories[0] == ("Video", 8000, 2)
    assert ("Documents", 1000, 2) in categories and ("Other", 10, 1) in categories
    assert extensions[0] == (".mp4", 5000, 1) and ("(none)", 10, 1) in extensions


@pytest.mark.parametrize(
    "name, expected",
    [("a.JPG", "Images"), ("a.tar.gz", "Archives"), (".bashrc", "Other"), ("a", "Other")],
)
def test_category(name, expected):
    assert category(os.fsencode(name)) == expected


def test_old_files(db, scanner, root):
    write(root / "ancient", 1)
    os.utime(root / "ancient", (0, 0))  # 1970 is not a believable date
    scan(scanner, root)
    old = Storage(db).old(root, days=365)
    assert [f.name for f in old.files] == ["report.pdf", "trip.mp4"] or [
        f.name for f in old.files
    ] == ["trip.mp4", "report.pdf"]
    assert (old.count, old.size, old.unreliable) == (2, 5900, 1)


def test_growth_between_scans(db, scanner, root):
    scan(scanner, root)
    write(root / "Videos" / "new.mp4", 1000)
    scan(scanner, root)
    growth = Storage(db).growth(root)
    assert [point.size for point in growth.points] == [9010, 10010]
    assert growth.changes == [("Video", 1000)]


def test_roots_are_listed_not_added(db, scanner, root):
    scan(scanner, root)
    scan(scanner, root / "Videos")
    summaries = Storage(db).roots()
    assert sorted((r.path.name, r.size) for r in summaries) == [("Videos", 8000), ("home", 9010)]
    assert all(r.disk_total >= r.disk_free > 0 and r.scanned_at for r in summaries)


def test_unplugged_root_still_answers(db, scanner, root):
    scan(scanner, root)
    shutil.rmtree(root)
    assert Storage(db).roots()[0].disk_total == 0
    assert Storage(db).children(root).size == 9010


def test_not_scanned(db, scanner, root, tmp_path):
    scan(scanner, root)
    storage = Storage(db)
    for path in (tmp_path, root / "nothing", root / "readme"):
        with pytest.raises(NotScannedError):
            storage.children(path)


def test_stays_responsive_with_a_large_index(db, scanner, tmp_path):
    base = tmp_path / "big"
    base.mkdir()
    scan(scanner, base)
    top = os.fsencode(os.path.realpath(base))
    folders = [os.path.join(top, b"d%04d" % number) for number in range(1000)]
    db.execute("BEGIN")
    insert = "INSERT INTO entries VALUES (1, ?, ?, ?, ?, ?, 1700000000000000000, 0, '1', ?, 0, 1)"
    db.executemany(
        insert,
        [(f, top, os.path.basename(f), "dir", 0, str(n + 1)) for n, f in enumerate(folders)],
    )
    db.executemany(
        insert,
        (
            (os.path.join(f, b"f%03d" % i), f, b"f%03d" % i, "file", 10, str(10_000 + n * 100 + i))
            for n, f in enumerate(folders)
            for i in range(100)
        ),
    )
    db.execute("DELETE FROM dir_totals")
    db.execute("COMMIT")
    storage = Storage(db)
    start = time.perf_counter()
    assert storage.children(base).size == 1_000_000
    build = time.perf_counter() - start
    start = time.perf_counter()
    storage.children(base)
    storage.children(base / "d0500")
    storage.largest(base)
    query = time.perf_counter() - start
    assert build < 10 and query < 2, (build, query)
