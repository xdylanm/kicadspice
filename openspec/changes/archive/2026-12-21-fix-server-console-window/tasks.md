## 1. Launcher

- [x] 1.1 Add `server_interpreter()` to `launcher.py`: on Windows, the `pythonw.exe` beside `sys.executable` when it exists, else `sys.executable`; use it in `server_command`
- [x] 1.2 In `_spawn`, drop `DETACHED_PROCESS` from the Windows creation flags, keeping `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`; update the docstrings
- [x] 1.3 Check that `serve` writes its startup line and uvicorn output to the log under `pythonw.exe`, registers, and stops with its token (no `None` stream crash)

## 2. Tests

- [x] 2.1 Unit test (all platforms, monkeypatched `sys.platform`/`sys.executable`): `pythonw.exe` chosen on Windows when present, `sys.executable` when absent and on other platforms; `server_command` starts with the chosen interpreter
- [x] 2.2 Windows-only test: start a server via `launcher.launch(..., open_browser=False)`, assert (per process, via `AttachConsole`/`GetConsoleWindow` in a helper) that neither the server nor the launched process has a visible console window, for `pythonw.exe` and the fallback, and that the server registered, answers, logged its startup line and stops
- [x] 2.3 Run `tests/test_launcher.py`, then the full suite, on Windows

## 3. Verification and docs

- [x] 3.1 Manual end to end on Windows: `kicadspice ui --no-browser <test project>` from the venv opens no window, the URL answers, `kicadspice ui --stop` stops it
- [x] 3.2 Check `docs/usage.md` for any description of how the server is started on Windows and update it if needed
