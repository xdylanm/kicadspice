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

**Window test: per process, not a before/after window list.** The Windows test starts a server through `launcher.launch(..., open_browser=False)` (both with `pythonw.exe` and with the fallback interpreter) and, for the server's pid from its registry record and the pid of the process the launcher started, asks a helper process to `AttachConsole` to it and check whether `GetConsoleWindow()` or its root owner (Windows Terminal owns the console's pseudo window) is visible. The probe on this machine distinguished all three cases: the old flags give a visible console, `pythonw.exe` gives no console, and the fallback gives a console with no window. A first version compared visible `ConsoleWindowClass`/`CASCADIA_HOSTING_WINDOW_CLASS` windows before and after, filtered by a title naming the interpreter, but Windows Terminal hosts the window in its own process and titles it with the venv's `python.exe` path, so another test run using the same venv at the same time (on this machine, other worktrees) made it fail spuriously. The test then checks the server registered, answers, wrote its startup line to the log (which would fail with `None` streams), and stops via `stop_servers`. It fails against the old code, but only when the suite runs from a venv (a base install's `python.exe` is no redirector, so the old flags showed no window there).

## Risks / Trade-offs

- [The test checks the server's own console, not every window on the desktop] → a console is the only way these processes get a window, and the server starts no console tool without `CREATE_NO_WINDOW`.
- [The fallback interpreter no longer has `DETACHED_PROCESS`, so it owns a (hidden) console] → it is a new console, not the launcher's terminal, so closing that terminal or Ctrl+C there does not reach the server; `CREATE_NEW_PROCESS_GROUP` is kept.
- [`pythonw.exe` missing in some layout] → fall back to `sys.executable`, still windowless thanks to the flag change.
- [A crash before Python sets up stdio is invisible under `pythonw.exe`] → it already went only to the log file; unchanged.

## Migration Plan

None; the change only affects how new servers are started. Running servers are unaffected.

## Open Questions

None.
