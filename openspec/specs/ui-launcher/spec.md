# ui-launcher Specification

## Purpose
Opens the spiceanalyst web UI for a KiCad project with one command. It reuses a server that is already running for that folder, or starts one in the background, and opens the browser at the project.
## Requirements
### Requirement: Launch the UI for a path
The CLI SHALL provide a `ui` subcommand taking an optional `PATH`, which defaults to the current directory.

The command SHALL resolve the server root and the project to open:
- **A `.kicad_pro` or `.kicad_sch` file:** the root SHALL be the file's folder, and the project SHALL be the `.kicad_sch` file with the same stem in that folder.
- **A folder:** the root SHALL be that folder. When it holds exactly one `.kicad_pro` that has a sibling `.kicad_sch` with the same stem, that schematic SHALL be the project. Otherwise there SHALL be no project.

The command SHALL then make sure a server is running for that root (see "Reuse a running server" and "Start a detached server"). It SHALL open the default web browser at the server's URL, adding `?project=<schematic path relative to the root>` when there is a project. It SHALL print that URL on standard output, then exit with status 0 while the server keeps running.

The command SHALL fail, with a diagnostic on standard error and a nonzero exit status, in these cases:
- `PATH` does not exist.
- `PATH` is a file other than a `.kicad_pro` or `.kicad_sch`.
- The project file's matching `.kicad_sch` does not exist.

#### Scenario: Launch for a project file
- **WHEN** a user runs `spiceanalyst ui boards/amp/amp.kicad_pro` and `boards/amp/amp.kicad_sch` exists
- **THEN** a server serves `boards/amp`, the browser opens at its URL with `?project=amp.kicad_sch`, and the command exits with status 0

#### Scenario: Launch for a folder with one project
- **WHEN** a user runs `spiceanalyst ui` in a folder holding `amp.kicad_pro` and `amp.kicad_sch`
- **THEN** the browser opens with `?project=amp.kicad_sch`

#### Scenario: Launch for a folder with several projects
- **WHEN** a user runs `spiceanalyst ui` in a folder holding two `.kicad_pro` files
- **THEN** the browser opens at the server's URL without a `project` parameter

#### Scenario: Path does not exist
- **WHEN** a user runs `spiceanalyst ui missing/`
- **THEN** the command exits with a nonzero status, names the path on standard error, and starts no server

#### Scenario: Unsupported file
- **WHEN** a user runs `spiceanalyst ui notes.txt`
- **THEN** the command exits with a nonzero status and says it expects a KiCad project file or a folder

### Requirement: Launch without a browser
With `--no-browser`, the `ui` subcommand SHALL do everything `spiceanalyst ui` does except open the browser, still printing the URL.

#### Scenario: URL only
- **WHEN** a user runs `spiceanalyst ui --no-browser amp.kicad_pro`
- **THEN** the command prints the URL with `?project=amp.kicad_sch`, a server for that folder is running, and no browser is opened

### Requirement: Server registry
Every running spiceanalyst web server SHALL be recorded in a registry file in the user's cache directory. This includes servers started by `spiceanalyst serve` as well as by `spiceanalyst ui`. Each record SHALL hold:
- the server's resolved root;
- its port;
- its process id;
- a random stop token.

A server SHALL add its record once it is accepting connections, and SHALL remove it when it exits normally. Being stopped by SIGTERM, or on Windows by Ctrl+Break (SIGBREAK), counts as a normal exit. The registry file SHALL be readable and writable only by the user, where the operating system supports that. Concurrent updates SHALL NOT lose another server's record. A record whose server does not answer, or whose server reports a different root, SHALL be treated as stale and removed when it is next read.

Concurrent updates SHALL be safe on Windows as well as POSIX. An update SHALL wait for the registry lock rather than fail when the lock file is being released by another process, and SHALL retry briefly when the registry file is transiently in use by another process. An update SHALL fail, without writing, when it cannot read an existing registry file; it SHALL NOT treat an unreadable file as empty and overwrite the records in it. A missing registry file SHALL be treated as empty. A registry file that does not hold valid registry JSON SHALL be treated as empty and replaced by the next update. When the lock cannot be taken in time, the error SHALL name the lock file and, where there was one, the underlying operating system error.

#### Scenario: Serve registers itself
- **WHEN** a user starts `spiceanalyst serve --root <dir> --port 8123`
- **THEN** the registry holds a record for `<dir>` on port 8123 until that server exits

#### Scenario: Stopped with SIGTERM
- **WHEN** a running `spiceanalyst serve` receives SIGTERM
- **THEN** the server shuts down and its record is removed from the registry

#### Scenario: Stopped with Ctrl+Break on Windows
- **WHEN** a running `spiceanalyst serve` on Windows receives Ctrl+Break (SIGBREAK)
- **THEN** the server shuts down and its record is removed from the registry

#### Scenario: Stale record
- **WHEN** the registry holds a record for a root whose server was killed
- **THEN** the next `spiceanalyst ui` for that root removes the record and starts a new server

#### Scenario: Simultaneous registrations on Windows
- **WHEN** twelve servers register at the same moment on Windows
- **THEN** the registry holds all twelve records and no registration raises an error

#### Scenario: Lock released while another update waits
- **WHEN** creating the lock file fails on Windows with a permission error because another holder is deleting it
- **THEN** the update waits and retries, and completes once the lock is free

#### Scenario: Registry briefly in use
- **WHEN** replacing or reading the registry file fails on Windows with a permission error that clears within a moment
- **THEN** the update retries and completes, and no temporary file is left behind

#### Scenario: Unreadable registry is not overwritten
- **WHEN** an update cannot read the existing registry file
- **THEN** the update fails and the file still holds every record it held before

#### Scenario: Corrupt registry is replaced
- **WHEN** the registry file holds invalid JSON and a server registers
- **THEN** the registry is rewritten holding that server's record

### Requirement: Reuse a running server
When the registry holds a live record whose root equals the resolved root, `spiceanalyst ui` SHALL use that server and SHALL NOT start another. A record is live when the server at its port answers and reports the same root.

#### Scenario: Second launch reuses the server
- **WHEN** a user runs `spiceanalyst ui amp.kicad_pro` twice in the same folder
- **THEN** both runs print a URL on the same port, and only one server is running for that folder

#### Scenario: Different root gets its own server
- **WHEN** a server is running for `boards/amp` and the user runs `spiceanalyst ui boards/filter`
- **THEN** a second server starts for `boards/filter` on a different port, and the first keeps running

### Requirement: Start a detached server
When no live server serves the resolved root, `spiceanalyst ui` SHALL start one listening on the loopback interface only.

It SHALL detach the server from the launching process. The server SHALL keep running after the command exits or its terminal closes, and SHALL open no console window on Windows, including when spiceanalyst runs from a virtual environment (such as a venv, pipx or uv tool install). The server's output SHALL still go to its log file.

It SHALL choose the port in this order, using the first that is free:
1. the port last recorded for that root;
2. 8000;
3. the next free port above 8000.

It SHALL wait until the server answers before opening the browser. When the server does not answer within 30 seconds, or exits first, the command SHALL fail with a nonzero status and name a log file holding the server's output.

#### Scenario: Server outlives the command
- **WHEN** `spiceanalyst ui` starts a server and exits
- **THEN** the UI stays reachable at the printed URL

#### Scenario: No console window on Windows
- **WHEN** a user on Windows, with spiceanalyst installed in a virtual environment, runs `spiceanalyst ui` and it starts a server
- **THEN** no console window appears while the server runs, the server answers at the printed URL, its output goes to its log file, and `spiceanalyst ui --stop` stops it

#### Scenario: Port stays the same for a root
- **WHEN** a server for `boards/amp` ran on port 8001, was stopped, and the user runs `spiceanalyst ui boards/amp` while 8001 is free
- **THEN** the new server listens on port 8001

#### Scenario: Server fails to start
- **WHEN** the server started by `spiceanalyst ui` exits before answering
- **THEN** the command exits with a nonzero status and names the log file with the server's output

### Requirement: List and stop servers
`spiceanalyst ui --list` SHALL print each live server's root and URL, one per line, and SHALL print nothing when none are running.

`spiceanalyst ui --stop [PATH]` SHALL stop the live server whose root is the one resolved from `PATH` (the current directory by default). `spiceanalyst ui --stop --all` SHALL stop every live server.

Stopping SHALL ask the server to shut down using its stop token, so the server ends normally and removes its scratch directory and its registry record.

A server SHALL be reported as stopped only once it no longer listens on its port, so that a new request to the port is refused, or once something other than a server for the same root answers there. A request that is reset, dropped or times out SHALL NOT count as proof that the server stopped. When the server has not stopped within 15 seconds, the command SHALL say so on standard error and exit with a nonzero status.

Stopping a root with no live server SHALL report that nothing was running and exit with status 0.

#### Scenario: List running servers
- **WHEN** servers are running for `boards/amp` and `boards/filter` and a user runs `spiceanalyst ui --list`
- **THEN** the output has one line for each, giving its root and URL

#### Scenario: Stop a server
- **WHEN** a user runs `spiceanalyst ui --stop boards/amp` while a server serves `boards/amp`
- **THEN** that server exits, its URL stops answering, and it no longer appears in `spiceanalyst ui --list`

#### Scenario: Nothing to stop
- **WHEN** a user runs `spiceanalyst ui --stop` in a folder with no running server
- **THEN** the command says no server is running for that folder and exits with status 0

#### Scenario: Port still resetting connections
- **WHEN** a user runs `spiceanalyst ui --stop` and the server's port, while closing, accepts connections and resets them
- **THEN** the command keeps waiting, and reports the server as stopped only once the port is closed

#### Scenario: Another server took the port
- **WHEN** a server that is being stopped closes its port and a server for another root starts on that port
- **THEN** the command reports the first server as stopped and leaves the other running

### Requirement: Open the browser without the desktop session's variables
Opening the browser (by `spiceanalyst ui` and by the MCP server's `ui_action`) SHALL work on Linux when the process was started without the desktop session's variables, as an app launcher, a service or a scheduled job may start it.

When the process runs on Linux, has neither `DISPLAY` nor `WAYLAND_DISPLAY` set, has no `BROWSER` set (the user's own choice of browser command), and is not part of an SSH session (neither `SSH_CONNECTION` nor `SSH_TTY` is set), opening the browser SHALL:
- recover the user's desktop session variables, taking only `DISPLAY`, `WAYLAND_DISPLAY`, `XAUTHORITY`, `XDG_RUNTIME_DIR`, `DBUS_SESSION_BUS_ADDRESS`, `XDG_CURRENT_DESKTOP`, `XDG_SESSION_TYPE` and `XDG_DATA_DIRS`, from the user's systemd session environment, and, for `XDG_RUNTIME_DIR` and `DBUS_SESSION_BUS_ADDRESS` when that does not give them, from the user's standard runtime directory `/run/user/<uid>` and its `bus` socket when they exist;
- never replace a variable that the process already has;
- when the recovered variables include `DISPLAY` or `WAYLAND_DISPLAY`, open the URL with the desktop's URL opener (`xdg-open`) run with the process's environment plus the recovered variables, its standard input and output not connected to the process's own, and count the browser as opened when that opener succeeds or is still running after a few seconds;
- when they include neither, try the browser as before this requirement, and when that also opens none, the reason SHALL be that no desktop session was found;
- not change the environment of the process itself.

In every other case the browser SHALL be opened as before this requirement. When no browser can be opened, the command SHALL still print the URL and SHALL say why on standard error when the reason is known: that no desktop session was found, that the desktop's URL opener is not installed, or that it failed.

#### Scenario: Started by an app without the session variables
- **WHEN** an app with only `PATH` and `HOME` in its environment starts `spiceanalyst ui amp.kicad_pro` on a Linux desktop whose systemd user session holds `DISPLAY=:1`
- **THEN** the browser opens at the project's URL, through `xdg-open` with `DISPLAY=:1` added to its environment

#### Scenario: Session variables already present
- **WHEN** a user runs `spiceanalyst ui` from a terminal on the desktop, with `DISPLAY` set
- **THEN** the browser is opened as before and no session variables are looked up

#### Scenario: Present variables are kept
- **WHEN** the process has `XDG_RUNTIME_DIR` set but no `DISPLAY`, and the user session holds a different `XDG_RUNTIME_DIR` and `DISPLAY=:1`
- **THEN** the opener's environment keeps the process's `XDG_RUNTIME_DIR` and adds `DISPLAY=:1`

#### Scenario: BROWSER set
- **WHEN** the process has `BROWSER` set and no `DISPLAY`
- **THEN** no session variables are recovered and the browser is opened as before, through `BROWSER`

#### Scenario: Over SSH
- **WHEN** a user runs `spiceanalyst ui` over SSH, without `DISPLAY`
- **THEN** no session variables are recovered and no browser is opened on the remote machine's desktop

#### Scenario: No desktop session
- **WHEN** neither the user's systemd session nor the standard runtime directory gives a `DISPLAY` or `WAYLAND_DISPLAY`, and no browser can be opened as before either
- **THEN** `spiceanalyst ui` prints the URL, says on standard error that it could not open a browser because no desktop session was found, and exits with status 0

### Requirement: Browser output stays out of the terminal
On Linux, when `spiceanalyst ui` (or the MCP server's `ui_action`) opens the browser with a display available and no `BROWSER` set, it SHALL open the URL with the desktop's URL opener (`xdg-open`), with its standard input, output and error not connected to the process's own, so that the browser's messages (such as GTK warnings) do not appear in the user's terminal or on the MCP server's streams. It SHALL count the browser as opened as in "Open the browser without the desktop session's variables". When `xdg-open` is not installed, the browser SHALL be opened as before this requirement. When `BROWSER` is set, and on other platforms, the browser SHALL be opened as before.

#### Scenario: No browser messages in the terminal
- **WHEN** a user runs `spiceanalyst ui amp.kicad_pro` from a terminal on a Linux desktop with `DISPLAY` set and no `BROWSER`
- **THEN** the browser opens at the project's URL through `xdg-open`, and nothing the browser prints appears in the terminal

#### Scenario: BROWSER set
- **WHEN** `BROWSER` is set and the user runs `spiceanalyst ui amp.kicad_pro`
- **THEN** the browser command from `BROWSER` is used, as before

