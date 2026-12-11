"""Types shared by the core and every interface."""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


@dataclass(frozen=True)
class FileRecord:
    path: Path
    size: int
    modified_ns: int


class ScanStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(frozen=True)
class ScanJob:
    id: int
    root: Path
    status: ScanStatus
