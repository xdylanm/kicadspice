"""ngspice runner tests using fake executables."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from spiceanalyst import ngspice
from spiceanalyst.ngspice import find_ngspice, ngspice_major_version, old_ngspice_warning, run_ngspice
from tests.support import fake_ngspice, needs_sim, shell_exe


def fake_exe(tmp_path: Path, body: str) -> Path:
    return shell_exe(tmp_path / "fake-ngspice", "# args: -b -r RAW -o LOG NETLIST\nRAW=$3; LOG=$5\n" + body)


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
    with pytest.raises(RuntimeError, match="not found; install ngspice 47 or later"):
        find_ngspice()
    assert old_ngspice_warning() is None


@pytest.mark.parametrize(
    ("platform", "available", "expected"),
    [
        ("win32", {"ngspice", "ngspice_con"}, "ngspice_con"),
        ("win32", {"ngspice"}, "ngspice"),
        ("linux", {"ngspice", "ngspice_con"}, "ngspice"),
    ],
)
def test_path_search_prefers_console_build_on_windows(monkeypatch, platform, available, expected):
    monkeypatch.delenv("NGSPICE_EXE", raising=False)
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setattr(shutil, "which", lambda name: f"/bin/{name}" if name in available else None)
    assert find_ngspice() == f"/bin/{expected}"


def test_unstartable_executable(monkeypatch, tmp_path, netlist):
    monkeypatch.setenv("NGSPICE_EXE", str(tmp_path / "does-not-exist"))
    with pytest.raises(RuntimeError, match="could not be started"):
        run_ngspice(netlist, "op")


def test_run_writes_private_init_file(monkeypatch, tmp_path, netlist):
    monkeypatch.setenv("NGSPICE_EXE", str(fake_exe(tmp_path, 'cp .spiceinit "$RAW"\n')))
    assert run_ngspice(netlist, "op").read_text().startswith("* written by spiceanalyst")
    assert run_ngspice(netlist, "op", init="set ngbehavior=hs\n").read_text().endswith("set ngbehavior=hs\n")


@needs_sim
def test_home_init_file_is_ignored(monkeypatch, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    (home / ".spiceinit").write_text("set ngbehavior=lt\n")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("SPICE_USERINIT_DIR", str(home))
    work = tmp_path / "w"
    work.mkdir()
    netlist = work / "n.cir"
    netlist.write_text(".title n\nV1 a 0 DC 1\nR1 a 0 1\n.op\n.end\n")
    run_ngspice(netlist, "op")
    assert "No compatibility mode selected" in netlist.with_suffix(".log").read_text()
    run_ngspice(netlist, "op", init="set ngbehavior=hs\n")
    assert "Compatibility modes selected: hs" in netlist.with_suffix(".log").read_text()


def test_search_dir_is_the_working_directory(monkeypatch, tmp_path, netlist):
    # `pwd -W` gives a Windows path under Git for Windows' sh; elsewhere it fails and plain `pwd` runs.
    monkeypatch.setenv("NGSPICE_EXE", str(fake_exe(tmp_path, '{ pwd -W 2>/dev/null || pwd; } > "$RAW"\n')))
    search = tmp_path / "project"
    search.mkdir()
    assert Path(run_ngspice(netlist, "op", search_dir=search).read_text().strip()) == search.resolve()
    assert Path(run_ngspice(netlist, "op").read_text().strip()) == netlist.parent.resolve()
    assert (netlist.parent / ".spiceinit").is_file() and not (search / ".spiceinit").exists()


def test_missing_include_message(monkeypatch, tmp_path, netlist):
    body = (
        'echo "Error: Could not find include file a.lib" > "$LOG"\n'
        'echo "error: could not find include file b.lib" >> "$LOG"\n'
        'echo "Error: Could not find include file a.lib" >> "$LOG"\nexit 1\n'
    )
    monkeypatch.setenv("NGSPICE_EXE", str(fake_exe(tmp_path, body)))
    with pytest.raises(RuntimeError) as info:
        run_ngspice(netlist, "op", search_dir=tmp_path)
    message = str(info.value)
    assert "library file(s): a.lib, b.lib." in message
    assert str(tmp_path) in message and "lib" in message and "absolute path" in message
    assert message.index("a.lib") < message.index("Simulator output:")
    assert "Could not find include file" in message.split("Simulator output:")[1]


# --- the minimum version ---


@pytest.mark.parametrize("version", ["44.2", "46"])
def test_old_ngspice_warning_names_both_versions(monkeypatch, tmp_path, version):
    exe = fake_ngspice(tmp_path, version)
    monkeypatch.setenv("NGSPICE_EXE", str(exe))
    warning = old_ngspice_warning()
    assert warning.startswith(f"ngspice {version.split('.')[0]} ({exe}) is older than 47") and "\n" not in warning


@pytest.mark.parametrize("body", ["echo '** ngspice-47 : x'", "echo '** ngspice-48.1 : x'", "echo nonsense", "exit 3"])
def test_no_warning_for_a_supported_or_unreadable_version(monkeypatch, tmp_path, body):
    monkeypatch.setenv("NGSPICE_EXE", str(shell_exe(tmp_path / "ngspice-x", body + "\n")))
    assert old_ngspice_warning() is None


def test_ngspice_version_is_checked_once_by_parallel_callers(monkeypatch, tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("NGSPICE_EXE", str(fake_ngspice(tmp_path, "44", calls=calls)))
    with ThreadPoolExecutor(8) as pool:
        assert set(pool.map(lambda _: ngspice_major_version(), range(8))) == {44}
    assert calls.read_text().split() == ["-v"]


def test_ngspice_version_timeout_gives_no_warning_and_is_remembered(monkeypatch, tmp_path):
    monkeypatch.setenv("NGSPICE_EXE", str(fake_ngspice(tmp_path)))
    checks = []

    def hang(command, timeout):
        checks.append(timeout)
        raise subprocess.TimeoutExpired(command, timeout)

    monkeypatch.setattr(ngspice, "run_program", hang)
    assert old_ngspice_warning() is None and old_ngspice_warning() is None
    assert checks == [ngspice.VERSION_TIMEOUT]


@pytest.mark.parametrize("console", [True, False])
def test_windows_gui_build_is_not_asked_for_its_version(monkeypatch, tmp_path, console):
    for name in ("ngspice.exe", "ngspice_con.exe") if console else ("ngspice.exe",):
        (tmp_path / name).write_text("")
        (tmp_path / name).chmod(0o755)
    monkeypatch.setattr(ngspice, "WINDOWS", True)
    asked = []
    monkeypatch.setattr(ngspice, "_run_version", lambda exe: asked.append(Path(exe).name) or 44)
    monkeypatch.setenv("NGSPICE_EXE", str(tmp_path / "ngspice.exe"))
    warning = old_ngspice_warning()
    assert ("ngspice 44" in warning and asked == ["ngspice_con.exe"]) if console else (warning is None and asked == [])


def test_version_is_read_whatever_the_exit_status(monkeypatch, tmp_path):
    monkeypatch.setenv("NGSPICE_EXE", str(shell_exe(tmp_path / "ngspice-x", "echo '** ngspice-44 : x'; exit 1\n")))
    assert ngspice_major_version() == 44
