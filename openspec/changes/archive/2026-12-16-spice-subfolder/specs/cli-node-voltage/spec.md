## MODIFIED Requirements

### Requirement: Structured study configuration command
The CLI SHALL provide a `run` subcommand that accepts a strict-JSON study configuration file as a positional argument. The configuration SHALL declare a `project` (a `.kicad_sch` path) and a `studies` list where each study has a unique `id`, a `name`, a `type`, and a `probes` object with optional `voltage` (net names) and `current` (current probe entries) lists, or, in the older form, a list of net names read as voltage probes (see the `current-probing` capability). Study names need not be unique. A diagnostic about one study's content SHALL name the study by its `name`, even when another study has the same name, and SHALL NOT name it by its `id`; a diagnostic about duplicate ids names the id. A study MAY carry a `description`; the command SHALL accept it whatever its value and SHALL NOT use it. A study's `type` SHALL be `"op"`, `"tran"` or `"ac"`. A study whose `type` is `"tran"` SHALL additionally declare an `analysis` object with transient timing parameters. A study whose `type` is `"ac"` SHALL additionally declare an `analysis` object with `variation`, `points`, `fstart` and `fstop` (see "AC analysis value validation"). The command SHALL accept an optional `--study <name>` flag; when given, every study whose `name` equals `<name>` exactly SHALL run, in configuration order. The command SHALL accept an optional `--study-id <id>` flag; when given, only the study whose `id` equals `<id>` SHALL run. `--study` and `--study-id` SHALL NOT be given together. When neither is given, every study in the configuration SHALL run. The command SHALL accept an optional `--output-dir <dir>` flag naming the directory where study output artifacts (such as transient waveform and AC response CSV files) are written; when omitted, output artifacts SHALL be written to the default output directory, `_spice/data/` in the directory of the configuration's resolved `project` schematic, which the command SHALL create (with `_spice/`) when it does not exist. The default output directory SHALL be created only when the command reaches the point of running studies, not when it fails before running any. `--output-dir` SHALL override the default; the directory it names SHALL be created when missing, as before, and no `_spice` folder SHALL be created for it.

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

### Requirement: Netlist resolution from project convention
The command SHALL resolve each study's netlist from the configuration's `project` schematic path and the study's hierarchical path. For a study on the whole design, the netlist SHALL be the `.cir` file with the schematic's base name in the `_spice` sub-folder of the schematic's directory. For a study on a sheet, the netlist SHALL be the file given by the `netlist-export` capability's sheet netlist naming rule (also in `_spice`). A netlist beside the schematic SHALL NOT be used. Resolving the name SHALL NOT require reading the schematic. Before running any study, the command SHALL check that every netlist the selected studies use exists. When any is missing, it SHALL fail without running any study and name each missing netlist on standard error; when an old netlist of the same name exists beside the schematic, the message SHALL also name it as the `netlist-export` capability's "Netlists from before the _spice folder" requires. When two selected studies have different hierarchical paths that resolve to the same netlist name, the command SHALL fail before running any study and name both hierarchical paths.

#### Scenario: Resolve a sibling netlist
- **WHEN** a configuration's `project` is `basic_R_divider.kicad_sch` and `_spice/basic_R_divider.cir` exists in the schematic's directory
- **THEN** the command uses `_spice/basic_R_divider.cir` as the netlist for every study without a hierarchical path

#### Scenario: Resolve a sheet netlist
- **WHEN** a configuration's `project` is `hier.kicad_sch` and a study has `"sheet": "/amp/bias/"`
- **THEN** the command uses `_spice/hier.amp.bias.cir` in `hier.kicad_sch`'s directory as that study's netlist

#### Scenario: Missing sibling netlist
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

### Requirement: Transient analysis waveform CSV output
When a `"tran"` study runs, the command SHALL perform one transient simulation using the study's `analysis` parameters (`tstep`, `tstop`, and optionally `tstart` and `uic`) and, for each of the study's `probes`, write one CSV file containing the probe's waveform: a header row of `time,<probe>` (where `<probe>` is the net name for a voltage probe and `I(<entry>)` for a current probe) followed by one row per simulation time point with the elapsed time and the probe's value. Each CSV file SHALL be named `<kebab-name>_<type>_<sanitized-probe>.csv`, written to the effective output directory (the `--output-dir` value, or the default output directory `_spice/data/` in the project schematic's directory when `--output-dir` is omitted), where:
- `<kebab-name>` is the study's `name` lowercased, with every run of characters other than `a`–`z` and `0`–`9` replaced by a single `-`, and leading and trailing `-` removed; when that leaves nothing, the study's `id` with `<sanitized-probe>`'s character rule applied is used instead;
- `<type>` is the study's `type`;
- `<sanitized-probe>` is that `<probe>` with every `/` or other filesystem-unsafe character replaced with `_`.

When two or more probes of the studies executed in one command would get the same file name, each of them SHALL instead be named `<kebab-name>_<type>_<sanitized-probe>_<id>.csv`, using its study's `id` (sanitized the same way), so that no file written by the command overwrites another. A voltage or current probe absent from the transient simulation results SHALL cause that study to fail, isolated from other requested studies, consistent with per-study execution and failure isolation.

#### Scenario: CSV file written per probe
- **WHEN** a `"tran"` study named `Transient analysis` with probe `/Vout` succeeds
- **THEN** the command writes a CSV file named `transient-analysis_tran__Vout.csv` in the effective output directory, with a header row `time,/Vout` followed by one row per simulation time point

#### Scenario: CSV file for a current probe
- **WHEN** a `"tran"` study named `Step response` with current probe `Q1:c` succeeds
- **THEN** the command writes `step-response_tran_I_Q1_c_.csv` in the effective output directory, with a header row `time,I(Q1:c)` followed by one row per simulation time point in amperes

#### Scenario: Name with punctuation
- **WHEN** a `"tran"` study named `  Clock / 10 MHz!` with probe `/clk` succeeds
- **THEN** the command writes `clock-10-mhz_tran__clk.csv`

#### Scenario: Name with no letters or digits
- **WHEN** a `"tran"` study with `id` `t1` and name `***` with probe `/out` succeeds
- **THEN** the command writes `t1_tran__out.csv`

#### Scenario: Same name and probe in two studies
- **WHEN** `kicadspice run config.json` runs two `"tran"` studies named `Check`, with `id`s `a1` and `b2`, that both probe `/out`
- **THEN** the command writes `check_tran__out_a1.csv` and `check_tran__out_b2.csv`, and neither overwrites the other

#### Scenario: No suffix without a clash
- **WHEN** `kicadspice run --study-id a1 config.json` runs only the first of those two studies
- **THEN** the command writes `check_tran__out.csv`

#### Scenario: Output directory defaults to the configuration file's directory
- **WHEN** a user runs `kicadspice run config.json` without `--output-dir`, `config.json` and its `project` schematic are in the same directory, and a `"tran"` study succeeds
- **THEN** the command writes that study's CSV files into `_spice/data/` in that directory, creating it if needed, and writes no CSV file beside `config.json`

#### Scenario: Output directory overridden by --output-dir
- **WHEN** a user runs `kicadspice run --output-dir <dir> config.json` and a `"tran"` study succeeds
- **THEN** the command writes that study's CSV files into `<dir>`

#### Scenario: Probed node absent from transient results
- **WHEN** a `"tran"` study's probe is absent from the transient simulation results
- **THEN** the command reports an error outcome for that study, writes no CSV file for it, and other requested studies still run and report their own outcome

### Requirement: Relative library paths resolve against the netlist directory
Every op, tran and ac study run, from `kicadspice run` and from the web UI, SHALL resolve a relative path in the netlist's `.include` or `.lib` statements against the directory that contains the resolved netlist, which is the project's `_spice` folder. This SHALL hold whether or not the study declares harness `sources`. Absolute paths SHALL resolve unchanged. The run's working files SHALL NOT be written into the netlist's directory (the study's output files in the default output directory `_spice/data/` are not working files). kicadspice SHALL NOT create a `lib` folder or copy library files.

When the simulator can't find an included or library file, the study SHALL fail with an error outcome that names each missing file and the directory relative paths were resolved against. The error SHALL say how to fix it: put the file in that directory or its `lib/` sub-folder (for example `_spice/lib/`) and reference it relative to the netlist's directory (for example `lib/<file>`), or reference it by an absolute path or KiCad path variable in the schematic's `Sim.Library` field and re-export the netlist. The simulator's own output SHALL also be included.

#### Scenario: Relative include beside the netlist
- **WHEN** the netlist `_spice/<name>.cir` contains `.include "jellybean.lib"` and `jellybean.lib` is in `_spice/`
- **THEN** an op study, a tran study and an ac study each run successfully and report their probes

#### Scenario: Relative include with harness sources
- **WHEN** the netlist contains a relative `.include` of a file in its directory and the study declares `sources`
- **THEN** the study runs successfully and reports its probes

#### Scenario: Relative include in a subdirectory
- **WHEN** the netlist `_spice/<name>.cir` contains `.include "lib/local.lib"` and `_spice/lib/local.lib` exists
- **THEN** the study runs successfully

#### Scenario: Relative include in a nested subdirectory
- **WHEN** the netlist contains `.include "lib/models/local.lib"` and `_spice/lib/models/local.lib` exists
- **THEN** the study runs successfully

#### Scenario: Relative include is not resolved beside the schematic
- **WHEN** the netlist `_spice/<name>.cir` contains `.include "local.lib"` and `local.lib` exists only beside the schematic, not in `_spice/`
- **THEN** the study reports the missing-library error naming `local.lib` and the `_spice` folder

#### Scenario: No files written beside the netlist
- **WHEN** a study with a relative include runs successfully
- **THEN** no new file has been created in the netlist's directory, apart from the study's output files in the default output directory `_spice/data/`

#### Scenario: Missing library reported by name
- **WHEN** the netlist contains `.include "missing.lib"` and no such file exists in the netlist's directory
- **THEN** the study reports an error outcome that names `missing.lib` and the netlist's `_spice` directory, suggests the `lib/` sub-folder of that directory, an absolute path or a KiCad path variable, and includes the simulator's output; other requested studies still run
