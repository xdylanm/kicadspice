"""ngspice runner tests using fake executables."""

import stat
from pathlib import Path

import pytest

from kicadspice.ngspice import find_ngspice, run_ngspice


def fake_exe(tmp_path: Path, body: str) -> Path:
    exe = tmp_path / "fake-ngspice"
    exe.write_text("#!/bin/sh\n# args: -b -r RAW -o LOG NETLIST\nRAW=$3; LOG=$5\n" + body)
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    return exe


@pytest.fixture
def netlist(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    path = work / "n.cir"
    path.write_text(".end\n")
    return path


def test_success_returns_raw_path(monkeypatch, tmp_path, netlist):
    monkeypatch.setenv("NGSPICE_EXE", str(fake_exe(tmp_path, 'echo data > "$RAW"\n')))
    assert run_ngspice(netlist, "op").read_text().strip() == "data"


def test_nonzero_exit_includes_log(monkeypatch, tmp_path, netlist):
    monkeypatch.setenv("NGSPICE_EXE", str(fake_exe(tmp_path, 'echo "boom in log" > "$LOG"\nexit 1\n')))
    with pytest.raises(RuntimeError, match="could not complete the op") as info:
        run_ngspice(netlist, "op")
    assert "boom in log" in str(info.value)


def test_nonzero_exit_falls_back_to_stdout(monkeypatch, tmp_path, netlist):
    monkeypatch.setenv("NGSPICE_EXE", str(fake_exe(tmp_path, 'echo "from stdout"\nexit 2\n')))
    with pytest.raises(RuntimeError, match="from stdout"):
        run_ngspice(netlist, "op")


def test_timeout(monkeypatch, tmp_path, netlist):
    monkeypatch.setenv("NGSPICE_EXE", str(fake_exe(tmp_path, "sleep 5\n")))
    with pytest.raises(RuntimeError, match="timed out"):
        run_ngspice(netlist, "op", timeout=0.2)


def test_missing_raw_file(monkeypatch, tmp_path, netlist):
    monkeypatch.setenv("NGSPICE_EXE", str(fake_exe(tmp_path, 'echo "no raw" > "$LOG"\n')))
    with pytest.raises(RuntimeError, match="did not produce a raw file") as info:
        run_ngspice(netlist, "op")
    assert "no raw" in str(info.value)


def test_missing_ngspice(monkeypatch):
    monkeypatch.delenv("NGSPICE_EXE", raising=False)
    monkeypatch.setenv("PATH", "")
    with pytest.raises(RuntimeError, match="not found"):
        find_ngspice()


def test_unstartable_executable(monkeypatch, tmp_path, netlist):
    monkeypatch.setenv("NGSPICE_EXE", str(tmp_path / "does-not-exist"))
    with pytest.raises(RuntimeError, match="could not be started"):
        run_ngspice(netlist, "op")
