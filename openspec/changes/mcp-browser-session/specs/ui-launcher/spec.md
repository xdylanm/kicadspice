## ADDED Requirements

### Requirement: Open the browser without the desktop session's variables
Opening the browser (by `kicadspice ui` and by the MCP server's `ui_action`) SHALL work on Linux when the process was started without the desktop session's variables, as an app launcher, a service or a scheduled job may start it.

When the process runs on Linux, has neither `DISPLAY` nor `WAYLAND_DISPLAY` set, has no `BROWSER` set (the user's own choice of browser command), and is not part of an SSH session (neither `SSH_CONNECTION` nor `SSH_TTY` is set), opening the browser SHALL:
- recover the user's desktop session variables, taking only `DISPLAY`, `WAYLAND_DISPLAY`, `XAUTHORITY`, `XDG_RUNTIME_DIR`, `DBUS_SESSION_BUS_ADDRESS`, `XDG_CURRENT_DESKTOP`, `XDG_SESSION_TYPE` and `XDG_DATA_DIRS`, from the user's systemd session environment, and, for `XDG_RUNTIME_DIR` and `DBUS_SESSION_BUS_ADDRESS` when that does not give them, from the user's standard runtime directory `/run/user/<uid>` and its `bus` socket when they exist;
- never replace a variable that the process already has;
- when the recovered variables include `DISPLAY` or `WAYLAND_DISPLAY`, open the URL with the desktop's URL opener (`xdg-open`) run with the process's environment plus the recovered variables, its standard input and output not connected to the process's own, and count the browser as opened when that opener succeeds or is still running after a few seconds;
- when they include neither, try the browser as before this requirement, and when that also opens none, the reason SHALL be that no desktop session was found;
- not change the environment of the process itself.

In every other case the browser SHALL be opened as before this requirement. When no browser can be opened, the command SHALL still print the URL and SHALL say why on standard error when the reason is known: that no desktop session was found, that the desktop's URL opener is not installed, or that it failed.

#### Scenario: Started by an app without the session variables
- **WHEN** an app with only `PATH` and `HOME` in its environment starts `kicadspice ui amp.kicad_pro` on a Linux desktop whose systemd user session holds `DISPLAY=:1`
- **THEN** the browser opens at the project's URL, through `xdg-open` with `DISPLAY=:1` added to its environment

#### Scenario: Session variables already present
- **WHEN** a user runs `kicadspice ui` from a terminal on the desktop, with `DISPLAY` set
- **THEN** the browser is opened as before and no session variables are looked up

#### Scenario: Present variables are kept
- **WHEN** the process has `XDG_RUNTIME_DIR` set but no `DISPLAY`, and the user session holds a different `XDG_RUNTIME_DIR` and `DISPLAY=:1`
- **THEN** the opener's environment keeps the process's `XDG_RUNTIME_DIR` and adds `DISPLAY=:1`

#### Scenario: BROWSER set
- **WHEN** the process has `BROWSER` set and no `DISPLAY`
- **THEN** no session variables are recovered and the browser is opened as before, through `BROWSER`

#### Scenario: Over SSH
- **WHEN** a user runs `kicadspice ui` over SSH, without `DISPLAY`
- **THEN** no session variables are recovered and no browser is opened on the remote machine's desktop

#### Scenario: No desktop session
- **WHEN** neither the user's systemd session nor the standard runtime directory gives a `DISPLAY` or `WAYLAND_DISPLAY`, and no browser can be opened as before either
- **THEN** `kicadspice ui` prints the URL, says on standard error that it could not open a browser because no desktop session was found, and exits with status 0
