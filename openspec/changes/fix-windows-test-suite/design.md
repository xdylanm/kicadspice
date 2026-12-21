## Context

On Windows 11 (Python 3.14, ngspice 47, Node 24) the suite has four groups of test-only failures (#120):

1. Node runners call `subprocess.run(["node", ...], capture_output=True, text=True)`. `text=True` decodes with the locale's code page (cp1252), while Node writes UTF-8.
2. `test_mcp_sim.py` checks `data_file.path` with `.endswith("rc_lowpass/_spice/data/...")` and `.rsplit("/", 1)`; the MCP returns native paths with backslashes.
3. `test_launcher.py`'s `root_server` fixture starts `[sys.executable, "-m", "kicadspice.cli", "serve", ...]`. In a Windows venv, `sys.executable` is a launcher that starts the base interpreter as a child, so `Popen.pid` is the launcher's pid while the registry records the server's `os.getpid()`.
4. In `test_wait_for_a_page_and_close_releases_the_waiter`, `rig.open(P1)` attaches the page, reports its project (which wakes the waiting `send_action` thread) and then drains the page's queue, discarding whatever arrived. If the woken thread delivers its `action` frame before that drain, the test finds no frame (`IndexError`). The `time.sleep(0.2)` only tries to make sure the thread is waiting first. In `test_waiting_for_a_new_page` (in `test_web_ui_actions.py`), the thread that opens the late page still makes its second `_report` call on `live.http` after the action has been answered, so the test can end and close the client under it (`httpx.ReadError: [WinError 10038]`).

## Goals / Non-Goals

**Goals:**
- The suite passes on Windows with `-W error::pytest.PytestUnhandledThreadExceptionWarning`, apart from #121.
- No test is weakened on Linux.

**Non-Goals:**
- Product code changes (the MCP's native paths are correct; the registry lock is #121).
- CI configuration changes.

## Decisions

- **One `run_node(*args)` helper in `tests/support.py`** that runs `node` with `capture_output=True, encoding="utf-8", check=True` and returns the completed process. Every Node caller uses it, so a new caller gets UTF-8 by default. Other `text=True` subprocess calls in the tests (ngspice version banner, `kicadspice.cli mcp` stderr, a Python one-liner) read ASCII-only output, so they stay as they are.
- **Paths compared with `pathlib`**: `Path(p).parts[-4:] == ("rc_lowpass", "_spice", "data", "<file>")` and `Path(p).name`.
- **Start the server with the base interpreter when running from a Windows venv.** In the `root_server` fixture, when `sys.platform == "win32"` and `sys.prefix != sys.base_prefix`, run `sys._base_executable` with `__PYVENV_LAUNCHER__` set to `sys.executable`. This is what the venv launcher itself does, and what the standard library's `multiprocessing` does on Windows for the same reason (it needs the real process handle). The base interpreter then reports the venv's `sys.prefix` and site-packages, so the server runs the same environment, and `Popen.pid` is the server's pid. The pid assertion stays exact on every platform, and the fixture's `kill()` and the `CTRL_BREAK_EVENT` reach the server rather than the launcher. On Linux and outside a venv the command is unchanged.
  - *Alternative: accept the record's pid if it is a child of `Popen.pid`* — needs the parent pid of another process; `psutil` is not a dependency, so this means ctypes Toolhelp code or shelling out to PowerShell, and it leaves `kill()` aimed at the launcher.
  - *Alternative: skip the pid check on Windows* — weakens the test.
- **Wait on a condition, not a sleep, in `test_wait_for_a_page_and_close_releases_the_waiter`.** A small helper wraps the rig hub's `_wait_for_page` on the instance to set a `threading.Event` when a request starts waiting; the test waits for that event before opening the page and before `hub.close()`. `Rig.open` gets a `drain=True` parameter; the test opens the page with `drain=False` so the `action` frame stays in the queue for `_frames`. `_wait_for_page` checks for an open page under the hub's lock before each wait, so opening the page between the event and the wait is still handled.
- **Join the opener thread in `test_waiting_for_a_new_page`** (with a timeout, asserting it finished) before the test returns. The 1 s delay inside the opener is the point of the test (the page appears after the request starts waiting) and the outcome does not depend on it, so it stays.

## Risks / Trade-offs

- [`__PYVENV_LAUNCHER__` and `sys._base_executable` are CPython internals] → they are what `multiprocessing` relies on; the branch only applies on Windows inside a venv.
- [Wrapping the private `_wait_for_page` couples the test to the hub's internals] → the test already exercises that waiting path specifically; a rename fails loudly as an `AttributeError`.
