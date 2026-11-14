"""Batch-mode ngspice runner."""

import os
import shutil
import subprocess
from pathlib import Path

LOG_TAIL_LINES = 40


def find_ngspice() -> str:
    """Locate ngspice via NGSPICE_EXE, else PATH."""
    configured = os.environ.get("NGSPICE_EXE")
    if configured:
        return configured
    found = shutil.which("ngspice")
    if found is None:
        raise RuntimeError("ngspice executable not found; set NGSPICE_EXE or add ngspice to PATH.")
    return found


def _log_tail(log_path: Path, fallback: str = "") -> str:
    text = log_path.read_text(errors="ignore") if log_path.is_file() else ""
    text = text.strip() or fallback.strip()
    return "\n".join(text.splitlines()[-LOG_TAIL_LINES:])


def _failure(message: str, log_path: Path, fallback: str = "") -> RuntimeError:
    tail = _log_tail(log_path, fallback)
    if tail:
        message += f"\nSimulator output:\n{tail}"
    return RuntimeError(message)


INIT_HEADER = "* written by kicadspice: ngspice reads only this init file for the run\n"


def run_ngspice(netlist: Path, description: str, timeout: float = 300.0, init: str = "") -> Path:
    """Run ngspice in batch mode on netlist and return the path of the ASCII raw file.

    The netlist's directory is treated as private to this run: a ``.spiceinit`` holding ``init``
    is written there first. ngspice searches the netlist's directory before SPICE_USERINIT_DIR,
    the working directory and HOME, and reads only the first file it finds, so the run never
    picks up a personal or project ``.spiceinit``.

    Raises RuntimeError (including the simulator's output where available) on failure.
    """
    executable = find_ngspice()
    (netlist.parent / ".spiceinit").write_text(INIT_HEADER + init)
    raw_path = netlist.with_suffix(".raw")
    log_path = netlist.with_suffix(".log")
    env = {**os.environ, "SPICE_ASCIIRAWFILE": "1"}
    command = [executable, "-b", "-r", str(raw_path), "-o", str(log_path), str(netlist)]
    try:
        completed = subprocess.run(
            command, cwd=netlist.parent, env=env, capture_output=True, text=True, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        raise _failure(f"ngspice timed out during the {description} after {timeout:g} s.", log_path) from None
    except OSError as error:
        raise RuntimeError(f"ngspice could not be started: {error}") from error

    output = (completed.stdout or "") + (completed.stderr or "")
    if completed.returncode != 0:
        raise _failure(f"ngspice could not complete the {description}.", log_path, output)
    if not raw_path.is_file():
        raise _failure(f"ngspice did not produce a raw file for the {description}.", log_path, output)
    return raw_path
