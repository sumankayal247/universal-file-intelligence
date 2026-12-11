"""SQLite connection and numbered schema migrations."""

import sqlite3
from collections.abc import Iterator
from importlib import resources
from pathlib import Path

from ufi.domain.errors import DatabaseError, SchemaTooNewError

Migration = tuple[int, str]


def load_migrations() -> list[Migration]:
    folder = resources.files(__name__) / "migrations"
    found = [
        (int(item.name.split("_")[0]), item.read_text(encoding="utf-8"))
        for item in folder.iterdir()
        if item.name.endswith(".sql")
    ]
    return sorted(found)


def open_database(path: Path, migrations: list[Migration] | None = None) -> sqlite3.Connection:
    """Open the database and bring it up to date. The caller closes the connection."""
    if migrations is None:
        migrations = load_migrations()
    if not migrations:
        raise DatabaseError("this build of UFI has no database migrations")
    try:
        db = sqlite3.connect(path, isolation_level=None)
        try:
            db.execute("PRAGMA busy_timeout = 5000")
            db.execute("PRAGMA foreign_keys = ON")
            _migrate(db, path, migrations)
        except BaseException:
            db.close()
            raise
    except (sqlite3.Error, OSError) as error:
        raise DatabaseError(f"cannot use the database {path}: {error}") from error
    return db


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
    current = _version(db)
    if current > latest:
        raise SchemaTooNewError(
            f"{path} was written by a newer UFI (schema {current}, this one knows {latest})"
        )
    if 0 < current < latest:
        _back_up(db, path.with_name(f"{path.name}.v{current}.bak"))
    for version, script in migrations:
        if version <= current:
            continue
        # The write lock is taken before looking again, so two processes cannot both apply.
        db.execute("BEGIN IMMEDIATE")
        try:
            if _version(db) < version:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS schema_migrations "
                    "(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
                )
                for statement in _statements(script):
                    db.execute(statement)
                db.execute("INSERT INTO schema_migrations VALUES (?, datetime('now'))", (version,))
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise


def _back_up(db: sqlite3.Connection, target: Path) -> None:
    copy = sqlite3.connect(target)
    try:
        db.backup(copy)
    finally:
        copy.close()
