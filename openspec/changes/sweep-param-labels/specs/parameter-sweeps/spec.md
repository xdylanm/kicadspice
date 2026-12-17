## MODIFIED Requirements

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

#### Scenario: Blank or non-text label rejected
- **WHEN** a target has `"label": "   "` or `"label": 5`
- **THEN** the command fails before running any study and the diagnostic names the study and says `label` must be a non-empty single-line string

#### Scenario: Shared labels allowed
- **WHEN** two targets with column names `R1` and `R2` both have `"label": "load"`
- **THEN** the config validates and the sweep runs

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
