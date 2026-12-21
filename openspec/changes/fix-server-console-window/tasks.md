## 1. Launcher

- [ ] 1.1 Add `server_interpreter()` to `launcher.py`: on Windows, the `pythonw.exe` beside `sys.executable` when it exists, else `sys.executable`; use it in `server_command`
- [ ] 1.2 In `_spawn`, drop `DETACHED_PROCESS` from the Windows creation flags, keeping `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`; update the docstrings
- [ ] 1.3 Check that `serve` writes its startup line and uvicorn output to the log under `pythonw.exe`, registers, and stops with its token (no `None` stream crash)

## 2. Tests

- [ ] 2.1 Unit test (all platforms, monkeypatched `sys.platform`/`sys.executable`): `pythonw.exe` chosen on Windows when present, `sys.executable` when absent and on other platforms; `server_command` starts with the chosen interpreter
- [ ] 2.2 Windows-only test: start a server via `launcher.launch(..., open_browser=False)`, assert no new visible console window titled with the interpreter path or `kicadspice` appears, and that the server registered, answers, logged its startup line and stops
- [ ] 2.3 Run `tests/test_launcher.py`, then the full suite, on Windows

## 3. Verification and docs

- [ ] 3.1 Manual end to end on Windows: `kicadspice ui --no-browser <test project>` from the venv opens no window, the URL answers, `kicadspice ui --stop` stops it
- [ ] 3.2 Check `docs/usage.md` for any description of how the server is started on Windows and update it if needed
