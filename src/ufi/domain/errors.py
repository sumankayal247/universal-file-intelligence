"""Errors with stable codes, so every interface can report them the same way."""

from typing import ClassVar


class UfiError(Exception):
    code: ClassVar[str] = "error"


class ConfigError(UfiError):
    code = "config_invalid"


class DatabaseError(UfiError):
    code = "database_error"


class DatabaseDamagedError(DatabaseError):
    code = "database_damaged"


class SchemaTooNewError(DatabaseError):
    code = "schema_too_new"


class FolderError(UfiError):
    code = "folder_unavailable"


class DisplayError(UfiError):
    code = "no_display"


class QtMissingError(UfiError):
    code = "qt_missing"


class ScanError(UfiError):
    code = "scan_error"


class ScanRootError(ScanError):
    code = "scan_root_invalid"


class ScanBusyError(ScanError):
    code = "scan_busy"


class ScanNotFoundError(ScanError):
    code = "scan_not_found"


class ScanStateError(ScanError):
    code = "scan_not_resumable"


class NotScannedError(UfiError):
    code = "not_scanned"


class UsageError(UfiError):
    code = "usage_error"


class ImagesMissingError(UfiError):
    code = "images_missing"


class UnreadableFileError(UfiError):
    code = "unreadable_file"


class PlatformUnsupportedError(UfiError):
    code = "platform_unsupported"


class ActionError(UfiError):
    code = "action_refused"


class AccessError(UfiError):
    code = "access_denied"
