## Context

`launcher.open_in_browser(url)` calls `webbrowser.open` and returns whether it worked. Both `kicadspice ui` (`launcher.launch`) and the MCP server's `ui_action` (through the injectable `open_browser` of `build_server`) use it; the web server (`kicadspice serve`, spawned by `launcher._spawn`) never opens a browser itself.

On this Linux/GNOME machine the Claude desktop app starts `kicadspice mcp` with only `HOME`, `LOGNAME`, `PATH`, `SHELL`, `USER` and `NODE_EXTRA_CA_CERTS` (read from `/proc/<pid>/environ`). `webbrowser.register_standard_browsers` registers graphical browsers and `xdg-open` only when `DISPLAY` or `WAYLAND_DISPLAY` is set, so its try-order is empty and `open` returns false. `systemctl --user show-environment` holds `DISPLAY=:1`, `XAUTHORITY=/run/user/1000/gdm/Xauthority`, `XDG_RUNTIME_DIR`, `DBUS_SESSION_BUS_ADDRESS`, `XDG_CURRENT_DESKTOP` and `XDG_SESSION_TYPE`, but `systemctl --user` itself fails ("Failed to connect to bus: No medium found") unless `XDG_RUNTIME_DIR` or `DBUS_SESSION_BUS_ADDRESS` is set, so those must be defaulted before asking it.

## Goals / Non-Goals

**Goals:**
- Open the browser from a Linux process started without the session-display variables, for the MCP server and `kicadspice ui` alike.
- Leave terminal use, macOS, Windows and SSH sessions as they are.
- Say why when no browser opens.

**Non-Goals:**
- Other Unix systems (BSDs): no report, and `/run/user` is a Linux/systemd convention.
- Recovering variables through other means (scanning other processes' `/proc/<pid>/environ`, `loginctl` sessions): the systemd user manager is the supported source on current desktops; others can be added if a report needs them.
- Opening a browser on the remote desktop for an SSH user.

## Decisions

**Only when needed: Linux, no `DISPLAY`/`WAYLAND_DISPLAY`, no `BROWSER`, not SSH.** A process that already has a display keeps the existing `webbrowser` path unchanged, so terminal use cannot regress. SSH (`SSH_CONNECTION` or `SSH_TTY`) is excluded: someone on a remote shell would not expect a tab to open on the machine's local screen, and before this change no tab opened there either. A set `BROWSER` is the user's explicit choice of browser command, which `webbrowser` honours, so it wins and nothing is recovered. macOS (`open`) and Windows (`os.startfile`) do not depend on these variables.

**Recovery order.** First default `XDG_RUNTIME_DIR` to `/run/user/<uid>` when that folder exists and `DBUS_SESSION_BUS_ADDRESS` to `unix:path=<runtime dir>/bus` when that socket exists (values the process already has are used instead), so that `systemctl --user show-environment` can reach the user manager; then run it (2 s timeout, output captured, stdin closed) and take only the allow-listed variables: `DISPLAY`, `WAYLAND_DISPLAY`, `XAUTHORITY`, `XDG_RUNTIME_DIR`, `DBUS_SESSION_BUS_ADDRESS`, `XDG_CURRENT_DESKTOP`, `XDG_SESSION_TYPE`, `XDG_DATA_DIRS`. The defaults fill in whatever systemd did not give. Any variable the process already has is dropped from the result, so nothing is overwritten. Values systemd prints quoted (`$'…'` for special characters, or starting with `"`) are skipped rather than mis-parsed. A missing `systemctl`, a timeout or a nonzero status gives no systemd variables, not an error. `XDG_DATA_DIRS` is included because `xdg-open` finds `.desktop` handlers (Flatpak and Snap browsers) through it; `XAUTHORITY` because X11 under GDM keeps the cookie outside `$HOME`. The allow-list keeps unrelated session state (`PATH`, `SSH_AUTH_SOCK`, `LANG`, …) out of the opener.
  *Alternative:* the runtime-dir defaults alone. They give the bus but not `DISPLAY`, which is what `xdg-open`'s browser needs on X11.

**Open with `xdg-open` in a child process, with a merged environment; leave `os.environ` alone.** `webbrowser` caches its try-order on first use and reads `os.environ`, so making it work would mean mutating the whole MCP process's environment (affecting the web server it may spawn later, and every subprocess) and resetting private `webbrowser` state. Instead the child gets `{**os.environ, **recovered}`. It is started with stdin, stdout and stderr on `DEVNULL` (the MCP server speaks its protocol on stdio, so a child must not write there) and in a new session, then waited on for up to 5 s: exit status 0 is success, nonzero is a failure with the status in the reason, and still running after 5 s (an `xdg-open` that runs the browser in the foreground) counts as opened and is left running rather than killed. A still-running `xdg-open` is reaped by a daemon thread waiting on it, so it leaves no zombie or `ResourceWarning`. `xdg-open` not on the merged `PATH` is a failure "xdg-open is not installed".
  *Alternative:* `gio open` directly. GNOME-only; `xdg-open` dispatches to it on GNOME anyway and covers KDE and others.

**Fall back to `webbrowser` when recovery finds no display.** Recovery only adds a way to open the browser; where it has nothing to offer, the behaviour before this change is kept: `webbrowser.open` is tried as before, so a terminal `kicadspice ui` on a headless text console still gets whatever browser it got before. Without a display `webbrowser` registers console browsers (`www-browser`, `lynx`, `w3m`) only when `TERM` is set; the Claude desktop app passes no `TERM`, so the MCP server's stdio cannot be taken over by one. When that fallback also opens nothing (false or `webbrowser.Error`), the reason given is "no desktop session was found".

**Reasons as an exception, the boolean kept.** `open_in_browser(url) -> bool` keeps its signature (the MCP server's injectable `open_browser` and the tests' fakes return booleans). When the reason is known it raises `launcher.BrowserUnavailable(reason)` instead of returning false; `launch` prints "Could not open a browser (<reason>); open <url> yourself." and `ui_action` answers "could not open a browser (<reason>); open <url> yourself". A plain false keeps the existing messages.

**Injection for tests.** The recovery function takes the environment, the uid, the runtime base folder and a `run` callable; the opener takes the environment, the platform and a `popen` callable, and finds `xdg-open` through the module attribute `launcher.opener_lookup` (`shutil.which`), which tests replace so the xdg-open tests run on Windows too (where `which` needs `PATHEXT`), so tests drive every branch with fakes and never start `systemctl`, `xdg-open` or a browser. Their defaults are the module attributes `launcher.session_query` and `launcher.opener_popen` (`subprocess.run` / `Popen`), which `tests/conftest.py` replaces with a refusal next to its `webbrowser.open` guard, so a test that forgets a fake fails instead of opening a real browser.

## Risks / Trade-offs

- [The systemd user session has no `DISPLAY` (a desktop that does not import it, or a TTY login)] → only the runtime-dir defaults are found, no display; `webbrowser` is tried as before, and if it opens nothing the reason says no desktop session was found; the URL is still given.
- [Several graphical sessions for one user] → systemd holds the most recently imported one; the tab may open on that one. Rare and harmless.
- [`ui_action` waits longer before answering] → only on the recovery path: at most 2 s for `systemctl` plus 5 s for `xdg-open`, both bounded, and only when no page shows the project.
- [A text console (no `DISPLAY`, no SSH) on a machine with a desktop session] → the tab opens on the desktop's display, which is where a browser can show anyway.
- [A stale `SSH_CONNECTION` inherited inside tmux or screen] → recovery is skipped, so such a process behaves as before this change.
- [`xdg-open` returns 0 although no browser appeared (misconfigured default browser)] → counted as opened; `ui_action` then reports no page connected within 20 s, with the URL.
