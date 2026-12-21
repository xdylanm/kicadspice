## Why

On Windows, every background web server started through the launcher opens an empty console window that stays open as long as the server runs ([#122](https://github.com/xdylanm/kicadspice/issues/122)). This hits `kicadspice ui`, the MCP server and the KiCad plugin button, and it pops up windows during the test suite. The `ui-launcher` spec already says a detached server opens no console window on Windows; the implementation breaks that whenever kicadspice runs from a virtual environment (including pipx and uv tool installs), which is the normal way to install it. It is the "No console windows" item of the 0.1.0 release plan (#95).

Source: https://github.com/xdylanm/kicadspice/issues/122

## What Changes

- On Windows, the launcher starts the detached server with the `pythonw.exe` that sits beside the running interpreter, falling back to the running interpreter when there is none.
- The Windows creation flags drop `DETACHED_PROCESS`, keeping `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`, so that even a console interpreter (the fallback, or a venv redirector's child) runs in a hidden console instead of opening a visible one.
- The server's output keeps going to its log file; its registry record and token shutdown are unchanged.
- A Windows-only test starts a server through the launcher and checks that no console window appears; a cross-platform unit test covers the interpreter choice.
- No change to how ngspice or kicad-cli are run.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `ui-launcher`: "Start a detached server" states that no console window opens on Windows also when kicadspice runs from a virtual environment, with a scenario for it.

## Impact

- `src/kicadspice/launcher.py`: `server_command` (interpreter choice) and `_spawn` (Windows creation flags).
- `tests/test_launcher.py`: new tests.
- No new dependencies; Linux and macOS behaviour is unchanged.
