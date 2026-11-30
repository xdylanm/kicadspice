## ADDED Requirements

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

## MODIFIED Requirements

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
