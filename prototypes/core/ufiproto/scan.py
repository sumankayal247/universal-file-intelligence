"""Read-only scan and exact-duplicate detection. No GUI imports."""
import hashlib
import os
import stat
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

CHUNK = 1024 * 1024


@dataclass
class FileEntry:
    path: str
    size: int


@dataclass
class ScanResult:
    files: list[FileEntry] = field(default_factory=list)
    errors: list[tuple[str, str]] = field(default_factory=list)


def safe_name(path: str) -> str:
    """Printable, UTF-8 safe form of a path that may hold undecodable bytes.

    Real backslashes are doubled, so two different names never look the same.
    """
    return os.fsencode(path).replace(b"\\", b"\\\\").decode("utf-8", "backslashreplace")


def scan(root: Path) -> ScanResult:
    """List regular files under root. Links are never followed."""
    result = ScanResult()
    pending = [os.fspath(root)]
    while pending:
        folder = pending.pop()
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            pending.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            size = entry.stat(follow_symlinks=False).st_size
                            result.files.append(FileEntry(entry.path, size))
                            if not os.access(entry.path, os.R_OK):
                                result.errors.append((entry.path, "Permission denied"))
                    except OSError as error:
                        result.errors.append((entry.path, error.strerror or str(error)))
        except OSError as error:
            result.errors.append((folder, error.strerror or str(error)))
    return result


def _digest(path: str) -> str:
    # The path may have been swapped for a link or pipe since the scan.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with open(fd, "rb") as handle:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError("not a regular file any more")
        digest = hashlib.sha256()
        while chunk := handle.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def find_duplicates(files: list[FileEntry], errors: list[tuple[str, str]]) -> list[list[str]]:
    """Group files with identical content. Unreadable files are added to errors."""
    reported = {path for path, _ in errors}
    by_size = defaultdict(list)
    for entry in files:
        by_size[entry.size].append(entry.path)
    by_content = defaultdict(list)
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        for path in paths:
            try:
                by_content[size, _digest(path)].append(path)
            except OSError as error:
                if path not in reported:
                    errors.append((path, error.strerror or str(error)))
    return sorted(sorted(group) for group in by_content.values() if len(group) > 1)
