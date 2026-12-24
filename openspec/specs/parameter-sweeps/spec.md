# parameter-sweeps Specification

## Purpose

Run one study across many parameter configurations and record its probe results as a single parameterized dataset, so a circuit's behaviour over a range of settings can be analysed in Python.

## Requirements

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

### Requirement: Sweep targets
Each sweep target SHALL name one setting that a `parameters` entry can set:
- `{"param": <name>}`: a top-level `.param` variable;
- `{"model": <name>, "param": <name>}`: a parameter on a `.model` card;
- `{"ref": <ref>, "field": "value" | "dc" | "ac"}`: a component's value, a source's DC value, or a source's AC magnitude;
- `{"ref": <ref>, "param": <name>}`: a parameter on an element, or a per-instance override on a subcircuit call.

For each point, the command SHALL apply each target's value to the study's private copy of the netlist by the same rules as the matching `parameters` entry, after all of the study's `parameters` entries, so the swept value replaces any nominal value for that setting. A target MAY carry a `name`, which is its column name in the output. Without one, the column name SHALL be `<param>` for a `.param`, `<model>.<param>` for a model parameter, `<ref>` for a component value, `<ref>.dc` or `<ref>.ac` for a source setting, and `<ref>.<param>` for an element parameter. Column names SHALL be unique within a sweep and SHALL NOT be `point`, `time` or `frequency`.

A target MAY also carry a `label`: free text that names the target for people. It SHALL NOT change the target's column name, the netlist, or any data column. A target's **display name** SHALL be its `label` with leading and trailing whitespace removed, or its column name when it has no `label`. Labels need not be unique, and MAY equal a column name, a reserved name or a probe's column. A config without any `label` SHALL validate, run and write its files exactly as before.

#### Scenario: Swept value replaces the nominal one
- **WHEN** a study has a `parameters` entry `{"model": "__RV1", "params": {"position": "0.2"}}` and a sweep axis on `{"model": "__RV1", "param": "position"}` with `"values": [0, 1]`
- **THEN** the first point simulates with position 0 and the second with position 1

#### Scenario: Source swept through a .param
- **WHEN** a harness source has `"DC": "{vin}"`, the study has a `parameters` entry `{"param": "vin", "value": "1"}`, and the sweep has an axis on `{"param": "vin"}` with `"values": [-5, 5]`
- **THEN** the source is at -5 V for the first point and 5 V for the second

#### Scenario: Default and given column names
- **WHEN** a sweep has targets `{"model": "__RV1", "param": "position"}` and `{"param": "vin", "name": "Vin"}`
- **THEN** the output columns for them are `__RV1.position` and `Vin`

#### Scenario: Label leaves the column name alone
- **WHEN** a sweep has the target `{"model": "__RV8", "param": "position", "label": "Gain pot"}`
- **THEN** its output column is `__RV8.position` and its display name is `Gain pot`

#### Scenario: Label with surrounding spaces
- **WHEN** a target has `"label": "  Gain pot "`
- **THEN** its display name is `Gain pot`

### Requirement: Sweep validation
The command SHALL validate every study's `sweep` as part of config validation, whether or not `--sweep` is given, and SHALL fail before running any study, exit with a nonzero status and write a diagnostic naming the study to standard error when:
- `sweep` is not a non-empty list, or an axis is not an object;
- an axis has no non-empty `targets` list, or a target is not one of the target forms;
- a target has a `name` that is not a non-empty string, or a `label` that is not a string, is empty or only whitespace, or contains a line break;
- an axis has an `enabled` that is not a boolean;
- an axis has none, or more than one, of the value forms (`step`, `num`, `values`), or has `step` or `num` without both `start` and `stop`, or has `start` or `stop` with `values`;
- an axis with more than one target uses `step` or `num`;
- `start`, `stop` or `step` is not a number or a single SPICE number; `step` is zero or points away from `stop`; `num` is not an integer of at least 2; `scale` is neither `"lin"` nor `"log"`, or is given without `num`; or a `"log"` range has a `start` or `stop` that is zero, or the two have opposite signs;
- a `values` item is not a number or a non-empty single-line string, or, on an axis with several targets, is not a list as long as `targets`;
- two targets in the sweep have the same column name, or a column name is `point`, `time` or `frequency`.

A disabled axis SHALL be validated in the same way as an enabled one, and its targets' column names SHALL count towards these clashes. Labels SHALL NOT count towards column-name clashes.

A target that names a `ref`, `model` or `.param` that is absent from the netlist SHALL be reported as that study's error when it runs, not as a config failure.

#### Scenario: Range on a zipped axis rejected
- **WHEN** an axis has two targets and `"start": 0, "stop": 1, "num": 5`
- **THEN** the command fails before running any study and the diagnostic names the study and says that an axis with several targets needs `values`

#### Scenario: Tuple of the wrong length rejected
- **WHEN** an axis has three targets and a `values` item `[1, 2]`
- **THEN** the command fails before running any study and the diagnostic names the study and the item

#### Scenario: Invalid sweep rejected without --sweep
- **WHEN** a study's sweep axis has `"step": 0` and the user runs `spiceanalyst run config.json` without `--sweep`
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

#### Scenario: Blank or non-text label rejected
- **WHEN** a target has `"label": "   "` or `"label": 5`
- **THEN** the command fails before running any study and the diagnostic names the study and says `label` must be a non-empty single-line string

#### Scenario: Shared labels allowed
- **WHEN** two targets with column names `R1` and `R2` both have `"label": "load"`
- **THEN** the config validates and the sweep runs

### Requirement: Running sweeps from the command line
`spiceanalyst run` SHALL accept a `--sweep` flag. With `--sweep`, each selected study that has a `sweep` SHALL run once per point. Selected studies without a `sweep` SHALL run as they do without the flag. Without `--sweep`, a study's `sweep` SHALL be ignored when it runs: the study SHALL run once with its `parameters`, and its output SHALL be exactly what it would be if the study had no `sweep`.

With `--sweep`, when any selected study has more than 100 points, the command SHALL fail before running any study, exit with a nonzero status, and write to standard error each such study's name and point count, together with the `--force-sweep` flag that allows them to run. With `--force-sweep` the sweep SHALL run whatever its size.

The command SHALL accept `--jobs N`, a positive integer defaulting to 1: the most points of one study that run at the same time. The output SHALL be the same whatever `N` is. `--force-sweep` and `--jobs` SHALL have no effect without `--sweep`.

#### Scenario: Sweep runs only with the flag
- **WHEN** a study has a sweep of 11 points and the user runs `spiceanalyst run config.json`
- **THEN** the study runs once at its nominal parameters and writes no sweep files

#### Scenario: Sweep with the flag
- **WHEN** the same study is run with `spiceanalyst run --sweep config.json`
- **THEN** 11 simulations run and the study's sweep files are written

#### Scenario: Large sweep stopped
- **WHEN** a study's sweep has two axes of 11 values each (121 points) and the user runs with `--sweep`
- **THEN** no study runs, the command exits nonzero, and standard error names the study, says it has 121 points, and mentions `--force-sweep`

#### Scenario: Large sweep forced
- **WHEN** the same study is run with `--sweep --force-sweep`
- **THEN** all 121 points run

#### Scenario: Parallel run gives the same result
- **WHEN** a sweep is run once with `--jobs 1` and once with `--jobs 4`
- **THEN** the two runs write the same data, in the same row order

### Requirement: Per-point execution and failure isolation
Each point SHALL be simulated on its own private copy of the netlist, with the study's sources, simulator settings and analysis, as the study would be simulated without a sweep. When something fails before any point can run (the netlist cannot be loaded, or one of the study's `parameters` entries cannot be applied), the study SHALL fail as a whole, as without a sweep. A failure belonging to one point (a swept value the netlist cannot take, a simulation failure, or a probe absent from that point's results) SHALL be recorded for that point, and the remaining points SHALL still run. A swept study's status SHALL be `"error"` when it fails as a whole or when every point fails, and `"ok"` otherwise. The command SHALL exit with a nonzero status when any study has status `"error"` or any point of any study failed.

#### Scenario: One point fails
- **WHEN** a 3-point sweep's second point sets a value the simulation cannot converge on
- **THEN** the first and third points' data are written, the second point is recorded as failed with its error, the study's status is `ok`, and the command exits nonzero

#### Scenario: Missing target is a study error
- **WHEN** a sweep target names `{"ref": "R99", "field": "value"}` and the netlist has no `R99`
- **THEN** every point fails with an error naming `R99`, the study's status is `error`, and other studies still run

### Requirement: Sweep data files
A study run with `--sweep` that has a `sweep` SHALL write to the output directory:
- `<stem>.parquet`: a Parquet table with one row per point and sample, in ascending point order (and, within a point, in the analysis's sample order);
- `<stem>.sweep.json`: the study's `id`, `name` and `type`, its `sweep` as configured, each column name with its target and, when the target has one, its `label` (trimmed), and for each point its `point` index, the value written to the netlist for each column, a `status` of `"ok"` or `"error"`, and, for a failed point, an `error` message;
- for an `"op"` study, `<stem>.csv`: the same rows and columns as the Parquet table, with a header row.

`<stem>` SHALL be `<kebab-name>_<type>` from the study's name and type. When two selected studies would share a stem, `_<id>` SHALL be added to each of them. The table's columns SHALL be, in order: `point`; one column per sweep target, named by its column name; for `"tran"`, `time`; for `"ac"`, `frequency`; then one column per voltage probe, named by its net, followed by one per current probe, named `I(<entry>)`. For `"ac"`, each probe SHALL have two columns, `<probe>_re` and `<probe>_im`. A target column SHALL hold numbers when every value of that target reads as a SPICE number, and text otherwise. A failed point SHALL have no rows. A swept `"tran"` or `"ac"` study SHALL NOT write per-probe CSV files. A target's `label` SHALL NOT change any column name in the Parquet table or the CSV, or the keys of a point's values in the sidecar.

#### Scenario: 1-D op sweep of the attenuverter wiper
- **WHEN** the `attenuverters` study probing `/YA` is swept on `{"model": "__RV1", "param": "position"}` from 0 to 1 with `"num": 11`, with `--sweep`
- **THEN** the Parquet file and the CSV each have 11 rows with columns `point`, `__RV1.position` and `/YA`, and the `/YA` value at position 0 differs from the one at position 1

#### Scenario: Tran sweep is long format
- **WHEN** a `tran` study with probe `/out` is swept over 3 values of `.param` `R`
- **THEN** the Parquet file has columns `point`, `R`, `time` and `/out`, holds every time sample of each point (the points may have different numbers of samples), and no per-probe CSV is written

#### Scenario: AC sweep columns
- **WHEN** an `ac` study with probe `/out` is swept
- **THEN** the Parquet file has columns `point`, the target columns, `frequency`, `/out_re` and `/out_im`

#### Scenario: Sidecar records failed points
- **WHEN** a sweep's point 1 fails
- **THEN** `<stem>.sweep.json` lists point 1 with `status` `error` and its message, and the Parquet file has no rows with `point` 1

#### Scenario: Labelled target keeps its column
- **WHEN** an `op` sweep on `{"model": "__RV1", "param": "position", "label": "Wiper"}` runs with `--sweep`
- **THEN** the Parquet file and the CSV have the column `__RV1.position` and no column `Wiper`, and the sidecar's `columns` entry is `{"name": "__RV1.position", "label": "Wiper", "target": {"model": "__RV1", "param": "position"}}`

### Requirement: Sweep result summary
In the default text output, a swept study's section header SHALL be `== <name> (<type>, sweep: <N> points) ==`. For a sweep with one target and an `"op"` study, the section SHALL show a table with one row per point: the target's value, headed by the target's display name, then each probe's value, or the point's error for a failed point. For any other sweep, the section SHALL list each point's index, its target values, each shown as `<display name>=<value>`, and its status, with the error for a failed point. The section SHALL then list the paths of the files written. With `--json`, a swept study's entry SHALL have its `id`, `name` and `status`, and a `sweep` object with `points` (the number of points), `failed` (the number of failed points), `files` (an object with the `parquet` and `sidecar` paths, and `csv` for an `"op"` study), and `results`, a list with each point's `point` index, `values` (column name to value, whatever the labels), `status`, and `error` when the point failed. A swept study that fails as a whole SHALL be reported as a failed study is reported without a sweep.

#### Scenario: 1-D op sweep prints a table
- **WHEN** a one-target `op` sweep of 5 points probing `/YA` runs with `--sweep`
- **THEN** its section is headed `== <name> (op, sweep: 5 points) ==` and shows 5 rows, each with the target value and the `/YA` voltage, followed by the CSV, Parquet and sidecar paths

#### Scenario: 2-D sweep lists points
- **WHEN** a 2-axis `tran` sweep of 6 points runs
- **THEN** its section lists the 6 points with their values and status, followed by the Parquet and sidecar paths

#### Scenario: JSON summary
- **WHEN** a 3-point sweep with one failed point runs with `--sweep --json`
- **THEN** the study's entry has `status` `ok` and a `sweep` object with `points` 3, `failed` 1, the file paths, and three `results` entries, one of them with `status` `error`

#### Scenario: Labels in the text output
- **WHEN** a 2-axis `tran` sweep has targets `{"param": "R", "label": "load"}` and `{"param": "C"}` and runs with `--sweep`
- **THEN** each point's line shows `load=<value>, C=<value>`, and with `--json` each point's `values` has the keys `R` and `C`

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
