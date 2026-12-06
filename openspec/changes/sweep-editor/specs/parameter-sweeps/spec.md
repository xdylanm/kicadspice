## ADDED Requirements

### Requirement: Disabled sweep axes
An axis with `"enabled": false` SHALL be left out of the study's points: its targets SHALL keep the values the study's `parameters` give them, it SHALL add no factor to the study's point count (including for the 100-point limit), and its targets SHALL have no columns in the Parquet table, the `op` CSV, the sidecar's columns and point values, or the summaries. The sidecar's `sweep` SHALL still record the axis as configured. When every axis of a study's sweep is disabled, the study SHALL run as if it had no `sweep`, with or without `--sweep`.

#### Scenario: Disabled axis left out
- **WHEN** a study's sweep has an enabled axis on `.param` `a` with `"values": [1, 2]` and a disabled axis on `.param` `b` with `"values": [10, 20, 30]`, the study's `parameters` set `b` to `5`, and the user runs with `--sweep`
- **THEN** the study runs 2 points, both with `b` = 5, and the Parquet table has columns `point`, `a` and the probe columns, but no `b`

#### Scenario: Disabled axis not counted for the limit
- **WHEN** a study's sweep has an enabled axis of 11 values and a disabled axis of 11 values, and the user runs with `--sweep`
- **THEN** the study runs its 11 points without needing `--force-sweep`

#### Scenario: All axes disabled
- **WHEN** every axis of a study's sweep is disabled and the user runs with `--sweep`
- **THEN** the study runs once with its `parameters` and writes the same files as without a `sweep`

## MODIFIED Requirements

### Requirement: Sweep study field
A study MAY declare a `sweep`: a non-empty list of axes. The study's points SHALL be the outer product of its enabled axes (see "Disabled sweep axes"), with the first axis outermost, numbered from 0 in that order. Each axis SHALL be an object with a non-empty `targets` list, an optional boolean `enabled` (default `true`), and exactly one way of generating values:
- `start`, `stop` and `step`: the values start, start+step, start+2·step, … up to and including `stop` (a value within 1e-9·|step| of `stop` counts as reaching it);
- `start`, `stop` and `num`, with an optional `scale` of `"lin"` (the default) or `"log"`: `num` values from `start` to `stop` inclusive, spaced evenly, or for `"log"` spaced evenly in logarithm;
- `values`: a non-empty list. On an axis with one target each item SHALL be that target's value. On an axis with several targets each item SHALL be a list holding one value per target, in target order, so the targets move together.

`start`, `stop` and `step` SHALL each be a JSON number (not a boolean) or a string that reads as one SPICE number (for example `"10k"`). A generated value SHALL be written to the netlist as a decimal number with up to 12 significant digits. A `values` item SHALL be a JSON number (not a boolean) or a non-empty single-line string, and SHALL be written to the netlist as given.

#### Scenario: Nested axes form an outer product
- **WHEN** a study's `sweep` has an axis on `.param` `a` with `"values": [1, 2]` and an axis on `.param` `b` with `"values": [10, 20, 30]`
- **THEN** the study has 6 points, in the order (1,10), (1,20), (1,30), (2,10), (2,20), (2,30)

#### Scenario: Range with step reaches stop
- **WHEN** an axis has `"start": 0, "stop": 1, "step": 0.1`
- **THEN** it generates 11 values from 0 to 1 inclusive

#### Scenario: Log range
- **WHEN** an axis has `"start": "1k", "stop": "1Meg", "num": 4, "scale": "log"`
- **THEN** it generates 1000, 10000, 100000 and 1000000

#### Scenario: Zipped tuples
- **WHEN** an axis has targets `.param` `a`, `b` and `c` and `"values": [[1, 2, 3], [4, 5, 6]]`
- **THEN** the study has 2 points: a=1, b=2, c=3, then a=4, b=5, c=6

#### Scenario: Expression values pass through
- **WHEN** an axis on `.param` `R2` has `"values": ["{R}", "{2*R}"]`
- **THEN** each point's netlist sets `R2` to exactly that text

### Requirement: Sweep validation
The command SHALL validate every study's `sweep` as part of config validation, whether or not `--sweep` is given, and SHALL fail before running any study, exit with a nonzero status and write a diagnostic naming the study to standard error when:
- `sweep` is not a non-empty list, or an axis is not an object;
- an axis has no non-empty `targets` list, or a target is not one of the target forms;
- an axis has an `enabled` that is not a boolean;
- an axis has none, or more than one, of the value forms (`step`, `num`, `values`), or has `step` or `num` without both `start` and `stop`, or has `start` or `stop` with `values`;
- an axis with more than one target uses `step` or `num`;
- `start`, `stop` or `step` is not a number or a single SPICE number; `step` is zero or points away from `stop`; `num` is not an integer of at least 2; `scale` is neither `"lin"` nor `"log"`, or is given without `num`; or a `"log"` range has a `start` or `stop` that is zero, or the two have opposite signs;
- a `values` item is not a number or a non-empty single-line string, or, on an axis with several targets, is not a list as long as `targets`;
- two targets in the sweep have the same column name, or a column name is `point`, `time` or `frequency`.

A disabled axis SHALL be validated in the same way as an enabled one, and its targets' column names SHALL count towards these clashes.

A target that names a `ref`, `model` or `.param` that is absent from the netlist SHALL be reported as that study's error when it runs, not as a config failure.

#### Scenario: Range on a zipped axis rejected
- **WHEN** an axis has two targets and `"start": 0, "stop": 1, "num": 5`
- **THEN** the command fails before running any study and the diagnostic names the study and says that an axis with several targets needs `values`

#### Scenario: Tuple of the wrong length rejected
- **WHEN** an axis has three targets and a `values` item `[1, 2]`
- **THEN** the command fails before running any study and the diagnostic names the study and the item

#### Scenario: Invalid sweep rejected without --sweep
- **WHEN** a study's sweep axis has `"step": 0` and the user runs `kicadspice run config.json` without `--sweep`
- **THEN** the command fails before running any study with a diagnostic about the step

#### Scenario: Duplicate column names rejected
- **WHEN** two targets both have the column name `vin`
- **THEN** the command fails before running any study and the diagnostic names the study and `vin`

#### Scenario: Non-boolean enabled rejected
- **WHEN** an axis has `"enabled": "no"`
- **THEN** the command fails before running any study and the diagnostic names the study and says `enabled` must be true or false

#### Scenario: Disabled axis still validated
- **WHEN** an axis has `"enabled": false` and `"step": 0`
- **THEN** the command fails before running any study with a diagnostic about the step
