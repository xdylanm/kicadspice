## 1. Launcher

- [ ] 1.1 Add `BrowserUnavailable`, the session-variable allow-list and `session_environment(env, uid, run_base, run)` in `src/kicadspice/launcher.py`: runtime-dir and bus defaults, `systemctl --user show-environment` parsed for allow-listed variables only, present variables never returned; verify with unit tests for systemd output, the defaults fallback, a failing/missing `systemctl`, `$'…'` values and already-set variables
- [ ] 1.2 Rework `open_in_browser(url, env, platform, popen, run)`: unchanged `webbrowser` path when a display is set, not Linux, or SSH; otherwise recover, then `xdg-open` with the merged environment on DEVNULL in a new session (exit 0 / still running = opened, nonzero / missing / no display = `BrowserUnavailable` with the reason); `os.environ` untouched; verify with unit tests using fake `popen` and `run`
- [ ] 1.3 Make `launch` print the reason from `BrowserUnavailable`; verify with a test of the stderr message

## 2. MCP server

- [ ] 2.1 Catch `BrowserUnavailable` in `ui_action` and put the reason in the could-not-open summary; verify with a test in `tests/test_mcp_ui.py`, keeping the existing false-return test

## 3. Docs and checks

- [ ] 3.1 Update the "browser did not open" troubleshooting entry and the `ui_action` paragraph in `docs/usage.md`; verify by reading them
- [ ] 3.2 Manually run the recovery under `env -i PATH=$PATH HOME=$HOME` on this machine and confirm it finds `DISPLAY` (no browser launched)
- [ ] 3.3 Run the full test suite and `openspec validate --all --strict`; verify both pass
