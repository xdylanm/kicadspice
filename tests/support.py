"""Shared test helpers."""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from kicadspice.ngspice import NO_WINDOW, find_ngspice

MIN_NGSPICE_VERSION = 47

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


def parse_ngspice_major(banner: str) -> int | None:
    match = re.search(r"ngspice-(\d+)", banner)
    return int(match.group(1)) if match else None


def ngspice_major_version() -> int | None:
    """Major version of the ngspice that kicadspice would run, or None if it is missing or unreadable."""
    try:
        result = subprocess.run(
            [find_ngspice(), "-v"], capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW
        )
    except (RuntimeError, OSError, subprocess.SubprocessError):
        return None
    return parse_ngspice_major(result.stdout + result.stderr)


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
    """Copy <name>.kicad_sch and <name>.cir into destination with library includes rewritten.

    Returns the schematic path. The files in source_dir are not modified.
    """
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copy(source_dir / f"{name}.kicad_sch", destination / f"{name}.kicad_sch")
    netlist = (source_dir / f"{name}.cir").read_text()
    (destination / f"{name}.cir").write_text(localize_library(netlist, library))
    return destination / f"{name}.kicad_sch"


needs_kicad = pytest.mark.skipif(shutil.which("kicad-cli") is None and not os.environ.get("KICAD_CLI"), reason="kicad-cli is not installed")

# A fake kicad-cli: `version` prints 9.9.9; `sch export netlist --format spice -o OUT IN` runs `body`
# with OUT and IN set. The default body copies IN's sibling `<IN stem>.src.cir` (or a stub) to OUT.
FAKE_EXPORT = 'if [ -f "${IN%.kicad_sch}.src.cir" ]; then cp "${IN%.kicad_sch}.src.cir" "$OUT"; else printf ".title fake\\nR1 a 0 1k\\n.end\\n" > "$OUT"; fi\n'


def fake_kicad_cli(directory: Path, body: str = FAKE_EXPORT, calls: Path | None = None) -> Path:
    """Write a fake kicad-cli script into ``directory``; each call is appended to ``calls`` if given."""
    exe = directory / "fake-kicad-cli"
    log = f'echo "$@" >> "{calls}"\n' if calls else ""
    exe.write_text(
        "#!/bin/sh\n" + log
        + 'if [ "$1" = version ]; then echo 9.9.9; exit 0; fi\n'
        + 'OUT=$7; IN=$8\n' + body
    )
    exe.chmod(0o755)
    return exe
