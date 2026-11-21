## MODIFIED Requirements

### Requirement: Structured study configuration command
The CLI SHALL provide a `run` subcommand that accepts a strict-JSON study configuration file as a positional argument. The configuration SHALL declare a `project` (a `.kicad_sch` path) and a `studies` list where each study has a unique `id`, a `name`, a `type`, and a `probes` object with optional `voltage` (net names) and `current` (current probe entries) lists, or, in the older form, a list of net names read as voltage probes (see the `current-probing` capability). Study names need not be unique. A study MAY carry a `description`; the command SHALL accept it whatever its value and SHALL NOT use it. A study whose `type` is `"tran"` SHALL additionally declare an `analysis` object with transient timing parameters. The command SHALL accept an optional `--study <name>` flag; when given, every study whose `name` equals `<name>` exactly SHALL run, in configuration order. The command SHALL accept an optional `--study-id <id>` flag; when given, only the study whose `id` equals `<id>` SHALL run. `--study` and `--study-id` SHALL NOT be given together. When neither is given, every study in the configuration SHALL run. The command SHALL accept an optional `--output-dir <dir>` flag naming the directory where study output artifacts (such as transient waveform CSV files) are written; when omitted, output artifacts SHALL be written to the configuration file's directory.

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

#### Scenario: Only operating-point studies are supported
- **WHEN** a study's `type` is neither `"op"` nor `"tran"`
- **THEN** the command fails before running any study and identifies the unsupported type on standard error

### Requirement: Config-level validation failures
The command SHALL fail before running any study, exit with a nonzero status, and write an actionable diagnostic to standard error when: the configuration file cannot be parsed as JSON; a required field (`project`, `studies`, a study's `id`, `type`, or `probes`) is missing; a `"tran"` study is missing its `analysis` object or the `analysis` object is missing `tstep` or `tstop`; two studies share the same `id`; the `project`'s netlist cannot be resolved; a `--study` value does not match any study's `name`; a `--study-id` value does not match any study's `id`; a study's `type` is unsupported; a study's `probes` is neither a list of non-empty strings nor an object whose only keys are `voltage` and `current`, each a list of non-empty strings; or a study's `parameters` entry is not an object, lacks a non-empty `ref`, has none of `value`, `params`, `dc` and `ac` (in any case), has a `value`, `dc` or `ac` (in any case) that is not a non-empty string, or has a `params` that is not a non-empty object of non-empty string names to non-empty string settings. Validation of `parameters` SHALL be structural only and SHALL NOT check element types, parameter names or setting values.

#### Scenario: Unknown --study name
- **WHEN** a user runs `kicadspice run --study <name> config.json` and no study in the configuration has that `name`
- **THEN** the command fails before running any study and identifies the unmatched name on standard error

#### Scenario: Unknown --study id
- **WHEN** a user runs `kicadspice run --study-id <id> config.json` and no study in the configuration has that `id`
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

#### Scenario: Malformed probes
- **WHEN** a study's `probes` is `{"current": "R1"}` or `{"power": ["R1"]}`
- **THEN** the command fails before running any study and identifies the study and the offending `probes` key on standard error

#### Scenario: Malformed parameters entry
- **WHEN** a study's `parameters` list contains an entry that is not an object, lacks `ref`, or has none of `value`, `params`, `dc` and `ac`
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

#### Scenario: Malformed dc or ac
- **WHEN** a study's `parameters` entry has a `dc` or `ac` that is empty or not a string
- **THEN** the command fails before running any study and identifies the malformed `parameters` entry on standard error

### Requirement: Text and JSON study result output
By default, the command SHALL write one grouped, human-readable section per executed study to standard output. Each section SHALL begin with the header line `== <name> (<type>) ==`, using the study's `name` and `type` and not its `id`. For a successful `"op"` study, the section SHALL list each probed node's voltage in volts, then each probed current, labelled `I(<entry>)`, in amperes. For a successful `"tran"` study, the section SHALL list the CSV file path written for each probe, voltages first, then currents labelled `I(<entry>)`. For a failed study, the section SHALL report an error message. When invoked with `--json`, the command SHALL instead write a single JSON document to standard output containing one entry per executed study with its `id`, `name`, a `status` of `"ok"` or `"error"`, and either: for a successful `"op"` study, a `probes` object with a `voltage` object mapping each probed node name to its voltage and a `current` object mapping each current probe entry, as the config spells it, to its current in amperes; for a successful `"tran"` study, a `probes` object of the same shape mapping each probe to the written CSV file path; or, for a failed study, an `error` message.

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

#### Scenario: JSON output for mixed outcomes
- **WHEN** `kicadspice run --json config.json` runs a configuration where one study succeeds and another fails
- **THEN** standard output is a single JSON document with one entry per study, each with its `id` and `name`, the successful study's entry containing a `probes` object with `voltage` and `current` maps, and the failed study's entry containing an `error` message

### Requirement: Transient analysis waveform CSV output
When a `"tran"` study runs, the command SHALL perform one transient simulation using the study's `analysis` parameters (`tstep`, `tstop`, and optionally `tstart` and `uic`) and, for each of the study's `probes`, write one CSV file containing the probe's waveform: a header row of `time,<probe>` (where `<probe>` is the net name for a voltage probe and `I(<entry>)` for a current probe) followed by one row per simulation time point with the elapsed time and the probe's value. Each CSV file SHALL be named `<kebab-name>_<type>_<sanitized-probe>.csv`, written to the effective output directory (the `--output-dir` value, or the configuration file's directory when `--output-dir` is omitted), where:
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
- **WHEN** a user runs `kicadspice run config.json` without `--output-dir` and a `"tran"` study succeeds
- **THEN** the command writes that study's CSV files into the same directory as `config.json`

#### Scenario: Output directory overridden by --output-dir
- **WHEN** a user runs `kicadspice run --output-dir <dir> config.json` and a `"tran"` study succeeds
- **THEN** the command writes that study's CSV files into `<dir>`

#### Scenario: Probed node absent from transient results
- **WHEN** a `"tran"` study's probe is absent from the transient simulation results
- **THEN** the command reports an error outcome for that study, writes no CSV file for it, and other requested studies still run and report their own outcome
