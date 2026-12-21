## 1. Node output as UTF-8

- [ ] 1.1 Add `run_node(*args)` to `tests/support.py` (runs `node` with `capture_output=True`, `encoding="utf-8"`, `check=True`).
- [ ] 1.2 Replace every `subprocess.run(["node", ...], ..., text=True, ...)` in `tests/test_web.py`, `test_web_family.py`, `test_web_reattach.py`, `test_web_sweep.py`, `test_web_sweep_runs.py` and `test_web_templates.py` with `run_node`; verify with grep that no Node call is left without it, and that `test_web_sweep.py::test_point_summary`, `::test_axis_summary` and `test_web_traces.py::test_overflow_lists_traces_as_one_entry` pass.

## 2. Native paths in MCP results

- [ ] 2.1 In `tests/test_mcp_sim.py`, compare `data_file.path` and `data_files[].path` with `pathlib` in `test_tran_run_writes_a_csv_and_measures` and `test_sweep_writes_files_and_measures_a_point`; verify both pass.

## 3. Server pid under a Windows venv

- [ ] 3.1 In `tests/test_launcher.py`'s `root_server` fixture, start the server with `sys._base_executable` and `__PYVENV_LAUNCHER__=sys.executable` on Windows inside a venv, unchanged elsewhere; verify `test_serve_registers_and_unregisters` and the other `root_server` tests pass.

## 4. Web event timing

- [ ] 4.1 In `tests/test_web_events.py`, add a `drain` parameter to `Rig.open` and a helper that signals when a hub request starts waiting for a page; replace both `time.sleep(0.2)` calls in `test_wait_for_a_page_and_close_releases_the_waiter` with waits on it and open the page without draining; verify the test passes repeatedly.
- [ ] 4.2 In `tests/test_web_ui_actions.py::test_waiting_for_a_new_page`, join the opener thread before the test returns; verify no unhandled thread exception with `-W error::pytest.PytestUnhandledThreadExceptionWarning`.
- [ ] 4.3 Check `test_web_events.py` and `test_web_ui_actions.py` for other fixed sleeps that stand in for a condition, or client threads left running at teardown; fix any found.

## 5. Verification

- [ ] 5.1 Run the full suite on Windows with `-W error::pytest.PytestUnhandledThreadExceptionWarning`; verify every test passes apart from the expected Windows skips and #121's `test_concurrent_updates_keep_every_record`.
- [ ] 5.2 Run the touched test files three times; verify they pass every time.
