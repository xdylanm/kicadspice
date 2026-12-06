## Context

A study's `parameters` entries are applied in order to a private copy of the netlist by `_prepare` in `cli.py`. netlistmod does each edit and returns a new, immutable `Netlist`. Each run then writes the copy (and a harness netlist when the study has `sources`), runs ngspice in batch mode in a temporary directory, and reads the probes from the raw file. `run_operating_point`, `simulate_transient` and `simulate_ac` each load the netlist themselves on every call.

The README makes sweeps the controller's job: ngspice is only an engine, and the KiCad netlist is one nominal configuration. So a sweep is N separate runs of the existing pipeline, one per point. See proposal.md for the motivation and scope.

## Goals / Non-Goals

**Goals:**
- One sweep model that covers ranges, lists, nesting and zipped tuples.
- Reuse the existing per-study pipeline for each point, with no second simulation path.
- Output that holds ragged transient data and loads directly into pandas or polars.
- Leave the run of a study without `--sweep` unchanged, byte for byte.

**Non-Goals:**
- Making each point faster (no `.dc` fast path, no netlist templating). Parallel points are the only speed-up in this phase.
- Streaming results to the web UI (phase 2).

## Decisions

### Sweep model: a list of axes, combined by outer product

```json
"sweep": [
  {"targets": [{"model": "__RV1", "param": "position", "name": "pos"}],
   "start": 0, "stop": 1, "num": 11},
  {"targets": [{"param": "vin"}], "values": [-5, 0, 5]}
]
```

- Each axis moves its targets together. More than one axis means nested loops, with the first axis outermost. A single axis with several targets and a `values` list of tuples is a zipped sweep. One shape covers both forms in issue #72, so there are no separate `nested` and `zip` keywords.
- An axis has exactly one way to generate its values:
  - `start`, `stop`, `step`: start, start+step, …, up to and including `stop`, with a tolerance of 1e-9·|step| so float steps still reach the end. The step must head towards `stop`.
  - `start`, `stop`, `num` (≥ 2) and an optional `scale` of `lin` (the default) or `log`: both endpoints included. For `log`, `start` and `stop` must be nonzero and have the same sign.
  - `values`: a non-empty list. When the axis has one target, each item is a value. When it has several, each item is a list with one value per target.
- A range only makes sense on an axis with exactly one target. A zipped axis needs `values`.
- Range endpoints and steps are SPICE numbers (`"10k"`), read with the existing `spice_number`. Generated values are written to the netlist as `%.12g` text. List values are numbers or SPICE text and are passed through unchanged, so `"{2*R}"` works. They need not be monotonic, since text like that can't be ordered.

*Considered:* separate `nested` and `zip` blocks (two shapes to validate and document); a string syntax like `a = 1:1:10` (compact, but a second grammar inside JSON).

### Targets mirror `parameters` entries, minus the value

| Target | Sets | Default column name |
|---|---|---|
| `{"param": "vin"}` | top-level `.param` | `vin` |
| `{"model": "__RV1", "param": "position"}` | `.model` param | `__RV1.position` |
| `{"ref": "R5", "field": "value"}` | component value | `R5` |
| `{"ref": "V1", "field": "dc"}` / `"ac"` | source DC value, or AC magnitude | `V1.dc` / `V1.ac` |
| `{"ref": "X1", "param": "gain"}` | element param or subcircuit instance override | `X1.gain` |

- A target is turned into a one-key `parameters` entry for each point and applied by the existing `_apply_parameter`, so netlistmod remains the only thing that edits the netlist.
- The point's entries go after the study's base `parameters`, so the swept value wins.
- An optional `name` overrides the column name. Column names must be unique within a sweep and must not clash with the output's fixed columns (`point`, `time`, `frequency`) or a probe column.

### Execution: load once, then a thread pool of per-point runs

- Split `_prepare` so it can take an already-loaded `Netlist`.
- The sweep runner loads the netlist and applies the base `parameters` once. For each point it applies that point's entries to that netlist (a cheap, immutable edit) and hands the result to the existing prepare, run and read steps, in a temporary directory of its own.
- A base `parameters` entry that fails (for example a `ref` missing from the netlist) fails the whole study before any point runs, as it does today.
- A point failure (a netlistmod error on a swept value, an ngspice failure, a missing probe) is caught per point using the existing `STUDY_ERRORS` set.
- `--jobs N` uses a `ThreadPoolExecutor`. Threads rather than processes, because each new Python process would build netlistmod's grammar again (about 10 s; see `netlistmod_ready`), while threads share it, and the heavy work runs in the ngspice subprocess anyway. `netlistmod_ready()` is called before the pool starts.

*Considered:* ngspice `.step`, or `.control` loops with `alter` (against the README principle, and they can't change everything `parameters` can); `.dc` (sources, resistors and temperature only). A `.dc` fast path may come later.

### Output: long-format Parquet, a JSON sidecar, and a CSV for `op`

Rows for one point, with the axis columns first:

```
op:    point | <cols…> | <net…> | I(<entry>)…
tran:  point | <cols…> | time | <net…> | I(<entry>)…
ac:    point | <cols…> | frequency | <probe>_re | <probe>_im | …
```

- Probe columns use the existing CSV naming: the net name, or `I(<entry>)`.
- A transient's time steps differ from point to point (ngspice picks them adaptively), so the data doesn't fit an N-D array without resampling, which would lose detail. A long table handles ragged rows naturally and loads with `pandas.read_parquet` or polars.
- An axis column is `float64` when every value on that target reads as a SPICE number, and text otherwise.
- Rows are in ascending `point` order. Each point is written as one row group with `pyarrow.parquet.ParquetWriter`, so memory holds only the points not yet written. With `--jobs` > 1, a point that finishes early waits in a small buffer until the points before it are written.
- `<stem>.sweep.json` records the study (`id`, `name`, `type`), the `sweep` as configured, the columns with their targets, and for each point its index, its values (as written to the netlist), its `status` and any `error`. Failed points have no Parquet rows. The sidecar is the place to look for what's missing.
- `op` sweeps also write `<stem>.csv` with the same columns, because the table is small and easy to read without tools.
- File names follow `study_file_stem` (`<kebab-name>_<type>`). When two selected studies would share a stem, `_<id>` is added to both, the same rule `plan_csv_names` uses for clashing names.

*Considered:* HDF5 (better as a group per point, awkward in pandas, and needs h5py or pytables); `.npz` (no shared table); CSV, or one file per point (large, slow, and many files). `pyarrow` is Apache-2.0, needs Python ≥ 3.11, and has no required dependencies of its own.

### CLI surface

- `--sweep` turns sweeping on. `--force-sweep` lifts the 100-point limit. `--jobs N` (default 1) sets how many points run at once.
- `--jobs` and `--force-sweep` have no effect without `--sweep`.
- The limit is checked after config validation and before any study runs. When any selected study expands to more than 100 points, the command exits nonzero and names each such study with its point count.
- Without `--sweep`, `sweep` is still validated, so a bad sweep is caught whether or not it runs.
- The web UI doesn't sweep in this phase. Its run uses the same nominal execution and adds a notice, because it already runs "the same execution as `kicadspice run --study <id>`", which, without `--sweep`, is the nominal run.

### Summary and exit status

- In the text output, a swept study's section header gets a sweep marker: `== <name> (<type>, sweep: N points) ==`.
- A 1-D `op` sweep prints a table of the axis column(s) and probe values, with failed points marked. Any other sweep prints one line per point with its values and status. Then come the paths of the files written.
- `--json` gives a swept study a `sweep` object: `points`, `failed`, `files` (`parquet`, `sidecar`, and `csv` for `op`), and the per-point list.
- A swept study's `status` is `"error"` only when it fails before any point runs or when every point fails. The command exits nonzero when any study has status `"error"` or any point failed, so scripts notice partial failures.

## Risks / Trade-offs

- [Per-point overhead: a netlist write, an ngspice launch and a raw file read each time] → Load and edit the netlist once, and use `--jobs` for parallel points. Time the attenuverters `op` sweep in the tests to get a baseline before considering a `.dc` fast path.
- [Large tran sweeps produce big files] → Parquet compression and a row group per point. The 100-point limit catches accidental sweep products.
- [`pyarrow` adds about 40 MB to every install, even for users who never sweep] → Accepted (decided with the user). It is imported lazily, only when a sweep runs.
- [netlistmod thread safety beyond the first grammar build is unverified] → Each thread works on its own immutable `Netlist`. A test runs a sweep with `--jobs 4` and compares it with `--jobs 1`.
- [A `.param` a source references has no nominal value, so the nominal run fails] → A documented rule. ngspice's error names the undefined parameter.
- [Parquet probe column names come from net names (`/YA`, `Net-(R1-Pad1)`)] → Kept as they are, matching the CSV headers. Pandas handles any string as a column name.

## Migration Plan

Additive. Configs without `sweep` and runs without `--sweep` behave exactly as before. Rollback means reverting the change. `pyarrow` stays harmless if left installed.

## Timing Baseline

Measured during implementation with ngspice 47 on the `attenuverters` asset, `RV1 wiper sweep` (11-point `op` sweep), wall time of the whole `kicadspice run` command:

| Run | Wall time |
|---|---|
| Without `--sweep` (one nominal point) | 11.5 s |
| `--sweep --jobs 1` | 12.5 s |
| `--sweep --jobs 4` | 12.5 s |

Nearly all of the time is netlistmod building its grammar once per process (about 10 s; see `netlistmod_ready`). Each extra point costs about 0.1 s, so `--jobs` makes no visible difference at this size. Parallel points pay off only when each point's ngspice run is long (large `tran` studies). A `.dc` fast path would save at most about 0.1 s per point here, so it isn't worth doing for `op` sweeps of this size.

## Open Questions

- The default `--jobs` may change once there are timings. Only the default would change.
