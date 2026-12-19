## MODIFIED Requirements

### Requirement: Create a project config
The server SHALL create a project config by writing `<name>.json` beside an existing `<name>.kicad_sch`. The new file SHALL name the project by its name, the schematic's file name without `.kicad_sch`, as `project` (see the `cli-node-voltage` capability's "Project name in a configuration") and SHALL contain one `op` study with id `op`, name `Operating point` and no probes, written as `"probes": {"voltage": [], "current": []}`, so the file passes the same validation as the CLI. When the project's netlist resolves and can be read, that study SHALL also have `parameters` holding one `{"param": <name>, "value": <value>}` entry per top-level `.param` definition the netlist information gives, in the same order, with the same spelling and value text. When the netlist has no top-level `.param`, is absent, or cannot be read, the study SHALL have no `parameters`, and creating the config SHALL still succeed. The server SHALL NOT overwrite an existing config and SHALL report an error when the schematic does not exist.

#### Scenario: Create beside a schematic
- **WHEN** a user creates a project for `a/b.kicad_sch` and `a/b.json` does not exist
- **THEN** `a/b.json` is written with `project` `b` and a single `op` study, and `kicadspice run a/b.json` accepts it

#### Scenario: Config already exists
- **WHEN** a user creates a project for a schematic whose `<name>.json` already exists
- **THEN** the request fails with an error and the existing file is unchanged

#### Scenario: Starter study gets the netlist's .param entries
- **WHEN** a user creates a project for the `param_divider` schematic and its config does not exist
- **THEN** the starter `op` study has `parameters` `[{"param": "n", "value": "2"}, {"param": "m", "value": "2"}, {"param": "R_base", "value": "10k"}]`, and `kicadspice run` accepts the config

#### Scenario: Starter study without .param entries
- **WHEN** a user creates a project for a schematic whose netlist has no top-level `.param`, or has no netlist
- **THEN** the config is written with a starter `op` study that has no `parameters`
