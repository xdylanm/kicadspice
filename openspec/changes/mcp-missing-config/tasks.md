## 1. get_config

- [ ] 1.1 In `src/kicadspice/mcp_server.py`, make `get_config` return `has_config: true` with a config, and on a 404 for a schematic that exists inside the root return `has_config: false`, `config: null` and the upsert_study hint; re-raise otherwise. Verify with the tests in 1.2.
- [ ] 1.2 Add tests in `tests/test_mcp.py`: no config (result shape, hint names upsert_study, no file created), unknown project fails, path outside the root fails, existing config has `has_config: true`; verify they pass.

## 2. Instructions and docs

- [ ] 2.1 Mention in `INSTRUCTIONS` that a new project has no config until the first `upsert_study` (get_config then says `has_config: false`); verify the instructions test (if any) still passes.
- [ ] 2.2 Update the `get_config` row of the MCP tool table in `docs/usage.md`; verify by reading the rendered row.

## 3. Verification

- [ ] 3.1 Run the full suite with ngspice 47 and verify every test passes with none skipped.
