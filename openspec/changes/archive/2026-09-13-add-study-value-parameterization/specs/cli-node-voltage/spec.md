## ADDED Requirements

### Requirement: Per-study component value overrides
Each study MAY declare a `parameters` list. Each entry SHALL be an object with a `ref` (a component reference expected to exist in the resolved netlist, e.g. `R1`) and a `value` (the value to set on that component, e.g. `47k`). Before running a study's analysis, the command SHALL apply that study's `parameters` entries, in order, to a private copy of the resolved netlist by setting each named component's value. A `parameters` entry whose `ref` does not match any component in the netlist SHALL cause that study to fail and report an error, isolated from other requested studies, consistent with per-study execution and failure isolation.

#### Scenario: Override a component's value before running a study
- **WHEN** a study declares `parameters: [{"ref": "R1", "value": "100k"}]`
- **THEN** the command applies that override to `R1` before running the study's analysis, and the study's results reflect the overridden value

#### Scenario: Per-study overrides don't affect other studies
- **WHEN** two studies in the same configuration declare different `parameters` overrides for the same `ref`
- **THEN** each study's analysis uses only its own configured value, independent of the other study

#### Scenario: Unknown parameter reference isolated to one study
- **WHEN** a study's `parameters` entry has a `ref` that does not exist in the resolved netlist
- **THEN** the command reports an error outcome for that study identifying the unresolvable reference, and other requested studies still run and report their own outcome

## MODIFIED Requirements

### Requirement: Per-study execution and failure isolation
Each requested study SHALL run and report independently of the others: a failure in one study (an operating-point simulation failure, a probed node absent from the results, or a `parameters` entry whose `ref` is absent from the netlist) SHALL NOT prevent other requested studies from running and reporting their own outcome. The command SHALL exit with a nonzero status if any requested study failed.

#### Scenario: One study fails, others still report
- **WHEN** a configuration has multiple studies and one study's probe is absent from its operating-point results while the other studies succeed
- **THEN** the command reports a successful outcome for each succeeding study, an error outcome for the failing study, and exits with a nonzero status

### Requirement: Config-level validation failures
The command SHALL fail before running any study, exit with a nonzero status, and write an actionable diagnostic to standard error when: the configuration file cannot be parsed as JSON; a required field (`project`, `studies`, a study's `id`, `type`, or `probes`) is missing; a `"tran"` study is missing its `analysis` object or the `analysis` object is missing `tstep` or `tstop`; two studies share the same `id`; the `project`'s netlist cannot be resolved; a `--study` value does not match any study's `id`; a study's `type` is unsupported; or a study's `parameters` entry is not an object, or is missing a non-empty `ref` or `value`.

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
- **WHEN** a study's `parameters` list contains an entry that is not an object, or is missing `ref` or `value`
- **THEN** the command fails before running any study and identifies the malformed `parameters` entry on standard error
