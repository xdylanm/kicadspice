## MODIFIED Requirements

### Requirement: Read tools
The server SHALL provide these read-only tools:
- `get_config(project?)`: the project's study configuration as `GET /api/projects/config` returns it (list-form probes shown in object form), without its version token, with `has_config: true`. When the project's schematic exists but it has no config yet, it SHALL return, instead of failing, `has_config: false`, `config: null` and a hint saying to add a study with `upsert_study`, which creates the config. An unknown project, a path that is not a schematic, or a path outside the root SHALL still fail.
- `netlist_info(project?, sheet?)`: the netlist's nets, components, current probe entries, models, parameters, `.param` definitions and element values, as `GET /api/projects/netlist` returns them, plus the netlist's freshness (`missing`, `stale` or `current`) and its root-relative path from `GET /api/projects/netlist/status`. When the netlist cannot be read, it SHALL return the server's reason and the freshness instead of failing.

#### Scenario: Read a config
- **WHEN** the agent calls `get_config` for a project whose config has studies `op` and `bode`
- **THEN** the result holds the config with both studies, exactly as the UI would load it, and `has_config` is `true`

#### Scenario: Project with no config yet
- **WHEN** the agent calls `get_config` for a project whose `.kicad_sch` exists but has no `<name>.json`
- **THEN** the call succeeds with the project, `has_config: false`, `config: null` and a hint naming `upsert_study`, and no config file is created

#### Scenario: Unknown project
- **WHEN** the agent calls `get_config` with a `project` whose `.kicad_sch` does not exist, or with a path outside the root
- **THEN** the call fails with the server's message

#### Scenario: Netlist not exported
- **WHEN** the agent calls `netlist_info` for a project with no `_spice/<name>.cir`
- **THEN** the result says the netlist is unavailable, with the server's reason and the status `missing`
