"""Running ngspice and kicad-cli with a time limit that also holds for the programs they start."""

import contextlib
import os
import select
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterable, Mapping
from pathlib import Path

from spiceanalyst.oserrors import describe_temporary_error

# On Windows, don't let a console child open a console window of its own when the server has none.
NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
KILL_TIMEOUT = 5.0
WAIT_SLICE = 0.2


class TemporaryOutputError(OSError):
    """The temporary files for a program's output could not be created, so it was not started."""


def run_program(
    command: list[str],
    timeout: float,
    *,
    cwd: Path | None = None,
    env: Mapping[str, str] | None = None,
    writes: Iterable[Path] = (),
) -> subprocess.CompletedProcess[bytes]:
    """Run ``command`` and return its output; past ``timeout``, stop it with its children and raise TimeoutExpired.

    ``subprocess.run`` can't be used for this: when ``command`` is a wrapper script, it stops only the wrapper
    and then waits, without limit, for the program that still holds the output pipes. The output goes to files.

    ``writes`` names temporary files the program uses: after stopping it, they are waited for until they can be deleted.
    An OSError means that the program could not be started, or is a ``TemporaryOutputError``.
    """
    with contextlib.ExitStack() as files:
        try:
            out, err = (files.enter_context(tempfile.TemporaryFile()) for _ in range(2))
        except OSError as error:
            folder = tempfile.tempdir or "the temporary folder"
            raise TemporaryOutputError(describe_temporary_error(error, folder, "a program's output")) from error
        # In this process's own group on POSIX, so that Ctrl+C and a closed terminal reach the program too.
        process = subprocess.Popen(
            command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err, creationflags=NO_WINDOW
        )
        try:
            _wait(process, timeout)
        except BaseException:
            _kill_tree(process)
            _await_release(writes)
            raise
        out.seek(0)
        err.seek(0)
        return subprocess.CompletedProcess(command, process.returncode, out.read(), err.read())


def _wait(process: subprocess.Popen[bytes], timeout: float) -> None:
    """``process.wait(timeout)``, but open to Ctrl+C on Windows and without its polling delay (up to 50 ms) on Linux."""
    deadline = time.monotonic() + timeout
    if sys.platform == "win32":
        while (left := deadline - time.monotonic()) > WAIT_SLICE:
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(WAIT_SLICE)
                return
        process.wait(max(left, 0))
        return
    if hasattr(os, "pidfd_open"):
        with contextlib.suppress(OSError):  # an old kernel, or a sandbox that refuses it
            descriptor = os.pidfd_open(process.pid)
            try:
                poller = select.poll()
                poller.register(descriptor, select.POLLIN)
                poller.poll(timeout * 1000)
            finally:
                os.close(descriptor)
    process.wait(max(deadline - time.monotonic(), 0))


def _kill_tree(process: subprocess.Popen[bytes]) -> None:
    """Kill a running ``process`` started by ``run_program`` and its children."""
    try:
        if sys.platform == "win32":
            taskkill = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "taskkill.exe")
            subprocess.run(
                [taskkill, "/T", "/F", "/PID", str(process.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=KILL_TIMEOUT,
                creationflags=NO_WINDOW,
            )
        elif process.poll() is None:  # else its id may already be another process's
            _kill_posix_tree(process.pid)
    except (OSError, subprocess.SubprocessError):
        pass
    finally:  # also when Ctrl+C interrupts the above
        with contextlib.suppress(OSError):
            process.kill()  # nothing to do when it has ended
    try:
        process.wait(KILL_TIMEOUT)
    except subprocess.TimeoutExpired:
        pass


def _kill_posix_tree(pid: int) -> None:
    """Suspend ``pid`` and its descendants, until no new ones are found, then kill them all."""
    tree: list[int] = []
    new = [pid]
    try:
        while new:
            tree += new
            for member in new:
                with contextlib.suppress(OSError):  # it has ended, or belongs to another user
                    os.kill(member, signal.SIGSTOP)
            new = [child for child in _descendants(pid, _parents()) if child not in tree]
    finally:
        for member in tree:
            with contextlib.suppress(OSError):
                os.kill(member, signal.SIGKILL)


def _parents(proc: Path = Path("/proc")) -> dict[int, int]:
    """Each running process's parent, by process id: from ``/proc`` on Linux, else from ``ps``."""
    if (proc / "self" / "stat").exists():
        parents = {}
        for entry in proc.iterdir():
            if entry.name.isdigit():
                with contextlib.suppress(OSError):  # it has ended
                    # "<pid> (<name>) <state> <parent> ...", where the name can hold spaces and parentheses
                    parents[int(entry.name)] = int((entry / "stat").read_bytes().rpartition(b")")[2].split()[1])
        return parents
    listing = subprocess.run(
        ["ps", "-A", "-o", "pid=", "-o", "ppid="], stdin=subprocess.DEVNULL, capture_output=True, timeout=KILL_TIMEOUT
    )
    rows = (line.split() for line in listing.stdout.splitlines())
    return {int(row[0]): int(row[1]) for row in rows if len(row) == 2 and row[0].isdigit() and row[1].isdigit()}


def _descendants(pid: int, parents: Mapping[int, int]) -> list[int]:
    """The children of ``pid``, and theirs, parents first."""
    found = [pid]
    for current in found:
        found += [child for child, parent in parents.items() if parent == current]
    return found[1:]


def _await_release(paths: Iterable[Path]) -> None:
    """Wait, up to ``KILL_TIMEOUT``, until no stopped program holds ``paths`` open (Windows can't delete them before)."""
    deadline = time.monotonic() + KILL_TIMEOUT
    for path in paths:
        while True:
            try:
                os.rename(path, path)
            except PermissionError:
                if time.monotonic() < deadline:
                    time.sleep(0.05)
                    continue
            except OSError:
                pass  # not written
            break
