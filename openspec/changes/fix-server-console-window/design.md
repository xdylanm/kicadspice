## Context

`launcher._spawn` starts `[sys.executable, "-m", "kicadspice.cli", "serve", ...]` with `DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW` and its stdout/stderr redirected to a log file. In a virtual environment `sys.executable` is `<venv>\Scripts\python.exe`, a small redirector that starts the base interpreter as a child and waits for it. The creation flags only apply to the redirector. `DETACHED_PROCESS` gives the redirector no console at all (and Windows ignores `CREATE_NO_WINDOW` when it is combined with `DETACHED_PROCESS`), so when it starts the real `python.exe`, a console program, Windows creates a new console for it and shows it (a Windows Terminal window titled with the venv `python.exe` path).

A probe on Windows 11 (venv over CPython 3.13, Windows Terminal as the default terminal), each variant printing to stdout, stderr and `logging` with output redirected to a file:

| Interpreter | Flags | Visible console window | Output in file |
|---|---|---|---|
| venv `python.exe` | DETACHED \| NEW_GROUP \| NO_WINDOW (today) | yes | yes |
| venv `pythonw.exe` | DETACHED \| NEW_GROUP \| NO_WINDOW | no | yes |
| venv `pythonw.exe` | NEW_GROUP \| NO_WINDOW | no | yes |
| venv `python.exe` | NEW_GROUP \| NO_WINDOW | no | yes |

Under `pythonw.exe` with redirected handles, `sys.stdout` and `sys.stderr` are real text streams on the log file (they are `None` only when the handles are not valid), so `print` and `logging` keep working.

## Goals / Non-Goals

**Goals:**
- No console window on Windows for a launcher-started server, from a venv or a base install.
- Output still reaches the log file; registry record and token shutdown unchanged.
- A test that catches a regression on Windows.

**Non-Goals:**
- How ngspice and kicad-cli are started (already `CREATE_NO_WINDOW`).
- The registry lock and the recorded pid (#120, #121).
- The log file's text encoding (the server writes with the locale encoding as it does today).

## Decisions

**Start the server with `pythonw.exe` beside `sys.executable`.** Both venv `Scripts` folders and base installs ship one; it is a GUI-subsystem program, so neither it nor (through a venv redirector) the base `pythonw.exe` it starts ever gets a console. A helper `server_interpreter()` returns `Path(sys.executable).with_name("pythonw.exe")` on Windows when that file exists, and `sys.executable` otherwise (other platforms, or an interpreter without a `pythonw.exe` such as some embedded or Store layouts). `server_command` uses it. Alternative considered: `sys._base_executable`, bypassing the redirector. Rejected: it is private, and skipping the redirector skips the venv setup the redirector performs (`__PYVENV_LAUNCHER__`), so the server might not see the venv's packages.

**Drop `DETACHED_PROCESS`; keep `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`.** With `pythonw.exe` the console flags are moot. They matter for the fallback: without `DETACHED_PROCESS`, `CREATE_NO_WINDOW` gives a console interpreter a new console with no window, which its children (the base `python.exe` behind a venv redirector, and any console tool the server runs) inherit, so they open no window either. The server still does not share the launching terminal's console, so closing that terminal or pressing Ctrl+C in it does not reach the server, and `CREATE_NEW_PROCESS_GROUP` keeps it out of the launcher's process group. So the probe's fourth row is a second line of defence behind the first decision, at no cost. Alternative: keep `DETACHED_PROCESS` (harmless with `pythonw.exe`), rejected because it is what defeats `CREATE_NO_WINDOW` in the fallback.

**Streams.** `_spawn` keeps redirecting stdin to `DEVNULL` and stdout/stderr to the log file, so `serve`'s `print` calls and uvicorn's logging work under `pythonw.exe`. No code in `serve` needs a `None` guard; the Windows test asserts the log file receives the startup line, which would fail if the streams were `None`.

**Window test.** The Windows test snapshots visible top-level windows of class `ConsoleWindowClass` or `CASCADIA_HOSTING_WINDOW_CLASS` before starting a server through `launcher.launch(..., open_browser=False)`, then polls for a short while the server runs. A window counts only when it is new and its title names the server's interpreter (the venv `python.exe`/`pythonw.exe` path or the base interpreter's), since Windows Terminal hosts the console in its own process, so filtering on the server's process id would miss the window. The title filter keeps unrelated windows opened concurrently from failing the test. The test then checks that the server registered, answers, logged its startup line, and stops via `stop_servers`.

## Risks / Trade-offs

- [The title filter could miss a console window whose title is not the interpreter path] → It is the title Windows gives a new console for a program started without one, which is what the probe saw; also accept titles containing `kicadspice` to be safe.
- [`pythonw.exe` missing in some layout] → fall back to `sys.executable`, still windowless thanks to the flag change.
- [A crash before Python sets up stdio is invisible under `pythonw.exe`] → it already went only to the log file; unchanged.

## Migration Plan

None; the change only affects how new servers are started. Running servers are unaffected.

## Open Questions

None.
