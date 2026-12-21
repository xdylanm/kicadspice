## 1. Web server confinement

- [x] 1.1 Add `_confined(path, root)` to `projects.py` (non-strict resolve, `PathError` "<rel> resolves outside the project root.") and verify with a unit test for an inside link, an outside link and a dangling outside link
- [x] 1.2 Confine the config in `load_project_config`, `save_project_config`, `create_config`, `run_project_study` and `config_version` before any existence check; verify with API tests that load/save (with overwrite)/create/run answer 400 naming the file, leak no content, and leave the link and outside file unchanged
- [x] 1.3 In `list_projects`, count an outside-linked config as present (`has_config` true, a dangling inside link is none) and use `_inside_file` for `has_netlist`; verify listing tests with outside config and netlist links
- [x] 1.4 Confine the netlist path in `_netlist_path` (including one resolved through the config's `project`) and catch `PathError` in `netlist_info` and `_starter_params`; verify netlist info says unavailable with the reason for a linked `.cir` and a linked `_spice` folder
- [x] 1.5 Confine the netlist target in `_export_paths` and the legacy netlist in `netlist_status_info`; verify status/export answer 400 and export writes nothing outside (fake kicad-cli)
- [x] 1.6 Confine the netlist in `run_project_study` (config `project` pointing outside the root); verify a run test answers 400
- [x] 1.7 Verify an inside symlinked config loads, saves and is listed with a config

## 2. MCP server

- [x] 2.1 Make `mcp_results.data_dir` confine the whole `_spice/data` path; verify a unit test with a linked `_spice/data` folder raises and nothing is created outside
- [x] 2.2 Verify via MCP tests that `get_config`, `upsert_study` and `create_config` fail with the outside-root message on an outside config link and change nothing

## 3. Review fixes

- [x] 3.1 Give `_run_export` an unpredictable temporary file (`mkstemp`); verify a planted link at the old fixed name leaves the outside file unchanged
- [x] 3.2 Add guidance to the outside-root errors; verify the page API and MCP messages carry it
- [x] 3.3 Save through an inside link to its target; verify the link survives a save and the target is updated
- [x] 3.4 Report a 400 from the netlist status softly in MCP `netlist_info`; verify with a linked `_spice` folder
- [x] 3.5 Confine a config `project`'s paths lexically before any lookup; verify netlist info, run and status refuse it
- [x] 3.6 Cover `delete_study`, `set_simulator` and `run_study` in the MCP outside-config test, and update docs/usage.md and docs/api.md

## 4. Verification

- [x] 4.1 Run the full test suite and `openspec validate --all --strict`; all pass
