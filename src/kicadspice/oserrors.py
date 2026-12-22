"""One-line descriptions of the file system errors met when creating or writing output."""

import errno
import stat
import sys
from pathlib import Path

WINDOWS = sys.platform == "win32"

# Windows error codes: access denied, a file in use by another process, a locked region, a name
# Windows rejects, a path too long.
_ACCESS_DENIED, _SHARING_VIOLATION, _LOCK_VIOLATION, _INVALID_NAME, _PATH_TOO_LONG = 5, 32, 33, 123, 206

_LOCKED = "it is open in another program (such as Excel); close it there and run again"
_PROBABLY_LOCKED = "it is probably open in another program (such as Excel); close it there and run again"


class OutputError(RuntimeError):
    """An output file or folder could not be written; the message names it and the likely cause."""


def _read_only(path: Path) -> bool:
    try:
        return not path.stat().st_mode & stat.S_IWRITE
    except OSError:
        return False


def _blocking_file(path: Path) -> Path | None:
    """The first of ``path`` and its parents that exists and is not a folder."""
    for candidate in (path, *path.parents):
        if candidate.exists() and not candidate.is_dir():
            return candidate
    return None


def _probe_write(path: Path) -> int | None:
    """On Windows, try opening ``path`` for writing with full sharing: 0 if it opens, else the Windows error code.

    A file another program holds without sharing (as Excel does) gives a sharing violation; an ACL
    or Controlled Folder Access refusal gives access denied. ``None`` when the probe cannot tell.
    """
    try:
        import _winapi
    except ImportError:
        return None
    generic_write, share_all, open_existing = 0x40000000, 7, 3
    try:
        handle = _winapi.CreateFile(str(path), generic_write, share_all, 0, open_existing, 0, 0)
    except OSError as error:
        return getattr(error, "winerror", None)
    _winapi.CloseHandle(handle)
    return 0


def _permission_cause(error: OSError, target: Path) -> str:
    if not target.is_file():
        return "permission denied"
    if _read_only(target):
        return "the file is read-only"
    if not WINDOWS or getattr(error, "winerror", None) not in (None, _ACCESS_DENIED):
        return "permission denied"
    probe = _probe_write(target)
    if probe in (_SHARING_VIOLATION, _LOCK_VIOLATION):
        return _LOCKED
    if probe == _ACCESS_DENIED:
        return "permission denied"
    return _PROBABLY_LOCKED


def _cause(error: OSError, path: Path, folder: bool) -> str:
    winerror = getattr(error, "winerror", None)
    # os.replace names the source as ``filename`` and the target as ``filename2``.
    failed = Path(error.filename2 or error.filename or path)
    if winerror == _INVALID_NAME or (WINDOWS and winerror is None and error.errno == errno.EINVAL):
        cause = "the name is not a valid Windows path"
        if '"' in str(path):
            cause += (
                '; it contains a quote ("), which happens when a backslash comes just before a closing quote, '
                'as in "C:\\out dir\\": leave off the trailing backslash'
            )
        return cause
    if winerror == _PATH_TOO_LONG:
        return "the path is too long"
    if isinstance(error, FileNotFoundError):
        return f"{failed} does not exist" if failed != path else "its drive or parent folder does not exist"
    if isinstance(error, (FileExistsError, NotADirectoryError)) and folder:
        blocker = _blocking_file(path)
        return f"{blocker} is a file, not a folder" if blocker else "part of the path is a file, not a folder"
    if not folder and failed.is_dir():
        return f"{failed} is a folder"
    if winerror in (_SHARING_VIOLATION, _LOCK_VIOLATION):
        return _LOCKED
    if isinstance(error, PermissionError):
        return _permission_cause(error, failed)
    return error.strerror or str(error)


def describe_output_error(error: OSError, path: Path | str, folder: bool = False) -> str:
    """One line naming ``path`` (the output folder, or file, being created or written) and the likely cause."""
    path = Path(path)
    action = f"Cannot create the output folder {path}" if folder else f"Cannot write {path}"
    return f"{action}: {_cause(error, path, folder)}."


def output_error(error: OSError, path: Path | str, folder: bool = False) -> OutputError:
    """An ``OutputError`` whose message is ``describe_output_error(error, path, folder)``, to raise from ``error``."""
    return OutputError(describe_output_error(error, path, folder))
