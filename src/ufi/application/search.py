"""Find scanned files, from plain words or exact filters. Works offline with no model."""

import os
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from ufi.domain.categories import category

_UNITS = {
    "b": 1,
    "kb": 10**3,
    "mb": 10**6,
    "gb": 10**9,
    "tb": 10**12,
    "k": 10**3,
    "m": 10**6,
    "g": 10**9,
}
_KINDS = {
    "video": "Video", "videos": "Video", "movie": "Video", "movies": "Video",
    "image": "Images", "images": "Images", "photo": "Images", "photos": "Images",
    "picture": "Images", "pictures": "Images",
    "audio": "Audio", "music": "Audio", "song": "Audio", "songs": "Audio",
    "document": "Documents", "documents": "Documents", "docs": "Documents",
    "archive": "Archives", "archives": "Archives", "zips": "Archives",
    "program": "Programs", "programs": "Programs", "installers": "Programs",
    "code": "Code",
}  # fmt: skip
_NOISE = {
    *("find", "show", "me", "my", "all", "the", "files", "file", "a", "an", "that", "are"),
    *("is", "with", "of", "modified", "changed", "which", "i", "have", "any"),
}


@dataclass
class Query:
    words: list[str] = field(default_factory=list)  # in the name or the text
    kind: str | None = None
    extension: str | None = None
    larger_than: int | None = None
    smaller_than: int | None = None
    before_ns: int | None = None  # changed before
    after_ns: int | None = None  # changed on or after
    folder: str | None = None  # a folder name the file is somewhere inside
    duplicates: bool = False
    understood: list[str] = field(default_factory=list)  # shown back to the user

    @property
    def empty(self) -> bool:
        return not self.understood


@dataclass(frozen=True)
class Hit:
    name: str
    path: Path
    size: int
    mtime_ns: int
    matched: str  # "name", "content" or "filters"
    snippet: str = ""


def _size(number: str, unit: str) -> int:
    return int(float(number) * _UNITS[unit.lower()])


def _ns(moment: datetime) -> int:
    return int(moment.timestamp()) * 10**9


def parse(text: str, now: datetime | None = None) -> Query:
    """Turn words like "videos larger than 500 MB before 2022 in Downloads" into filters."""
    now = now or datetime.now()
    query = Query()
    rest = " " + text.strip() + " "

    def take(pattern: str) -> re.Match[str] | None:
        nonlocal rest
        found = re.search(pattern, rest, re.IGNORECASE)
        if found:
            rest = rest[: found.start()] + " " + rest[found.end() :]
        return found

    for phrase in re.findall(r'"([^"]+)"', rest):
        query.words.append(phrase)
        query.understood.append(f"contains “{phrase}”")
    rest = re.sub(r'"[^"]*"', " ", rest)

    size = r"(\d+(?:\.\d+)?)\s*(tb|gb|mb|kb|g|m|k|b)\b"
    if found := take(r"(?<=\s)(?:larger|bigger|greater|more|over|above)(?:\s+than)?\s+" + size):
        query.larger_than = _size(found[1], found[2])
        query.understood.append(f"larger than {found[1]} {found[2].upper()}")
    if found := take(r"(?<=\s)(?:smaller|less|under|below)(?:\s+than)?\s+" + size):
        query.smaller_than = _size(found[1], found[2])
        query.understood.append(f"smaller than {found[1]} {found[2].upper()}")

    if found := take(
        r"(?<=\s)(?:older\s+than|not\s+changed\s+(?:for|in))\s+"
        r"(\d{1,3})\s+(day|week|month|year)s?\b"
    ):
        days = {"day": 1, "week": 7, "month": 30, "year": 365}[found[2].lower()]
        query.before_ns = _ns(now - timedelta(days=days * int(found[1])))
        query.understood.append(f"not changed for {found[1]} {found[2].lower()}(s)")
    if found := take(
        r"(?<=\s)(?:(?:in|from)\s+the\s+)?(?:last|past)\s+"
        r"(\d{1,3})?\s*(day|week|month|year)s?\b"
    ):
        days = {"day": 1, "week": 7, "month": 30, "year": 365}[found[2].lower()]
        query.after_ns = _ns(now - timedelta(days=days * int(found[1] or 1)))
        query.understood.append(f"changed in the last {found[1] or ''} {found[2].lower()}(s)")
    if found := take(r"(?<=\s)(before|after|since|from|in|during)\s+((?:19|20)\d\d)\b"):
        year, word = int(found[2]), found[1].lower()
        if word == "before":
            query.before_ns = _ns(datetime(year, 1, 1))
            query.understood.append(f"changed before {year}")
        elif word in ("from", "in", "during"):
            query.after_ns = _ns(datetime(year, 1, 1))
            query.before_ns = _ns(datetime(year + 1, 1, 1))
            query.understood.append(f"changed in {year}")
        else:
            start = year + 1 if word == "after" else year
            query.after_ns = _ns(datetime(start, 1, 1))
            query.understood.append(f"changed {word} {year}")

    if take(r"(?<=\s)duplicate[sd]?(?=\s)"):
        query.duplicates = True
        query.understood.append("has an identical copy")
    if found := take(r"(?<=\s)(?:in|inside)\s+(?:my\s+|the\s+)?([^\s]+)(?:\s+folder)?(?=\s)"):
        query.folder = found[1].strip("/")
        query.understood.append(f"inside a folder called {query.folder}")
    types = "pdf|docx|xlsx|pptx|jpg|jpeg|png|mp4|mkv|mp3|zip|iso"
    ending = rf"(?<=\s)(?:\*?\.([a-z0-9]{{1,8}})|({types})s?)(?:\s+files?)?(?=\s)"
    if found := take(ending):
        query.extension = "." + (found[1] or found[2]).lower()
        query.understood.append(f"ending in {query.extension}")
    for word in rest.split():
        lowered = word.lower()
        if lowered in _KINDS and query.kind is None:
            query.kind = _KINDS[lowered]
            query.understood.append(query.kind.lower())
        elif lowered in ("large", "big", "huge") and query.larger_than is None:
            query.larger_than = 100 * 10**6
            query.understood.append("larger than 100 MB")
        elif lowered in ("old",) and query.before_ns is None:
            query.before_ns = _ns(now - timedelta(days=365))
            query.understood.append("not changed for a year")
        elif lowered not in _NOISE:
            query.words.append(word)
            query.understood.append(f"mentions “{word}”")
    return query


def _like(text: str) -> str:
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _fts(word: str) -> str:
    # Quoted, so that nothing typed is read as query syntax; * finds word beginnings.
    return '"' + word.replace('"', '""') + '"*'


class Search:
    def __init__(self, db: sqlite3.Connection) -> None:
        self._db = db
        db.create_function("ufi_category", 1, category, deterministic=True)
        db.create_function(
            "ufi_fold", 1, lambda raw: raw.decode("utf-8", "replace").casefold(),
            deterministic=True,
        )  # fmt: skip

    def run(self, query: Query, limit: int = 200, within: list[bytes] | None = None) -> list[Hit]:
        """Files matching every filter and every word. Names are listed before contents."""
        if query.empty:
            return []
        where, values = ["e.kind = 'file'"], []
        filters: list[tuple[str, object]] = [
            ("e.size > ?", query.larger_than),
            ("e.size < ?", query.smaller_than),
            ("e.mtime_ns < ?", query.before_ns),
            ("e.mtime_ns >= ?", query.after_ns),
            ("ufi_category(e.name) = ?", query.kind),
        ]
        for condition, value in filters:
            if value is not None:
                where.append(condition)
                values.append(value)
        if query.extension:
            where.append("ufi_fold(e.name) LIKE ? ESCAPE '\\'")
            values.append("%" + _like(query.extension)[1:-1])
        if query.folder:
            where.append("ufi_fold(e.parent) || '/' LIKE ? ESCAPE '\\'")
            values.append(_like(f"/{query.folder.casefold()}/"))
        if query.duplicates:
            where.append(
                "EXISTS (SELECT 1 FROM file_hashes h JOIN file_hashes o ON o.digest = h.digest"
                " AND o.algorithm = h.algorithm AND o.path != h.path"
                " WHERE h.root_id = e.root_id AND h.path = e.path AND h.algorithm = 'sha256')"
            )
        if within is not None:
            ranges = []
            for folder in within:
                prefix = folder.rstrip(b"/")
                ranges.append("(e.path >= ? AND e.path < ?)")
                values += [prefix + b"/", prefix + b"0"]
            where.append("(" + " OR ".join(ranges or ["0"]) + ")")
        base = " AND ".join(where)
        hits: dict[bytes, Hit] = {}

        def add(rows: sqlite3.Cursor, matched: str) -> None:
            for name, path, size, mtime, *snippet in rows:
                path = bytes(path)
                if len(hits) < limit and path not in hits:
                    hits[path] = Hit(
                        bytes(name).decode("utf-8", "backslashreplace"),
                        Path(os.fsdecode(path)),
                        size,
                        mtime,
                        matched,
                        snippet[0] if snippet else "",
                    )

        columns = "e.name, e.path, e.size, e.mtime_ns"
        names = " AND ".join(["ufi_fold(e.name) LIKE ? ESCAPE '\\'"] * len(query.words))
        add(
            self._db.execute(
                f"SELECT {columns} FROM entries e WHERE {base}"
                f"{' AND ' + names if names else ''} ORDER BY e.size DESC, e.path LIMIT ?",
                [*values, *(_like(word.casefold()) for word in query.words), limit],
            ),
            "name" if query.words else "filters",
        )
        if query.words and len(hits) < limit:
            add(
                self._db.execute(
                    f"SELECT {columns}, snippet(file_text_fts, 0, '', '', '…', 14)"
                    " FROM file_text_fts JOIN file_text t ON t.id = file_text_fts.rowid"
                    " JOIN entries e ON e.root_id = t.root_id AND e.path = t.path"
                    f" WHERE file_text_fts MATCH ? AND {base} ORDER BY rank LIMIT ?",
                    [" AND ".join(map(_fts, query.words)), *values, limit],
                ),
                "content",
            )
        return list(hits.values())
