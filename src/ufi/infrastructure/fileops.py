"""The only code that changes files: moves that never overwrite and never follow a link."""

import contextlib
import ctypes
import errno
import os
import stat

from ufi.infrastructure.filesystem import open_folder

_RENAME_NOREPLACE = 1


def _rename_noreplace(source_dir: int, source: bytes, target_dir: int, target: bytes) -> None:
    """Rename within one filesystem, failing if the target exists."""
    libc = ctypes.CDLL(None, use_errno=True)
    renameat2 = getattr(libc, "renameat2", None)  # glibc 2.28 and newer
    if renameat2 is not None:
        done = renameat2(source_dir, source, target_dir, target, _RENAME_NOREPLACE)
        if done == 0:
            return
        code = ctypes.get_errno()
        if code not in (errno.ENOSYS, errno.EINVAL):
            raise OSError(code, os.strerror(code))
    # Some filesystems lack the flag. A hard link also refuses an existing target.
    os.link(source, target, src_dir_fd=source_dir, dst_dir_fd=target_dir, follow_symlinks=False)
    os.unlink(source, dir_fd=source_dir)


def make_folders(root: bytes, folder: bytes) -> None:
    """Create folder and its missing parents below root, following no link."""
    below = os.path.relpath(folder, root)
    if below == b".":
        return
    parts = below.split(b"/")
    if b".." in parts:
        raise OSError(errno.EINVAL, "the destination is outside the folder")
    current = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in parts:
            with contextlib.suppress(FileExistsError):
                os.mkdir(part, 0o700 if part.startswith(b".Trash") else 0o777, dir_fd=current)
            flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            deeper = os.open(part, flags, dir_fd=current)
            os.close(current)
            current = deeper
    finally:
        os.close(current)


def _parts(root: bytes, path: bytes) -> list[bytes]:
    parts = os.path.relpath(path, root).split(b"/")
    if parts[0] in (b"..", b"."):
        raise OSError(errno.EINVAL, "outside the folder")
    return parts


def move_file(
    source_root: bytes,
    source: bytes,
    target_root: bytes,
    target: bytes,
    expected: tuple[int, int, str, str] | None = None,
) -> None:
    """Move one regular file. expected is (size, mtime_ns, dev, ino) it must still have."""
    source_parts, target_parts = _parts(source_root, source), _parts(target_root, target)
    source_dir = open_folder(source_root, source_parts[:-1])
    try:
        info = os.stat(source_parts[-1], dir_fd=source_dir, follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode):
            raise OSError(errno.EINVAL, "not a regular file")
        if expected is not None:
            now = (info.st_size, info.st_mtime_ns, str(info.st_dev), str(info.st_ino))
            if now != expected:
                raise OSError(errno.ESTALE, "it changed since you reviewed it")
        target_dir = open_folder(target_root, target_parts[:-1])
        try:
            _rename_noreplace(source_dir, source_parts[-1], target_dir, target_parts[-1])
        finally:
            os.close(target_dir)
    except FileExistsError:
        raise OSError(errno.EEXIST, "a file with that name is already there") from None
    except OSError as error:
        if error.errno == errno.EXDEV:
            raise OSError(errno.EXDEV, "the destination is on another drive") from None
        raise
    finally:
        os.close(source_dir)
