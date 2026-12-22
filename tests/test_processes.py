"""Running a program briefly: its output, and stopping it with its children."""

import subprocess
import sys
import time

import pytest

from kicadspice import kicad, ngspice
from kicadspice.processes import run_briefly
from tests.support import shell_exe

# A program that starts a child, which writes ``alive`` when it is still running after 4 s and holds the output open.
CHILD = "import sys, time; time.sleep(4); open(sys.argv[1], 'w').close(); time.sleep(20)"
PARENT = "import subprocess, sys; subprocess.run([sys.executable, '-c', sys.argv[1], sys.argv[2]])"


@pytest.fixture
def hanging(tmp_path):
    """A wrapper script whose child outlives it, and the file the child writes when it isn't stopped."""
    (tmp_path / "parent.py").write_text(PARENT)
    alive = tmp_path / "alive"
    command = f'"{sys.executable}" "{tmp_path / 'parent.py'}" "{CHILD}" "{alive}"'
    if sys.platform == "win32":
        wrapper = tmp_path / "wrap.cmd"
        wrapper.write_text(f"@{command}\n")
    else:
        wrapper = shell_exe(tmp_path / "wrap", command + "\n:\n")
    return str(wrapper), alive


def test_output_and_exit_status(tmp_path):
    completed = run_briefly([sys.executable, "-c", "import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)"], 30)
    assert (completed.stdout.strip(), completed.stderr.strip(), completed.returncode) == (b"out", b"err", 3)


def test_timeout_stops_the_children_and_returns(hanging):
    wrapper, alive = hanging
    start = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        run_briefly([wrapper], 1.5)
    assert time.monotonic() - start < 10
    time.sleep(4)
    assert not alive.exists()  # the child was stopped too


def test_hanging_wrappers_give_no_version(monkeypatch, hanging):
    wrapper, _ = hanging
    monkeypatch.setenv("NGSPICE_EXE", wrapper)
    monkeypatch.setenv("KICAD_CLI", wrapper)
    monkeypatch.setattr(ngspice, "VERSION_TIMEOUT", 0.5)
    start = time.monotonic()
    assert ngspice.old_ngspice_warning() is None
    assert kicad.kicad_cli_major_minor(wrapper, timeout=0.5) is None
    assert kicad.kicad_cli_info(timeout=0.5)["checking"] is True
    assert time.monotonic() - start < 15
