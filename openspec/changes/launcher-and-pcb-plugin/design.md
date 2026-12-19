## Context

`kicadspice serve` (`src/kicadspice/cli.py`) runs uvicorn in the foreground with `uvicorn.run`, serving `create_app(root)` on 127.0.0.1. Two details of the current code shape the design:
- **Scratch cleanup:** each server creates a private scratch directory and removes it on shutdown (lifespan, plus `atexit`). It only does this when the process ends normally.
- **Port-bound storage:** the page keeps workspace layouts in `localStorage`, keyed by root (`/api/info`). The browser scopes `localStorage` to the origin, which includes the port, so a server that comes back on another port loses the saved layouts.

On the KiCad side (see proposal.md and #96), KiCad 9 runs IPC API plugins from the PCB editor only:
- **Python:** each plugin gets its own venv. On Windows it is built from KiCad's bundled Python; on Linux, from the interpreter set under Preferences > Plugins (see "Path check results").
- **Environment:** the plugin process gets only `KICAD_API_SOCKET` and `KICAD_API_TOKEN`.
- **Finding the project:** the project has to come from the API via kicad-python (`KiCad().get_board().get_project()`). Nothing documents that KiCad fills in `path`.

## Goals / Non-Goals

**Goals:**
- One launcher used both by people at a terminal and by the plugin, with the same reuse and port rules.
- A server keeps the same port from one launch to the next, so layouts survive.
- A plugin thin enough that KiCad 11's schematic editor needs only a new scope.
- Clean shutdown on Linux and Windows.

**Non-Goals:**
- Stopping a server automatically when no page has been open for a while.
- Reusing a server whose root is a parent of the requested folder. Only an exact root match is reused.
- Focusing a browser tab that is already open. Each launch opens a new tab.
- macOS support or testing (#95).
- PCM packaging, installers and a native window (#74).

## Decisions

### D1. The launcher always detaches the server; `serve` stays in the foreground
- **Choice:** `kicadspice ui` always starts its server detached, whether a person ran it or the plugin did. Use `kicadspice serve` for a foreground server, which is unchanged apart from registering itself.
- **Why:**
  - It gives one rule for both callers, and the plugin needs detachment anyway.
  - `--list` and `--stop` cover finding and stopping background servers.
- **Rejected:** detaching only when stdin is not a TTY. That would make the same command behave differently depending on how it was started.

### D2. Start the child with the launcher's own interpreter
- **Choice:** the launcher runs `[sys.executable, "-m", "kicadspice.cli", "serve", "--root", R, "--port", P]`. This uses the same environment the user installed kicadspice into, with no lookup on PATH.
- **Detaching on POSIX:** `start_new_session=True`, stdin from `/dev/null`.
- **Detaching on Windows:** `creationflags = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`.
- **Output:** stdout and stderr go to `<cache>/logs/server-<hash of root>.log`, replaced on each start. A start failure names that file.

### D3. Registry: a JSON file in the user's cache directory, with no new dependency
- **Location:** `%LOCALAPPDATA%\kicadspice\servers.json` on Windows. Elsewhere, `$XDG_CACHE_HOME/kicadspice/servers.json`, falling back to `~/.cache/kicadspice/servers.json`.
  - We pick the path ourselves rather than add platformdirs for two paths.
  - The `KICADSPICE_CACHE_DIR` environment variable overrides the location, so tests and unusual setups can move it.
- **Contents:** `{"servers": {<resolved root>: {"port", "pid", "token", "started"}}, "last_ports": {<resolved root>: port}}`.
  - `last_ports` outlives the server and gives D5 its sticky port.
- **Writes:**
  - Each write happens under a lock file created with `O_CREAT|O_EXCL`. A waiter retries for 2 s, then breaks a lock older than 10 s.
  - The file is written to a temporary file and moved into place with `os.replace`.
  - On POSIX the file is created with mode 0600, because it holds stop tokens.
- **Liveness:** a record is live when `GET http://127.0.0.1:<port>/api/info` answers within 1 s with the same resolved root. Readers remove dead records. A pid check alone would be wrong, because pids and ports are reused.

### D4. The server registers itself after it binds
- **Choice:** `serve` switches from `uvicorn.run` to `uvicorn.Config` plus `uvicorn.Server`, so it can set `server.should_exit`.
  - A small thread waits for `server.started`, then writes the record with a fresh token from `secrets.token_urlsafe(32)`.
  - The record is removed in a `finally` block, with an `atexit` backstop.
- **Why register only once bound:** a record then always points at a port that is accepting connections, so the launcher waits only on the record plus `/api/info`.

### D5. Port choice in the launcher, with a retry
- **Choice:** the candidates are the root's `last_ports` entry, then 8000, then 8001 to 8099. The launcher skips any port it cannot bind on 127.0.0.1 in a quick test bind, and starts the child on the first free one.
  - If the child exits before answering, which is the bind race, the launcher tries the next candidate, up to 3 attempts. It then fails and names the log.
  - The overall wait is 30 s, which covers a cold `create_app`. netlistmod's warm-up already runs in a background thread.
- **Rejected:** port 0 with the server reporting back. It is race-free, but gives a new port every time and so loses layouts.

### D6. Shutdown endpoint guarded by a header token
- **Choice:** `POST /api/shutdown` requires the header `X-Kicadspice-Token: <token>`, compared with `hmac.compare_digest`. It sets `should_exit`, so the lifespan shutdown removes scratch and the `finally` block unregisters.
  - The token reaches `create_app` as an optional argument. `create_app(root)` with no token has no working shutdown, which keeps the tests simple.
- **Why a custom header:** another web page cannot send one to 127.0.0.1 without a CORS preflight, and the server allows none. So a hostile page cannot stop a server.
- **Rejected:** `os.kill`. On Windows that is TerminateProcess, which skips cleanup and leaves the scratch directory behind.

### D7. Deep link is handled in the page, not in the server
- **Choice:** a small exported helper, for example `deepLinkTarget(search, projects)` in a static module, returns the matching path or a "missing" result. `app.js` calls it in `onMounted` after `refreshProjects()`, then:
  - sets `selectedPath` and calls `openProject()`, which already handles the no-config case;
  - drops the parameter with `history.replaceState`.
  - The helper is tested under Node, like the other helpers.

### D8. Plugin layout and behaviour
- **Files:** `kicad_plugin/` holds:
  - `plugin.json`: identifier `io.github.xdylanm.kicadspice`, one action `open-kicadspice`, scopes `["pcb"]`, show-button, and icons `icons/kicadspice-light.png` and `icons/kicadspice-dark.png`, 24 px;
  - `plugin.py`;
  - `requirements.txt`;
  - `README.md`, with short manual-install steps that link to `docs/usage.md`.
- **plugin.py:**
  - Its logic is plain functions that take their inputs, so tests run without KiCad or kicad-python:
    - `find_kicadspice(environ, which, home, platform)`;
    - `project_file(project)`;
    - `error_page(title, body)`;
  - `main()` wires them to kipy:
    1. Connect, get the board and its project, and build `<path>/<name>.kicad_pro`.
    2. Find the executable.
    3. Run `subprocess.run([exe, "ui", project_file], capture_output=True, timeout=60)`, adding `CREATE_NO_WINDOW` on Windows.
    4. On failure, show an error dialog:
       - **Windows:** the standard message box through `ctypes` (`MessageBoxW`), which is always available.
       - **Linux:** wxPython, which KiCad's Linux packages install (Ubuntu's `kicad` depends on `python3-wxgtk4.0`). KiCad builds the plugin venv with `--system-site-packages`, so wx imports there. If wx is missing, try `zenity`.
       - **The dialog's text:** the explanation, with long launcher output cut to its last 20 lines, then a pointer to the user guide's plugin section and the path of the log.
       - **The log:** the full message goes to `kicadspice-plugin.log` in the system temp folder, overwritten on each failure, and also to stderr.
       - **No browser page:** the plugin writes no file other than that log. An HTML page outside the plugin's control could have unexpected side effects, and a snap browser can't open one from `/tmp` anyway.
- **Usual install locations searched on Linux:** `~/.local/bin`, which covers both pipx and uv tool.
- **Usual install locations searched on Windows:**
  - `%USERPROFILE%\.local\bin`
  - `%APPDATA%\Python\Python313\Scripts`
  - `%LOCALAPPDATA%\Programs\Python\Python313\Scripts`
- **Why not import kicadspice:** see proposal.md. Running the user's executable also keeps the plugin's venv down to kicad-python.
- **Why a dialog:** an IPC plugin has no API for showing a message in KiCad 9, and KiCad 9 does not show plugin output. The first plan was a browser page, but a dialog is where people expect an error from a toolbar button.

### D9. Path check before plugin work
- **Choice:** task group 1 is a throwaway plugin, not committed, that writes to a file in the user's home folder:
  - `get_board().get_project().path`
  - `get_project().name`
  - `get_board().name`
  - the board's document specifier
  - `sys.executable` and `PATH`
- **Run by:** the user, on KiCad 9.0.9 with the API server enabled.
- **What it also answers:**
  - whether `requirements.txt` gets installed;
  - what happens with the API server disabled;
  - whether KiCad shows plugin stderr anywhere;
  - what PATH a desktop-launched KiCad passes on.
- **Recording:** the results go in "Path check results" below before task group 5 starts. If `path` is empty, D8 falls back to the open PCB document's project specifier, and then to an error message asking the user to use `kicadspice ui` directly.

## Risks / Trade-offs

- **A desktop-launched KiCad on Linux may have a PATH without `~/.local/bin`.** → Mitigation: D8 also searches the usual install locations, `KICADSPICE_EXE` overrides the search, and the not-found page explains both.
- **First plugin run builds a venv and downloads kicad-python,** which is slow and needs network. → Mitigation: the docs say so, and later runs are fast.
- **kicad-python and KiCad versions can drift.** → Mitigation: pin the kicad-python range that the path check confirms on 9.0.9.
- **Background servers can be forgotten.** → Mitigation: `--list` and `--stop`, mentioned in the launcher output (for example "stop with `kicadspice ui --stop`"). Automatic idle shutdown is a non-goal for now.
- **The registry file holds tokens in plain text.** → Mitigation: it is user-only (0600 on POSIX; the per-user profile folder on Windows). Holding a token only allows stopping a server.
- **Another program may own port 8000.** → Mitigation: the launcher moves on to 8001 and later. Layouts are kept per port, so they follow the root's sticky port.
- **A server killed hard leaves a stale record and scratch directory.** → Mitigation: the liveness check removes the record. The scratch leak is the same as today.

## Migration Plan

Nothing to migrate: `serve` keeps its options. Rollback means removing the `ui` subcommand and the plugin folder. A leftover `servers.json` does no harm.

## Path check results

Run on 18 Dec 2026, KiCad 9.0.9 (Ubuntu 24.04 package), with the throwaway plugin started from the PCB editor's toolbar on the `clk_pulse` project.

- **Project:**
  - `board.get_project()` returned `Project(name='clk_pulse', path='/home/.../tmp/clk_pulse')`.
  - The **path is the absolute project folder**, so `<path>/<name>.kicad_pro` is the project file.
  - `board.name` is the file name only (`clk_pulse.kicad_pcb`).
  - The board's document specifier carries the same project, so it gives no separate fallback.
- **Fallback:** if `path` or `name` is empty, the plugin shows its error, telling the user to run `kicadspice ui <project>` themselves. There is nothing else to try.
- **Plugin environment:**
  - **The venv:** KiCad created it with `<interpreter> -m venv --system-site-packages` in `~/.cache/kicad/9.0/python-environments/<identifier>`.
  - **requirements.txt:** installed beside `plugin.json`.
  - **kicad-python:** version 0.9.3 was installed and works with 9.0.9, so `requirements.txt` pins `kicad-python>=0.9.3`.
  - **The interpreter:** comes from the "Python interpreter" setting under Preferences > Plugins (`api.interpreter_path` in `kicad_common.json`; here `/usr/bin/python3`, Python 3.12). It is not the first `python` on PATH, and this machine has no `python` on PATH.
- **What the process gets:**
  - The working directory is the plugin folder.
  - The environment has `KICAD_API_SOCKET` and `KICAD_API_TOKEN`, plus KiCad's library variables.
  - KiCad started from the desktop passes a system PATH **without `~/.local/bin`**, so `kicadspice` was not found on PATH. The search of the usual install folders (D8) is needed, not optional.
- **The toolbar button:**
  - An action without `icons-light`/`icons-dark` is listed in Preferences > PCB Editor > Plugins, with "show button" ticked, but **no toolbar button appears**.
  - With 24 px PNG icons the button appears after a restart. The icons are therefore required, as the plugin spec already says.
- **API server:**
  - The server was off at first (`api.enable_server: false`). With it off and no icons, nothing showed, so the test doesn't separate the two causes.
  - The plugin treats a failed `ping()` as the API being unreachable and reports it.
- **Browser and console:**
  - A page opened with `webbrowser.open(file URI)` appeared in the default browser (but see the next point).
  - Snap Firefox (Ubuntu's default) has a private `/tmp` and cannot read hidden folders, so a page in the temp folder is "file not found". This is one reason the plugin reports errors in a dialog instead (D8).
  - KiCad 9 did not visibly show the plugin's stdout or stderr. KiCad's docs say that starts in 10.0.1.

