"""Things worth a person's attention. Every one is a suggestion to review, never a verdict."""

import os
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

_DAY_NS = 86_400 * 10**9
_INSTALLERS = (".deb", ".rpm", ".appimage", ".iso", ".exe", ".msi", ".dmg", ".run")


@dataclass(frozen=True)
class Found:
    name: str
    path: Path
    size: int
    mtime_ns: int


@dataclass(frozen=True)
class Insight:
    key: str
    title: str
    reason: str
    files: list[Found]
    count: int
    size: int


# key: (title, why it is shown, SQL condition on entries e)
_VISIBLE = "e.kind = 'file' AND e.hidden = 0 AND instr(CAST(e.path AS TEXT), '/.') = 0"


def _rules(now_ns: int) -> list[tuple[str, str, str, str]]:
    month, year = now_ns - 30 * _DAY_NS, now_ns - 365 * _DAY_NS
    installers = " OR ".join(f"lower(CAST(e.name AS TEXT)) LIKE '%{end}'" for end in _INSTALLERS)
    return [
        ("large", "Very large files", "Over 500 MB each. Worth a look when space is short.",
         "e.size >= 500000000"),
        ("installers", "Old installers", "Setup files not changed for a month. If the program "
         "is installed, the installer can usually be downloaded again.",
         f"({installers}) AND e.mtime_suspect = 0 AND e.mtime_ns < {month}"),
        ("downloads", "Old downloads", "In a Downloads folder and not changed for a year.",
         "instr(CAST(e.parent AS TEXT) || '/', '/Downloads/') > 0 AND e.mtime_suspect = 0"
         f" AND e.mtime_ns < {year}"),
        ("forgotten", "Forgotten big files",
         "Over 50 MB and not changed for two years. You may still be using them.",
         f"e.size >= 50000000 AND e.mtime_suspect = 0 AND e.mtime_ns < {year - 365 * _DAY_NS}"),
        ("empty", "Empty files", "They hold nothing. Some programs still expect them.",
         "e.size = 0"),
    ]  # fmt: skip


def insights(db: sqlite3.Connection, limit: int = 200) -> list[Insight]:
    """Each kind of finding that has at least one file, largest first."""
    found = []
    # Nested scanned folders list a file twice; grouping by path counts it once.
    for key, title, reason, condition in _rules(time.time_ns()):
        source = (
            "(SELECT e.name AS name, e.path AS path, e.size AS size, e.mtime_ns AS mtime_ns"
            f" FROM entries e WHERE {_VISIBLE} AND {condition} GROUP BY e.path)"
        )
        count, size = db.execute(
            f"SELECT count(*), coalesce(sum(size), 0) FROM {source}"
        ).fetchone()
        if not count:
            continue
        files = [
            Found(
                bytes(name).decode("utf-8", "backslashreplace"),
                Path(os.fsdecode(bytes(path))),
                bytes_,
                mtime,
            )
            for name, path, bytes_, mtime in db.execute(
                f"SELECT * FROM {source} ORDER BY size DESC, path LIMIT ?", (limit,)
            )
        ]
        found.append(Insight(key, title, reason, files, count, size))
    return found
