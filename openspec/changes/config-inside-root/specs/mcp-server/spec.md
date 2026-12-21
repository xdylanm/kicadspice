## ADDED Requirements

### Requirement: Project files outside the root
When the web server refuses a project's config because it resolves outside the root (see the `web-ui` capability's "Derived project files stay inside the root"), `get_config` SHALL fail with the server's message instead of returning `has_config: false`, and `create_config`, `upsert_study`, `delete_study`, `set_simulator` and `run_study` SHALL fail with that message and SHALL NOT create or change any file. The MCP server SHALL write a run's or sweep's data files only into a `_spice/data/` folder that resolves inside the root; when the folder resolves outside it (for example through a linked `_spice` or `data` folder), it SHALL write nothing and the summary SHALL say the data file could not be saved and why, instead of failing the run.

#### Scenario: get_config on an outside config
- **WHEN** a project's `<name>.json` is a symbolic link to a JSON file outside the root and the agent calls `get_config`
- **THEN** the call fails with a message saying `<name>.json` resolves outside the project root, and the file's content is not in the result

#### Scenario: upsert_study does not create over an outside config
- **WHEN** a project's `<name>.json` is a symbolic link to a file outside the root and the agent calls `upsert_study` or `create_config`
- **THEN** the call fails with that message, and the link and the outside file are unchanged

#### Scenario: Data folder linked outside the root
- **WHEN** a project's `_spice/data` is a symbolic link to a folder outside the root and a `tran` study run by the agent finishes
- **THEN** the summary has no data file and a note saying it could not be saved because the folder resolves outside the root, and nothing is written in the outside folder
