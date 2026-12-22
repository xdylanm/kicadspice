"""Running a program briefly, for its version."""

import os
import signal
import subprocess
import sys
import tempfile

# On Windows, don't let a console child open a console window of its own when the server has none.
NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
KILL_TIMEOUT = 5.0


def run_briefly(command: list[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
    """Run ``command`` and return its output; past ``timeout``, stop it with its children and raise TimeoutExpired.

    ``subprocess.run`` can't be used for this: when ``command`` is a wrapper script, it stops only the wrapper
    and then waits, without limit, for the program that still holds the output pipes. The output goes to files.
    """
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            creationflags=NO_WINDOW,
            start_new_session=sys.platform != "win32",
        )
        try:
            process.wait(timeout)
        except BaseException:
            _kill_tree(process)
            raise
        out.seek(0)
        err.seek(0)
        return subprocess.CompletedProcess(command, process.returncode, out.read(), err.read())


def _kill_tree(process: subprocess.Popen[bytes]) -> None:
    """Kill a running ``process`` started by ``run_briefly`` and its children."""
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
        else:
            os.killpg(process.pid, signal.SIGKILL)  # its own session, so its process group
    except (OSError, subprocess.SubprocessError):
        pass
    process.kill()  # nothing to do when it has ended
    try:
        process.wait(KILL_TIMEOUT)
    except subprocess.TimeoutExpired:
        pass
