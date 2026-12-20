## 1. Hint text

- [ ] 1.1 Add `mcp_results.netlist_hint(status)` (None for `current`; `export_netlist` advice for `missing`/`stale`; KiCad menu, netlist path, kicad-cli's reason and `KICAD_CLI` when `kicad_cli.available` is false) and `agent_reason(reason)` (drops the trailing "Export it from KiCad."); verify with unit tests for each case

## 2. Tools

- [ ] 2.1 `netlist_info` adds `hint` from the status response and returns the agent-facing `reason`; update its docstring; verify with MCP tests for missing (kicad-cli available and unavailable), stale and current netlists
- [ ] 2.2 `run_study` appends the hint to a refusal when the study's netlist (its `sheet`'s, if any) is `missing`, leaving the message alone if the status lookup fails; verify with an MCP test that runs a study of a project with no netlist

## 3. Docs and suite

- [ ] 3.1 Update the MCP tool table in `docs/usage.md` to mention `hint`; verify by reading the table
- [ ] 3.2 Run the full suite with ngspice 47: all pass, none skipped
