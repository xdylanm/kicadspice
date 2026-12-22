"""One-line descriptions of the file system errors met when creating or writing output."""

import stat
import sys
from pathlib import Path

WINDOWS = sys.platform == "win32"

# Windows error codes: a file in use by another process, a locked region, a name Windows rejects.
_SHARING_VIOLATION, _LOCK_VIOLATION, _INVALID_NAME = 32, 33, 123


class OutputError(RuntimeError):
    """An output file or folder could not be written; the message names it and the likely cause."""


def _read_only(path: Path) -> bool:
    try:
        return not path.stat().st_mode & stat.S_IWRITE
    except OSError:
        return False


def _cause(error: OSError, path: Path, folder: bool) -> str:
    winerror = getattr(error, "winerror", None)
    # os.replace names the source as ``filename`` and the target as ``filename2``.
    failed = error.filename2 or error.filename or path
    if winerror == _INVALID_NAME or (WINDOWS and error.errno == 22):
        cause = "the name is not a valid Windows path"
        if '"' in str(path):
            cause += (
                '; it contains a quote ("), which happens when a backslash comes just before a closing quote, '
                'as in "C:\\out dir\\": leave off the trailing backslash'
            )
        return cause
    if isinstance(error, FileNotFoundError):
        return f"{failed} does not exist" if str(failed) != str(path) else "its drive or parent folder does not exist"
    if isinstance(error, (FileExistsError, NotADirectoryError)) and folder:
        return f"{failed} is a file, not a folder"
    if winerror in (_SHARING_VIOLATION, _LOCK_VIOLATION):
        return "it is open in another program (such as Excel); close it there and run again"
    if isinstance(error, PermissionError):
        target = Path(failed)
        if target.is_file() and _read_only(target):
            return "the file is read-only"
        if WINDOWS and target.is_file():
            return "it is probably open in another program (such as Excel); close it there and run again"
        return "permission denied"
    return error.strerror or str(error)


def describe_output_error(error: OSError, path: Path | str, folder: bool = False) -> str:
    """One line naming ``path`` (the output folder, or file, being created or written) and the likely cause."""
    path = Path(path)
    action = f"Cannot create the output folder {path}" if folder else f"Cannot write {path}"
    return f"{action}: {_cause(error, path, folder)}."


def output_error(error: OSError, path: Path | str, folder: bool = False) -> OutputError:
    return OutputError(describe_output_error(error, path, folder))

