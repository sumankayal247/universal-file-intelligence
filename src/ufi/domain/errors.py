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


class PlatformUnsupportedError(UfiError):
    code = "platform_unsupported"
