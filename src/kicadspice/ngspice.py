"""Batch-mode ngspice runner."""

import locale
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

MIN_NGSPICE_VERSION = 47
VERSION_TIMEOUT = 10.0
LOG_TAIL_LINES = 40


# On Windows, don't let a console child open a console window of its own when the server has none.
NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

WINDOWS = sys.platform == "win32"
# The longest working folder Windows starts a program in, even with long paths enabled.
MAX_WINDOWS_CWD = 258


def find_ngspice() -> str:
    """Locate ngspice via NGSPICE_EXE, else PATH.

    On Windows the PATH search prefers ``ngspice_con``: the Windows distribution's ``ngspice.exe``
    is a GUI program that opens a window on every run, even in batch mode.
    """
    configured = os.environ.get("NGSPICE_EXE")
    if configured:
        return configured
    names = ("ngspice_con", "ngspice") if sys.platform == "win32" else ("ngspice",)
    found = next((path for path in map(shutil.which, names) if path), None)
    if found is None:
        raise RuntimeError(
            f"ngspice executable not found; install ngspice {MIN_NGSPICE_VERSION} or later, "
            "and set NGSPICE_EXE or add ngspice to PATH."
        )
    return found


def parse_ngspice_major(banner: str) -> int | None:
    match = re.search(r"ngspice-(\d+)", banner)
    return int(match.group(1)) if match else None


_VERSIONS: dict[tuple[str, int, int], int | None] = {}
_VERSIONS_LOCK = threading.Lock()


def ngspice_major_version() -> int | None:
    """Major version of the ngspice that kicadspice runs; None if missing or unreadable.

    Remembered by path, modification time and size for this process, a check that times out included.
    """
    try:
        path = shutil.which(find_ngspice())
        if path is None:
            return None
        console = Path(path).with_name("ngspice_con.exe")
        if WINDOWS and Path(path).stem.lower() == "ngspice" and console.is_file():
            path = str(console)  # the GUI build opens a window and never answers -v
        stat = os.stat(path)
    except (RuntimeError, OSError):
        return None
    key = (path, stat.st_mtime_ns, stat.st_size)
    with _VERSIONS_LOCK:  # held during the check, so runs in parallel share one
        if key not in _VERSIONS:
            _VERSIONS[key] = _run_version(path)
        return _VERSIONS[key]


def _run_version(executable: str) -> int | None:
    try:
        completed = subprocess.run(
            [executable, "-v"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=VERSION_TIMEOUT,
            creationflags=NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return parse_ngspice_major(decode_output(completed.stdout + completed.stderr))


def old_ngspice_warning() -> str | None:
    """A warning when the ngspice that kicadspice runs is known to be below the minimum version, else None."""
    major = ngspice_major_version()
    if major is None or major >= MIN_NGSPICE_VERSION:
        return None
    return (
        f"ngspice {major} ({find_ngspice()}) is older than {MIN_NGSPICE_VERSION}, the minimum version for kicadspice; "
        "some studies may fail."
    )


def decode_output(data: bytes) -> str:
    """ngspice output as text, decoded line by line.

    ngspice writes text from files (netlist lines, include paths) as UTF-8 but echoes paths from its
    command line in the ANSI code page on Windows, so one log can hold both. Each line is read as
    UTF-8 and, when it is not valid UTF-8, in the locale's encoding with undecodable bytes replaced.
    CRLF and a lone CR become LF, as text mode would read them.
    """
    lines = []
    for line in data.splitlines(keepends=True):
        try:
            lines.append(line.decode("utf-8"))
        except UnicodeDecodeError:
            lines.append(line.decode(locale.getencoding(), errors="replace"))
    return "".join(lines).replace("\r\n", "\n").replace("\r", "\n")


def read_log(log_path: Path) -> str:
    """An ngspice log's text (see ``decode_output``), or "" when there is none."""
    return decode_output(log_path.read_bytes()) if log_path.is_file() else ""


def _log_tail(log_path: Path, fallback: str = "") -> str:
    text = read_log(log_path)
    text = text.strip() or fallback.strip()
    return "\n".join(text.splitlines()[-LOG_TAIL_LINES:])


_MISSING_INCLUDE = re.compile(r"Could not find include file\s+(\S.*?)\s*$", re.I | re.M)


def _missing_files(text: str) -> list[str]:
    """Distinct file names ngspice reported as missing includes, in order of appearance."""
    names = [name.strip("\"'") for name in _MISSING_INCLUDE.findall(text)]
    return list(dict.fromkeys(names))


def _failure(message: str, log_path: Path, fallback: str = "", *, search_dir: Path) -> RuntimeError:
    log_text = read_log(log_path)
    missing = _missing_files(log_text + "\n" + fallback)
    if missing:
        message = (
            f"ngspice could not find the library file(s): {', '.join(missing)}. "
            f"Relative .include/.lib paths are resolved against {search_dir}. "
            f"Put the file(s) there or in its lib/ sub-folder (e.g. {search_dir / 'lib'}) and reference them "
            "relative to the netlist (e.g. lib/<file>), or reference them by an absolute path or a KiCad path "
            "variable (e.g. ${KIPRJMOD}, or a user path variable) in the symbol's Sim.Library field "
            "and re-export the netlist."
        )
    tail = _log_tail(log_path, fallback)
    if tail:
        message += f"\nSimulator output:\n{tail}"
    return RuntimeError(message)


def _start_failure(error: OSError, cwd: Path) -> str:
    folder = str(cwd.absolute())
    if WINDOWS and len(folder) > MAX_WINDOWS_CWD:
        return (
            f"ngspice could not be started: the project path is too long for ngspice on Windows. Its working "
            f"folder {folder} is {len(folder)} characters long, and Windows allows at most {MAX_WINDOWS_CWD}; "
            f"move the project to a path at least {len(folder) - MAX_WINDOWS_CWD} characters shorter."
        )
    return f"ngspice could not be started: {error}"


INIT_HEADER = "* written by kicadspice: ngspice reads only this init file for the run\n"


def run_ngspice(
    netlist: Path, description: str, timeout: float = 300.0, init: str = "", *, search_dir: Path | None = None
) -> Path:
    """Run ngspice in batch mode on netlist and return the path of the ASCII raw file.

    The netlist's directory is treated as private to this run: a ``.spiceinit`` holding ``init``
    is written there first. ngspice searches the netlist's directory before SPICE_USERINIT_DIR,
    the working directory and HOME, and reads only the first file it finds, so the run never
    picks up a personal or project ``.spiceinit``.

    ``search_dir`` is the working directory of the ngspice process (default: the netlist's
    directory); relative ``.include``/``.lib`` paths that are not found beside the netlist are
    resolved against it. The netlist, raw file, log and ``.spiceinit`` stay in the netlist's directory.
    The raw file and log are named after the netlist, and all three paths go on ngspice's command
    line, which ngspice on Windows reads in the ANSI code page: give the netlist an ASCII file name.

    Raises RuntimeError (including the simulator's output where available) on failure.
    """
    executable = find_ngspice()
    cwd = search_dir if search_dir is not None else netlist.parent
    (netlist.parent / ".spiceinit").write_text(INIT_HEADER + init, encoding="utf-8", newline="\n")
    raw_path = netlist.with_suffix(".raw")
    log_path = netlist.with_suffix(".log")
    env = {**os.environ, "SPICE_ASCIIRAWFILE": "1"}
    command = [executable, "-b", "-r", str(raw_path), "-o", str(log_path), str(netlist)]
    try:
        completed = subprocess.run(
            command, cwd=cwd, env=env, capture_output=True, timeout=timeout, creationflags=NO_WINDOW
        )
    except subprocess.TimeoutExpired:
        message = f"ngspice timed out during the {description} after {timeout:g} s."
        raise _failure(message, log_path, search_dir=cwd) from None
    except OSError as error:
        raise RuntimeError(_start_failure(error, Path(cwd))) from error

    output = decode_output(completed.stdout or b"") + decode_output(completed.stderr or b"")
    if completed.returncode != 0:
        raise _failure(f"ngspice could not complete the {description}.", log_path, output, search_dir=cwd)
    if not raw_path.is_file():
        raise _failure(f"ngspice did not produce a raw file for the {description}.", log_path, output, search_dir=cwd)
    return raw_path
