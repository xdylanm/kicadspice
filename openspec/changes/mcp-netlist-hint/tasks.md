## 1. Hint text

- [x] 1.1 Add `mcp_results.netlist_hint(status)` (None for `current`; `export_netlist` advice for `missing`/`stale`; KiCad menu, netlist path, kicad-cli's reason and `KICAD_CLI` when `kicad_cli.available` is false) and `agent_reason(reason)` (drops the trailing "Export it from KiCad."); verify with unit tests for each case

## 2. Tools

- [x] 2.1 `netlist_info` adds `hint` from the status response and returns the agent-facing `reason`; update its docstring; verify with MCP tests for missing (kicad-cli available and unavailable), stale and current netlists
- [x] 2.2 `run_study` appends the hint to a refusal when the study's netlist (its `sheet`'s, if any) is `missing`, leaving the message alone if the status lookup fails; verify with an MCP test that runs a study of a project with no netlist

## 3. Docs and suite

- [x] 3.1 Describe the `hint` in the MCP section of `docs/usage.md` (a paragraph after the tool table, so the table rows other changes edit stay untouched); verify by reading the section
- [x] 3.2 Run the full suite with ngspice 47: all pass, none skipped
