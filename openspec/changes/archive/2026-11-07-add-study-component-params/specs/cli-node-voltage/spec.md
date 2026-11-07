## MODIFIED Requirements

### Requirement: Per-study component value overrides
Each study MAY declare a `parameters` list. Each entry SHALL be an object with a `ref` (a component reference expected to exist in the resolved netlist, e.g. `R1`, `XRV1`) and at least one of `value` (the value to set on that component, e.g. `47k`) and `params` (an object mapping parameter names to the setting for each, e.g. `{"POS": "0.3"}`). Before running a study's analysis, the command SHALL apply that study's `parameters` entries, in order, to a private copy of the resolved netlist; within an entry, `value` SHALL be applied first, then each item of `params` in the order listed. Which combinations an element supports (value only, value and params, or params only) SHALL be determined by the netlist editing layer, and the command SHALL NOT impose its own rules about element types, parameter names or setting values. A `parameters` entry whose `ref` does not match any component in the netlist, a setting the netlist editing layer refuses to apply, or a setting that makes the simulation fail SHALL cause that study to fail and report an error, isolated from other requested studies, consistent with per-study execution and failure isolation. The reported error SHALL identify the `ref` and, where applicable, the parameter name, and SHALL include the underlying reason given by the netlist editing layer or the simulator unaltered.

#### Scenario: Override a component's value before running a study
- **WHEN** a study declares `parameters: [{"ref": "R1", "value": "100k"}]`
- **THEN** the command applies that override to `R1` before running the study's analysis, and the study's results reflect the overridden value

#### Scenario: Set a component's parameters
- **WHEN** a study declares `parameters: [{"ref": "XRV1", "params": {"POS": "0.3"}}]` against a netlist containing `XRV1` defined by `R` and `POS`
- **THEN** the command sets `POS` to `0.3` on `XRV1` before running the study's analysis, and the study's results reflect the new setting

#### Scenario: Value and params in one entry
- **WHEN** an entry has both `value` and `params` for a component that supports both
- **THEN** both are applied, `value` first, and the study's results reflect both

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

### Requirement: Config-level validation failures
The command SHALL fail before running any study, exit with a nonzero status, and write an actionable diagnostic to standard error when: the configuration file cannot be parsed as JSON; a required field (`project`, `studies`, a study's `id`, `type`, or `probes`) is missing; a `"tran"` study is missing its `analysis` object or the `analysis` object is missing `tstep` or `tstop`; two studies share the same `id`; the `project`'s netlist cannot be resolved; a `--study` value does not match any study's `id`; a study's `type` is unsupported; or a study's `parameters` entry is not an object, lacks a non-empty `ref`, has neither `value` nor `params`, has a `value` that is not a non-empty string, or has a `params` that is not a non-empty object of non-empty string names to non-empty string settings. Validation of `parameters` SHALL be structural only and SHALL NOT check element types, parameter names or setting values.

#### Scenario: Unknown --study id
- **WHEN** a user runs `kicadspice run --study <id> config.json` and no study in the configuration has that `id`
- **THEN** the command fails before running any study and identifies the unmatched id on standard error

#### Scenario: Duplicate study ids
- **WHEN** a configuration contains two or more studies with the same `id`
- **THEN** the command fails before running any study and identifies the duplicate id on standard error

#### Scenario: Tran study missing analysis parameters
- **WHEN** a study's `type` is `"tran"` and its `analysis` object is missing or lacks `tstep` or `tstop`
- **THEN** the command fails before running any study and identifies the missing analysis parameter on standard error

#### Scenario: Malformed parameters entry
- **WHEN** a study's `parameters` list contains an entry that is not an object, lacks `ref`, or has neither `value` nor `params`
- **THEN** the command fails before running any study and identifies the malformed `parameters` entry on standard error

#### Scenario: Malformed params
- **WHEN** a study's `parameters` entry has a `params` that is a list, is empty, or maps a name to a non-string setting
- **THEN** the command fails before running any study and identifies the malformed `parameters` entry on standard error

#### Scenario: Params only is accepted
- **WHEN** a study's `parameters` entry has a `ref` and a well-formed `params` but no `value`
- **THEN** configuration validation accepts the entry
