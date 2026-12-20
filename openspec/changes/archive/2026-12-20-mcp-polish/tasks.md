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

## 4. Review follow-ups

- [x] 4.1 Treat a 409 from the create inside `upsert_study` as a lost race and re-read; after a create, say so in the "kept changing" error, and fall back to a plain "config was created" note when the config cannot be read; verify with tests in `tests/test_mcp.py` (race, edited starter kept, retry still drops the starter, `param_divider` starter dropped, unreadable config)
- [x] 4.2 Accept `magnitude="abs"` on a `tran` run (only `db` is refused) and say what a `null` value means in `measure`'s description; verify with `tests/test_mcp_sim.py` (tran with `abs`, out-of-range frequency, dBA on a current probe)
- [x] 4.3 Let a page showing a project without a config report the project and load a config created elsewhere (`sync.js` `configAction` "load", `pageState`; `app.js` `onConfig`); verify with `tests/test_web_sync.py` and a live-server test in `tests/test_web_events.py`
- [x] 4.4 Update the `mcp-server` and `web-ui` deltas and `docs/api.md`; verify with `openspec validate mcp-polish --strict`

