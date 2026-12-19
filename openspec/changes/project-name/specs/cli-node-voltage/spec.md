## ADDED Requirements

### Requirement: Project name in a configuration
A configuration's `project` SHALL name the project's root schematic in one of three forms, each a path relative to the configuration's directory unless it is absolute:

- **A project name without an extension**, such as `clk_pulse` or `../board/board`: the schematic SHALL be that path with `.kicad_sch` appended. This is the form that documentation and new configurations use.
- **A `.kicad_pro` path**, such as `clk_pulse.kicad_pro`: the schematic SHALL be the `.kicad_sch` file with the same stem in the same folder. The `.kicad_pro` file itself SHALL NOT be required to exist.
- **A `.kicad_sch` path**, such as `clk_pulse.kicad_sch` (the legacy form): the schematic SHALL be that path.

The two extensions SHALL be recognized only in lower case, as KiCad writes them. Any other value, including one that contains a `.`, SHALL be read as a project name: `.kicad_sch` SHALL be appended to the whole value, and no part of it SHALL be replaced. No value SHALL be rejected for its extension. A `project` that is not a string, or is empty or only whitespace, SHALL fail configuration validation, before running any study, with a diagnostic naming the `project` field.

When the value is a project name or a `.kicad_pro` path and its schematic does not exist, every operation that resolves the project SHALL fail with a diagnostic that names the expected schematic and the `project` value. Those operations are running studies, exporting netlists before a run, choosing the default output folder, and the web UI's netlist status and export. The diagnostic SHALL be given before kicad-cli runs, and `kicadspice run` SHALL fail before running any study. A legacy `.kicad_sch` value SHALL behave as it did before: no new check of the schematic's existence SHALL be made for it. A configuration SHALL NOT be rewritten to another form when it is loaded or saved.

#### Scenario: Project name
- **WHEN** a configuration in `boards/clk/` names `"project": "clk_pulse"` and `boards/clk/clk_pulse.kicad_sch` exists
- **THEN** the project's schematic is `boards/clk/clk_pulse.kicad_sch`, its netlist is `boards/clk/_spice/clk_pulse.cir`, and `kicadspice run --export-netlist` exports that netlist from that schematic

#### Scenario: .kicad_pro path
- **WHEN** a configuration names `"project": "clk_pulse.kicad_pro"` and `clk_pulse.kicad_sch` exists beside it
- **THEN** the project's schematic is `clk_pulse.kicad_sch`, and `kicadspice run --export-netlist` exports the netlist without kicad-cli's "Failed to load schematic"

#### Scenario: Legacy .kicad_sch path
- **WHEN** a configuration names `"project": "clk_pulse.kicad_sch"`
- **THEN** the project's schematic is `clk_pulse.kicad_sch`, and every command behaves as it did before this form was called legacy

#### Scenario: Name with a dot
- **WHEN** a configuration names `"project": "amp.v2"`
- **THEN** the project's schematic is `amp.v2.kicad_sch` and its netlist is `_spice/amp.v2.cir`

#### Scenario: Other extension
- **WHEN** a configuration names `"project": "amp.json"` and `amp.json.kicad_sch` does not exist
- **THEN** `kicadspice run` fails before running any study, naming `amp.json.kicad_sch` as the missing schematic

#### Scenario: Schematic missing for a project name
- **WHEN** a configuration names `"project": "clk_pulse"` or `"project": "clk_pulse.kicad_pro"` and `clk_pulse.kicad_sch` does not exist
- **THEN** `kicadspice run` (with or without `--export-netlist`) fails before running any study and before kicad-cli runs, and the diagnostic names `clk_pulse.kicad_sch` and the `project` value

#### Scenario: Empty project
- **WHEN** a configuration names `"project": ""`, `"project": "  "` or `"project": 5`
- **THEN** configuration validation fails before running any study, and the diagnostic names the `project` field and says it must be a non-empty project name

#### Scenario: Extension in upper case
- **WHEN** a configuration names `"project": "amp.KICAD_PRO"`
- **THEN** the value is read as a project name and its schematic is `amp.KICAD_PRO.kicad_sch`

#### Scenario: Config is not rewritten
- **WHEN** a configuration that names `"project": "amp.kicad_sch"` is loaded and saved in the web UI
- **THEN** the saved file still names `"project": "amp.kicad_sch"`

## MODIFIED Requirements

### Requirement: Structured study configuration command
The CLI SHALL provide a `run` subcommand that accepts a strict-JSON study configuration file as a positional argument. The configuration SHALL declare a `project` (the project name, which names the root schematic; see "Project name in a configuration") and a `studies` list where each study has a unique `id`, a `name`, a `type`, and a `probes` object with optional `voltage` (net names) and `current` (current probe entries) lists, or, in the older form, a list of net names read as voltage probes (see the `current-probing` capability). Study names need not be unique. A diagnostic about one study's content SHALL name the study by its `name`, even when another study has the same name, and SHALL NOT name it by its `id`; a diagnostic about duplicate ids names the id. A study MAY carry a `description`; the command SHALL accept it whatever its value and SHALL NOT use it. A study's `type` SHALL be `"op"`, `"tran"` or `"ac"`. A study whose `type` is `"tran"` SHALL additionally declare an `analysis` object with transient timing parameters. A study whose `type` is `"ac"` SHALL additionally declare an `analysis` object with `variation`, `points`, `fstart` and `fstop` (see "AC analysis value validation"). The command SHALL accept an optional `--study <name>` flag; when given, every study whose `name` equals `<name>` exactly SHALL run, in configuration order. The command SHALL accept an optional `--study-id <id>` flag; when given, only the study whose `id` equals `<id>` SHALL run. `--study` and `--study-id` SHALL NOT be given together. When neither is given, every study in the configuration SHALL run. The command SHALL accept an optional `--output-dir <dir>` flag naming the directory where study output artifacts (such as transient waveform and AC response CSV files) are written; when omitted, output artifacts SHALL be written to the default output directory, `_spice/data/` in the directory of the schematic the configuration's `project` resolves to, which the command SHALL create (with `_spice/`) when it does not exist. The default output directory SHALL be created only when the command reaches the point of running studies, not when it fails before running any. `--output-dir` SHALL override the default; the directory it names SHALL be created when missing, as before, and no `_spice` folder SHALL be created for it.

#### Scenario: Run every study in a configuration
- **WHEN** a user runs `kicadspice run config.json` with a configuration containing one or more studies
- **THEN** the command runs each study and reports each study's outcome

#### Scenario: Run studies selected by name
- **WHEN** a user runs `kicadspice run --study "Operating point" config.json` and exactly one study is named `Operating point`
- **THEN** the command runs only that study and reports its outcome

#### Scenario: Name shared by several studies
- **WHEN** a user runs `kicadspice run --study Check config.json` and two studies are named `Check`
- **THEN** the command runs both studies, in configuration order, and reports each outcome

#### Scenario: Run a single selected study
- **WHEN** a user runs `kicadspice run --study-id k7q2m9xd config.json` and a study has `id` `k7q2m9xd`
- **THEN** the command runs only that study and reports its outcome

#### Scenario: --study and --study-id together
- **WHEN** a user runs `kicadspice run --study Check --study-id k7q2m9xd config.json`
- **THEN** the command fails before running any study, exits with a nonzero status and reports on standard error that the two flags cannot be used together

#### Scenario: Description is ignored
- **WHEN** a study has `"description": "Checks the bias point."`
- **THEN** the configuration is accepted and the study runs and reports exactly as it would without the description

#### Scenario: AC study accepted
- **WHEN** a study has `"type": "ac"` and `"analysis": {"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}`
- **THEN** the configuration is accepted and the study runs an AC analysis

#### Scenario: Diagnostics name the study
- **WHEN** a study with id `og9dlm7g` and name `Bode` has an invalid `analysis.points`
- **THEN** the diagnostic on standard error names `Bode` and not `og9dlm7g`

#### Scenario: Unsupported study types are rejected
- **WHEN** a study's `type` is none of `"op"`, `"tran"` and `"ac"`
- **THEN** the command fails before running any study and identifies the unsupported type on standard error

#### Scenario: Output defaults to the project's _spice/data folder
- **WHEN** a user runs `kicadspice run config.json`, `config.json` names `"project": "basic_R_divider.kicad_sch"`, and a `"tran"` study succeeds
- **THEN** its CSV files are written to `_spice/data/` in the schematic's directory, which is created if missing

#### Scenario: Config in another folder
- **WHEN** `studies/config.json` names `"project": "../board/board.kicad_sch"` and a `"tran"` study runs without `--output-dir`
- **THEN** its CSV files are written to `board/_spice/data/`, beside that project's netlists, and no `_spice` folder is created in `studies/`

#### Scenario: --output-dir overrides the default
- **WHEN** a user runs `kicadspice run --output-dir out config.json`
- **THEN** output is written to `out/` and no `_spice/data/` folder is created

#### Scenario: Output folder for a project name
- **WHEN** `studies/config.json` names `"project": "../board/board"` and a `"tran"` study runs without `--output-dir`
- **THEN** its CSV files are written to `board/_spice/data/`, beside `board/board.kicad_sch`

### Requirement: Netlist resolution from project convention
The command SHALL resolve each study's netlist from the schematic the configuration's `project` resolves to (see "Project name in a configuration") and the study's hierarchical path. For a study on the whole design, the netlist SHALL be the `.cir` file with the schematic's base name in the `_spice` sub-folder of the schematic's directory. For a study on a sheet, the netlist SHALL be the file given by the `netlist-export` capability's sheet netlist naming rule (also in `_spice`). A netlist beside the schematic SHALL NOT be used. Resolving the name SHALL NOT require reading the schematic. Before running any study, the command SHALL check that every netlist the selected studies use exists. When any is missing, it SHALL fail without running any study and name each missing netlist on standard error; when an old netlist of the same name exists beside the schematic, the message SHALL also name it as the `netlist-export` capability's "Netlists from before the _spice folder" requires. When two selected studies have different hierarchical paths that resolve to the same netlist name, the command SHALL fail before running any study and name both hierarchical paths.

#### Scenario: Resolve the _spice netlist
- **WHEN** a configuration's `project` is `basic_R_divider.kicad_sch` and `_spice/basic_R_divider.cir` exists in the schematic's directory
- **THEN** the command uses `_spice/basic_R_divider.cir` as the netlist for every study without a hierarchical path

#### Scenario: Resolve a sheet netlist
- **WHEN** a configuration's `project` is `hier.kicad_sch` and a study has `"sheet": "/amp/bias/"`
- **THEN** the command uses `_spice/hier.amp.bias.cir` in `hier.kicad_sch`'s directory as that study's netlist

#### Scenario: Missing _spice netlist
- **WHEN** a configuration's `project` has no corresponding `.cir` file in the `_spice` folder of its directory
- **THEN** the command fails before running any study and identifies the missing netlist on standard error

#### Scenario: Missing netlist with an old netlist beside the schematic
- **WHEN** `_spice/basic_R_divider.cir` does not exist and `basic_R_divider.cir` exists beside `basic_R_divider.kicad_sch`
- **THEN** the command fails before running any study, and the error names both files and says netlists now live in `_spice/` (export again or move the old file)

#### Scenario: Missing sheet netlist
- **WHEN** a selected study has `"sheet": "/amp/"` and `_spice/hier.amp.cir` does not exist
- **THEN** the command fails before running any study and names `_spice/hier.amp.cir` on standard error

#### Scenario: Only selected studies' netlists are required
- **WHEN** `--study-id` selects a study on the whole design, and another study in the config is on a sheet whose netlist does not exist
- **THEN** the selected study runs

#### Scenario: Two paths with the same netlist name
- **WHEN** two selected studies have hierarchical paths `/a b/` and `/a_b/`
- **THEN** the command fails before running any study and names both hierarchical paths

#### Scenario: Resolve the netlist of a project name
- **WHEN** a configuration's `project` is `basic_R_divider` and `_spice/basic_R_divider.cir` exists beside `basic_R_divider.kicad_sch`
- **THEN** the command uses `_spice/basic_R_divider.cir` as the netlist for every study without a hierarchical path

#### Scenario: Resolve a sheet netlist of a .kicad_pro project
- **WHEN** a configuration's `project` is `hier.kicad_pro` and a study has `"sheet": "/amp/bias/"`
- **THEN** the command uses `_spice/hier.amp.bias.cir` in `hier.kicad_sch`'s directory as that study's netlist
