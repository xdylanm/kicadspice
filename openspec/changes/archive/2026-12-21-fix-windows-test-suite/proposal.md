## Why

The test suite fails on Windows 11 with 7 failures, caused by the tests rather than by kicadspice (issue [#120](https://github.com/xdylanm/kicadspice/issues/120)). Fixing them exposed one product bug: on Windows, `kicadspice serve` stopped with Ctrl+Break exits without removing its registry record. Together these block the Windows CI job planned for the 0.1.0 release (#95).

Source: https://github.com/xdylanm/kicadspice/issues/120

## What Changes

- Tests that run JS modules under Node decode Node's output as UTF-8 through one shared helper in `tests/support.py`, instead of the platform's default code page (cp1252 on Windows garbles `…` and `×`).
- `tests/test_mcp_sim.py` compares the MCP's data file paths with `pathlib` instead of assuming `/` separators. The MCP keeps returning native paths.
- `tests/test_launcher.py`'s server fixture starts the server so that `Popen.pid` is the server's own pid on Windows too (a venv's `Scripts\python.exe` is a launcher that runs the base interpreter as a child).
- `tests/test_web_events.py::test_wait_for_a_page_and_close_releases_the_waiter` waits until the request is waiting for a page instead of sleeping a fixed 0.2 s, and opens the page without discarding the frame it is sent.
- `tests/test_web_ui_actions.py::test_waiting_for_a_new_page` joins the thread that opens the late page before the live server is torn down, so no client call runs against a closed connection. `test_shutdown_with_a_waiting_request_is_prompt` likewise waits for its request to be waiting instead of sleeping, and joins its client thread.
- `tests/test_web_events.py::test_save_event_reaches_the_other_page_only` waits until the file clock has moved past the first save's version before saving again, so the two saves cannot share an mtime (and so a version) on Windows' coarse file times.
- Two symlink tests in `tests/test_mcp.py` (added since the issue was filed) skip where Windows does not allow symlinks, through the existing `symlink_or_skip` helper.
- `kicadspice serve` on Windows treats Ctrl+Break (SIGBREAK) like SIGTERM: the server shuts down, removes its registry record and runs its other cleanup, instead of being ended by the default SIGBREAK handler (exit code 3, no cleanup). This is the only product change; Linux behaviour is unchanged.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `ui-launcher`: the "Server registry" requirement states that being stopped by SIGTERM, or on Windows by Ctrl+Break (SIGBREAK), is a normal exit that removes the server's record, with a scenario for each.

The test-only fixes change no requirements: no spec states how the tests run on a given platform, and `ci-merge-gate` says nothing about Windows (adding a Windows CI job is #95's scope).

## Impact

- `src/kicadspice/cli.py`: `serve` handles SIGBREAK where the platform has it.
- `tests/support.py`: new `run_node` helper.
- `tests/test_web.py`, `test_web_family.py` (also used by `test_web_traces.py`), `test_web_reattach.py`, `test_web_sweep.py`, `test_web_sweep_runs.py`, `test_web_templates.py`: use `run_node`.
- `tests/test_mcp.py`, `tests/test_mcp_sim.py`, `tests/test_launcher.py`, `tests/test_web_events.py`, `tests/test_web_ui_actions.py`.
- Out of scope: the registry lock `PermissionError` behind `test_concurrent_updates_keep_every_record` (#121), and turning on `-W error::pytest.PytestUnhandledThreadExceptionWarning` in CI.
