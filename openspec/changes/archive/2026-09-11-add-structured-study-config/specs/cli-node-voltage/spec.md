## REMOVED Requirements

### Requirement: Operating-point voltage command
**Reason**: The `op` subcommand's single-node positional-argument contract is replaced by a structured study configuration command that supports multiple studies and probes per invocation.
**Migration**: Replace `kicadspice op <netlist> <node>` invocations with a JSON study configuration file and `kicadspice run [--study <id>] <config.json>`.

### Requirement: Scalar voltage result
**Reason**: A single scalar result is no longer sufficient once one invocation can run multiple studies with multiple probes each.
**Migration**: Read the per-study `probes` result (grouped under the study in text output; nested as `probes: {node: voltage}` in `--json` output).

### Requirement: Actionable command failures
**Reason**: Failures are now classified as config-level (whole-command) or per-study, replacing the single ungrouped failure model.
**Migration**: See the new "Config-level validation failures" and "Per-study execution and failure isolation" requirements.

## ADDED Requirements

### Requirement: Structured study configuration command
The CLI SHALL provide a `run` subcommand that accepts a strict-JSON study configuration file as a positional argument. The configuration SHALL declare a `project` (a `.kicad_sch` path) and a `studies` list where each study has a unique `id`, a `name`, a `type`, and a `probes` list of node names. The command SHALL accept an optional `--study <id>` flag; when given, only the matching study SHALL run; when omitted, every study in the configuration SHALL run.

#### Scenario: Run every study in a configuration
- **WHEN** a user runs `kicadspice run config.json` with a configuration containing one or more studies
- **THEN** the command runs each study and reports each study's outcome

#### Scenario: Run a single selected study
- **WHEN** a user runs `kicadspice run --study <id> config.json` and `<id>` matches a study in the configuration
- **THEN** the command runs only that study and reports its outcome

#### Scenario: Only operating-point studies are supported
- **WHEN** a study's `type` is not `"op"`
- **THEN** the command fails before running any study and identifies the unsupported type on standard error

### Requirement: Netlist resolution from project convention
The command SHALL resolve a configuration's `project` schematic path to a netlist by looking for a `.cir` file with the same base name in the same directory.

#### Scenario: Resolve a sibling netlist
- **WHEN** a configuration's `project` is `basic_R_divider.kicad_sch` and `basic_R_divider.cir` exists alongside it
- **THEN** the command uses `basic_R_divider.cir` as the netlist for every study in the configuration

#### Scenario: Missing sibling netlist
- **WHEN** a configuration's `project` has no corresponding `.cir` file in its directory
- **THEN** the command fails before running any study and identifies the missing netlist on standard error

### Requirement: Per-study execution and failure isolation
Each requested study SHALL run and report independently of the others: a failure in one study (an operating-point simulation failure, or a probed node absent from the results) SHALL NOT prevent other requested studies from running and reporting their own outcome. The command SHALL exit with a nonzero status if any requested study failed.

#### Scenario: One study fails, others still report
- **WHEN** a configuration has multiple studies and one study's probe is absent from its operating-point results while the other studies succeed
- **THEN** the command reports a successful outcome for each succeeding study, an error outcome for the failing study, and exits with a nonzero status

### Requirement: Config-level validation failures
The command SHALL fail before running any study, exit with a nonzero status, and write an actionable diagnostic to standard error when: the configuration file cannot be parsed as JSON; a required field (`project`, `studies`, a study's `id`, `type`, or `probes`) is missing; two studies share the same `id`; the `project`'s netlist cannot be resolved; a `--study` value does not match any study's `id`; or a study's `type` is unsupported.

#### Scenario: Unknown --study id
- **WHEN** a user runs `kicadspice run --study <id> config.json` and no study in the configuration has that `id`
- **THEN** the command fails before running any study and identifies the unmatched id on standard error

#### Scenario: Duplicate study ids
- **WHEN** a configuration contains two or more studies with the same `id`
- **THEN** the command fails before running any study and identifies the duplicate id on standard error

### Requirement: Text and JSON study result output
By default, the command SHALL write one grouped, human-readable section per executed study to standard output, identifying the study and each probed node's voltage in volts, or an error message if the study failed. When invoked with `--json`, the command SHALL instead write a single JSON document to standard output containing one entry per executed study with its `id`, `name`, a `status` of `"ok"` or `"error"`, and either a `probes` object mapping node name to voltage or an `error` message.

#### Scenario: Default text output for a successful study
- **WHEN** a study with probe `/Vout` succeeds
- **THEN** standard output identifies the study and reports `/Vout`'s voltage in volts

#### Scenario: JSON output for mixed outcomes
- **WHEN** `kicadspice run --json config.json` runs a configuration where one study succeeds and another fails
- **THEN** standard output is a single JSON document with one entry per study, the successful study's entry containing a `probes` map, and the failed study's entry containing an `error` message
