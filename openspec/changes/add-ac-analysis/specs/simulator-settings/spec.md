## MODIFIED Requirements

### Requirement: Runs are isolated from personal init files
Every ngspice run that kicadspice starts SHALL read init settings only from the config's `simulator` object. This includes op, tran and ac studies from `kicadspice run` and the web UI, and the web UI's stimulus preview. A `.spiceinit` in the user's home directory, in a directory named by `SPICE_USERINIT_DIR`, or beside the project's schematic or netlist SHALL NOT affect the run.

#### Scenario: Home init file ignored
- **WHEN** `~/.spiceinit` sets `set ngbehavior=lt` and a config with no `simulator` object is run
- **THEN** ngspice reports no compatibility mode selected

#### Scenario: Project init file ignored
- **WHEN** the project directory contains a `.spiceinit` setting `set ngbehavior=psa` and the config has no `simulator` object
- **THEN** ngspice reports no compatibility mode selected

#### Scenario: Config mode wins over home init file
- **WHEN** `~/.spiceinit` sets `set ngbehavior=lt` and the config sets `"compatibility": "hs"`
- **THEN** ngspice reports only the `hs` mode selected

#### Scenario: AC run isolated
- **WHEN** `~/.spiceinit` sets `set ngbehavior=lt` and an `ac` study of a config with no `simulator` object is run
- **THEN** ngspice reports no compatibility mode selected for that run
