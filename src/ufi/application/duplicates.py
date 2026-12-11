"""Exact copies and similar pictures among scanned files. Reads files; changes nothing."""

import os
import sqlite3
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from ufi.domain.errors import ImagesMissingError
from ufi.infrastructure.hashing import cache, exact, images


@dataclass(frozen=True)
class Copy:
    path: Path
    size: int
    mtime_ns: int


@dataclass(frozen=True)
class Group:
    id: str
    size: int
    files: list[Copy]
    oldest: Path

    @property
    def wasted(self) -> int:
        return self.size * (len(self.files) - 1)


@dataclass(frozen=True)
class Similar:
    confidence: str
    files: list[Copy]


@dataclass
class Report:
    groups: list = field(default_factory=list)  # type: ignore[type-arg]
    changed: list[Path] = field(default_factory=list)
    errors: list[tuple[Path, str]] = field(default_factory=list)
    complete: bool = True


@dataclass(frozen=True)
class _Candidate:
    root_id: int
    root: bytes
    path: bytes


def _never() -> bool:
    return False


def _first_sight(seen: set[object], candidate: _Candidate, info: os.stat_result) -> bool:
    """False if this file, by path or identity, has already been counted."""
    keys: set[object] = {candidate.path}
    if info.st_ino:
        keys.add((info.st_dev, info.st_ino))
    if seen & keys:
        return False
    seen |= keys
    return True


class Duplicates:
    def __init__(self, db: sqlite3.Connection) -> None:
        self._db = db

    def find(
        self,
        below: Path | str | None = None,
        min_size: int = 1,
        should_stop: Callable[[], bool] = _never,
    ) -> Report:
        """Groups of identical files, those wasting the most space first."""
        report = Report()
        self._forget_gone()
        where, values = self._scope(below)
        sizes = [
            row[0]
            for row in self._db.execute(
                f"SELECT size FROM entries e WHERE kind = 'file' AND size >= ?{where}"
                # Names of one file (hard links, nested roots) do not make a pair.
                " GROUP BY size HAVING count(DISTINCT CASE WHEN ino = '0'"
                " THEN CAST(path AS TEXT) ELSE dev || ':' || ino END) > 1 ORDER BY size DESC",
                (max(min_size, 1), *values),
            )
        ]
        for size in sizes:
            candidates = self._candidates(f"e.size = ?{where}", (size, *values))
            if len(candidates) < 2:
                continue
            by_edges: list[list[tuple[_Candidate, os.stat_result | None]]]
            if size <= exact.EDGE:  # the quick look would read the whole file anyway
                by_edges = [[(c, None) for c in candidates]]
            else:
                split = self._split(candidates, "edges-64k", exact.edges, report, should_stop)
                by_edges = [list(group) for _, group in split]
            for same_edges in by_edges:
                if len(same_edges) < 2:
                    continue
                full = self._split(
                    [c for c, _ in same_edges], exact.ALGORITHM, exact.full, report, should_stop
                )
                for digest, copies in full:
                    files = [
                        Copy(Path(os.fsdecode(c.path)), info.st_size, info.st_mtime_ns)
                        for c, info in copies
                    ]
                    if len(files) > 1:
                        oldest = min(files, key=lambda f: (f.mtime_ns, str(f.path))).path
                        files.sort(key=lambda f: str(f.path))
                        report.groups.append(Group(digest[:12], files[0].size, files, oldest))
            if not report.complete:
                break
        report.groups.sort(key=lambda group: (-group.wasted, group.id))
        return report

    def similar_images(
        self, below: Path | str | None = None, should_stop: Callable[[], bool] = _never
    ) -> Report:
        """Groups of pictures that look alike. Resemblance, not identity."""
        if not images.available():
            raise ImagesMissingError(
                "comparing pictures needs Pillow: uv sync --extra images (with your Qt extra)"
            )
        report = Report()
        where, values = self._scope(below)
        wanted = " OR ".join("lower(CAST(e.name AS TEXT)) LIKE ?" for _ in images.EXTENSIONS)
        candidates = self._candidates(
            f"e.size > 0 AND ({wanted}){where}",
            (*(f"%{extension}" for extension in images.EXTENSIONS), *values),
        )
        hashed: list[tuple[int, Copy]] = []
        seen: set[object] = set()
        for candidate, digest, info in self._hash_each(
            candidates, images.ALGORITHM, images.compute, report, should_stop
        ):
            if not _first_sight(seen, candidate, info):
                continue
            value = int(digest, 16)
            # A flat picture hashes to all zeros, which would match every other flat one.
            if value:
                path = Path(os.fsdecode(candidate.path))
                hashed.append((value, Copy(path, info.st_size, info.st_mtime_ns)))

        near_by = images.HashIndex()
        for number, (value, _) in enumerate(hashed):
            near_by.add(value, number)
        grouped: set[int] = set()
        for number, (value, _) in enumerate(hashed):
            if not report.complete or should_stop():
                report.complete = False
                break
            if number in grouped:
                continue
            near = [(i, d) for i, d in near_by.within(value, 10) if i not in grouped]
            if len(near) < 2:
                continue
            grouped.update(i for i, _ in near)
            confidence = "very likely" if max(d for _, d in near) <= 4 else "possibly"
            files = sorted((hashed[i][1] for i, _ in near), key=lambda f: str(f.path))
            report.groups.append(Similar(confidence, files))
        report.groups.sort(key=lambda group: -sum(f.size for f in group.files))
        return report

    def _forget_gone(self) -> None:
        self._db.execute(
            "DELETE FROM file_hashes WHERE NOT EXISTS (SELECT 1 FROM entries e"
            " WHERE e.root_id = file_hashes.root_id AND e.path = file_hashes.path)"
        )

    def _scope(self, below: Path | str | None) -> tuple[str, tuple[bytes, ...]]:
        if below is None:
            return "", ()
        target = os.fsencode(os.path.realpath(os.path.expanduser(below)))
        prefix = target.rstrip(os.fsencode(os.sep))
        low, high = prefix + os.fsencode(os.sep), prefix + bytes([ord(os.sep) + 1])
        return " AND e.path >= ? AND e.path < ?", (low, high)

    def _candidates(self, condition: str, values: tuple[object, ...]) -> list[_Candidate]:
        """Matching files, each real file once however many names or roots lead to it."""
        rows = self._db.execute(
            "SELECT e.root_id, r.path, e.path, e.dev, e.ino FROM entries e"
            " JOIN scan_roots r ON r.id = e.root_id"
            f" WHERE e.kind = 'file' AND {condition} ORDER BY e.path",
            values,
        )
        found: dict[object, _Candidate] = {}
        for root_id, root, path, dev, ino in rows:
            key = (dev, ino) if ino != "0" else bytes(path)
            found.setdefault(key, _Candidate(root_id, bytes(root), bytes(path)))
        return list(found.values())

    def _hash_each(
        self,
        candidates: list[_Candidate],
        algorithm: str,
        compute: Callable,  # type: ignore[type-arg]
        report: Report,
        should_stop: Callable[[], bool],
    ) -> Iterable[tuple[_Candidate, str, os.stat_result]]:
        for candidate in candidates:
            if not report.complete or should_stop():
                report.complete = False
                return
            try:
                digest, info = cache.cached(
                    self._db,
                    candidate.root_id,
                    candidate.root,
                    candidate.path,
                    algorithm,
                    compute,
                )
            except cache.FileChanged:
                report.changed.append(Path(os.fsdecode(candidate.path)))
            except FileNotFoundError:
                continue  # removed since the scan
            except OSError as error:
                shown = Path(os.fsdecode(candidate.path))
                report.errors.append((shown, error.strerror or str(error)))
            else:
                yield candidate, digest, info

    def _split(
        self,
        candidates: list[_Candidate],
        algorithm: str,
        compute: Callable,  # type: ignore[type-arg]
        report: Report,
        should_stop: Callable[[], bool],
    ) -> list[tuple[str, list[tuple[_Candidate, os.stat_result]]]]:
        """Candidates grouped by (size now, hash), each group with its hash."""
        by_value: dict[tuple[int, str], list[tuple[_Candidate, os.stat_result]]] = {}
        seen: set[object] = set()
        for candidate, digest, info in self._hash_each(
            candidates, algorithm, compute, report, should_stop
        ):
            # Judged by the file actually opened, which may differ from what was scanned.
            if not _first_sight(seen, candidate, info):
                continue
            by_value.setdefault((info.st_size, digest), []).append((candidate, info))
        return [(digest, group) for (_, digest), group in by_value.items()]
