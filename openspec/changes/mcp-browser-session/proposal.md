## Why

`ui_action` could not open a browser when the MCP server was started by the Claude desktop app (#112). On Linux the app starts `kicadspice mcp` with `PATH`, `HOME` and a few login variables, but without the desktop session's `DISPLAY`, `WAYLAND_DISPLAY`, `XDG_RUNTIME_DIR` or `DBUS_SESSION_BUS_ADDRESS`. Python's `webbrowser` only offers graphical browsers when `DISPLAY` or `WAYLAND_DISPLAY` is set, so no browser opened, although the user is sitting at a desktop session. The URL was returned, so the user could recover, but the action's main promise (the page opens by itself) failed.

## What Changes

- On Linux, when the process has neither `DISPLAY` nor `WAYLAND_DISPLAY`, has no `BROWSER` set and is not in an SSH session, opening a browser recovers the user's desktop session variables (from the user's systemd session environment, falling back to the standard per-user runtime directory and session bus socket) and opens the URL with the desktop's opener using them. Only session-display variables are taken, a variable that is already set is never replaced, and the process's own environment is not changed.
- Processes that already have a display or a `BROWSER` setting, macOS, Windows and SSH sessions open the browser as before, and so does a process for which recovery finds no display.
- When no browser can be opened, the message (the `ui_action` summary and the `kicadspice ui` diagnostic) says why, for example that no desktop session was found, and still gives the URL.
- `kicadspice ui` uses the same opener, so it also opens the browser when started from an environment without the session variables (a cron job, a service, another app's launcher).

## Capabilities

### New Capabilities

### Modified Capabilities
- `ui-launcher`: new requirement for opening the browser from a process started without the desktop session's variables, and for the failure diagnostic giving the reason.
- `mcp-server`: "Open a browser for a UI action" — the could-not-open summary gives the reason as well as the URL.

## Impact

- `src/kicadspice/launcher.py`: the browser opener and the session-variable recovery.
- `src/kicadspice/mcp_server.py`: the `ui_action` could-not-open summary.
- Tests in `tests/test_launcher.py` and `tests/test_mcp_ui.py`; `docs/usage.md` troubleshooting note.
- No new dependencies. Uses `systemctl --user show-environment` and `xdg-open` when present; neither is required.
