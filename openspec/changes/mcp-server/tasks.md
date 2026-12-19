## 1. Setup

- [x] 1.1 Add `mcp>=2.4,<3` to `[project].dependencies` in `pyproject.toml`, install it into the dev venv (`/home/dmcguire/Source/modular/kicadspice/.venv/bin/pip install 'mcp>=2.4,<3'`), and verify `python -c "from mcp.server.mcpserver import MCPServer; from mcp import Client"` succeeds
- [x] 1.2 Create `src/kicadspice/mcp_server.py` with `build_server(root, default_project, link=None) -> MCPServer` (name `kicadspice`, workflow `instructions`, `log_level="WARNING"`) and no tools yet; verify a test lists zero tools through `mcp.Client(server)` in `anyio.run`

## 2. Server link

- [x] 2.1 Implement `ApiError` and `ServerLink(root, transport=None)`: port lookup through `launcher.live_servers()` then `launcher.start_server(root)` (never `launch`), urllib JSON transport with 30 s timeout (none for the run POST), `{"error"}` → `ApiError(status, message)`, one re-find-and-retry on connection refused, and `stream_to` downloads written to a temp file then `os.replace`d; verify with unit tests using a fake transport (error mapping, retry on refused only, atomic download)
- [x] 2.2 Add a TestClient-backed transport helper for tests (`tests/test_mcp.py` fixture over `create_app(root)` used as a context manager) and verify a `GET /api/projects` round trip through `ServerLink`
- [x] 2.3 Launcher integration test: with a `servers`-style fixture (free `BASE_PORT`, tracked `_spawn`, everything stopped at teardown), `ServerLink.request("GET", "/projects")` starts a server that `launcher.list_servers()` lists; after `launcher.stop_servers(root)` the next request starts one again

## 3. Projects and read tools

- [x] 3.1 Implement project resolution (explicit `project`, else the default from `resolve_target`, else the only listed project, else `ToolError` listing paths) and `list_projects`; verify tests for the default, the single project and the ambiguous case
- [x] 3.2 Implement `get_config` (config without version) and `netlist_info` (netlist info merged with `status`/`netlist`; unavailable → reason, not error) with read-only annotations; verify tests on a copied `basic_R_divider` (available) and on a project without `_spice/` (`missing`)
- [x] 3.3 Implement `export_netlist` over `POST /api/projects/netlist/export` (`422`/`503` → `ToolError`); verify with `fake_kicad_cli` from `tests/support.py` (success returns `current`) and with kicad-cli absent (tool error with the server's message)

## 4. Study-level writes

- [x] 4.1 Implement the read-modify-write helper (GET → apply → PUT with version, retry on `409` up to 3 attempts, `422` → `ToolError`, `unsaved_pages` > 0 → `notice`) and `upsert_study` (replace in place / append; create the config with `POST /api/projects` on `404`, `created_config: true`); verify tests: add appends, replace keeps order, invalid `tran` without `analysis.tstop` fails naming it with the file byte-for-byte unchanged, config creation
- [x] 4.2 Implement `delete_study` (unknown id → `ToolError` listing ids, nothing saved; `destructiveHint`) and `set_simulator` (set, or remove on `null`/`{}`; invalid compatibility → server message); verify tests for each
- [x] 4.3 Verify the conflict and notice paths with transport wrappers: one that saves a different edit to the file between the GET and the PUT (the tool succeeds and both edits are in the file), one that always conflicts (fails after 3 attempts), one that adds `"unsaved_pages": 2` (answer has the notice) and the plain server (no notice)

## 5. Runs, summaries and data files

- [x] 5.1 Implement `Job` and the job thread (POST run; poll a sweep every 0.5 s recording progress; refused POST → job refused; states `running`/`done`/`cancelled`; registry capped at 200 jobs) plus `run_study(study_id, project?, wait=True, timeout=120, force=False, nominal=False)` and `run_status(run_id, wait_seconds=0)` with clamping and the ~1 s refusal grace; verify non-sim tests with a fake transport: refusal (`409`, `404`, `422`) is a tool error in both modes (an unknown study id is checked before the run starts), `timeout=0` returns `running`, unknown run id names the session lifetime
- [x] 5.2 Implement summaries for `op`, `tran`, `ac`, error results and sweeps (units `V`/`A`, `I(<entry>)` labels with `entry`, x axis, signal min/max, sweep columns/values, failed points capped at 20) from the server's responses only; verify with unit tests on recorded response dicts that no list of samples appears
- [x] 5.3 Implement data files into `<root>/<dirname(project)>/_spice/data/`: `tran`/`ac` CSV via `GET /api/runs/{id}/csv` with every probe streamed to `<study_file_stem>_<id>.csv` (columns from its header), sweep files via `/api/sweeps/{id}/files/{parquet,sidecar,csv}` under their `Content-Disposition` basenames, and `404` → `data_file: null` with `data_note`; verify with a fake transport (paths, names, header, replaced-run note)
- [x] 5.4 ngspice tests (`needs_sim`, copied assets): `op` on `basic_R_divider` (values with `V`, no file); `ac` `bode` on `rc_lowpass` (x in `Hz`, CSV `frequency,/out_re,/out_im` in `_spice/data/`); a `tran` study (CSV `time,…`); `wait=false` then `run_status(wait_seconds=60)` reaches `done` with the same summary; the `rc_lowpass_sweep.json` sweep writes `.parquet` and `.sweep.json` and reports 3 points; the result JSON has no array longer than the probe count; the UI's `GET /api/projects/results` shows the agent's run

## 6. Measure

- [x] 6.1 Implement `measure(run_id, probe, kind="voltage", point=None, times=None, gate=None, frequencies=None, scale=None)`: map to the server run id (sweep needs `point`; `op` → tool error), forward only given fields, add units, `404` naming the run → "replaced by a newer run" error; verify ngspice tests: `tran` value and gate stats, `ac` magnitude/phase at a frequency, a sweep point, a time field on an `ac` run (server's `400` message), and measure after re-running the study through the API → replaced

## 7. CLI and stdio

- [x] 7.1 Add the `mcp` subparser (`PATH` optional) and handler in `cli.py`: `resolve_target` errors → stderr, exit 1, nothing on stdout; lazy import of `kicadspice.mcp_server`; `run("stdio")`; verify `cli.main(["mcp", "missing/"])` returns 1 with empty stdout and starts no server
- [x] 7.2 End-to-end stdio test: with a `kicadspice serve` subprocess registered in the private cache (as `root_server` in `tests/test_launcher.py`), launch `python -m kicadspice.cli mcp <root>` through `mcp.Client(StdioServerParameters(...))` with `PYTHONPATH` passed through, list the 10 tools and call `list_projects`; verify the server's projects come back and no second server was registered
- [x] 7.3 Add a test that a tool error leaves the server usable (`run_study` for an unknown study, then `list_projects` succeeds)

## 8. Docs and wrap-up

- [x] 8.1 Add a "Driving kicadspice from an agent (`kicadspice mcp`)" section to `docs/usage.md`: registering it (`claude mcp add kicadspice -- kicadspice mcp /path/to/project`, and the generic `{"command": "kicadspice", "args": ["mcp", "<path>"]}` client config), the tool list with parameters, the summary + `_spice/data/` file behavior, run ids lasting for the session, and the unsaved-edits notice; verify the examples match the implemented tool names and parameters
- [x] 8.2 Confirm `docs/api.md` needs no change (no endpoint changed) and the README's command list mentions `mcp` if it lists subcommands
- [x] 8.3 Run the full suite with `cd /home/dmcguire/Source/modular/kicadspice-mcp-server && PYTHONPATH=$PWD/src NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice /home/dmcguire/Source/modular/kicadspice/.venv/bin/pytest --no-header --tb=short -rfEs --disable-warnings -p no:cacheprovider` and verify it passes with no new skips beyond kicad-cli-dependent ones, and that the user's real launcher cache is untouched
