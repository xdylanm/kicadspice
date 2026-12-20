## 1. Config creation

- [x] 1.1 Add the `create_config(project?)` tool in `src/kicadspice/mcp_server.py`: `POST /api/projects`, answering `created: true` and the studies (id, name, type); on a 409 read the config and answer `created: false` with its studies; verify with tests in `tests/test_mcp.py` for both cases (file unchanged on the second)
- [x] 1.2 Make `upsert_study` drop the seeded starter study when it created the config (only if still exactly as seeded), list the saved config's study ids with `created_config: true`, and say in a refused save's error that the config was created with its studies; verify with tests: new config holds only the upserted study, upserting `op` on a new config, an invalid study on a new config
- [x] 1.3 Update the tool-count asserts (`tests/test_mcp.py` tool list, `tests/test_mcp_cli.py` count) and verify both tests pass

## 2. measure

- [x] 2.1 Check `scale` (`log`, `lin`) and the new `magnitude` (`abs`, `db`) in `measure` before the request, with errors listing the valid values (and pointing to `magnitude` for dB); refuse `magnitude` on a `tran` run; list the values in the tool description; verify with tests in `tests/test_mcp.py`
- [x] 2.2 Convert an `ac` answer's magnitudes to 20·log10 with `magnitude: "db"` (0 → null), units `dBV` / `dBA`; verify with a real `ac` run of `rc_lowpass` in `tests/test_mcp_sim.py` (about -3 dBV at the corner, about -20 dBV a decade above)

## 3. Docs

- [x] 3.1 Update `INSTRUCTIONS` in `mcp_server.py` (create_config, measure's magnitude) and the MCP section of `docs/usage.md` (tool table, example in dB); verify by reading them back
- [x] 3.2 Run the full suite with ngspice 47 and verify every test passes with none skipped
