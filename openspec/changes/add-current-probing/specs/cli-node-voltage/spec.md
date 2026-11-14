## MODIFIED Requirements

### Requirement: Structured study configuration command
The CLI SHALL provide a `run` subcommand that accepts a strict-JSON study configuration file as a positional argument. The configuration SHALL declare a `project` (a `.kicad_sch` path) and a `studies` list where each study has a unique `id`, a `name`, a `type`, and a `probes` object with optional `voltage` (net names) and `current` (current probe entries) lists, or, in the older form, a list of net names read as voltage probes (see the `current-probing` capability). A study whose `type` is `"tran"` SHALL additionally declare an `analysis` object with transient timing parameters. The command SHALL accept an optional `--study <id>` flag; when given, only the matching study SHALL run; when omitted, every study in the configuration SHALL run. The command SHALL accept an optional `--output-dir <dir>` flag naming the directory where study output artifacts (such as transient waveform CSV files) are written; when omitted, output artifacts SHALL be written to the configuration file's directory.

#### Scenario: Run every study in a configuration
- **WHEN** a user runs `kicadspice run config.json` with a configuration containing one or more studies
- **THEN** the command runs each study and reports each study's outcome

#### Scenario: Run a single selected study
- **WHEN** a user runs `kicadspice run --study <id> config.json` and `<id>` matches a study in the configuration
- **THEN** the command runs only that study and reports its outcome

#### Scenario: Only operating-point studies are supported
- **WHEN** a study's `type` is neither `"op"` nor `"tran"`
- **THEN** the command fails before running any study and identifies the unsupported type on standard error

### Requirement: Per-study execution and failure isolation
Each requested study SHALL run and report independently of the others: a failure in one study (a netlist that cannot be loaded or edited for the study, an operating-point or transient simulation failure, a probed node or current absent from the results, a current probe entry that names no element or an element or terminal that cannot be probed, or a `parameters` entry whose `ref` is absent from the netlist or whose `value` cannot be applied) SHALL NOT prevent other requested studies from running and reporting their own outcome. The command SHALL exit with a nonzero status if any requested study failed.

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

### Requirement: Config-level validation failures
The command SHALL fail before running any study, exit with a nonzero status, and write an actionable diagnostic to standard error when: the configuration file cannot be parsed as JSON; a required field (`project`, `studies`, a study's `id`, `type`, or `probes`) is missing; a `"tran"` study is missing its `analysis` object or the `analysis` object is missing `tstep` or `tstop`; two studies share the same `id`; the `project`'s netlist cannot be resolved; a `--study` value does not match any study's `id`; a study's `type` is unsupported; a study's `probes` is neither a list of non-empty strings nor an object whose only keys are `voltage` and `current`, each a list of non-empty strings; or a study's `parameters` entry is not an object, lacks a non-empty `ref`, has none of `value`, `params`, `dc` and `ac` (in any case), has a `value`, `dc` or `ac` (in any case) that is not a non-empty string, or has a `params` that is not a non-empty object of non-empty string names to non-empty string settings. Validation of `parameters` SHALL be structural only and SHALL NOT check element types, parameter names or setting values.

#### Scenario: Unknown --study id
- **WHEN** a user runs `kicadspice run --study <id> config.json` and no study in the configuration has that `id`
- **THEN** the command fails before running any study and identifies the unmatched id on standard error

#### Scenario: Duplicate study ids
- **WHEN** a configuration contains two or more studies with the same `id`
- **THEN** the command fails before running any study and identifies the duplicate id on standard error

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
By default, the command SHALL write one grouped, human-readable section per executed study to standard output. For a successful `"op"` study, the section SHALL identify the study and list each probed node's voltage in volts, then each probed current, labelled `I(<entry>)`, in amperes. For a successful `"tran"` study, the section SHALL identify the study and list the CSV file path written for each probe, voltages first, then currents labelled `I(<entry>)`. For a failed study, the section SHALL report an error message. When invoked with `--json`, the command SHALL instead write a single JSON document to standard output containing one entry per executed study with its `id`, `name`, a `status` of `"ok"` or `"error"`, and either: for a successful `"op"` study, a `probes` object with a `voltage` object mapping each probed node name to its voltage and a `current` object mapping each current probe entry, as the config spells it, to its current in amperes; for a successful `"tran"` study, a `probes` object of the same shape mapping each probe to the written CSV file path; or, for a failed study, an `error` message.

#### Scenario: Default text output for a successful study
- **WHEN** a study with probe `/Vout` succeeds
- **THEN** standard output identifies the study and reports `/Vout`'s voltage in volts

#### Scenario: Default text output with a current probe
- **WHEN** an `"op"` study with voltage probe `/Vout` and current probe `R1` succeeds
- **THEN** standard output reports `/Vout`'s voltage in volts and then `I(R1)` in amperes

#### Scenario: Default text output for a successful tran study
- **WHEN** a study with type `"tran"` and probe `/Vout` succeeds
- **THEN** standard output identifies the study and reports the CSV file path written for `/Vout`

#### Scenario: JSON output for mixed outcomes
- **WHEN** `kicadspice run --json config.json` runs a configuration where one study succeeds and another fails
- **THEN** standard output is a single JSON document with one entry per study, the successful study's entry containing a `probes` object with `voltage` and `current` maps, and the failed study's entry containing an `error` message

### Requirement: Transient analysis waveform CSV output
When a `"tran"` study runs, the command SHALL perform one transient simulation using the study's `analysis` parameters (`tstep`, `tstop`, and optionally `tstart` and `uic`) and, for each of the study's `probes`, write one CSV file containing the probe's waveform: a header row of `time,<probe>` (where `<probe>` is the net name for a voltage probe and `I(<entry>)` for a current probe) followed by one row per simulation time point with the elapsed time and the probe's value. Each CSV file SHALL be named `<study-id>.<sanitized-probe>.csv`, written to the effective output directory (the `--output-dir` value, or the configuration file's directory when `--output-dir` is omitted), where `<sanitized-probe>` is that `<probe>` with every `/` or other filesystem-unsafe character replaced with `_`. A voltage or current probe absent from the transient simulation results SHALL cause that study to fail, isolated from other requested studies, consistent with per-study execution and failure isolation.

#### Scenario: CSV file written per probe
- **WHEN** a `"tran"` study with `id` `"tran"` and probe `/Vout` succeeds
- **THEN** the command writes a CSV file named `tran._Vout.csv` in the effective output directory, with a header row `time,/Vout` followed by one row per simulation time point

#### Scenario: CSV file for a current probe
- **WHEN** a `"tran"` study with `id` `"tran"` and current probe `Q1:c` succeeds
- **THEN** the command writes `tran.I_Q1_c_.csv` in the effective output directory, with a header row `time,I(Q1:c)` followed by one row per simulation time point in amperes

#### Scenario: Output directory defaults to the configuration file's directory
- **WHEN** a user runs `kicadspice run config.json` without `--output-dir` and a `"tran"` study succeeds
- **THEN** the command writes that study's CSV files into the same directory as `config.json`

#### Scenario: Output directory overridden by --output-dir
- **WHEN** a user runs `kicadspice run --output-dir <dir> config.json` and a `"tran"` study succeeds
- **THEN** the command writes that study's CSV files into `<dir>`

#### Scenario: Probed node absent from transient results
- **WHEN** a `"tran"` study's probe is absent from the transient simulation results
- **THEN** the command reports an error outcome for that study, writes no CSV file for it, and other requested studies still run and report their own outcome
