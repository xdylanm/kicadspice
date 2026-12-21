## 1. Web server confinement

- [ ] 1.1 Add `_confined(path, root)` to `projects.py` (non-strict resolve, `PathError` "<rel> resolves outside the project root.") and verify with a unit test for an inside link, an outside link and a dangling outside link
- [ ] 1.2 Confine the config in `load_project_config`, `save_project_config`, `create_config`, `run_project_study` and `config_version` before any existence check; verify with API tests that load/save (with overwrite)/create/run answer 400 naming the file, leak no content, and leave the link and outside file unchanged
- [ ] 1.3 Use `_inside_file` for `has_config` and `has_netlist` in `list_projects`; verify a listing test with outside config and netlist links
- [ ] 1.4 Confine the netlist path in `_netlist_path` (including one resolved through the config's `project`) and catch `PathError` in `netlist_info` and `_starter_params`; verify netlist info says unavailable with the reason for a linked `.cir` and a linked `_spice` folder
- [ ] 1.5 Confine the netlist target in `_export_paths` and the legacy netlist in `netlist_status_info`; verify status/export answer 400 and export writes nothing outside (fake kicad-cli)
- [ ] 1.6 Confine the netlist in `run_project_study` (config `project` pointing outside the root); verify a run test answers 400
- [ ] 1.7 Verify an inside symlinked config loads, saves and is listed with a config

## 2. MCP server

- [ ] 2.1 Make `mcp_results.data_dir` confine the whole `_spice/data` path; verify a unit test with a linked `_spice/data` folder raises and nothing is created outside
- [ ] 2.2 Verify via MCP tests that `get_config`, `upsert_study` and `create_config` fail with the outside-root message on an outside config link and change nothing

## 3. Verification

- [ ] 3.1 Run the full test suite and `openspec validate --all --strict`; all pass
