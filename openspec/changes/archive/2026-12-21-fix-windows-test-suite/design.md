## Context

On Windows 11 (Python 3.14, ngspice 47, Node 24) the suite has four groups of test-only failures (#120), and fixing the third exposes a product bug (item 5):

1. Node runners call `subprocess.run(["node", ...], capture_output=True, text=True)`. `text=True` decodes with the locale's code page (cp1252), while Node writes UTF-8.
2. `test_mcp_sim.py` checks `data_file.path` with `.endswith("rc_lowpass/_spice/data/...")` and `.rsplit("/", 1)`; the MCP returns native paths with backslashes.
3. `test_launcher.py`'s `root_server` fixture starts `[sys.executable, "-m", "kicadspice.cli", "serve", ...]`. In a Windows venv, `sys.executable` is a launcher that starts the base interpreter as a child, so `Popen.pid` is the launcher's pid while the registry records the server's `os.getpid()`.
4. In `test_wait_for_a_page_and_close_releases_the_waiter`, `rig.open(P1)` attaches the page, reports its project (which wakes the waiting `send_action` thread) and then drains the page's queue, discarding whatever arrived. If the woken thread delivers its `action` frame before that drain, the test finds no frame (`IndexError`). The `time.sleep(0.2)` only tries to make sure the thread is waiting first. In `test_waiting_for_a_new_page` (in `test_web_ui_actions.py`), the thread that opens the late page still makes its second `_report` call on `live.http` after the action has been answered, so the test can end and close the client under it (`httpx.ReadError: [WinError 10038]`).
5. With the pid fixed, `test_serve_registers_and_unregisters` reaches its last check on Windows for the first time: after `CTRL_BREAK_EVENT` the server exits with code 3 and leaves its registry record. uvicorn 0.55 lists SIGBREAK in `HANDLED_SIGNALS` on Windows. `Server.capture_signals` installs its own handler for each, shuts down gracefully on the signal, restores the handlers it found and then calls `signal.raise_signal` with the captured signal. `serve` installs a handler only for SIGTERM (one that calls `sys.exit(143)` so its `finally` and `atexit` cleanup run); SIGBREAK still has the C runtime's default handler, which ends the process at once with code 3.

## Goals / Non-Goals

**Goals:**
- The suite passes on Windows with `-W error::pytest.PytestUnhandledThreadExceptionWarning`, apart from #121.
- No test is weakened on Linux.
- `kicadspice serve` removes its registry record when stopped with Ctrl+Break on Windows.

**Non-Goals:**
- Other product code changes (the MCP's native paths are correct; the registry lock is #121).
- CI configuration changes.

## Decisions

- **One `run_node(*args)` helper in `tests/support.py`** that runs `node` with `capture_output=True, encoding="utf-8", check=True` and returns the completed process. Every Node caller uses it, so a new caller gets UTF-8 by default. Other `text=True` subprocess calls in the tests (ngspice version banner, `kicadspice.cli mcp` stderr, a Python one-liner) read ASCII-only output, so they stay as they are.
- **Paths compared with `pathlib`**: `Path(p).parts[-4:] == ("rc_lowpass", "_spice", "data", "<file>")` and `Path(p).name`.
- **Start the server with the base interpreter when running from a Windows venv.** In the `root_server` fixture, when `sys.platform == "win32"` and `sys.prefix != sys.base_prefix`, run `sys._base_executable` with `__PYVENV_LAUNCHER__` set to `sys.executable`. This is what the venv launcher itself does, and what the standard library's `multiprocessing` does on Windows for the same reason (it needs the real process handle). The base interpreter then reports the venv's `sys.prefix` and site-packages, so the server runs the same environment, and `Popen.pid` is the server's pid. The pid assertion stays exact on every platform, and the fixture's `kill()` and the `CTRL_BREAK_EVENT` reach the server rather than the launcher. On Linux and outside a venv the command is unchanged.
  On Windows the fixture also starts the server with `CREATE_NEW_PROCESS_GROUP`, as `kicadspice ui` does. `CTRL_BREAK_EVENT` is delivered to a process group; once `Popen.pid` is the server itself (not a group leader), sending it without a group of its own reaches every process on the test's console, pytest included.
  - *Alternative: accept the record's pid if it is a child of `Popen.pid`* — needs the parent pid of another process; `psutil` is not a dependency, so this means ctypes Toolhelp code or shelling out to PowerShell, and it leaves `kill()` aimed at the launcher.
  - *Alternative: skip the pid check on Windows* — weakens the test.
- **Wait on a condition, not a sleep, in `test_wait_for_a_page_and_close_releases_the_waiter`.** A small helper wraps the rig hub's `_wait_for_page` on the instance to set a `threading.Event` when a request starts waiting; the test waits for that event before opening the page and before `hub.close()`. `Rig.open` gets a `drain=True` parameter; the test opens the page with `drain=False` so the `action` frame stays in the queue for `_frames`. `_wait_for_page` checks for an open page under the hub's lock before each wait, so opening the page between the event and the wait is still handled.
- **Join the opener thread in `test_waiting_for_a_new_page`** (with a timeout, asserting it finished) before the test returns. The 1 s delay inside the opener is the point of the test (the page appears after the request starts waiting) and the outcome does not depend on it, so it stays.
- **`serve` handles SIGBREAK the way it handles SIGTERM.** Before `server.run()`, install one handler, `sys.exit(128 + signum)`, for SIGTERM and, where `signal` has it, SIGBREAK, and restore both previous handlers in the existing `finally`. uvicorn records these as the previous handlers when it starts, so its re-raise after a graceful shutdown lands in ours; `SystemExit` then runs `serve`'s `finally` (unregister) and `atexit`. The exit code is 128 + the signal number, as before for SIGTERM (143) and 149 for SIGBREAK (21), the usual convention for a process ended by a signal. Linux has no SIGBREAK, so its behaviour is unchanged.
  - *Alternative: a separate SIGBREAK handler with exit code 0 or 3* — 0 hides that a signal stopped the server; 3 is the C runtime's abort-style code. One formula keeps the two paths alike.
- **Back-to-back saves wait for the file clock.** A config's version is its mtime in ns. On this machine two writes in quick succession got the same `st_mtime_ns` 147 times in 200 (file times advance in ~0.5 ms steps; the default Windows tick is 15.6 ms). In `test_save_event_reaches_the_other_page_only` the second save could then keep the first save's version, nothing was announced, and `s1.next()` timed out. The test now waits until `time.time_ns()` is 20 ms past the version before the second save, and asserts the versions differ so a repeat shows as a clear failure rather than a stream timeout.
- **Symlink tests skip where Windows forbids symlinks.** Two tests added to `tests/test_mcp.py` after #120 was filed (#110) call `Path.symlink_to` directly; they use the existing `symlink_or_skip` helper, like the suite's other symlink tests.

## Open Questions

- mtime-only config versions can repeat for saves (or an outside edit and a save) within one file-time step, so a page may miss a change and a conflict may go undetected. Rare for people, but real; a product decision (e.g. add size or a content hash to the version) outside this change.

## Risks / Trade-offs

- [`__PYVENV_LAUNCHER__` and `sys._base_executable` are CPython internals] → they are what `multiprocessing` relies on; the branch only applies on Windows inside a venv.
- [Wrapping the private `_wait_for_page` couples the test to the hub's internals] → the test already exercises that waiting path specifically; a rename fails loudly as an `AttributeError`.
