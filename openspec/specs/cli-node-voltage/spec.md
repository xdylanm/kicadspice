# cli-node-voltage Specification

## Purpose

Allow command-line users to obtain a named node's DC operating-point voltage from a SPICE circuit netlist.
## Requirements
### Requirement: Structured study configuration command
The CLI SHALL provide a `run` subcommand that accepts a strict-JSON study configuration file as a positional argument. The configuration SHALL declare a `project` (the project name, which names the root schematic; see "Project name in a configuration") and a `studies` list where each study has a unique `id`, a `name`, a `type`, and a `probes` object with optional `voltage` (net names) and `current` (current probe entries) lists, or, in the older form, a list of net names read as voltage probes (see the `current-probing` capability). Study names need not be unique. A diagnostic about one study's content SHALL name the study by its `name`, even when another study has the same name, and SHALL NOT name it by its `id`; a diagnostic about duplicate ids names the id. A study MAY carry a `description`; the command SHALL accept it whatever its value and SHALL NOT use it. A study's `type` SHALL be `"op"`, `"tran"` or `"ac"`. A study whose `type` is `"tran"` SHALL additionally declare an `analysis` object with transient timing parameters. A study whose `type` is `"ac"` SHALL additionally declare an `analysis` object with `variation`, `points`, `fstart` and `fstop` (see "AC analysis value validation"). The command SHALL accept an optional `--study <name>` flag; when given, every study whose `name` equals `<name>` exactly SHALL run, in configuration order. The command SHALL accept an optional `--study-id <id>` flag; when given, only the study whose `id` equals `<id>` SHALL run. `--study` and `--study-id` SHALL NOT be given together. When neither is given, every study in the configuration SHALL run. The command SHALL accept an optional `--output-dir <dir>` flag naming the directory where study output artifacts (such as transient waveform and AC response CSV files) are written; when omitted, output artifacts SHALL be written to the default output directory, `_spice/data/` in the directory of the schematic the configuration's `project` resolves to, which the command SHALL create (with `_spice/`) when it does not exist. The default output directory SHALL be created only when the command reaches the point of running studies, not when it fails before running any. `--output-dir` SHALL override the default; the directory it names SHALL be created when missing, as before, and no `_spice` folder SHALL be created for it.

#### Scenario: Run every study in a configuration
- **WHEN** a user runs `spiceanalyst run config.json` with a configuration containing one or more studies
- **THEN** the command runs each study and reports each study's outcome

#### Scenario: Run studies selected by name
- **WHEN** a user runs `spiceanalyst run --study "Operating point" config.json` and exactly one study is named `Operating point`
- **THEN** the command runs only that study and reports its outcome

#### Scenario: Name shared by several studies
- **WHEN** a user runs `spiceanalyst run --study Check config.json` and two studies are named `Check`
- **THEN** the command runs both studies, in configuration order, and reports each outcome

#### Scenario: Run a single selected study
- **WHEN** a user runs `spiceanalyst run --study-id k7q2m9xd config.json` and a study has `id` `k7q2m9xd`
- **THEN** the command runs only that study and reports its outcome

#### Scenario: --study and --study-id together
- **WHEN** a user runs `spiceanalyst run --study Check --study-id k7q2m9xd config.json`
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
- **WHEN** a user runs `spiceanalyst run config.json`, `config.json` names `"project": "basic_R_divider.kicad_sch"`, and a `"tran"` study succeeds
- **THEN** its CSV files are written to `_spice/data/` in the schematic's directory, which is created if missing

#### Scenario: Config in another folder
- **WHEN** `studies/config.json` names `"project": "../board/board.kicad_sch"` and a `"tran"` study runs without `--output-dir`
- **THEN** its CSV files are written to `board/_spice/data/`, beside that project's netlists, and no `_spice` folder is created in `studies/`

#### Scenario: --output-dir overrides the default
- **WHEN** a user runs `spiceanalyst run --output-dir out config.json`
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

### Requirement: Per-study execution and failure isolation
Each requested study SHALL run and report independently of the others: a failure in one study (a netlist that cannot be loaded or edited for the study, an operating-point, transient or AC simulation failure, a probed node or current absent from the results, a current probe entry that names no element or an element or terminal that cannot be probed, a `parameters` entry whose `ref` is absent from the netlist or whose `value` cannot be applied, a `parameters` entry whose `model` is absent from the netlist or whose `params` cannot be applied, or a `.param` entry whose `value` cannot be applied or makes the simulation fail) SHALL NOT prevent other requested studies from running and reporting their own outcome. The command SHALL exit with a nonzero status if any requested study failed.

#### Scenario: One study fails, others still report
- **WHEN** a configuration has multiple studies and one study's probe is absent from its operating-point results while the other studies succeed
- **THEN** the command reports a successful outcome for each succeeding study, an error outcome for the failing study, and exits with a nonzero status

#### Scenario: Current probe cannot be resolved
- **WHEN** one study probes current `XU1`, a subcircuit instance, and another study's probes all resolve
- **THEN** the first study reports an error outcome naming `XU1`, the other study reports its results, and the command exits with a nonzero status

#### Scenario: Netlist cannot be loaded for a study
- **WHEN** the resolved netlist contains a construct the netlist editor cannot read
- **THEN** the command reports an error outcome for each requested study identifying the problem, and exits with a nonzero status

#### Scenario: Simulator failure reported with its output
- **WHEN** the simulator exits unsuccessfully or produces no result file for a study
- **THEN** the command reports an error outcome for that study that includes the simulator's own output where available, and other requested studies still run and report their own outcome

#### Scenario: AC study fails, others still report
- **WHEN** an `"ac"` study fails in the simulator and an `"op"` study in the same configuration succeeds
- **THEN** the command reports the `"ac"` study's error with the simulator's output, reports the `"op"` study's values, and exits with a nonzero status

#### Scenario: Failing .param entry isolated to one study
- **WHEN** one study declares `{"param": "R_base", "value": "{undefined_name*2}"}` against the `param_divider` asset and another study in the same configuration has no `.param` entry
- **THEN** the first study reports an error that includes the simulator's output, the other study reports its results, and the command exits with a nonzero status

### Requirement: Config-level validation failures
The command SHALL fail before running any study, exit with a nonzero status, and write an actionable diagnostic to standard error when: the configuration file cannot be parsed as JSON; a required field (`project`, `studies`, a study's `id`, `type`, or `probes`) is missing; a `"tran"` study is missing its `analysis` object or the `analysis` object is missing `tstep` or `tstop`; an `"ac"` study is missing its `analysis` object or the `analysis` object is missing `variation`, `points`, `fstart` or `fstop`; two studies share the same `id`; the `project`'s netlist cannot be resolved; a `--study` value does not match any study's `name`; a `--study-id` value does not match any study's `id`; a study's `type` is unsupported; a study's `probes` is neither a list of non-empty strings nor an object whose only keys are `voltage` and `current`, each a list of non-empty strings; or a study's `parameters` entry is not an object, has more than one of `ref`, `model` and `param`, has none of a non-empty string `ref`, a non-empty string `model` and a non-empty string `param`, has none of `value`, `params`, `dc` and `ac` (in any case), has a `value` or `dc` (in any case) that is not a non-empty string, has an `ac` (in any case) that is neither a non-empty string nor an object with a non-empty string `mag`, an optional non-empty string `phase` and no other key, has a `params` that is not a non-empty object of non-empty string names to non-empty string settings, has a `model` together with a `value`, `dc` or `ac` (in any case) or without `params`, or has a `param` together with `params`, `dc` or `ac` (in any case) or without a `value` that is a non-empty string. Validation of `parameters` SHALL be structural only and SHALL NOT check element types, whether a model or `.param` exists, parameter names or setting values.

#### Scenario: Unknown --study name
- **WHEN** a user runs `spiceanalyst run --study <name> config.json` and no study in the configuration has that `name`
- **THEN** the command fails before running any study and identifies the unmatched name on standard error

#### Scenario: Unknown --study id
- **WHEN** a user runs `spiceanalyst run --study-id <id> config.json` and no study in the configuration has that `id`
- **THEN** the command fails before running any study and identifies the unmatched id on standard error

#### Scenario: Duplicate study ids
- **WHEN** a configuration contains two or more studies with the same `id`
- **THEN** the command fails before running any study and identifies the duplicate id on standard error

#### Scenario: Duplicate study names accepted
- **WHEN** a configuration contains two studies with different `id`s and the same `name`
- **THEN** configuration validation accepts it

#### Scenario: Tran study missing analysis parameters
- **WHEN** a study's `type` is `"tran"` and its `analysis` object is missing or lacks `tstep` or `tstop`
- **THEN** the command fails before running any study and identifies the missing analysis parameter on standard error

#### Scenario: AC study missing analysis parameters
- **WHEN** a study's `type` is `"ac"` and its `analysis` object is missing or lacks `variation`, `points`, `fstart` or `fstop`
- **THEN** the command fails before running any study and identifies the study and the missing analysis parameter on standard error

#### Scenario: Malformed probes
- **WHEN** a study's `probes` is `{"current": "R1"}` or `{"power": ["R1"]}`
- **THEN** the command fails before running any study and identifies the study and the offending `probes` key on standard error

#### Scenario: Malformed parameters entry
- **WHEN** a study's `parameters` list contains an entry that is not an object, has none of `ref`, `model` and `param`, or has none of `value`, `params`, `dc` and `ac`
- **THEN** the command fails before running any study and identifies the malformed `parameters` entry on standard error

#### Scenario: Malformed params
- **WHEN** a study's `parameters` entry has a `params` that is a list, is empty, or maps a name to a non-string setting
- **THEN** the command fails before running any study and identifies the malformed `parameters` entry on standard error

#### Scenario: Params only is accepted
- **WHEN** a study's `parameters` entry has a `ref` and a well-formed `params` but no `value`
- **THEN** configuration validation accepts the entry

#### Scenario: DC or AC only is accepted
- **WHEN** a study's `parameters` entry has a `ref` and a non-empty string `dc` or `ac` but no `value` or `params`
- **THEN** configuration validation accepts the entry

#### Scenario: AC with a phase is accepted
- **WHEN** a study's `parameters` entry is `{"ref": "V1", "ac": {"mag": "1", "phase": "90"}}`
- **THEN** configuration validation accepts the entry

#### Scenario: Malformed dc or ac
- **WHEN** a study's `parameters` entry has a `dc` or `ac` that is empty or not a string, other than an `ac` object of the accepted form
- **THEN** the command fails before running any study and identifies the malformed `parameters` entry on standard error

#### Scenario: Malformed ac object
- **WHEN** a study's `parameters` entry has an `ac` of `{"phase": "90"}`, `{"mag": 1}` or `{"mag": "1", "deg": "90"}`
- **THEN** the command fails before running any study and identifies the malformed `parameters` entry on standard error

#### Scenario: Both ref and model
- **WHEN** a study's `parameters` entry is `{"ref": "ARV1", "model": "__RV1", "params": {"position": "0.2"}}`
- **THEN** the command fails before running any study and identifies the malformed `parameters` entry on standard error

#### Scenario: Model entry with a value or source setting
- **WHEN** a study's `parameters` entry has a `model` and a `value`, `dc` or `DC`
- **THEN** the command fails before running any study and identifies the malformed `parameters` entry on standard error

#### Scenario: Model entry without params
- **WHEN** a study's `parameters` entry is `{"model": "__RV1"}`, or its `params` is `{}`
- **THEN** the command fails before running any study and identifies the malformed `parameters` entry on standard error

#### Scenario: Model entry is accepted without checking the model
- **WHEN** a study's `parameters` entry is `{"model": "__NOPE", "params": {"anything": "1"}}`
- **THEN** configuration validation accepts the entry

#### Scenario: More than one entry kind
- **WHEN** a study's `parameters` entry is `{"param": "n", "ref": "R1", "value": "2"}` or `{"param": "n", "model": "__RV1", "params": {"position": "0.2"}}`
- **THEN** the command fails before running any study and identifies the malformed `parameters` entry on standard error

#### Scenario: Malformed .param entry
- **WHEN** a study's `parameters` entry is `{"param": "n"}`, `{"param": "", "value": "2"}`, `{"param": "n", "value": 2}`, `{"param": "n", "value": ""}`, or `{"param": "n", "value": "2"}` with `params`, `dc`, `DC` or `ac` added
- **THEN** the command fails before running any study and identifies the malformed `parameters` entry on standard error

#### Scenario: .param entry is accepted without checking the netlist
- **WHEN** a study's `parameters` entry is `{"param": "not_in_netlist", "value": "{a*b}"}`
- **THEN** configuration validation accepts the entry

### Requirement: Text and JSON study result output
By default, the command SHALL write one grouped, human-readable section per executed study to standard output. Each section SHALL begin with the header line `== <name> (<type>) ==`, using the study's `name` and `type` and not its `id`. For a successful `"op"` study, the section SHALL list each probed node's voltage in volts, then each probed current, labelled `I(<entry>)`, in amperes. For a successful `"tran"` or `"ac"` study, the section SHALL list the CSV file path written for each probe, voltages first, then currents labelled `I(<entry>)`. For a failed study, the section SHALL report an error message. When invoked with `--json`, the command SHALL instead write a single JSON document to standard output containing one entry per executed study with its `id`, `name`, a `status` of `"ok"` or `"error"`, and either: for a successful `"op"` study, a `probes` object with a `voltage` object mapping each probed node name to its voltage and a `current` object mapping each current probe entry, as the config spells it, to its current in amperes; for a successful `"tran"` or `"ac"` study, a `probes` object of the same shape mapping each probe to the written CSV file path; or, for a failed study, an `error` message.

#### Scenario: Default text output for a successful study
- **WHEN** an `"op"` study named `Operating point` with probe `/Vout` succeeds
- **THEN** standard output has a section headed `== Operating point (op) ==` that reports `/Vout`'s voltage in volts

#### Scenario: Header does not show the id
- **WHEN** a study with `id` `k7q2m9xd`, name `Bias` and type `op` runs
- **THEN** its section header is `== Bias (op) ==` and the text output does not contain `k7q2m9xd`

#### Scenario: Default text output with a current probe
- **WHEN** an `"op"` study with voltage probe `/Vout` and current probe `R1` succeeds
- **THEN** standard output reports `/Vout`'s voltage in volts and then `I(R1)` in amperes

#### Scenario: Default text output for a successful tran study
- **WHEN** a study named `Transient analysis` with type `"tran"` and probe `/Vout` succeeds
- **THEN** standard output has a section headed `== Transient analysis (tran) ==` that reports the CSV file path written for `/Vout`

#### Scenario: Default text output for a successful ac study
- **WHEN** a study named `Bode` with type `"ac"` and probe `/out` succeeds
- **THEN** standard output has a section headed `== Bode (ac) ==` that reports the CSV file path written for `/out`

#### Scenario: JSON output for an ac study
- **WHEN** `spiceanalyst run --json config.json` runs a successful `"ac"` study with probe `/out`
- **THEN** that study's entry has `status` `ok` and `probes.voltage["/out"]` equal to the written CSV file path

#### Scenario: JSON output for mixed outcomes
- **WHEN** `spiceanalyst run --json config.json` runs a configuration where one study succeeds and another fails
- **THEN** standard output is a single JSON document with one entry per study, each with its `id` and `name`, the successful study's entry containing a `probes` object with `voltage` and `current` maps, and the failed study's entry containing an `error` message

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
- **WHEN** `spiceanalyst run config.json` runs two `"tran"` studies named `Check`, with `id`s `a1` and `b2`, that both probe `/out`
- **THEN** the command writes `check_tran__out_a1.csv` and `check_tran__out_b2.csv`, and neither overwrites the other

#### Scenario: No suffix without a clash
- **WHEN** `spiceanalyst run --study-id a1 config.json` runs only the first of those two studies
- **THEN** the command writes `check_tran__out.csv`

#### Scenario: Output directory defaults to _spice/data
- **WHEN** a user runs `spiceanalyst run config.json` without `--output-dir`, `config.json` and its `project` schematic are in the same directory, and a `"tran"` study succeeds
- **THEN** the command writes that study's CSV files into `_spice/data/` in that directory, creating it if needed, and writes no CSV file beside `config.json`

#### Scenario: Output directory overridden by --output-dir
- **WHEN** a user runs `spiceanalyst run --output-dir <dir> config.json` and a `"tran"` study succeeds
- **THEN** the command writes that study's CSV files into `<dir>`

#### Scenario: Probed node absent from transient results
- **WHEN** a `"tran"` study's probe is absent from the transient simulation results
- **THEN** the command reports an error outcome for that study, writes no CSV file for it, and other requested studies still run and report their own outcome

### Requirement: Per-study component value overrides
Each study MAY declare a `parameters` list. Each entry SHALL be a component entry or a model entry (see model parameter overrides). A component entry SHALL be an object with a `ref` (a component reference expected to exist in the resolved netlist, e.g. `R1`, `XRV1`, `V1`) and at least one of `value` (the value to set on that component, e.g. `47k`), `params` (an object mapping parameter names to the setting for each, e.g. `{"POS": "0.3"}`), `dc` (the DC value to set on a voltage or current source, e.g. `5`) and `ac` (the AC magnitude to set on a voltage or current source, e.g. `1`, or an object `{"mag", "phase"}` setting its magnitude and, when given, its phase in degrees, e.g. `{"mag": "1", "phase": "90"}`). The keys `dc` and `ac` SHALL be matched case-insensitively (`DC`, `Dc`, `dc` are equivalent); if an entry spells the same key in more than one case, the one listed last SHALL take effect. Before running a study's analysis, the command SHALL apply that study's `parameters` entries, component and model entries alike, in order, to a private copy of the resolved netlist; within an entry, `value` SHALL be applied first, then `dc`, then `ac`, then each item of `params` in the order listed. An `ac` given as a string SHALL set the magnitude only, leaving any phase already on the line as the netlist editing layer leaves it. Which combinations an element supports (including whether it accepts `dc` and `ac`) SHALL be determined by the netlist editing layer, and the command SHALL NOT impose its own rules about element types, parameter names or setting values. A `parameters` entry whose `ref` does not match any component in the netlist, a setting the netlist editing layer refuses to apply, or a setting that makes the simulation fail SHALL cause that study to fail and report an error, isolated from other requested studies, consistent with per-study execution and failure isolation. The reported error SHALL identify the `ref` and, where applicable, the parameter name (`dc` and `ac` count as parameter names), and SHALL include the underlying reason given by the netlist editing layer or the simulator unaltered.

#### Scenario: Override a component's value before running a study
- **WHEN** a study declares `parameters: [{"ref": "R1", "value": "100k"}]`
- **THEN** the command applies that override to `R1` before running the study's analysis, and the study's results reflect the overridden value

#### Scenario: Set a component's parameters
- **WHEN** a study declares `parameters: [{"ref": "XRV1", "params": {"POS": "0.3"}}]` against a netlist containing `XRV1` defined by `R` and `POS`
- **THEN** the command sets `POS` to `0.3` on `XRV1` before running the study's analysis, and the study's results reflect the new setting

#### Scenario: Value and params in one entry
- **WHEN** an entry has both `value` and `params` for a component that supports both
- **THEN** both are applied, `value` first, and the study's results reflect both

#### Scenario: Set a source's DC and AC values
- **WHEN** a study declares `parameters: [{"ref": "V1", "dc": "5", "ac": "1"}]` against a netlist containing voltage source `V1`
- **THEN** the command sets `V1`'s DC value to `5` and its AC magnitude to `1` before running the study's analysis, and the study's results reflect the DC value

#### Scenario: Set a source's AC phase
- **WHEN** an `"ac"` study declares `parameters: [{"ref": "V1", "ac": {"mag": "1", "phase": "90"}}]` against a netlist containing voltage source `V1`
- **THEN** `V1`'s line in the study's netlist copy has `AC 1 90`, and the study's results reflect a 90° source phase

#### Scenario: Keys are case-insensitive
- **WHEN** a study declares `parameters: [{"ref": "V1", "DC": "5", "Ac": "1"}]`
- **THEN** the entry is treated exactly as `{"ref": "V1", "dc": "5", "ac": "1"}`

#### Scenario: DC on an element that is not a source
- **WHEN** a study's `parameters` entry sets `dc` on `R1`, a resistor
- **THEN** the command reports an error outcome for that study naming `R1` and `dc` and including the netlist editing layer's explanation, and other requested studies still run

#### Scenario: Per-study overrides don't affect other studies
- **WHEN** two studies in the same configuration declare different `parameters` overrides for the same `ref`
- **THEN** each study's analysis uses only its own configured value or parameters, independent of the other study

#### Scenario: Unknown parameter reference isolated to one study
- **WHEN** a study's `parameters` entry has a `ref` that does not exist in the resolved netlist
- **THEN** the command reports an error outcome for that study identifying the unresolvable reference, and other requested studies still run and report their own outcome

#### Scenario: Setting rejected by the netlist editing layer
- **WHEN** a study's `parameters` entry sets a value or parameter the netlist editing layer refuses (for example `value` on an element with no value slot, or an unsupported parameter)
- **THEN** the command reports an error outcome for that study naming the `ref` and parameter and including the editing layer's explanation, and other requested studies still run and report their own outcome

#### Scenario: Setting rejected by the simulator
- **WHEN** a `parameters` setting is applied successfully but the simulator fails to run the study
- **THEN** the command reports an error outcome for that study including the simulator's reported reason, and other requested studies still run and report their own outcome

### Requirement: Per-study model parameter overrides
A `parameters` entry MAY name a `model` instead of a `ref`: a `.model` name defined at the top level of the resolved netlist, for example `__RV1`. A model entry SHALL have a `params` object that maps parameter names to the setting for each, for example `{"position": "0.2"}`. It SHALL NOT have `value`, `dc` or `ac`. Model names SHALL be matched case-insensitively. In the study's private copy of the netlist, the command SHALL apply each item of `params` in the order listed:
- a parameter the model already has SHALL get the new setting;
- any other parameter name SHALL be added to the model.

The command SHALL NOT check parameter names or setting values; whether a setting is accepted SHALL be determined by the netlist editing layer. Models defined only in included libraries or inside subcircuits SHALL NOT be targets. A model entry whose `model` names no top-level model, or a setting the netlist editing layer refuses to apply, SHALL cause that study to fail and report an error, isolated from other requested studies. The reported error SHALL name the model and, where applicable, the parameter, and SHALL include the netlist editing layer's reason unaltered. A setting that makes the simulation fail SHALL be reported as for component overrides.

#### Scenario: Move a potentiometer's wiper
- **WHEN** a study of the `attenuverters` asset declares `parameters: [{"model": "__RV1", "params": {"position": "0.2"}}]`
- **THEN** `__RV1`'s `position` is `0.2` for that study's analysis, and the study's results differ from those of the same study without the entry

#### Scenario: Model name matched in any case
- **WHEN** a study declares `parameters: [{"model": "__rv1", "params": {"position": "0.2"}}]` against a netlist defining `__RV1`
- **THEN** the study's results are the same as with `"model": "__RV1"`

#### Scenario: Add a parameter the model does not list
- **WHEN** a model entry sets a parameter name that the model's card does not have
- **THEN** that parameter is added to the model for the study's analysis, and the command does not reject it

#### Scenario: Model and component entries together
- **WHEN** a study declares `[{"ref": "R1a1", "value": "47k"}, {"model": "__RV1", "params": {"position": "0.2"}}]`
- **THEN** both are applied, in order, before the study's analysis

#### Scenario: Model overrides don't affect other studies
- **WHEN** two studies in the same configuration set different `position` values on `__RV1`
- **THEN** each study's analysis uses only its own setting, and the netlist file on disk is unchanged

#### Scenario: Unknown model isolated to one study
- **WHEN** a study's model entry names `__RV9`, which the netlist does not define
- **THEN** that study reports an error naming `__RV9` that includes the netlist editing layer's reason, and other requested studies still run and report their own outcome

#### Scenario: Model setting rejected by the netlist editing layer
- **WHEN** a model entry sets `position` to `abc def`
- **THEN** that study reports an error naming the model and `position` that includes the netlist editing layer's reason, and other requested studies still run and report their own outcome

### Requirement: Per-study .param overrides
A `parameters` entry MAY name a `param` instead of a `ref` or `model`: the name of a top-level SPICE `.param` variable, for example `R_base`. A `.param` entry SHALL have a `value` holding the variable's value as SPICE text, for example `10k`, `2` or `{n*2}`. It SHALL NOT have `params`, `dc` or `ac`. In the study's private copy of the netlist, the command SHALL apply the entry in its place in the `parameters` list, in order with component and model entries:
- when the netlist defines a top-level `.param` of that name, matched case-insensitively, its value SHALL be replaced and no second definition SHALL be added (when the name is assigned more than once, the assignment that takes effect is replaced);
- otherwise a top-level `.param` assignment of that name and value SHALL be added on a new line: right after the last top-level `.param` line, or, when the netlist has none, right after its title line.

A later entry, of any kind, MAY refer to a variable set or added by an earlier entry, for example `{"ref": "R1", "value": "{n*R_base}"}`. The command SHALL NOT check the name or the value. Whether a value is accepted SHALL be determined by the netlist editing layer, which accepts an expression only in braces (`{n*2}`, not `n*2`). `.param` definitions inside subcircuits or in included libraries SHALL NOT be targets. A value the netlist editing layer refuses to apply SHALL cause that study to fail and report an error, isolated from other requested studies; the error SHALL name the param and SHALL include the netlist editing layer's reason unaltered. A value that makes the simulation fail, for example one that refers to an undefined name, SHALL cause that study to fail as any simulator failure does, with the simulator's own output, isolated from other requested studies. The DUT netlist file on disk SHALL NOT be modified.

#### Scenario: Override an existing .param
- **WHEN** a study of the `param_divider` asset, whose netlist defines `.param n=2`, `.param m=2` and `.param R_base=10k`, with `R1 VCC /Vout {n*R_base}` and `R2 /Vout 0 {m*R_base}` across a 5 V source, declares `parameters: [{"param": "n", "value": "3"}]` and probes `/Vout`
- **THEN** the study reports `/Vout` as 2 V, where the same study without the entry reports 2.5 V

#### Scenario: Name matched in any case
- **WHEN** a study of `param_divider` declares `[{"param": "r_base", "value": "20k"}]`
- **THEN** the netlist's `R_base` takes the value `20k` for that study, with no second `R_base` definition, and the study runs successfully

#### Scenario: Add a new .param and refer to it
- **WHEN** a study of `param_divider` declares `[{"param": "k", "value": "3"}, {"ref": "R2", "value": "{k*R_base}"}]`
- **THEN** a `.param` for `k` is added, `R2` is `30k` for the study's analysis, and the study reports `/Vout` as 3 V

#### Scenario: New .param placed at the top of a netlist without any
- **WHEN** a study of `basic_R_divider`, whose netlist has no `.param`, declares `[{"param": "k", "value": "2"}]`
- **THEN** the study's netlist copy has `.param k=2` on the line right after `.title KiCad schematic`

#### Scenario: New .param placed after the existing ones
- **WHEN** a study of `param_divider` declares `[{"param": "k", "value": "3"}]`
- **THEN** the study's netlist copy has `.param k=3` on the line right after the netlist's last `.param` line

#### Scenario: Sallen-Key Q set by .param overrides
- **WHEN** `"ac"` studies of the `sallen_key_param` asset are run. The asset is a unity-gain Sallen-Key low-pass with `.param R=10k C=10n m=1 n={sqrt(2)}`, input resistor `{m*R}`, second resistor `{R/m}`, feedback capacitor `{n*C}` and ground capacitor `{C/n}`, so f0 = 1/(2πRC) ≈ 1591.5 Hz and Q = n/(m+1/m). The studies are: one without entries, one with `[{"param": "n", "value": "2"}]`, and one with `[{"param": "m", "value": "2"}, {"param": "n", "value": "2"}]`.
- **THEN** at f0 each study's output phase is about −90°, and its magnitude is about 0.707, 1.0 and 0.8 respectively, within a few percent

#### Scenario: .param entries in a harness study
- **WHEN** a study of `param_divider` declares `sources` and `parameters: [{"param": "n", "value": "3"}]`
- **THEN** the harness netlist the simulator runs has `n` set to `3`

#### Scenario: .param overrides don't affect other studies
- **WHEN** two studies in the same configuration set different values for `n`
- **THEN** each study's analysis uses only its own value, and the netlist file on disk is unchanged

#### Scenario: Value rejected by the netlist editing layer
- **WHEN** a study declares `{"param": "n", "value": "n*2"}` (an expression without braces)
- **THEN** that study reports an error naming `n` that includes the netlist editing layer's reason, and other requested studies still run and report their own outcome

#### Scenario: Value that makes the simulation fail
- **WHEN** a study declares `{"param": "R_base", "value": "{undefined_name*2}"}`
- **THEN** that study reports an error that includes the simulator's output, and other requested studies still run and report their own outcome

### Requirement: Study sources config validation
The command SHALL fail before running any study when a study's `sources` field is invalid. It SHALL exit with a nonzero status and write an actionable diagnostic to standard error. The field is invalid when any of the following holds:

- `sources` is present but is not a list.
- An entry is not an object.
- An entry lacks a non-empty `name`.
- An entry lacks a `type` of `"V"`.
- An entry lacks a `nets` list of exactly two names.
- Two sources in one study share a `name`.
- An entry's `AC` is neither a single value nor an object with a `mag`, an optional `phase` and no other key, each a single value.
- An entry's `stimulus` has an unsupported `type`.
- An entry's `stimulus` lacks a required parameter for its type.
- An entry's `stimulus` has a parameter its type does not define.
- A stimulus parameter value is neither a number nor a single SPICE value.
- An earlier optional parameter that has no default value is left unset while a later one is given.
- A `PWL` stimulus lacks a `points` list of at least one `[time, value]` pair.
- A `PWL` point coordinate is neither a number nor a single SPICE value.

#### Scenario: Malformed source entry
- **WHEN** a study's source has a `nets` list with one element
- **THEN** the command fails before running any study and identifies the study and source on standard error

#### Scenario: Malformed AC
- **WHEN** a source's `AC` is `{"mag": "1 2"}`
- **THEN** the command fails before running any study and identifies the study, the source and `AC.mag` on standard error

#### Scenario: Unsupported stimulus type
- **WHEN** a source's `stimulus.type` is `"SAW"`
- **THEN** the command fails before running any study and identifies the unsupported stimulus type on standard error

#### Scenario: Missing stimulus parameter
- **WHEN** a `SIN` stimulus lacks `va`
- **THEN** the command fails before running any study and identifies the missing parameter on standard error

#### Scenario: Invalid stimulus parameter value
- **WHEN** a `PULSE` stimulus declares `v2` as `"5 AC 1"`
- **THEN** the command fails before running any study and identifies the source, the parameter `v2` and its value on standard error

#### Scenario: Malformed PWL points
- **WHEN** a `PWL` stimulus has `points` `[]`, or a point `[1]`
- **THEN** the command fails before running any study and identifies the source and its `points` on standard error

### Requirement: Transient analysis value validation
For a `"tran"` study, each of `analysis.tstep`, `analysis.tstop` and, when present, `analysis.tstart` SHALL be either a JSON number (not a boolean) or a string that the netlist editing layer reads as one bare SPICE value (for example `1u` or `20e-3`); a string that is empty, contains whitespace between parts, contains a line break, or reads as anything other than a single value SHALL be rejected. When present, `analysis.uic` SHALL be `true` or `false`. A violation SHALL make the command fail before running any study, exit with a nonzero status, and write a diagnostic to standard error naming the study and the field with its value. Numeric values SHALL be accepted and rendered into the `.tran` statement exactly as before.

#### Scenario: SPICE value strings accepted
- **WHEN** a `"tran"` study declares `"tstep": "1u"` and `"tstop": "20m"`
- **THEN** the configuration is accepted and the transient analysis uses those values

#### Scenario: Numbers unchanged
- **WHEN** a `"tran"` study declares `"tstep": 1e-6` and `"tstop": 0.02`
- **THEN** the configuration is accepted and the `.tran` statement is the same as before this requirement

#### Scenario: Split value rejected
- **WHEN** a `"tran"` study declares `"tstep": "1 u"`
- **THEN** the command fails before running any study and names the study and `analysis.tstep` on standard error

#### Scenario: Injected line rejected
- **WHEN** a `"tran"` study declares a `tstop` string containing a line break followed by another netlist line
- **THEN** the command fails before running any study and names the study and `analysis.tstop` on standard error

#### Scenario: Non-boolean uic rejected
- **WHEN** a `"tran"` study declares `"uic": "yes"`
- **THEN** the command fails before running any study and names the study and `analysis.uic` on standard error

### Requirement: Relative library paths resolve against the netlist directory
Every op, tran and ac study run, from `spiceanalyst run` and from the web UI, SHALL resolve a relative path in the netlist's `.include` or `.lib` statements against the directory that contains the resolved netlist, which is the project's `_spice` folder. This SHALL hold whether or not the study declares harness `sources`. Absolute paths SHALL resolve unchanged. The run's working files SHALL NOT be written into the netlist's directory (the study's output files in the default output directory `_spice/data/` are not working files). spiceanalyst SHALL NOT create a `lib` folder or copy library files.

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

### Requirement: AC analysis frequency-response CSV output
When an `"ac"` study runs, the command SHALL perform one small-signal AC simulation with the statement `.ac <variation> <points> <fstart> <fstop>` built from the study's `analysis`, and, for each of the study's `probes`, write one CSV file of the probe's complex response. The header row SHALL be `frequency,<probe>_re,<probe>_im`, where `<probe>` is the net name for a voltage probe and `I(<entry>)` for a current probe. It SHALL be followed by one row per simulated frequency, in the simulator's order, holding the frequency in hertz and the real and imaginary parts of the probe's value (volts for a voltage, amperes for a current), at full precision. The command SHALL NOT convert the values to magnitude or phase, and SHALL NOT unwrap phase. Files SHALL be named and placed exactly as `"tran"` CSV files are (see "Transient analysis waveform CSV output"), with `<type>` `ac`, and SHALL share that requirement's clash rule with every other probe of the studies executed in one command. A voltage or current probe absent from the AC results SHALL cause that study to fail, isolated from other requested studies.

A current probe in an `"ac"` study SHALL be a branch current: a voltage source (including a harness source, as `V<name>`), an inductor, or an E or H source. The simulator's AC results hold zero or the DC operating point for any other device current (a resistor, capacitor, B, F, G or current source, diode, or transistor terminal). So a current probe of any other element SHALL cause that study to fail before the simulator runs, isolated from other requested studies. The error SHALL name each such probe as `I(<entry>)`, say that the simulator gives an AC current only for a branch, and suggest adding a 0 V voltage source in series in the schematic and probing its current instead.

#### Scenario: CSV file written per probe
- **WHEN** an `"ac"` study named `Bode` with `analysis` `{"variation": "dec", "points": 10, "fstart": "10", "fstop": "100k"}` and probe `/out` succeeds
- **THEN** the command writes `bode_ac__out.csv` in the effective output directory, with the header `frequency,/out_re,/out_im` and 41 rows from 10 Hz to 100 kHz

#### Scenario: Branch current probe
- **WHEN** an `"ac"` study named `Bode` with harness source `in` probes current `Vin` and succeeds
- **THEN** the command writes `bode_ac_I_Vin_.csv` with the header `frequency,I(Vin)_re,I(Vin)_im` and the source's AC current at each frequency

#### Scenario: Device current probe refused
- **WHEN** an `"ac"` study probes current `R1`, a resistor, and another study in the configuration succeeds
- **THEN** the first study reports an error naming `I(R1)` that explains that only branch currents have an AC response and suggests a 0 V series source, it writes no CSV file, and the other study still runs

#### Scenario: Transistor terminal refused
- **WHEN** an `"ac"` study probes current `Q1:c`
- **THEN** that study reports an error naming `I(Q1:c)`, and the simulator is not run for it

#### Scenario: Values are the raw complex response
- **WHEN** the `rc_lowpass` AC study probes the output with a harness source of `AC 1` on the input
- **THEN** the row at the frequency nearest 1/(2πRC) has `re` and `im` both within 2% of 0.5 and −0.5

#### Scenario: Linear sweep
- **WHEN** an `"ac"` study has `analysis` `{"variation": "lin", "points": 5, "fstart": "1k", "fstop": "5k"}`
- **THEN** each of its CSV files has rows at 1 kHz, 2 kHz, 3 kHz, 4 kHz and 5 kHz

#### Scenario: Probe absent from AC results
- **WHEN** an `"ac"` study's probe is absent from the AC results
- **THEN** the command reports an error outcome for that study, writes no CSV file for it, and other requested studies still run

#### Scenario: Shares the clash rule with tran files
- **WHEN** `spiceanalyst run config.json` runs two `"ac"` studies named `Bode`, with `id`s `a1` and `b2`, that both probe `/out`
- **THEN** the command writes `bode_ac__out_a1.csv` and `bode_ac__out_b2.csv`

### Requirement: AC analysis value validation
An `"ac"` study's `analysis` SHALL have:
- a `variation` of `"dec"`, `"oct"` or `"lin"`;
- a `points` that is a JSON integer of at least 1 (not a boolean);
- an `fstart` and an `fstop`, each a JSON number (not a boolean) or a string that the netlist editing layer reads as one bare SPICE value, by the same rule as the transient analysis values.

`fstop` SHALL be greater than `fstart`. For a `dec` or `oct` sweep, `fstart` SHALL be greater than zero. For a `lin` sweep, `fstart` SHALL NOT be negative. The values SHALL be compared by their numeric value, with SPICE scale suffixes applied, so `"1Meg"` compares as one million. A violation SHALL make the command fail before running any study, exit with a nonzero status, and write a diagnostic to standard error naming the study, the field and its value. Values SHALL be written into the `.ac` statement as given.

#### Scenario: SPICE values accepted
- **WHEN** an `"ac"` study declares `{"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}`
- **THEN** the configuration is accepted and the study runs `.ac dec 20 10 1Meg`

#### Scenario: Unknown variation
- **WHEN** an `"ac"` study declares `"variation": "log"`
- **THEN** the command fails before running any study and names the study, `analysis.variation` and `log` on standard error

#### Scenario: Points not a positive integer
- **WHEN** an `"ac"` study declares `"points"` as `0`, `2.5`, `"20"` or `true`
- **THEN** the command fails before running any study and names the study and `analysis.points` on standard error

#### Scenario: Log sweep from zero
- **WHEN** a `"dec"` study declares `"fstart": 0`
- **THEN** the command fails before running any study and names the study and `analysis.fstart` on standard error

#### Scenario: Linear sweep from zero
- **WHEN** a `"lin"` study declares `"fstart": 0` and `"fstop": "10k"`
- **THEN** the configuration is accepted

#### Scenario: Stop not above start
- **WHEN** an `"ac"` study declares `"fstart": "1Meg"` and `"fstop": "1k"`
- **THEN** the command fails before running any study and names the study and `analysis.fstop` on standard error

#### Scenario: Injected line rejected
- **WHEN** an `"ac"` study declares an `fstop` string containing a line break followed by another netlist line
- **THEN** the command fails before running any study and names the study and `analysis.fstop` on standard error

### Requirement: Study hierarchical path
A study MAY carry a `sheet`: the hierarchical path of the sheet it simulates, as defined by the `netlist-export` capability (e.g. `"/dut/"`). A study without `sheet`, or whose `sheet` is `""` or `"/"`, SHALL simulate the whole design. A `sheet` that is not a string SHALL be a config-level validation failure that names the study. Probes, parameter entries and test harness sources SHALL be checked against, and applied to, the study's own netlist, so net names are relative to the sheet (`/DUT_OUT` for a net labelled `DUT_OUT` in the sheet).

#### Scenario: Study on a sheet
- **WHEN** a config's `project` is `slew.kicad_sch` and a study has `"sheet": "/dut/"` and probes `/DUT_OUT`
- **THEN** the study runs on `slew.dut.cir` and reports `/DUT_OUT`

#### Scenario: Study without a sheet
- **WHEN** a study has no `sheet`
- **THEN** it runs on the whole design's netlist, as before

#### Scenario: Non-string sheet
- **WHEN** a study has `"sheet": 3`
- **THEN** the command fails before running any study with a message naming the study and the `sheet` field

### Requirement: Project name in a configuration
A configuration's `project` SHALL name the project's root schematic in one of three forms, each a path relative to the configuration's directory unless it is absolute:

- **A project name without an extension**, such as `clk_pulse` or `../board/board`: the schematic SHALL be that path with `.kicad_sch` appended. This is the form that documentation and new configurations use.
- **A `.kicad_pro` path**, such as `clk_pulse.kicad_pro`: the schematic SHALL be the `.kicad_sch` file with the same stem in the same folder. The `.kicad_pro` file itself SHALL NOT be required to exist.
- **A `.kicad_sch` path**, such as `clk_pulse.kicad_sch` (the legacy form): the schematic SHALL be that path.

The two extensions SHALL be recognized only in lower case, as KiCad writes them. Any other value, including one that contains a `.`, SHALL be read as a project name: `.kicad_sch` SHALL be appended to the whole value, and no part of it SHALL be replaced. No value SHALL be rejected for its extension. A `project` that is not a string, or is empty or only whitespace, SHALL fail configuration validation, before running any study, with a diagnostic naming the `project` field.

When the value is a project name or a `.kicad_pro` path and its schematic does not exist, every operation that resolves the project SHALL fail with a diagnostic that names the expected schematic and the `project` value. Those operations are running studies, exporting netlists before a run, choosing the default output folder, and the web UI's netlist status and export. The diagnostic SHALL be given before kicad-cli runs, and `spiceanalyst run` SHALL fail before running any study. A legacy `.kicad_sch` value SHALL behave as it did before: no new check of the schematic's existence SHALL be made for it. A configuration SHALL NOT be rewritten to another form when it is loaded or saved.

#### Scenario: Project name
- **WHEN** a configuration in `boards/clk/` names `"project": "clk_pulse"` and `boards/clk/clk_pulse.kicad_sch` exists
- **THEN** the project's schematic is `boards/clk/clk_pulse.kicad_sch`, its netlist is `boards/clk/_spice/clk_pulse.cir`, and `spiceanalyst run --export-netlist` exports that netlist from that schematic

#### Scenario: .kicad_pro path
- **WHEN** a configuration names `"project": "clk_pulse.kicad_pro"` and `clk_pulse.kicad_sch` exists beside it
- **THEN** the project's schematic is `clk_pulse.kicad_sch`, and `spiceanalyst run --export-netlist` exports the netlist without kicad-cli's "Failed to load schematic"

#### Scenario: Legacy .kicad_sch path
- **WHEN** a configuration names `"project": "clk_pulse.kicad_sch"`
- **THEN** the project's schematic is `clk_pulse.kicad_sch`, and every command behaves as it did before this form was called legacy

#### Scenario: Name with a dot
- **WHEN** a configuration names `"project": "amp.v2"`
- **THEN** the project's schematic is `amp.v2.kicad_sch` and its netlist is `_spice/amp.v2.cir`

#### Scenario: Other extension
- **WHEN** a configuration names `"project": "amp.json"` and `amp.json.kicad_sch` does not exist
- **THEN** `spiceanalyst run` fails before running any study, naming `amp.json.kicad_sch` as the missing schematic

#### Scenario: Schematic missing for a project name
- **WHEN** a configuration names `"project": "clk_pulse"` or `"project": "clk_pulse.kicad_pro"` and `clk_pulse.kicad_sch` does not exist
- **THEN** `spiceanalyst run` (with or without `--export-netlist`) fails before running any study and before kicad-cli runs, and the diagnostic names `clk_pulse.kicad_sch` and the `project` value

#### Scenario: Empty project
- **WHEN** a configuration names `"project": ""`, `"project": "  "` or `"project": 5`
- **THEN** configuration validation fails before running any study, and the diagnostic names the `project` field and says it must be a non-empty project name

#### Scenario: Extension in upper case
- **WHEN** a configuration names `"project": "amp.KICAD_PRO"`
- **THEN** the value is read as a project name and its schematic is `amp.KICAD_PRO.kicad_sch`

#### Scenario: Config is not rewritten
- **WHEN** a configuration that names `"project": "amp.kicad_sch"` is loaded and saved in the web UI
- **THEN** the saved file still names `"project": "amp.kicad_sch"`

### Requirement: Configuration file encoding
The command SHALL read a configuration file as UTF-8 on every platform, whatever the system's code page, and SHALL accept a configuration that begins with a UTF-8 byte order mark, ignoring the mark. A configuration file that is not valid UTF-8 SHALL be a config-level validation failure: the command SHALL fail before running any study, exit with a nonzero status and report on standard error that the file is not UTF-8 text.

#### Scenario: Non-ASCII study name
- **WHEN** a configuration saved as UTF-8 has a study named `Sum µ Ω`
- **THEN** the study is reported with the name `Sum µ Ω` on every platform

#### Scenario: Configuration with a byte order mark
- **WHEN** a configuration file begins with the UTF-8 byte order mark `EF BB BF` followed by valid JSON
- **THEN** the configuration is accepted exactly as it would be without the mark

#### Scenario: Configuration that is not UTF-8
- **WHEN** a configuration file contains the byte `0xB5` on its own (a `µ` saved in a Windows code page)
- **THEN** the command fails before running any study and reports on standard error that the config file is not UTF-8 text

### Requirement: Output folder and file errors name the path and cause
When `spiceanalyst run` cannot create the effective output directory, it SHALL print one line to stderr that names the directory and the likely cause, SHALL exit with status 1, SHALL run no study, and SHALL NOT print a traceback. The cause SHALL say, where it can be told from the error: that the drive or a parent folder does not exist; that the path is too long; that a file is in the way of a folder (naming that file); that the name is not a valid Windows path (and, when the name contains a `"`, that a backslash just before a closing quote passes the quote as part of the path, so the trailing backslash should be left off); or that permission is denied.

When a study cannot write one of its output files (a probe CSV, or a sweep's Parquet, CSV or sidecar file), that study SHALL fail with an error that names the file and the likely cause, SHALL NOT print a traceback, and the other selected studies SHALL still run. A folder where the output file goes SHALL be reported as a folder. On Windows, a file that another program holds open without sharing (as Excel does) SHALL be reported as open in another program (such as Excel), with a hint to close it there and run again; a file whose writing is refused by its permissions SHALL be reported as permission denied; when spiceanalyst cannot tell which of the two it is, it SHALL say the file is probably open in another program. A read-only file SHALL be reported as read-only. A write that fails part way through a sweep SHALL fail that study in the same way.

#### Scenario: Output folder on a drive that does not exist
- **WHEN** a user runs `spiceanalyst run --output-dir Q:\x config.json` on Windows and drive `Q:` does not exist
- **THEN** stderr has one line naming `Q:\x` and saying `Q:\` does not exist, the exit status is 1, no study runs, and no traceback is printed

#### Scenario: Quote in the output folder name
- **WHEN** the output directory arrives as `C:\out dir"` (typed as `--output-dir "C:\out dir\"`)
- **THEN** stderr has one line naming `C:\out dir"`, saying it is not a valid Windows path and to leave off the backslash before the closing quote, and the exit status is 1 with no traceback

#### Scenario: A file is in the way of the output folder
- **WHEN** `--output-dir` names a path below a regular file
- **THEN** stderr has one line naming the output directory and the regular file, saying that file is not a folder, and the exit status is 1 with no traceback

#### Scenario: Output CSV open in another program
- **WHEN** a `"tran"` study's CSV file in the output directory is open in a program that locks it, on Windows
- **THEN** that study's error names the CSV file and says it is open in another program and to close it there, the other studies still run and write their output, and the exit status is 1 with no traceback

#### Scenario: Output file writable only by others
- **WHEN** a study's CSV file exists on Windows, is not read-only, is not open in another program, and its permissions refuse writing
- **THEN** that study's error names the CSV file and says permission is denied

### Requirement: ngspice working folder too long on Windows
When ngspice cannot be started on Windows because its working directory (the directory of the resolved netlist, the project's `_spice` folder) is longer than Windows allows for a program's working folder (258 characters), the study SHALL fail with an error that names the folder, gives its length and the limit, says the project path is too long for ngspice on Windows, and says to move the project to a shorter path. This SHALL apply to every op, tran and ac study run, from `spiceanalyst run` and from the web UI, and the error SHALL reach the web UI and the MCP server as the study's error. Relative `.include` and `.lib` paths SHALL still resolve against the netlist's directory (see "Relative library paths resolve against the netlist directory").

#### Scenario: Project folder at 279 characters
- **WHEN** a study runs on Windows for a project whose `_spice` folder path is longer than 258 characters
- **THEN** the study's error says the project path is too long for ngspice on Windows, names the `_spice` folder with its length and the 258-character limit, and says to move the project to a shorter path, instead of "[WinError 267] The directory name is invalid"

### Requirement: Minimum ngspice version
When `spiceanalyst run` runs studies with an ngspice older than 47, it SHALL print one warning line to standard error, naming the version found, the executable's path and the 47 minimum, and SHALL run the studies as usual. The warning SHALL be printed once per command, before the studies run, however many studies and sweep points there are, and SHALL NOT change the results on standard output (including `--json`) or the exit status. The version SHALL be read from the `** ngspice-<version>` line that `ngspice -v` prints, whatever its exit status, and remembered per executable, by its path, modification time and size, for as long as the spiceanalyst process runs. When the version can't be read (`ngspice -v` can't be run, does not answer within 10 seconds or prints no such line), there SHALL be no warning and the studies SHALL run as usual. A check that doesn't answer in time SHALL be stopped together with the programs it started, also when ngspice is run through a wrapper script. On Windows, where `ngspice.exe` is a GUI program that opens a window and doesn't answer `-v`, the version SHALL be read from an `ngspice_con.exe` in the same folder; when there is none, `ngspice.exe` SHALL NOT be run for its version, which then can't be read.

When ngspice can't be found, the error SHALL name 47 as the minimum version.

#### Scenario: Old ngspice, study succeeds
- **WHEN** ngspice is version 44 and `spiceanalyst run --json study.json` runs a study that works with it
- **THEN** stderr has one warning naming 44 and 47, standard output is the same JSON document as without the warning, and the exit status is 0

#### Scenario: Old ngspice, study fails
- **WHEN** ngspice is version 44 and a study fails because it needs 47
- **THEN** stderr has the warning, and the study's error is reported as usual

#### Scenario: One warning for a sweep
- **WHEN** ngspice is version 44 and a sweep of several points runs with several jobs
- **THEN** the warning is printed once and `ngspice -v` is run once

#### Scenario: Version can't be read
- **WHEN** `ngspice -v` can't be run or prints no version
- **THEN** there is no warning and the study runs as usual

#### Scenario: Wrapper script that hangs
- **WHEN** `NGSPICE_EXE` names a script that starts a program which never answers `-v`
- **THEN** after about 10 seconds both are stopped, there is no warning, and the study runs

#### Scenario: Only the Windows GUI build
- **WHEN** ngspice is `ngspice.exe` on Windows with no `ngspice_con.exe` beside it
- **THEN** it is not run for its version, and there is no warning

#### Scenario: ngspice not found
- **WHEN** no ngspice is on `PATH` and `NGSPICE_EXE` is unset
- **THEN** each study's error says that ngspice 47 or later is needed and how to point to it

### Requirement: Simulation time limit
An ngspice run of a study, or of one point of a sweep, SHALL be stopped after 300 seconds, together with the programs it started, also when ngspice is run through a wrapper script. The study or point SHALL then fail promptly with an error that says the simulation timed out and gives the limit, with the simulator's output where available. Files that the stopped programs still hold open for a moment SHALL NOT replace this error with another. This SHALL apply to runs from the command line, the web UI and the MCP server.

#### Scenario: ngspice runs too long behind a wrapper script
- **WHEN** `NGSPICE_EXE` names a script that starts a program which is still running after 300 seconds
- **THEN** both are stopped, and the study fails with an error saying that ngspice timed out after 300 s

#### Scenario: Interrupted from the keyboard
- **WHEN** the user presses Ctrl+C while `spiceanalyst run` waits for ngspice, running one simulation at a time
- **THEN** ngspice and the programs it started are stopped and the command ends, without waiting for the simulation to finish; on Linux and macOS, where Ctrl+C reaches those programs too, one that ignores it can keep running when the wrapper script that started it has already ended

