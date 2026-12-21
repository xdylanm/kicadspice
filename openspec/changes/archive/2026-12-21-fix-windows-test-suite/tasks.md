## 1. Node output as UTF-8

- [x] 1.1 Add `run_node(*args)` to `tests/support.py` (runs `node` with `capture_output=True`, `encoding="utf-8"`, `check=True`).
- [x] 1.2 Replace every `subprocess.run(["node", ...], ..., text=True, ...)` in `tests/test_web.py`, `test_web_family.py`, `test_web_reattach.py`, `test_web_sweep.py`, `test_web_sweep_runs.py` and `test_web_templates.py` with `run_node`; verify with grep that no Node call is left without it, and that `test_web_sweep.py::test_point_summary`, `::test_axis_summary` and `test_web_traces.py::test_overflow_lists_traces_as_one_entry` pass.

## 2. Native paths in MCP results

- [x] 2.1 In `tests/test_mcp_sim.py`, compare `data_file.path` and `data_files[].path` with `pathlib` in `test_tran_run_writes_a_csv_and_measures` and `test_sweep_writes_files_and_measures_a_point`; verify both pass.
- [x] 2.2 In `tests/test_mcp.py`, create symlinks with `symlink_or_skip` in `test_get_config_dangling_config_symlink_has_no_config` and `test_schematic_inside`; verify they skip on Windows without Developer Mode.

## 3. Server pid under a Windows venv

- [x] 3.1 In `tests/test_launcher.py`'s `root_server` fixture, start the server with `sys._base_executable` and `__PYVENV_LAUNCHER__=sys.executable` on Windows inside a venv, in its own process group on Windows, unchanged elsewhere; verify the pid check in `test_serve_registers_and_unregisters` passes (its registry check needs 3.2) and the other `root_server` tests pass.
- [x] 3.2 In `src/kicadspice/cli.py`'s `serve`, install a `sys.exit(128 + signum)` handler for SIGTERM and, where available, SIGBREAK before `server.run()`, and restore both in the `finally`; verify `test_serve_registers_and_unregisters` passes on Windows unchanged (record removed after Ctrl+Break) and that a Ctrl+Break'd server exits with code 149.

## 4. Web event timing

- [x] 4.1 In `tests/test_web_events.py`, add a `drain` parameter to `Rig.open` and a helper that signals when a hub request starts waiting for a page; replace both `time.sleep(0.2)` calls in `test_wait_for_a_page_and_close_releases_the_waiter` with waits on it and open the page without draining; verify the test passes repeatedly.
- [x] 4.2 In `tests/test_web_ui_actions.py::test_waiting_for_a_new_page`, join the opener thread before the test returns; verify no unhandled thread exception with `-W error::pytest.PytestUnhandledThreadExceptionWarning`.
- [x] 4.3 Check `test_web_events.py` and `test_web_ui_actions.py` for other fixed sleeps that stand in for a condition, or client threads left running at teardown; fix any found (found: `test_web_ui_actions.py::test_shutdown_with_a_waiting_request_is_prompt` slept 0.5 s and left its client thread running; it now waits for the request to be waiting and joins the client).
- [x] 4.4 In `test_save_event_reaches_the_other_page_only`, wait until the file clock is past the first save's version before saving again and assert the versions differ; verify the test passes repeatedly.

## 5. Verification

- [x] 5.1 Run the full suite on Windows with `-W error::pytest.PytestUnhandledThreadExceptionWarning`; verify every test passes apart from the expected Windows skips and #121's `test_concurrent_updates_keep_every_record`.
- [x] 5.2 Run the touched test files three times; verify they pass every time.
