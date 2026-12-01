"""KiCad integration: exporting a project's SPICE netlist with kicad-cli, and its out-of-date status.

The exported netlist is KiCad's output as is; kicadspice never edits it (netlistmod edits only the
simulated copies). Schematic files are read only to follow sub-sheet references for the status.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from kicadspice.ngspice import NO_WINDOW

EXPORT_TIMEOUT = 60.0
VERSION_TIMEOUT = 5.0
OUTPUT_TAIL_LINES = 20
TEMP_SUFFIX = ".kicadspice-tmp"
NOT_FOUND = "kicad-cli was not found; install KiCad 8 or later, or set KICAD_CLI to its path."

# A sheet's file reference in a .kicad_sch, e.g. (property "Sheetfile" "pp_driver_8x.kicad_sch"
_SHEETFILE = re.compile(r'\(property\s+"Sheetfile"\s+"((?:[^"\\]|\\.)*)"')


class KicadCliError(RuntimeError):
    """kicad-cli cannot be found or started."""


class NetlistExportError(RuntimeError):
    """kicad-cli ran but did not produce a netlist."""


def find_kicad_cli() -> str:
    """kicad-cli from KICAD_CLI when set, else from PATH."""
    configured = os.environ.get("KICAD_CLI")
    if configured:
        if not (os.path.isfile(configured) and os.access(configured, os.X_OK)):
            raise KicadCliError(f"KICAD_CLI is set to {configured!r}, which is not an executable file.")
        return configured
    found = shutil.which("kicad-cli")
    if found is None:
        raise KicadCliError(NOT_FOUND)
    return found


def kicad_cli_info() -> dict[str, Any]:
    """``{"available": True, "version"}`` from ``kicad-cli version``, or ``{"available": False, "reason"}``."""
    try:
        executable = find_kicad_cli()
        completed = subprocess.run(
            [executable, "version"], capture_output=True, text=True, timeout=VERSION_TIMEOUT, creationflags=NO_WINDOW
        )
    except KicadCliError as error:
        return {"available": False, "reason": str(error)}
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"available": False, "reason": f"kicad-cli could not be run: {error}"}
    if completed.returncode != 0:
        return {"available": False, "reason": f"kicad-cli version exited with status {completed.returncode}."}
    return {"available": True, "version": completed.stdout.strip().splitlines()[0] if completed.stdout.strip() else ""}


def _tail(text: str) -> str:
    return "\n".join(text.strip().splitlines()[-OUTPUT_TAIL_LINES:])


def export_netlist(schematic: Path, netlist: Path | None = None, timeout: float = EXPORT_TIMEOUT) -> Path:
    """Export ``schematic``'s SPICE netlist to ``netlist`` (default: beside it, ``.cir``) and return it.

    kicad-cli writes a hidden temporary file in the same directory, which then replaces the target in
    one rename, so the target is always either the complete old or the complete new netlist. On any
    failure the temporary file is removed and the target is left as it was.
    """
    schematic = Path(schematic)
    target = Path(netlist) if netlist is not None else schematic.with_suffix(".cir")
    executable = find_kicad_cli()
    temporary = target.with_name(f".{target.name}{TEMP_SUFFIX}")
    command = [executable, "sch", "export", "netlist", "--format", "spice", "-o", str(temporary), str(schematic)]
    try:
        try:
            completed = subprocess.run(
                command, capture_output=True, text=True, timeout=timeout, creationflags=NO_WINDOW
            )
        except subprocess.TimeoutExpired:
            raise NetlistExportError(f"kicad-cli timed out exporting {schematic.name} after {timeout:g} s.") from None
        except OSError as error:
            raise KicadCliError(f"kicad-cli could not be started: {error}") from error
        output = _tail((completed.stdout or "") + "\n" + (completed.stderr or ""))
        if completed.returncode != 0:
            message = f"kicad-cli could not export the netlist of {schematic.name} (exit status {completed.returncode})."
            raise NetlistExportError(message + (f"\n{output}" if output else ""))
        if not temporary.is_file() or temporary.stat().st_size == 0:
            message = f"kicad-cli exited without writing a netlist for {schematic.name}."
            raise NetlistExportError(message + (f"\n{output}" if output else ""))
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return target


def schematic_files(schematic: Path) -> list[Path]:
    """The schematic and every sub-sheet file it references, recursively, each once; missing files skipped."""
    seen: set[Path] = set()
    ordered: list[Path] = []
    pending = [Path(schematic)]
    while pending:
        path = pending.pop()
        key = path.resolve()
        if key in seen or not path.is_file():
            continue
        seen.add(key)
        ordered.append(path)
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        for reference in _SHEETFILE.findall(text):
            pending.append(path.parent / reference.replace('\\"', '"'))
    return ordered


def netlist_status(schematic: Path, netlist: Path | None = None) -> str:
    """``missing``, ``stale`` (a schematic file is newer than the netlist) or ``current``."""
    target = Path(netlist) if netlist is not None else Path(schematic).with_suffix(".cir")
    try:
        exported = target.stat().st_mtime_ns
    except OSError:
        return "missing"
    for path in schematic_files(Path(schematic)):
        try:
            if path.stat().st_mtime_ns > exported:
                return "stale"
        except OSError:
            continue
    return "current"
