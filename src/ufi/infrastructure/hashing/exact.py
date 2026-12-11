"""SHA-256 of file contents, read in blocks."""

import hashlib
import os
from typing import Any, BinaryIO

ALGORITHM = "sha256"
BLOCK = 1024 * 1024
EDGE = 64 * 1024


def _read_all(handle: BinaryIO, digest: Any) -> None:
    while block := handle.read(BLOCK):
        digest.update(block)


def full(handle: BinaryIO) -> str:
    digest = hashlib.sha256()
    handle.seek(0)
    _read_all(handle, digest)
    return digest.hexdigest()


def edges(handle: BinaryIO) -> str:
    """A quick fingerprint of the first and last block, to rule files out cheaply."""
    digest = hashlib.sha256()
    handle.seek(0)
    digest.update(handle.read(EDGE))
    size = os.fstat(handle.fileno()).st_size
    if size > EDGE:
        handle.seek(max(size - EDGE, EDGE))
        digest.update(handle.read(EDGE))
    return digest.hexdigest()
