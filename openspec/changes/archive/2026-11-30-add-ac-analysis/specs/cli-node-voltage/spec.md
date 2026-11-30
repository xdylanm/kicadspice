## ADDED Requirements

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
- **WHEN** `kicadspice run config.json` runs two `"ac"` studies named `Bode`, with `id`s `a1` and `b2`, that both probe `/out`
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

## MODIFIED Requirements

### Requirement: Structured study configuration command
The CLI SHALL provide a `run` subcommand that accepts a strict-JSON study configuration file as a positional argument. The configuration SHALL declare a `project` (a `.kicad_sch` path) and a `studies` list where each study has a unique `id`, a `name`, a `type`, and a `probes` object with optional `voltage` (net names) and `current` (current probe entries) lists, or, in the older form, a list of net names read as voltage probes (see the `current-probing` capability). Study names need not be unique. A diagnostic about one study's content SHALL name the study by its `name`, even when another study has the same name, and SHALL NOT name it by its `id`; a diagnostic about duplicate ids names the id. A study MAY carry a `description`; the command SHALL accept it whatever its value and SHALL NOT use it. A study's `type` SHALL be `"op"`, `"tran"` or `"ac"`. A study whose `type` is `"tran"` SHALL additionally declare an `analysis` object with transient timing parameters. A study whose `type` is `"ac"` SHALL additionally declare an `analysis` object with `variation`, `points`, `fstart` and `fstop` (see "AC analysis value validation"). The command SHALL accept an optional `--study <name>` flag; when given, every study whose `name` equals `<name>` exactly SHALL run, in configuration order. The command SHALL accept an optional `--study-id <id>` flag; when given, only the study whose `id` equals `<id>` SHALL run. `--study` and `--study-id` SHALL NOT be given together. When neither is given, every study in the configuration SHALL run. The command SHALL accept an optional `--output-dir <dir>` flag naming the directory where study output artifacts (such as transient waveform and AC response CSV files) are written; when omitted, output artifacts SHALL be written to the configuration file's directory.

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

#### Scenario: Only operating-point studies are supported
- **WHEN** a study's `type` is none of `"op"`, `"tran"` and `"ac"`
- **THEN** the command fails before running any study and identifies the unsupported type on standard error

### Requirement: Per-study execution and failure isolation
Each requested study SHALL run and report independently of the others: a failure in one study (a netlist that cannot be loaded or edited for the study, an operating-point, transient or AC simulation failure, a probed node or current absent from the results, a current probe entry that names no element or an element or terminal that cannot be probed, a `parameters` entry whose `ref` is absent from the netlist or whose `value` cannot be applied, or a `parameters` entry whose `model` is absent from the netlist or whose `params` cannot be applied) SHALL NOT prevent other requested studies from running and reporting their own outcome. The command SHALL exit with a nonzero status if any requested study failed.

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

### Requirement: Config-level validation failures
The command SHALL fail before running any study, exit with a nonzero status, and write an actionable diagnostic to standard error when: the configuration file cannot be parsed as JSON; a required field (`project`, `studies`, a study's `id`, `type`, or `probes`) is missing; a `"tran"` study is missing its `analysis` object or the `analysis` object is missing `tstep` or `tstop`; an `"ac"` study is missing its `analysis` object or the `analysis` object is missing `variation`, `points`, `fstart` or `fstop`; two studies share the same `id`; the `project`'s netlist cannot be resolved; a `--study` value does not match any study's `name`; a `--study-id` value does not match any study's `id`; a study's `type` is unsupported; a study's `probes` is neither a list of non-empty strings nor an object whose only keys are `voltage` and `current`, each a list of non-empty strings; or a study's `parameters` entry is not an object, has both a `ref` and a `model`, has neither a non-empty string `ref` nor a non-empty string `model`, has none of `value`, `params`, `dc` and `ac` (in any case), has a `value` or `dc` (in any case) that is not a non-empty string, has an `ac` (in any case) that is neither a non-empty string nor an object with a non-empty string `mag`, an optional non-empty string `phase` and no other key, has a `params` that is not a non-empty object of non-empty string names to non-empty string settings, or has a `model` together with a `value`, `dc` or `ac` (in any case) or without `params`. Validation of `parameters` SHALL be structural only and SHALL NOT check element types, whether a model exists, parameter names or setting values.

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

#### Scenario: AC study missing analysis parameters
- **WHEN** a study's `type` is `"ac"` and its `analysis` object is missing or lacks `variation`, `points`, `fstart` or `fstop`
- **THEN** the command fails before running any study and identifies the study and the missing analysis parameter on standard error

#### Scenario: Malformed probes
- **WHEN** a study's `probes` is `{"current": "R1"}` or `{"power": ["R1"]}`
- **THEN** the command fails before running any study and identifies the study and the offending `probes` key on standard error

#### Scenario: Malformed parameters entry
- **WHEN** a study's `parameters` list contains an entry that is not an object, has neither `ref` nor `model`, or has none of `value`, `params`, `dc` and `ac`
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
- **WHEN** `kicadspice run --json config.json` runs a successful `"ac"` study with probe `/out`
- **THEN** that study's entry has `status` `ok` and `probes.voltage["/out"]` equal to the written CSV file path

#### Scenario: JSON output for mixed outcomes
- **WHEN** `kicadspice run --json config.json` runs a configuration where one study succeeds and another fails
- **THEN** standard output is a single JSON document with one entry per study, each with its `id` and `name`, the successful study's entry containing a `probes` object with `voltage` and `current` maps, and the failed study's entry containing an `error` message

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

### Requirement: Relative library paths resolve against the netlist directory
Every op, tran and ac study run, from `kicadspice run` and from the web UI, SHALL resolve a relative path in the netlist's `.include` or `.lib` statements against the directory that contains the resolved netlist. This SHALL hold whether or not the study declares harness `sources`. Absolute paths SHALL resolve unchanged. The run's working files SHALL NOT be written into the netlist's directory.

When the simulator can't find an included or library file, the study SHALL fail with an error outcome that names each missing file and the directory relative paths were resolved against. The error SHALL say how to fix it: place the file in that directory, or reference it by an absolute path or KiCad project variable in the schematic and re-export the netlist. The simulator's own output SHALL also be included.

#### Scenario: Relative include beside the netlist
- **WHEN** the netlist contains `.include "jellybean.lib"` and `jellybean.lib` is in the same directory as the netlist
- **THEN** an op study, a tran study and an ac study each run successfully and report their probes

#### Scenario: Relative include with harness sources
- **WHEN** the netlist contains a relative `.include` of a file beside it and the study declares `sources`
- **THEN** the study runs successfully and reports its probes

#### Scenario: Relative include in a subdirectory
- **WHEN** the netlist contains `.include "models/local.lib"` and `models/local.lib` exists under the netlist's directory
- **THEN** the study runs successfully

#### Scenario: No files written beside the netlist
- **WHEN** a study with a relative include runs successfully
- **THEN** no new file has been created in the netlist's directory

#### Scenario: Missing library reported by name
- **WHEN** the netlist contains `.include "missing.lib"` and no such file exists in the netlist's directory
- **THEN** the study reports an error outcome that names `missing.lib` and the netlist's directory, explains how to make the file available, and includes the simulator's output; other requested studies still run
