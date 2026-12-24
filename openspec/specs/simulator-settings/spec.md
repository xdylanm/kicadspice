## Purpose

Project-wide ngspice settings, namely a compatibility mode and solver options, declared once in the study config and applied to every simulation of that config. Results depend only on the config, never on init files elsewhere on the machine.

## Requirements

### Requirement: Simulator settings in the config
A study config MAY carry a top-level `simulator` object that applies to every study in the config. It SHALL accept two optional keys:
- `compatibility`, an ngspice compatibility mode;
- `options`, an object of solver option names to settings.

A config without `simulator`, or with an empty `simulator` object, SHALL run as it does without any solver settings. Keys other than `compatibility` and `options` SHALL be rejected, so a misspelled setting is never silently ignored.

#### Scenario: Config without simulator settings
- **WHEN** a config has no `simulator` key and its studies are run
- **THEN** the studies run with ngspice's default behaviour and no `.options` line is added

#### Scenario: Settings apply to every study
- **WHEN** a config with `"simulator": {"compatibility": "psa"}` has an op study and a tran study and both are run
- **THEN** both runs use the PSpice compatibility mode

#### Scenario: Unknown key rejected
- **WHEN** a config has `"simulator": {"compat": "psa"}`
- **THEN** validation fails with a message naming `simulator.compat` and listing the accepted keys `compatibility` and `options`, and no study runs

### Requirement: Compatibility mode
`simulator.compatibility` SHALL be a string made of one ngspice dialect flag optionally followed by `a` (apply to the whole netlist rather than only to included files), or `a` alone. The dialect flags are `ps` (PSpice), `hs` (HSpice), `lt` (LTspice), `ltps` (LTspice and PSpice), `spe` (Spectre), `s3` (Spice3), `ki` (KiCad) and `eg` (EAGLE). Any other value SHALL be rejected with a message that lists the accepted values, because ngspice ignores an unrecognised mode without reporting it. An accepted mode SHALL take effect before ngspice reads the netlist, so it governs how the netlist and its included model files are parsed.

#### Scenario: PSpice mode applied
- **WHEN** a config sets `"compatibility": "psa"` and a study is run
- **THEN** ngspice reports the compatibility modes `ps` and `a` as selected for that run

#### Scenario: Unrecognised mode rejected
- **WHEN** a config sets `"compatibility": "pspice"`
- **THEN** validation fails with a message naming `simulator.compatibility` and listing the accepted values, and no study runs

#### Scenario: Every accepted mode is recognised by ngspice
- **WHEN** each accepted compatibility value is used for a run
- **THEN** ngspice reports exactly the flags that value names as selected

### Requirement: Solver options
`simulator.options` SHALL be an object whose keys are option names (a letter or underscore followed by letters, digits or underscores). Each setting SHALL be one of:
- a number;
- a single SPICE value string, such as `1e-4`, `gear` or `{tol}`;
- `true`, for an option that takes no value (such as `klu`).

Each run SHALL add one `.options` line holding every option to the simulated copy of the netlist, writing `name=value`, or just `name` for `true`. The project's netlist file SHALL NOT be modified. An empty name, a malformed name, or a setting that is `false`, `null`, empty, a list, an object, or a string that is not a single SPICE value SHALL be rejected with a message naming the option. An `options` object with no entries SHALL add no `.options` line.

#### Scenario: Options added to the simulated netlist
- **WHEN** a config sets `"options": {"reltol": "1e-4", "method": "gear", "klu": true}` and a study is run
- **THEN** the simulated netlist contains `.options reltol=1e-4 method=gear klu` and the project's netlist file is unchanged

#### Scenario: Option takes effect in a harness run
- **WHEN** a study with `sources` runs with `"options": {"temp": 100}`
- **THEN** the simulated circuit runs at 100 °C, as shown by a diode's forward voltage differing from the same run without the option

#### Scenario: Invalid option setting rejected
- **WHEN** a config sets `"options": {"reltol": "1e-4 abstol=1"}`
- **THEN** validation fails with a message naming `simulator.options.reltol`, and no study runs

### Requirement: Runs are isolated from personal init files
Every ngspice run that spiceanalyst starts SHALL read init settings only from the config's `simulator` object. This includes op, tran and ac studies from `spiceanalyst run` and the web UI, and the web UI's stimulus preview. A `.spiceinit` in the user's home directory, in a directory named by `SPICE_USERINIT_DIR`, or beside the project's schematic or netlist SHALL NOT affect the run.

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
