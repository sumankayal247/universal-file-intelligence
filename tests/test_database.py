import sqlite3
import threading

import pytest

from ufi.domain.errors import DatabaseError, SchemaTooNewError
from ufi.domain.models import ScanStatus
from ufi.infrastructure.database import load_migrations, open_database

M1 = (1, "CREATE TABLE a (name TEXT);")
M2 = (2, "CREATE TABLE b (name TEXT);\nALTER TABLE a ADD COLUMN extra TEXT;")
BROKEN = (2, "CREATE TABLE b (name TEXT);\nCREATE TABLE a (name TEXT);")


def versions(path):
    db = sqlite3.connect(path)
    try:
        return [row[0] for row in db.execute("SELECT version FROM schema_migrations ORDER BY 1")]
    finally:
        db.close()


def test_new_database_is_at_latest_version(tmp_path):
    path = tmp_path / "ufi.db"
    open_database(path, [M1, M2]).close()
    open_database(path, [M1, M2]).close()
    assert versions(path) == [1, 2]
    assert [p.name for p in tmp_path.iterdir()] == ["ufi.db"]


def test_upgrade_keeps_data_and_backs_up(tmp_path):
    path = tmp_path / "ufi.db"
    db = open_database(path, [M1])
    db.execute("INSERT INTO a VALUES ('kept')")
    db.close()
    db = open_database(path, [M1, M2])
    assert db.execute("SELECT name FROM a").fetchall() == [("kept",)]
    db.close()
    assert versions(path) == [1, 2]
    assert versions(tmp_path / "ufi.db.v1.bak") == [1]


def test_failed_migration_rolls_back(tmp_path):
    path = tmp_path / "ufi.db"
    open_database(path, [M1]).close()
    with pytest.raises(DatabaseError):
        open_database(path, [M1, BROKEN])
    assert versions(path) == [1]
    db = sqlite3.connect(path)
    assert db.execute("SELECT name FROM sqlite_master WHERE name = 'b'").fetchall() == []
    db.close()


def test_newer_database_refused(tmp_path):
    path = tmp_path / "ufi.db"
    open_database(path, [M1, M2]).close()
    before = path.read_bytes()
    with pytest.raises(SchemaTooNewError):
        open_database(path, [M1])
    assert path.read_bytes() == before


def test_garbage_file_refused(tmp_path):
    path = tmp_path / "ufi.db"
    path.write_bytes(b"this is not a database" * 100)
    before = path.read_bytes()
    with pytest.raises(DatabaseError):
        open_database(path, [M1])
    assert path.read_bytes() == before


def test_foreign_keys_on(tmp_path):
    db = open_database(tmp_path / "ufi.db")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO scan_jobs (root_id, status, created_at) VALUES (99, 'pending', 'now')"
        )
    db.close()


def test_job_status_matches_the_domain(tmp_path):
    db = open_database(tmp_path / "ufi.db")
    db.execute("INSERT INTO scan_roots (id, path) VALUES (1, '/x')")
    insert = "INSERT INTO scan_jobs (root_id, status, created_at) VALUES (1, ?, 'now')"
    for status in ScanStatus:
        db.execute(insert, (status.value,))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(insert, ("nonsense",))
    db.close()


def test_two_openers_at_once(tmp_path):
    for attempt in range(10):
        path = tmp_path / f"{attempt}.db"
        barrier = threading.Barrier(8)
        failures = []

        def opener(path=path, barrier=barrier, failures=failures):
            barrier.wait()
            try:
                open_database(path, [M1, M2]).close()
            except Exception as error:
                failures.append(error)

        threads = [threading.Thread(target=opener) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert failures == []
        assert versions(path) == [1, 2]


def test_bundled_migrations_are_numbered_from_one():
    numbers = [version for version, _ in load_migrations()]
    assert numbers == list(range(1, len(numbers) + 1)) and numbers
