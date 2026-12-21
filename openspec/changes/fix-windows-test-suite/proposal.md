## Why

The test suite fails on Windows 11 with 7 failures, all caused by the tests rather than by kicadspice (issue [#120](https://github.com/xdylanm/kicadspice/issues/120)). This blocks the Windows CI job planned for the 0.1.0 release (#95).

Source: https://github.com/xdylanm/kicadspice/issues/120

## What Changes

- Tests that run JS modules under Node decode Node's output as UTF-8 through one shared helper in `tests/support.py`, instead of the platform's default code page (cp1252 on Windows garbles `…` and `×`).
- `tests/test_mcp_sim.py` compares the MCP's data file paths with `pathlib` instead of assuming `/` separators. The MCP keeps returning native paths.
- `tests/test_launcher.py`'s server fixture starts the server so that `Popen.pid` is the server's own pid on Windows too (a venv's `Scripts\python.exe` is a launcher that runs the base interpreter as a child).
- `tests/test_web_events.py::test_wait_for_a_page_and_close_releases_the_waiter` waits until the request is waiting for a page instead of sleeping a fixed 0.2 s, and opens the page without discarding the frame it is sent.
- `tests/test_web_ui_actions.py::test_waiting_for_a_new_page` joins the thread that opens the late page before the live server is torn down, so no client call runs against a closed connection.
- No change to product code under `src/`.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

(none) — no spec states requirements about how the tests run on a given platform. `ci-merge-gate` requires CI to run the suite but says nothing about Windows; adding a Windows CI job is #95's scope.

## Impact

- `tests/support.py`: new `run_node` helper.
- `tests/test_web.py`, `test_web_family.py` (also used by `test_web_traces.py`), `test_web_reattach.py`, `test_web_sweep.py`, `test_web_sweep_runs.py`, `test_web_templates.py`: use `run_node`.
- `tests/test_mcp_sim.py`, `tests/test_launcher.py`, `tests/test_web_events.py`, `tests/test_web_ui_actions.py`.
- Out of scope: the registry lock `PermissionError` behind `test_concurrent_updates_keep_every_record` (#121), and turning on `-W error::pytest.PytestUnhandledThreadExceptionWarning` in CI.
