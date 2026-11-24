## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: Per-study execution and failure isolation
Each requested study SHALL run and report independently of the others: a failure in one study (a netlist that cannot be loaded or edited for the study, an operating-point or transient simulation failure, a probed node or current absent from the results, a current probe entry that names no element or an element or terminal that cannot be probed, a `parameters` entry whose `ref` is absent from the netlist or whose `value` cannot be applied, or a `parameters` entry whose `model` is absent from the netlist or whose `params` cannot be applied) SHALL NOT prevent other requested studies from running and reporting their own outcome. The command SHALL exit with a nonzero status if any requested study failed.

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
The command SHALL fail before running any study, exit with a nonzero status, and write an actionable diagnostic to standard error when: the configuration file cannot be parsed as JSON; a required field (`project`, `studies`, a study's `id`, `type`, or `probes`) is missing; a `"tran"` study is missing its `analysis` object or the `analysis` object is missing `tstep` or `tstop`; two studies share the same `id`; the `project`'s netlist cannot be resolved; a `--study` value does not match any study's `name`; a `--study-id` value does not match any study's `id`; a study's `type` is unsupported; a study's `probes` is neither a list of non-empty strings nor an object whose only keys are `voltage` and `current`, each a list of non-empty strings; or a study's `parameters` entry is not an object, has both a `ref` and a `model`, has neither a non-empty string `ref` nor a non-empty string `model`, has none of `value`, `params`, `dc` and `ac` (in any case), has a `value`, `dc` or `ac` (in any case) that is not a non-empty string, has a `params` that is not a non-empty object of non-empty string names to non-empty string settings, or has a `model` together with a `value`, `dc` or `ac` (in any case) or without `params`. Validation of `parameters` SHALL be structural only and SHALL NOT check element types, whether a model exists, parameter names or setting values.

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

#### Scenario: Malformed dc or ac
- **WHEN** a study's `parameters` entry has a `dc` or `ac` that is empty or not a string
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

### Requirement: Per-study component value overrides
Each study MAY declare a `parameters` list. Each entry SHALL be a component entry or a model entry (see model parameter overrides). A component entry SHALL be an object with a `ref` (a component reference expected to exist in the resolved netlist, e.g. `R1`, `XRV1`, `V1`) and at least one of `value` (the value to set on that component, e.g. `47k`), `params` (an object mapping parameter names to the setting for each, e.g. `{"POS": "0.3"}`), `dc` (the DC value to set on a voltage or current source, e.g. `5`) and `ac` (the AC magnitude to set on a voltage or current source, e.g. `1`). The keys `dc` and `ac` SHALL be matched case-insensitively (`DC`, `Dc`, `dc` are equivalent); if an entry spells the same key in more than one case, the one listed last SHALL take effect. Before running a study's analysis, the command SHALL apply that study's `parameters` entries, component and model entries alike, in order, to a private copy of the resolved netlist; within an entry, `value` SHALL be applied first, then `dc`, then `ac`, then each item of `params` in the order listed. Which combinations an element supports (including whether it accepts `dc` and `ac`) SHALL be determined by the netlist editing layer, and the command SHALL NOT impose its own rules about element types, parameter names or setting values. A `parameters` entry whose `ref` does not match any component in the netlist, a setting the netlist editing layer refuses to apply, or a setting that makes the simulation fail SHALL cause that study to fail and report an error, isolated from other requested studies, consistent with per-study execution and failure isolation. The reported error SHALL identify the `ref` and, where applicable, the parameter name (`dc` and `ac` count as parameter names), and SHALL include the underlying reason given by the netlist editing layer or the simulator unaltered.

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
