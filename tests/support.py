"""Shared test helpers."""

import functools
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from kicadspice.ngspice import MIN_NGSPICE_VERSION, NO_WINDOW, find_ngspice, ngspice_major_version

# An .include/.lib line whose path ends in the library's filename, whatever the directory prefix.
_LIBRARY_LINE = re.compile(r"^(?P<directive>\.(?:include|lib))\s+[\"']?[^\"'\n]*jellybean\.lib[\"']?[ \t]*(?P<rest>.*)$", re.I | re.M)


def library_path() -> Path | None:
    """Locate jellybean.lib: OPENJELLYBEAN_LIB if set, else the installed openjellybean package."""
    configured = os.environ.get("OPENJELLYBEAN_LIB")
    if configured:
        path = Path(configured).expanduser()
        return path if path.is_file() else None
    try:
        import openjellybean
    except ImportError:
        return None
    path = openjellybean.library_path()
    return path if path.is_file() else None


def sim_unavailable_reason() -> str | None:
    """Why simulation tests cannot run here, or None when they can."""
    major = ngspice_major_version()
    if major is None:
        return f"ngspice >= {MIN_NGSPICE_VERSION} is required but was not found"
    if major < MIN_NGSPICE_VERSION:
        return f"ngspice >= {MIN_NGSPICE_VERSION} is required (found {major})"
    if library_path() is None:
        return "the openjellybean model library is unavailable (pip install openjellybean or set OPENJELLYBEAN_LIB)"
    return None


# clk_pulse's schematic has no supply sources (they are excluded from simulation), so any
# simulated study on it declares the rails as harness sources.
CLK_RAILS = [
    {"name": "p12", "type": "V", "nets": ["/VBUS_+12", "GND"], "DC": 12},
    {"name": "n12", "type": "V", "nets": ["GND", "/VBUS_-12"], "DC": 12},
    {"name": "p5", "type": "V", "nets": ["+5V", "GND"], "DC": 5},
]

# attenuverters has no sources either: rails plus a DC input on each stage.
ATTENUVERTER_SOURCES = [
    {"name": "p12", "type": "V", "nets": ["+12V", "GND"], "DC": 12},
    {"name": "n12", "type": "V", "nets": ["GND", "-12V"], "DC": 12},
    {"name": "ina", "type": "V", "nets": ["/XA", "GND"], "DC": 1},
    {"name": "inb", "type": "V", "nets": ["/XB", "GND"], "DC": 1},
    {"name": "inc", "type": "V", "nets": ["/XC", "GND"], "DC": 1},
]

_reason = sim_unavailable_reason()
needs_sim = pytest.mark.skipif(_reason is not None, reason=_reason or "")


def localize_library(netlist_text: str, library: Path) -> str:
    """Point every jellybean.lib include at ``library``; fail if the netlist has none."""
    localized, count = _LIBRARY_LINE.subn(
        lambda m: f'{m.group("directive")} "{library}"' + (f" {m.group('rest')}" if m.group("rest") else ""), netlist_text
    )
    if count == 0:
        raise ValueError("netlist has no .include/.lib line for jellybean.lib")
    return localized


def localized_project(source_dir: Path, destination: Path, name: str, library: Path) -> Path:
    """Copy <name>.kicad_sch and _spice/<name>.cir into destination with library includes rewritten.

    The localized netlist is written to ``destination/_spice/<name>.cir``. Returns the schematic path.
    The files in source_dir are not modified.
    """
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copy(source_dir / f"{name}.kicad_sch", destination / f"{name}.kicad_sch")
    netlist = (source_dir / "_spice" / f"{name}.cir").read_text()
    (destination / "_spice").mkdir(exist_ok=True)
    (destination / "_spice" / f"{name}.cir").write_text(localize_library(netlist, library))
    return destination / f"{name}.kicad_sch"


def run_node(*args) -> subprocess.CompletedProcess:
    """Run ``node`` with ``args``; its output is read as UTF-8 (``text=True`` would use cp1252 on Windows)."""
    return subprocess.run(["node", *map(str, args)], capture_output=True, encoding="utf-8", check=True)


# The KiCad versions the real kicad-cli tests run on (the ``kicad_cli`` fixture in conftest.py).
KICAD_VERSIONS = ("9.0", "10.0", "11.0")


def kicad_cli_variable(version: str) -> str:
    """The environment variable that names the kicad-cli of KiCad ``version``: ``KICAD_CLI_10_0`` for 10.0."""
    return "KICAD_CLI_" + version.replace(".", "_")


@functools.lru_cache
def kicad_cli_version(executable: str) -> str:
    """``X.Y`` of the X.Y.Z that ``executable version`` prints; raises ValueError when it gives none."""
    try:
        # Generous: an AppImage's first start is slow.
        result = subprocess.run(
            [executable, "version"], capture_output=True, text=True, timeout=60, creationflags=NO_WINDOW
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError(f"{executable} could not be run: {error}") from error
    match = re.search(r"^(\d+\.\d+)\.\d+", result.stdout, re.M)
    if result.returncode != 0 or match is None:
        raise ValueError(f"{executable} version gave no version (exit status {result.returncode}): {result.stdout + result.stderr}")
    return match.group(1)


def kicad_cli_for(version: str) -> str:
    """The kicad-cli to test KiCad ``version`` with.

    When ``KICAD_CLI_<X>_<Y>`` is set, that version was asked for, so an executable that is missing, does
    not run or is another version fails the test. When it is unset, ``KICAD_CLI`` or the kicad-cli on PATH
    is used if it is that version; otherwise the test is skipped.
    """
    variable = kicad_cli_variable(version)
    configured = os.environ.get(variable)
    executable = configured or os.environ.get("KICAD_CLI") or shutil.which("kicad-cli")
    if executable is None:
        pytest.skip(f"KiCad {version} is not available: {variable} is not set and kicad-cli is not on PATH")
    try:
        found = kicad_cli_version(executable)
    except ValueError as error:
        pytest.fail(f"KiCad {version}: {error}")
    if found != version:
        if configured:
            pytest.fail(f"{variable} is set to {configured}, which is KiCad {found}, not {version}")
        pytest.skip(f"KiCad {version} is not available: {variable} is not set and the default kicad-cli is KiCad {found}")
    return executable

# A fake kicad-cli: `version` prints 9.9.9; `sch export netlist --format spice -o OUT IN` runs `body`
# with OUT and IN set. The default body copies IN's sibling `<IN stem>.src.cir` (or a stub) to OUT.
FAKE_EXPORT = 'if [ -f "${IN%.kicad_sch}.src.cir" ]; then cp "${IN%.kicad_sch}.src.cir" "$OUT"; else printf ".title fake\\nR1 a 0 1k\\n.end\\n" > "$OUT"; fi\n'


def fake_kicad_cli(
    directory: Path, body: str = FAKE_EXPORT, calls: Path | None = None, version_delay: float = 0
) -> Path:
    """Write a fake kicad-cli script into ``directory``; each call is appended to ``calls`` if given.

    ``version_delay`` makes ``kicad-cli version`` sleep first, like an AppImage's slow first start.
    """
    log = f'echo "$@" >> "{calls.as_posix()}"\n' if calls else ""
    delay = f"sleep {version_delay:g}; " if version_delay else ""
    return shell_exe(
        directory / "fake-kicad-cli",
        log + f'if [ "$1" = version ]; then {delay}echo 9.9.9; exit 0; fi\n' + 'OUT=$7; IN=$8\n' + body,
    )


def fake_ngspice(directory: Path, version: str = "44.2", body: str = 'echo "needs a newer ngspice" > "$LOG"; exit 1\n',
                 calls: Path | None = None) -> Path:
    """Write a fake ngspice into ``directory`` whose ``-v`` names ``version``; a run executes ``body`` with RAW and LOG set.

    Each call's first argument is appended to ``calls`` if given.
    """
    log = f'echo "$1" >> "{calls.as_posix()}"\n' if calls else ""
    return shell_exe(
        directory / "fake-ngspice",
        log + f'if [ "$1" = -v ]; then echo "** ngspice-{version} : Circuit level simulation program"; exit 0; fi\n'
        + "RAW=$3; LOG=$5\n" + body,
    )


def real_ngspice_body() -> str:
    """A ``fake_ngspice`` body that runs the real ngspice."""
    return f'exec "{Path(shutil.which(find_ngspice())).as_posix()}" "$@"\n'


def _windows_sh() -> Path | None:
    """Git for Windows' ``bin/sh.exe``, found from git's location."""
    git = shutil.which("git")
    if git is None:
        return None
    return next((p / "bin" / "sh.exe" for p in Path(git).resolve().parents if (p / "bin" / "sh.exe").is_file()), None)


def shell_exe(path: Path, body: str) -> Path:
    """Make the POSIX sh script ``body`` runnable as a program, and return the path to run.

    Elsewhere this writes ``path`` with a ``#!/bin/sh`` line. On Windows, which can't run that,
    it writes the script to ``path.sh`` and a ``path.cmd`` launcher that runs it with Git for
    Windows' sh (the test is skipped if there is none), and returns the ``.cmd``. Killing the
    launcher on a timeout doesn't stop sh, so a fake that sleeps holds the output pipe until it ends.
    """
    if sys.platform != "win32":
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(0o755)
        return path
    sh = _windows_sh()
    if sh is None:
        pytest.skip("fake executables need Git for Windows' sh on Windows")
    script = path.with_name(path.name + ".sh")
    script.write_text(body, newline="\n")
    launcher = path.with_name(path.name + ".cmd")
    launcher.write_text(f'@"{sh}" "{script}" %*\n@exit /b %ERRORLEVEL%\n')
    return launcher


def symlink_or_skip(link: Path, target: Path, target_is_directory: bool = False) -> None:
    """Create a symlink, skipping the test where the OS doesn't allow it (Windows without Developer Mode or admin)."""
    try:
        link.symlink_to(target, target_is_directory=target_is_directory)
    except OSError as error:
        if getattr(error, "winerror", None) == 1314:
            pytest.skip("creating symlinks on Windows needs Developer Mode or admin rights")
        raise
