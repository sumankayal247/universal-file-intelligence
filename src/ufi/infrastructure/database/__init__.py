"""SQLite connection and numbered schema migrations."""

import contextlib
import sqlite3
from collections.abc import Iterator
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path

from ufi.domain.errors import DatabaseDamagedError, DatabaseError, SchemaTooNewError

Migration = tuple[int, str]


def load_migrations(folder: Traversable | None = None) -> list[Migration]:
    """Read the numbered .sql files, which must run 1, 2, 3 without gaps."""
    folder = folder or resources.files(__name__) / "migrations"
    try:
        found = sorted(
            (int(item.name.split("_")[0]), item.read_text(encoding="utf-8"))
            for item in folder.iterdir()
            if item.name.endswith(".sql")
        )
    except (OSError, ValueError) as error:
        raise DatabaseError(
            f"this build of UFI has unusable database migrations: {error}"
        ) from None
    if not found or [number for number, _ in found] != list(range(1, len(found) + 1)):
        raise DatabaseError("this build of UFI has missing or misnumbered database migrations")
    return found


def open_database(
    path: Path, migrations: list[Migration] | None = None, *, verify: bool = False
) -> sqlite3.Connection:
    """Open the database and bring it up to date. The caller closes the connection.

    verify checks the whole file for damage, which takes longer as the index grows.
    It always runs before an upgrade.
    """
    if migrations is None:
        migrations = load_migrations()
    try:
        db = sqlite3.connect(path, isolation_level=None)
        try:
            db.execute("PRAGMA busy_timeout = 30000")
            db.execute("PRAGMA foreign_keys = ON")
            _migrate(db, path, migrations)
            _use_write_ahead_log(db)
            if verify:
                _check_integrity(db, path)
        except BaseException:
            db.close()
            raise
    except (sqlite3.Error, OSError) as error:
        kind = DatabaseDamagedError if "malformed" in str(error) else DatabaseError
        raise kind(f"cannot use the database {path}: {error}") from error
    return db


def _use_write_ahead_log(db: sqlite3.Connection) -> None:
    """Let usage and the window read while a scan writes."""
    # Switching needs the database to itself; if another process holds it, try next time.
    with contextlib.suppress(sqlite3.OperationalError):
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("PRAGMA synchronous = NORMAL")


def _check_integrity(db: sqlite3.Connection, path: Path) -> None:
    problems = db.execute("PRAGMA quick_check(3)").fetchall()
    if problems != [("ok",)]:
        raise DatabaseDamagedError(f"{path} is damaged: {problems[0][0]}")


def _version(db: sqlite3.Connection) -> int:
    table = db.execute("SELECT 1 FROM sqlite_master WHERE name = 'schema_migrations'").fetchone()
    if table is None:
        return 0
    return int(db.execute("SELECT coalesce(max(version), 0) FROM schema_migrations").fetchone()[0])


def _statements(script: str) -> Iterator[str]:
    # executescript() would commit early, so the statements are run one at a time.
    buffer = ""
    for line in script.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            yield buffer
            buffer = ""
    if buffer.strip():
        yield buffer


def _migrate(db: sqlite3.Connection, path: Path, migrations: list[Migration]) -> None:
    latest = migrations[-1][0]
    if _version(db) == latest:
        return
    # The write lock is taken before looking again, so that only one process backs up
    # and upgrades. The whole upgrade succeeds or none of it does.
    db.execute("BEGIN IMMEDIATE")
    try:
        current = _version(db)
        if current:
            _check_integrity(db, path)
        if current > latest:
            raise SchemaTooNewError(
                f"{path} was written by a newer UFI (schema {current}, this one knows {latest})"
            )
        if 0 < current < latest:
            _back_up(path, current)
        db.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
        )
        for version, script in migrations:
            if version > current:
                for statement in _statements(script):
                    db.execute(statement)
                db.execute("INSERT INTO schema_migrations VALUES (?, datetime('now'))", (version,))
        db.execute("COMMIT")
    except BaseException:
        # SQLite may already have rolled back, for example when the disk is full.
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def _back_up(path: Path, version: int) -> None:
    target = path.with_name(f"{path.name}.v{version}.bak")
    number = 1
    while target.exists():
        number += 1
        target = path.with_name(f"{path.name}.v{version}.{number}.bak")
    # A second connection, because the one holding the write lock cannot be copied from.
    source = sqlite3.connect(path)
    copy = sqlite3.connect(target)
    try:
        source.backup(copy)
    finally:
        copy.close()
        source.close()
