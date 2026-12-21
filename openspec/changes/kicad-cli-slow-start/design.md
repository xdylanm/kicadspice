## Context

`kicad.kicad_cli_info()` runs `kicad-cli version` with `VERSION_TIMEOUT = 5.0` and maps a timeout to `{"available": False, "reason": ...}`. In `web/server.py`, `create_app` keeps a `cli_cache` and `kicad_cli()` calls `kicad_cli_info()` synchronously, inside the request, whenever the cached answer is older than `KICAD_CLI_TTL = 60.0`. The status endpoint and the export endpoint both call it; the export endpoint re-checks (`fresh=True`) after an `Unavailable` error. `projects.export_project_netlist` does not itself refuse on the cached answer; the page disables the button from `kicad_cli.available`. The page polls `/api/projects/netlist/status` every 5 s while visible (`NETLIST_POLL_MS`). The MCP `netlist_info` tool reads only `status` and `netlist` from the status endpoint; `export_netlist` posts to the export endpoint.

## Goals / Non-Goals

**Goals:**
- A slow first `kicad-cli version` never shows up as "unavailable" and never disables the Export button.
- Status requests stay cheap: no request waits for a 20 s check.
- Tests exercise the timing with a fake sleeping kicad-cli and short injected timeouts.

**Non-Goals:**
- No change to the export timeout (60 s) or to how `kicadspice export-netlist` / `run --export-netlist` find kicad-cli; the CLI never calls the version check.
- No change to the MCP tools' hint texts (another branch rewords them).

## Decisions

**A `KicadCliMonitor` object owns the check.** A small class in `src/kicadspice/web/cli_status.py` holds the last answer, the time it was taken, and the running thread, behind a lock. `create_app` builds one per app with `check=kicad_cli_info` (which reads `VERSION_TIMEOUT` at call time), `ttl`, `grace` and `clock` arguments, so tests can inject a short timeout and TTL. `lifespan` calls `monitor.start()` next to the netlistmod warm-up. Alternative considered: keep the dict cache in `create_app` and add a thread there; rejected because the state machine (running / definitive / timed-out, stale-while-revalidate) is easier to test in isolation.

**`status()` semantics.**
- With a definitive answer (available or unavailable) younger than the TTL: return it.
- With a definitive answer older than the TTL: start a background check if none runs, and return the old answer at once (stale while revalidating).
- With no definitive answer (first check running, or the last check timed out): start a check if none runs, wait for it until `grace` (1 s) after it started, then return its answer or the checking state. Polls that arrive later in a slow check return at once.
- The short grace wait keeps a fast kicad-cli (0.2 s) answering definitively on the first request, which matters when a request arrives right at start or in a `TestClient` without lifespan, and costs a slow one at most a second, once per check. This is the one place a request waits; it never waits for the full check.

**Timeouts are not answers.** `kicad_cli_info(timeout)` returns `{"available": False, "checking": True, "reason": CHECKING}` on `subprocess.TimeoutExpired`. The monitor stores it without a timestamp of a definitive answer: if a previous answer was "available" it keeps that (its age stays old, so the next request re-checks); otherwise the checking state stands and the next request starts a new check. A missing executable, `OSError`, or non-zero exit stays a definitive unavailable answer cached for the TTL. `VERSION_TIMEOUT` becomes 20 s.

**Status shapes.** Available `{"available": true, "version": "10.0.9"}`; unavailable `{"available": false, "reason": "..."}`; checking `{"available": false, "checking": true, "reason": "kicad-cli is starting or slow to respond; checking again."}`. Keeping `available: false` for checking means an old client treats it as before (disabled), never as falsely available; new clients look at `checking`.

**Export records the outcome.** The export endpoint no longer re-checks the cache before exporting; it calls `export_project_netlist` and then reports through the monitor. It does not ask the monitor before exporting, so an export never waits for a check. On success it calls `monitor.status()` (with nothing known yet this starts a check and waits at most the grace after it started, so a fast kicad-cli's version is in the response) and then `monitor.record_available()`: the known version is kept if there is one; without one it records `{"available": true, "version": ""}` as stale so the next status request fetches the version in the background. On `Unavailable` (kicad-cli not found) it records `{"available": false, "reason": <message>}`. A running check that later finishes overwrites the record with its own answer, except that a timeout never replaces an available answer.

**Page.** `cliAvailable` becomes "can export" (`available || checking`); a new `cliChecking` computed drives the banner text "Checking kicad-cli…" and the tooltip. The existing 5 s poll and focus re-check pick up the answer; no new timer is needed. An empty `version` tooltip falls back to "Export … with kicad-cli".

## Risks / Trade-offs

- [A kicad-cli that always takes over 20 s keeps being re-run every ~25 s while a page polls] → Only one check runs at a time; the export still works; the docs point AppImage users at an extracted kicad-cli or a wrapper.
- [A check thread outlives the app in tests] → Daemon threads; the check is bounded by its timeout and the fake scripts sleep only a few seconds.
- [Leftover processes] A timed-out `kicad-cli version` kills only the direct child, so a child an AppImage starts may keep running until it ends by itself, and a check still running at shutdown is left to finish on its own (its daemon thread does not hold the server up) → Accepted: the version command ends on its own once KiCad has started, and it is run at most once at a time.
- [Old clients see `available: false` while checking and keep the button disabled] → Same as today; only the shipped page is updated, and it ships with the server.

## Migration Plan

None: the response keeps its fields and adds `checking` only in the new state.
