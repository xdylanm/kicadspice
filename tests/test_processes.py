"""Running ngspice and kicad-cli: their output, and stopping them with their children at the time limit (#162, #166)."""

import contextlib
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import pytest

from spiceanalyst import kicad, ngspice, processes
from spiceanalyst.cli import run_operating_point
from spiceanalyst.kicad import KicadCliError, NetlistExportError, export_netlist
from spiceanalyst.ngspice import run_ngspice
from spiceanalyst.processes import _descendants, _kill_posix_tree, _kill_tree, _parents, run_program
from tests.support import shell_exe
from tests.test_cli import DIVIDER_NETLIST

WINDOWS = sys.platform == "win32"
# A program that starts a child with its arguments. The child holds the output, and the file it is told to write, open
# for 40 s, and adds to the file ``beats`` for as long as it runs.
PARENT = "import subprocess, sys; subprocess.run([sys.executable, *sys.argv[1:]])"
CHILD = """import sys, time
held = [open(name, "w") for name in sys.argv[2:] if name.endswith((".raw", ".spiceanalyst-tmp"))]
for _ in range(200):
    with open(sys.argv[1], "a") as beats:
        beats.write(".")
    time.sleep(0.2)
"""
# Long enough for the child to start; a slow runner that takes longer only makes a test prove less.
LIMIT = 3.0
PROMPT = 20.0  # far more than stopping the programs takes, and far less than the child's 40 s


@pytest.fixture
def hanging(tmp_path):
    """A wrapper script whose child outlives it, and the file the child adds to while it runs."""
    parent, child, beats = tmp_path / "parent.py", tmp_path / "child.py", tmp_path / "beats"
    parent.write_text(PARENT)
    child.write_text(CHILD)
    command = f'"{sys.executable}" "{parent}" "{child}" "{beats}"'
    if WINDOWS:
        wrapper = tmp_path / "wrap.cmd"
        wrapper.write_text(f"@{command} %*\n")
    else:
        wrapper = shell_exe(tmp_path / "wrap", command + ' "$@"\n:\n')
    return str(wrapper), beats


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A schematic with an exported netlist, and a kicad-cli version that is known without running it."""
    monkeypatch.setattr(kicad, "cached_major_minor", lambda executable: (10, 0))
    schematic = tmp_path / "p" / "p.kicad_sch"
    (schematic.parent / "_spice").mkdir(parents=True)
    schematic.write_text("(kicad_sch)\n")
    (schematic.parent / "_spice" / "p.cir").write_text("old\n")
    return schematic


def _assert_old_netlist_only(project):
    (netlist,) = (project.parent / "_spice").iterdir()
    assert netlist.read_text() == "old\n"


def _assert_stopped(beats):
    def size():
        return beats.stat().st_size if beats.exists() else 0

    time.sleep(0.5)
    before = size()
    time.sleep(2)
    assert size() == before


# --- run_program ---


def test_output_and_exit_status(tmp_path):
    completed = run_program([sys.executable, "-c", "import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)"], 30)
    assert (completed.stdout.strip(), completed.stderr.strip(), completed.returncode) == (b"out", b"err", 3)


def test_large_output_folder_and_environment(tmp_path):
    code = "import os, sys; sys.stdout.write('o' * 5_000_000); sys.stderr.write('e' * 5_000_000 + os.getcwd() + os.environ['X'])"
    completed = run_program([sys.executable, "-c", code], 60, cwd=tmp_path, env={**os.environ, "X": "-x-"})
    assert completed.stdout == b"o" * 5_000_000
    assert completed.stderr.startswith(b"e" * 5_000_000) and completed.stderr.endswith(tmp_path.name.encode() + b"-x-")


def test_timeout_stops_the_children_and_returns(hanging):
    wrapper, beats = hanging
    start = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        run_program([wrapper], LIMIT)
    assert time.monotonic() - start < PROMPT
    _assert_stopped(beats)


def test_ctrl_c_stops_the_children_and_returns(hanging):
    wrapper, beats = hanging

    def interrupt():
        if WINDOWS:
            signal.raise_signal(signal.SIGINT)  # seen by the main thread once it runs Python code again
        else:
            signal.pthread_kill(threading.main_thread().ident, signal.SIGINT)

    timer = threading.Timer(LIMIT, interrupt)
    start = time.monotonic()
    timer.start()
    try:
        with pytest.raises(KeyboardInterrupt):
            run_program([wrapper], 300)
    finally:
        timer.cancel()
    assert time.monotonic() - start < PROMPT
    _assert_stopped(beats)


@pytest.mark.skipif(WINDOWS, reason="process groups are POSIX's")
def test_program_stays_in_the_terminals_process_group():
    """So Ctrl+C and a closed terminal reach it also when a worker thread waits for it."""
    completed = run_program([sys.executable, "-c", "import os; print(os.getpgrp(), os.getsid(0))"], 30)
    assert completed.stdout.split() == [str(os.getpgrp()).encode(), str(os.getsid(0)).encode()]


@pytest.mark.skipif(not WINDOWS, reason="only Windows refuses to delete an open file")
def test_written_file_can_be_deleted_after_a_timeout(tmp_path):
    written = tmp_path / "x.raw"
    held = written.open("w")
    timer = threading.Timer(2, held.close)
    timer.start()
    with pytest.raises(subprocess.TimeoutExpired):
        run_program([sys.executable, "-c", "import time; time.sleep(40)"], 0.5, writes=[written])
    written.unlink()
    timer.join()


def test_descendants_from_proc(tmp_path):
    for pid, name, parent in ((1, "init", 0), (10, "sh", 1), (11, "a) S (b", 10), (12, "ngspice", 11), (13, "other", 1)):
        (tmp_path / str(pid)).mkdir()
        (tmp_path / str(pid) / "stat").write_text(f"{pid} ({name}) S {parent} 10 10 0 -1\n")
    (tmp_path / "14").mkdir()  # it ended
    (tmp_path / "self").mkdir()
    (tmp_path / "self" / "stat").write_text("")
    assert _descendants(10, _parents(tmp_path)) == [11, 12]


@pytest.mark.skipif(WINDOWS, reason="taskkill finds the children on Windows")
def test_parents_from_ps(tmp_path):
    assert _parents(tmp_path)[os.getpid()] == os.getppid()


def test_unreadable_ps_lines_are_skipped(monkeypatch, tmp_path):
    listing = b"  PID  PPID\n   10     1\n\n   11\n   12    10\n   13     -\n"
    monkeypatch.setattr(processes.subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess([], 0, listing))
    assert _parents(tmp_path) == {10: 1, 12: 10}


@pytest.fixture
def sent(monkeypatch):
    """The (signal, process id) pairs sent by ``_kill_posix_tree``; process 11 refuses them."""
    pairs = []

    def kill(pid, name):
        pairs.append((name, pid))
        if pid == 11:
            raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(processes.os, "kill", kill)
    monkeypatch.setattr(processes.signal, "SIGSTOP", "stop", raising=False)
    monkeypatch.setattr(processes.signal, "SIGKILL", "kill", raising=False)
    return pairs


def test_posix_tree_is_killed_past_a_refusal_and_with_late_children(monkeypatch, sent):
    listings = iter([{11: 10, 12: 10}, {11: 10, 12: 10, 13: 12}, {11: 10, 12: 10, 13: 12}])  # 13 starts late
    monkeypatch.setattr(processes, "_parents", lambda: next(listings))
    _kill_posix_tree(10)
    assert sent == [(name, pid) for name in ("stop", "kill") for pid in (10, 11, 12, 13)]


def test_posix_tree_is_killed_when_the_listing_is_interrupted(monkeypatch, sent):
    def interrupted():
        raise KeyboardInterrupt

    monkeypatch.setattr(processes, "_parents", interrupted)
    with pytest.raises(KeyboardInterrupt):
        _kill_posix_tree(10)
    assert sent == [("stop", 10), ("kill", 10)]


@pytest.mark.parametrize("error", [KeyboardInterrupt, OSError])
def test_program_is_killed_when_stopping_its_tree_fails(monkeypatch, error):
    def fail(*args, **kwargs):
        raise error

    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(40)"])
    try:
        with monkeypatch.context() as patch:
            patch.setattr(*((processes.subprocess, "run") if WINDOWS else (processes, "_kill_posix_tree")), fail)
            with pytest.raises(KeyboardInterrupt) if error is KeyboardInterrupt else contextlib.nullcontext():
                _kill_tree(process)
        assert process.wait(PROMPT) != 0
    finally:
        process.kill()
        process.wait()


# --- the callers ---


def test_hanging_wrappers_give_no_version(monkeypatch, hanging):
    wrapper, _ = hanging
    monkeypatch.setenv("NGSPICE_EXE", wrapper)
    monkeypatch.setenv("KICAD_CLI", wrapper)
    monkeypatch.setattr(ngspice, "VERSION_TIMEOUT", 0.5)
    start = time.monotonic()
    assert ngspice.old_ngspice_warning() is None
    assert kicad.kicad_cli_major_minor(wrapper, timeout=0.5) is None
    assert kicad.kicad_cli_info(timeout=0.5)["checking"] is True
    assert time.monotonic() - start < PROMPT


def test_simulation_timeout_stops_a_wrapped_ngspice(monkeypatch, tmp_path, hanging):
    wrapper, beats = hanging
    monkeypatch.setenv("NGSPICE_EXE", wrapper)
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as folder:  # whose removal fails on Windows if the .raw is still open
        netlist = Path(folder) / "n.cir"
        netlist.write_text(".end\n")
        with pytest.raises(RuntimeError, match=r"^ngspice timed out during the op after 3 s\.$"):
            run_ngspice(netlist, "op", timeout=LIMIT)
    assert time.monotonic() - start < PROMPT
    _assert_stopped(beats)


def test_export_timeout_stops_a_wrapped_kicad_cli(monkeypatch, project, hanging):
    wrapper, beats = hanging
    monkeypatch.setenv("KICAD_CLI", wrapper)
    start = time.monotonic()
    with pytest.raises(NetlistExportError, match=r"^kicad-cli timed out exporting p\.kicad_sch after 3 s\.$"):
        export_netlist(project, timeout=LIMIT)
    assert time.monotonic() - start < PROMPT
    _assert_old_netlist_only(project)
    _assert_stopped(beats)


def test_locked_file_does_not_hide_the_timeout(monkeypatch, tmp_path, project):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))  # where the locked file is left
    held = []

    def time_out(command, timeout, *, writes, **kwargs):
        held.append(open(writes[0], "w"))
        raise subprocess.TimeoutExpired(command, timeout)

    monkeypatch.setattr(ngspice, "run_program", time_out)
    monkeypatch.setattr(kicad, "run_program", time_out)
    monkeypatch.setenv("NGSPICE_EXE", "ngspice")
    monkeypatch.setenv("KICAD_CLI", sys.executable)
    try:
        with pytest.raises(RuntimeError, match="ngspice timed out"):
            run_operating_point(DIVIDER_NETLIST, ["/Vout"])
        with pytest.raises(NetlistExportError, match="kicad-cli timed out"):
            export_netlist(project)
    finally:
        for file in held:
            file.close()


def test_no_room_for_the_output_is_not_a_failure_to_start(monkeypatch, tmp_path, project):
    netlist = tmp_path / "n.cir"
    netlist.write_text(".end\n")
    monkeypatch.setenv("NGSPICE_EXE", sys.executable)
    monkeypatch.setenv("KICAD_CLI", sys.executable)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "gone"))
    with pytest.raises(RuntimeError, match="^Cannot write a program's output in .*gone: "):
        run_ngspice(netlist, "op")
    with pytest.raises(NetlistExportError, match="^Cannot write a program's output in .*gone: "):
        export_netlist(project)
    _assert_old_netlist_only(project)


def test_program_that_cannot_be_started(monkeypatch, tmp_path, project):
    broken = tmp_path / "broken.exe"
    broken.write_text("not a program")
    broken.chmod(0o755)
    netlist = tmp_path / "n.cir"
    netlist.write_text(".end\n")
    monkeypatch.setenv("NGSPICE_EXE", str(broken))
    monkeypatch.setenv("KICAD_CLI", str(broken))
    with pytest.raises(RuntimeError, match="^ngspice could not be started: "):
        run_ngspice(netlist, "op")
    with pytest.raises(KicadCliError, match="^kicad-cli could not be started: "):
        export_netlist(project)
    _assert_old_netlist_only(project)
