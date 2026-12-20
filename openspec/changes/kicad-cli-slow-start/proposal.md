## Why

The web server decides whether kicad-cli is available by running `kicad-cli version` with a 5 s timeout, and caches the answer for 60 s. A KiCad AppImage's first launch can take longer than 5 s, so kicadspice reports kicad-cli as unavailable, disables **Export netlist** for up to a minute, and tells the user to export from KiCad by hand, although the same kicad-cli exports fine a moment later (#115).

## What Changes

- The server checks kicad-cli in the background, one check at a time, with a 20 s timeout. The first check starts when the server starts (as netlistmod's warm-up does), and later ones when the cached answer is older than a minute. A status request never starts a second check, and waits for a running check only briefly when no answer is known yet.
- The netlist status gains a third kicad-cli state, **checking**: `{"available": false, "checking": true, "reason": "kicad-cli is starting or slow to respond; checking again"}`. It is reported while the first check runs and after a check times out. A timeout is never cached as unavailable: the next status request starts a new check. A missing executable, a failed start or a non-zero exit is still cached as unavailable, as today. Old clients that read only `available` see the same `false` as before.
- An export is not held back by the checking state; it uses its own 60 s timeout. A successful export records kicad-cli as available, and an export that can't find kicad-cli records it as unavailable.
- The web page shows "Checking kicad-cli…" instead of the unavailable message while checking, keeps **Export netlist** enabled, and keeps polling the status every 5 s as it does now.
- `docs/usage.md` gets a note for AppImage installs (point `KICAD_CLI` at a wrapper script, or at `squashfs-root/usr/bin/kicad-cli` after `--appimage-extract`), and `docs/api.md` describes the checking state.

## Capabilities

### New Capabilities

### Modified Capabilities
- `web-ui`: "Netlist export and out-of-date flag" adds the kicad-cli checking state, the background check and its timeout, and lets an export go ahead unless kicad-cli is known to be missing.

## Impact

- `src/kicadspice/kicad.py`: version-check timeout raised to 20 s; a timeout is reported as checking, not unavailable.
- `src/kicadspice/web/server.py` (and a small helper module for the background check): replaces the synchronous 60 s cache.
- `src/kicadspice/web/static/app.js`: banner, button and tooltip for the checking state.
- MCP tools: no change. `netlist_info` does not report kicad-cli, and `export_netlist` goes through the export endpoint, which no longer depends on the cached answer.
- Docs: `docs/usage.md`, `docs/api.md`. Tests: `tests/test_kicad.py`, `tests/test_web.py`, `tests/test_mcp.py`, with a fake kicad-cli that sleeps.
