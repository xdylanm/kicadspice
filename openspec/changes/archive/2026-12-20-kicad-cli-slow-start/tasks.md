## 1. Version check

- [x] 1.1 In `src/kicadspice/kicad.py`, raise `VERSION_TIMEOUT` to 20 s, give `kicad_cli_info` a `timeout` argument (default read from `VERSION_TIMEOUT` at call time), and report a timeout as `{"available": False, "checking": True, "reason": ...}`; verify with tests in `tests/test_kicad.py` using a fake kicad-cli whose `version` sleeps past a short timeout, plus the existing available / missing / non-zero-exit tests.

## 2. Background monitor

- [x] 2.1 Add `src/kicadspice/web/cli_status.py` with `KicadCliMonitor(check, ttl, grace, clock)`: `start()`, `status()`, `record_available()`, `record_unavailable(reason)`, one check thread at a time, stale-while-revalidate for definitive answers, a grace wait only while no answer is known, and timeouts never cached as unavailable (an earlier available answer survives a timeout); verify with unit tests in `tests/test_kicad_cli_status.py` driving injected check functions and events (no real sleeps beyond fractions of a second): single check under concurrent calls, checking state then answer, timeout re-checks on next request, unavailable cached for the TTL, stale answer returned while re-checking, record_available keeps the version.
- [x] 2.2 In `src/kicadspice/web/server.py`, replace `cli_cache`/`kicad_cli()` with a monitor built from `KICAD_CLI_TTL`, `VERSION_TIMEOUT` and a 1 s grace, start it in `lifespan`, and in the export endpoint export first, then `record_available()` on success or `record_unavailable()` on `projects.Unavailable`, returning the status with the recorded answer; verify with `tests/test_web.py`: a fake kicad-cli whose `version` sleeps gives `checking` then `available` on later polls, export succeeds while checking and returns `available`, and the existing missing-kicad-cli and export tests still pass.

## 3. Web page

- [x] 3.1 In `src/kicadspice/web/static/app.js`, add `cliChecking`, enable Export while checking (`cliAvailable` = available or checking), show "Checking kicad-cli…" in the banner instead of the unavailable text, and give the checking and empty-version tooltips; verify with a static test in `tests/test_web.py` on the served `app.js` (the template text and the computed) and a manual curl run against a real server with a fake slow kicad-cli.

## 4. MCP

- [x] 4.1 Confirm `netlist_info` and `export_netlist` don't read `kicad_cli` and need no change; verify with a `tests/test_mcp.py` test in which `export_netlist` succeeds while the fake kicad-cli's `version` is still sleeping.

## 5. Docs

- [x] 5.1 Add an AppImage note to the kicad-cli section of `docs/usage.md` (slow first start; point `KICAD_CLI` at a wrapper, or at `squashfs-root/usr/bin/kicad-cli` after `--appimage-extract`), describe the checking state in the UI section, and update the `kicad_cli` shape and re-check wording in `docs/api.md`; verify by reading the rendered sections.

## 6. Verification

- [x] 6.1 Run the full suite with ngspice 47 and confirm every test passes with none skipped.
