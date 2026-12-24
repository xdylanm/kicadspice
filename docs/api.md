# HTTP API

Served by `spiceanalyst serve` under `/api` (interactive docs at `/api/docs`).
The server only answers requests whose `Host` is `127.0.0.1`, `localhost` or `[::1]` (any port), and
refuses a request other than `GET`/`HEAD`/`OPTIONS` whose `Origin` is not its own (`http://` + the
`Host`); requests without an `Origin`, as local tools send them, are accepted. This keeps pages on
other sites, through DNS rebinding or cross-site requests, from using the API.
A project is identified by the root-relative POSIX path of its `.kicad_sch`
(`path`); its config is the sibling `<name>.json`. Errors are
`{"error": "<message>"}`: `403` for another `Host` or a cross-site write (above), `400` for a path outside the root (also a config, netlist or `_spice` folder that is a symbolic link to a place outside it), a bad
waveform/CSV window or a bad measure request, `404` for a missing schematic/config/study/run/sweep/probe, `409`
for an existing config, a save conflict or a study that is still running, `422` for an invalid config, a
sweep of more than 100 points without `force`, an
invalid or failing stimulus preview (or a `width` out of range).

| Request | Response |
|---|---|
| `GET /api/info` | `{"root"}`: the resolved `--root` (the UI keys its stored layouts by it) |
| `GET /api/projects` | `[{"path", "has_config", "has_netlist"}]` (`has_netlist` is true when `_spice/<name>.cir` exists; a netlist beside the schematic does not count): each `.kicad_sch` with a sibling `<name>.kicad_pro` or `<name>.json` (sub-sheet files and autosave copies are left out, but the other endpoints still accept their paths) |
| `POST /api/projects` `{"path"}` | `201 {"config", "version"}`: creates `<name>.json` with one `op` study, which starts with one `{"param", "value"}` entry per top-level netlist `.param` when the netlist can be read (no `parameters` otherwise) |
| `GET /api/projects/config?path=` | `{"config", "version"}`; `422` for a config of a newer `format_version` |
| `PUT /api/projects/config?path=` `{"config", "version", "overwrite"?}` | `{"version", "unsaved_pages"}`; validates first; `409` when `version` is stale unless `overwrite`. The file is written with `format_version` first (and a kept `$schema` before it; see Config schema in usage.md). `unsaved_pages` counts the other open pages showing the project that had unsaved edits and were notified (live updates, below) |
| `GET /api/projects/netlist?path=&sheet=` | `{"available": true, "nets", "components", "currents", "models", "params", "param_defs", "values"}` or `{"available": false, "reason"}` |
| `GET /api/projects/netlist/status?path=&sheet=` | `{"status": "missing"\|"stale"\|"current", "netlist", "kicad_cli": {"available", "version"\|"reason", "checking"?}, "problem"?, "legacy"?}` (below) |
| `POST /api/projects/netlist/export` `{"path", "sheet"?}` | the same status object after exporting with kicad-cli; `422 {"error"}` when the export fails, `503` when kicad-cli is not found or is older than 9.0. A successful export records kicad-cli as available |
| `POST /api/projects/run` `{"path", "study_id", "force"?, "nominal"?}` (optional `X-Spiceanalyst-Page` header, below) | `op`: one study result as printed by `spiceanalyst run --json`, `{"id", "name", "status", "probes" \| "error"}`. `tran`/`ac`: a run summary (below) or `{"id", "name", "status": "error", "error"}`. A study with an enabled sweep axis starts its sweep in the background and returns at once (below), unless `nominal` is true: it then runs once with its `parameters`, as `spiceanalyst run` without `--sweep` does. More than 100 points need `force`, as `--force-sweep` does; `409` while the study is still running. Any of these responses also has a `warning` when ngspice is older than 47 |
| `GET /api/projects/results?path=` | `{"results": {<study id>: {"result", "study", "run_id", "state"?}}}`: each study's latest result the server still holds (below) |
| `GET /api/events?page=<id>` | server-sent events for an open page (live updates, below) |
| `PUT /api/pages/{page_id}` `{"project", "version", "unsaved"}` | records the project, config version and unsaved-edits flag of an open page; `DELETE /api/pages/{page_id}` (or `POST …/close`) forgets it |
| `GET /api/pages` | `[{"page_id", "project", "version", "unsaved", "connected"}]`: the open pages |
| `GET /api/sweeps/{sweep_id}?since=` | a sweep's progress and its finished points from index `since` (default 0) (below) |
| `POST /api/sweeps/{sweep_id}/cancel` | stops the sweep after its current point and returns its progress; nothing changes for a sweep that has ended |
| `GET /api/sweeps/{sweep_id}/files/{kind}` | an ended sweep's data file as a download, with the CLI's file name: `parquet` (`<stem>.parquet`), `sidecar` (`<stem>.sweep.json`) or, for an `op` sweep, `csv` (`<stem>.csv`). `404` while it runs, or for `csv` on a `tran`/`ac` sweep; `400` for another `kind` |
| `POST /api/sweeps/{sweep_id}/curves` | one probe's curves for up to 200 points of a `tran` or `ac` sweep, on one shared x array for a plot `width` pixels wide (below) |
| `GET /api/sweeps/{sweep_id}/curves/csv?probe=&kind=&point=&column=&f0=&f1=` | an `ac` family's raw complex responses as one CSV table, as a download (below); `400` for a `tran` sweep |
| `GET /api/runs/{run_id}/waveform?probe=&kind=&width=&t0=&t1=` | one probe's samples in a time window (below) |
| `POST /api/runs/{run_id}/waveforms` `{"traces", "t0"?, "t1"?, "width"}` | several probes' samples on one time array (below); for an AC run `{"traces", "f0"?, "f1"?, "scale"?, "width"}` |
| `POST /api/runs/{run_id}/measure` `{"probe", "kind"?, "times"?, "gate"?, "options"?}` | values at times and gate statistics (below); for an AC run `{"probe", "kind"?, "frequencies", "scale"?}` |
| `GET /api/runs/{run_id}/csv?probe=&kind=&t0=&t1=` | full-resolution samples of one or more probes as a CSV download (below); `f0=&f1=` for an AC run |
| `GET /api/projects/sheets?path=` | `[{"path": "/", "file"}, {"path": "/amp/", "file": "amp.kicad_sch"}, …]`: the design's hierarchical paths, root first, then depth first with siblings by name; `"missing": true` on a sheet whose file isn't found |
| `GET /api/stimulus/functions` | the supported stimulus functions and their parameters (below) |
| `GET /api/simulator` | `{"compatibility": {"dialects": [{"flag", "label"}], "whole": "a"}}`: the compatibility choices for the settings editor |
| `POST /api/stimulus/preview` `{"stimulus", "DC"?, "width"?}` | one source's waveform simulated alone, for previews (below) |

`netlist/status` compares modification times only and never runs an export:
`stale` means the schematic, or a sub-sheet it references, is newer than the
netlist. The project's schematic is the config's `project` when the config names
one, otherwise `path`; a schematic outside the root is refused. `netlist` is
the netlist's path relative to the root (`<project folder>/_spice/<name>.cir`). `legacy` is present only when `status` is `missing` and an old netlist of the same name exists beside the schematic: its path relative to the root (netlists used to live there; spiceanalyst never reads it). `kicad_cli` is
`{"available": true, "version"}`, `{"available": false, "reason"}` when kicad-cli can't be found or run, is older than 9.0 (or
`kicad-cli version` fails), or `{"available": false, "checking": true, "reason"}` while the server's background
`kicad-cli version` check (20 s timeout) has not answered yet or timed out; an export is not held back by
`checking`. The server checks at start and re-checks about once a minute without making the request wait (a request made while nothing is known yet waits up to 1 s for the running check); a
check that times out is retried on the next request instead of being reported as unavailable. `kicad_cli` describes the
default kicad-cli (the one chosen without a schematic); unless `KICAD_CLI` is set, an export may use another one chosen
for the project's KiCad version (see "Which kicad-cli" in [usage.md](usage.md#exporting-the-netlist)). `netlist/export` creates `_spice/` when missing, replaces the netlist atomically (a failure leaves it
unchanged) and returns the new status.

`sheet` (optional on `netlist`, `netlist/status` and `netlist/export`) is a
hierarchical path such as `/amp/`: the call then works on that sheet's netlist
(`_spice/<root>.amp.cir`) instead of the whole design's. For a sheet, `stale` means the
sheet's file or a sheet inside it is newer than the netlist. When the path
doesn't resolve, `status` is `missing` (or `stale` if the netlist exists) and
`problem` says why; exporting it fails with `422`.

`netlist` lists in `currents` the current probe entries its top-level elements
support (`R1`, `V1`, and one per transistor terminal, such as `Q1:c`).
`models` maps each top-level `.model` name to its parameter names in card order
(`{"__RV1": ["r", "position"]}`); it is `{}` when the netlist has none.
`params` gives the settings as written, name to text in order, for the named
parameters on each component's element line and on each model's card; components
without any are left out, a name repeated keeps its first spelling and setting,
and a brace expression keeps its braces:

```json
"params": {"components": {"XRV1": {"R": "100k", "POS": "{2*rr}"}},
           "models": {"__RV1": {"r": "100k", "position": "0.5"}}}
```

`param_defs` maps each top-level `.param` name (first spelling) to its value text
(braces kept; the last assignment wins), in netlist order; it is `{}` when there
are none:

```json
"param_defs": {"n": "2", "m": "2", "R_base": "10k"}
```

`values` maps each designator to the value written on its element line (braces
kept), for the elements that have one. Sources, diodes and subcircuit instances
have none:

```json
"values": {"R1": "{n*R_base}", "R2": "{m*R_base}"}
```

`version` is an opaque token that identifies the config file's content (writing
the same bytes again keeps it); send back the one you last received. `config`
returns a study's list-form `probes` as `{"voltage": [...], "current": []}`
without changing the file. `run` executes the study as saved on disk.

A `tran` run writes no CSV files. The server keeps its data in memory as the
study's latest result (a new run of the study discards the previous one; all results
are lost when the server stops) and returns a summary:

```json
{"id": "tran", "name": "Transient analysis", "status": "ok", "type": "tran",
 "run_id": "4bc2c58d83904e208d8cd995ee0b09e0", "t0": 0, "t1": 2e-06, "points": 283,
 "probes": {"voltage": {"/Vin": {"min": 0, "max": 1}, "/Vout": {"min": 0.143, "max": 5.0}},
            "current": {"Q1:c": {"min": 5e-12, "max": 0.000486}}}}
```

**Sweeps.** Running a study with an enabled sweep axis starts a background run of
every point, one at a time, as `spiceanalyst run --sweep` would. The study as saved
when the run starts is used throughout. The response:

```json
{"id": "step", "name": "Step", "status": "running", "type": "tran",
 "sweep": {"sweep_id": "0e6c…", "total": 4}}
```

`GET /api/sweeps/{sweep_id}` returns `{"sweep_id", "state", "status", "total",
"done", "failed", "results", "error"?, "cancelled"?}`. `state` is `running`,
`done`, `cancelled` or `error`; `status` is `running`, then `ok`, or `error` when
every point failed or the sweep failed before its first point. `results` holds
the finished points from index `since`, each `{"point", "values", "status",
"error"?}` as in the CLI's JSON report. An `ok` point of an `op` sweep adds
`probes` (`{"voltage", "current"}`); an `ok` point of a `tran` or `ac` sweep adds
its own run summary, whose `run_id` works with the run endpoints like a single
run's:

```json
{"sweep_id": "0e6c…", "state": "running", "status": "running", "total": 4, "done": 2, "failed": 0,
 "results": [{"point": 0, "values": {"R1": "500"}, "status": "ok", "run_id": "51a2…", "t0": 0, "t1": 0.002, "points": 412,
              "probes": {"voltage": {"/out": {"min": 0, "max": 0.98}}, "current": {}}}, …]}
```

**Family curves.** `POST /api/sweeps/{sweep_id}/curves` takes `{"probe", "kind"?,
"points", "width", "t0"?, "t1"?}` for a `tran` sweep or `{…, "f0"?, "f1"?, "scale"?}`
for an `ac` sweep. `points` holds 1 to 200 point numbers and `width` is 1 to 10000.
A missing window end defaults to the requested points' earliest start or latest end,
and `scale` is `log` (the default) or `lin`. The window is cut into `width` equal
columns (equal in log10(f) on a log scale), and `x` holds the window's ends and two
entries per column, at its quarter and three-quarter points. In each column, a
curve keeps its smallest and largest sample, so peaks survive; a column with no
sample is interpolated from its neighbours. A curve's values are `null` outside its
own first and last sample. Each entry of `curves` is in request order: `values`
for a `tran` point, `magnitude` and unwrapped `phase` in degrees for an `ac` point,
or `status` `error` (with `error`) or `pending` and no values. A running sweep
answers with the points that have finished. An `op` sweep, more than 200 points, an
unknown point, an empty window or window fields of the other analysis type give
`400`; an unknown sweep or probe gives `404`.

```json
{"sweep_id": "0e6c…", "t0": 0, "t1": 0.002, "decimated": true,
 "x": [0, 5e-7, 1.5e-6, …, 0.002],
 "curves": [{"point": 0, "values": [0, 0, 0, …, 0.99]},
            {"point": 1, "status": "error", "error": "ngspice could not complete …"},
            {"point": 2, "values": [0, 0, 0, …, 0.97]}]}
```

**Family CSV.** `GET /api/sweeps/{sweep_id}/curves/csv` returns the raw complex
response of each requested `point` of an `ac` sweep as one table: `frequency`,
then `<probe> <column>=<value>_re` and `_im` for each point, one row per frequency
from `f0` to `f1` (default all). `column` (repeatable) names the target columns that
label each curve, by default all of them. The file is named
`<kebab-name>_ac_<probe>_by_<column>.csv`. A `tran` sweep, or points whose frequencies
differ, give `400` with a hint to use the sweep's Parquet file; so does a point that
failed or hasn't finished, or an unknown `column`.

```csv
frequency,/out R1=1k_re,/out R1=1k_im,/out R1=2k_re,/out R1=2k_im
10.0,0.9999002045725757,-0.009989267655685868,0.999600937764062,-0.01997255580214265
```

A sweep is kept as its study's latest result, with its points' runs and its
files; a new run of the study discards them all, and their ids become `404`.

**Latest results.** `GET /api/projects/results` lists, for each of the
project's studies that has one, the latest result the server holds, so a page
can show results again after a reload. `result` is what the run request
returned: the `op` values, the `tran`/`ac` summary, the error, or for a sweep the
start response above. `study` is the study as it ran, with `probes` in the
object form that `config` returns. `run_id` identifies this result (the run request's response carries it as
`result_id`, so a page can recognise its own result) and is new for
every kept result: a `tran`/`ac` run's `run_id`, a sweep's `sweep_id`, else one the
server assigns (live updates, below). A sweep's entry adds its current `state`;
read its points with `GET /api/sweeps/{sweep_id}`. A project with no results
gives `{"results": {}}`.

```json
{"results": {"bode": {"result": {"id": "bode", "status": "ok", "type": "ac", "run_id": "7d01…", …},
                      "study": {"id": "bode", "name": "Bode", "type": "ac", …}},
             "step": {"result": {"id": "step", "status": "running", "type": "tran", "sweep": {"sweep_id": "0e6c…", "total": 4}},
                      "study": {"id": "step", …}, "state": "done"}}}
```

**Live updates.** An open page subscribes to `GET /api/events?page=<id>`
(`text/event-stream`; the page makes up its id, 8 to 64 characters of
`[0-9A-Za-z_-]`; anything else is `400`). The stream starts with `retry: 2000`
and `hello`, sends a `: ping` comment every 15 s, and ends when the server shuts
down. Events carry JSON:

```
event: hello
data: {"page_id": "k3j9x0w2m1q8z7ab"}

event: config
data: {"project": "amp/amp.kicad_sch", "version": "3f2a9c0d81b4e7a6", "origin": null}

event: result
data: {"project": "amp/amp.kicad_sch", "study": "bode", "run_id": "7d01…", "origin": "q8z7abk3j9x0w2m1"}
```

- `config`: the config of a project the page shows changed, whether saved
  through the server or written by any other program (checked about once a
  second). `version` is the new version, `null` once the file is gone.
- `result`: a run through the server kept a new latest result for a study of
  that project (for a sweep, at its start). Read it with
  `GET /api/projects/results`; `run_id` is the entry's.
- `origin` is the page that caused the event (from its `X-Spiceanalyst-Page`
  header on the save or run request), or `null` for any other client, such as
  the MCP server. A page is never sent events for its own requests.

Each page tells the server what it shows with `PUT /api/pages/{page_id}`
(`project` is the root-relative schematic path or `null`, `version` the config
version it holds, `null` while the project has no config, so the page is sent a
`config` event when one is created, `unsaved` whether it has unsaved edits) and forgets itself
with `DELETE` or, from `pagehide`, `POST /api/pages/{page_id}/close`. A page
that has had no stream and no report for 150 seconds is dropped (a hidden
tab keeps reporting every minute, so only a page that is gone goes silent that long). A page that
reports a version that differs from the file's is sent a `config` event at once.

```
curl -s -X PUT localhost:8000/api/pages/k3j9x0w2m1q8z7ab -H 'Content-Type: application/json' \
  -d '{"project": "amp/amp.kicad_sch", "version": "3f2a9c0d81b4e7a6", "unsaved": false}'
curl -s localhost:8000/api/pages
curl -s -N 'localhost:8000/api/events?page=k3j9x0w2m1q8z7ab'
```

**UI actions.** What an agent may ask the page to do is listed in one catalogue,
`GET /actions.json` (the file `web/static/actions.json`): `{"version": 1, "actions":
[{"name", "target", "tile_kind"?, "study_types"?, "delivery", "params", "description"}]}`.
`target` is `study` or `tile` (the id the request must carry; `workspace` is
reserved), `delivery` is `all` (every page showing the project) or `one` (one
page: `run`, `run_sweep`, `cancel`), and `params` is a JSON Schema. The actions:
`select_study`, `add_tile`, `close_tile`, `add_trace`, `remove_trace`,
`show_trace`, `hide_trace`, `show_ac_parts`, `set_ac_units`, `set_x_scale`, `fit`,
`run`, `run_sweep`, `cancel`.

```
curl -s -X POST localhost:8000/api/ui/actions -H 'Content-Type: application/json' \
  -d '{"project": "amp/amp.kicad_sch", "action": "add_tile", "study": "bode", "params": {"traces": [{"probe": "/out"}]}}'
-> {"id": "Zq1x...", "action": "add_tile", "project": "amp/amp.kicad_sch",
    "pages": [{"page_id": "k3j9x0w2m1q8z7ab", "status": "applied", "message": null, "tile": "5b1c..."}]}
```

`POST /api/ui/actions` (`project`, `action`, `study`?, `tile`?, `params`?,
`wait_for_page`? up to 30 s) checks the request against the catalogue (`400`
naming the problem), sends an `action` event to the pages and waits up to 5 s for
their replies. Each page's `status` is `applied`, `not_found`, `refused`, `error`
(its reply), `queued` (a background tab; viewing actions only, at most 50 kept)
or `no_answer`. With no page showing the project, `pages` is empty unless
`wait_for_page` waits for one to open. `POST /api/ui/state` (`project`?) asks the
open pages what they show and answers `{"pages": [{"page_id", "project",
"connected", "status", "view"}]}`; a background page has `connected` false and
`view` null. Pages answer with `POST /api/ui/replies/{id}` (header
`X-Spiceanalyst-Page`; `404` for an unknown request or a page it was not sent to).

The stream carries two more events: `action` (`{"id", "project", "action",
"study", "tile", "params"}`) and `state` (`{"id"}`), sent right after `hello`
for actions queued while the page had no stream.

`waveform`, `measure` and `csv` name a probe with `probe` and `kind`:
`voltage` (the default; `probe` is a net) or `current` (`probe` is a current
probe entry such as `Q1:c`). Their responses include `kind`, and values are in
volts or amperes accordingly. Any other `kind` is a `400`; a probe the run did
not record as that kind is a `404`. A current's CSV header and file name use its
label: `time,I(Q1:c)` in `step-response_tran_I_Q1_c_.csv`.

`waveform` returns `{"run_id", "probe", "t0", "t1", "decimated", "points",
"time", "values"}` for `t0 <= t <= t1` (seconds; default: the whole run), drawn
`width` pixels wide (1-10000). `points` counts the run's samples in the window.
With at most `2 × width` of them, every sample is returned (`decimated` false);
otherwise each pixel column's minimum and maximum sample, in time order
(`decimated` true). The nearest sample outside each edge is included so a line
reaches the edges. An unknown or replaced `run_id`, or a probe the run did not
record, is a `404`.

`waveforms` does the same for 1 to 16 `traces` `{"probe", "kind"?}` at once and
returns `{"run_id", "t0", "t1", "decimated", "points", "time", "traces":
[{"probe", "kind", "values"}]}`, one `values` array per trace in request order,
each as long as `time`. When decimating, it keeps every trace's minimum and
maximum per column, so `time` holds at most `2 × width` samples per trace (plus
the two edges), and every value is a recorded sample. A probe the run did not
record is a `404` naming it; an empty list, more than 16 traces or a missing
`width` is a `422`.

```json
{"run_id": "4bc2…", "t0": 0, "t1": 2e-06, "decimated": false, "points": 283,
 "time": [0.0, 2e-09, …],
 "traces": [{"probe": "/Vout", "kind": "voltage", "values": [5.0, 5.0, …]},
            {"probe": "Q1:c", "kind": "current", "values": [5e-12, 5e-12, …]}]}
```

`measure` works on the full-resolution samples, joined by straight lines. For
each of `times` (at most 16) it returns the interpolated value, or `null`
outside the run. With a `gate` `{"t0", "t1"}` (`t0 < t1`) it returns the
statistics over the part of the gate inside the run: `min` and `max` (including
the interpolated edge values), `pp` (max − min), and the time-weighted `mean`
and `rms`; they are `null` when that part has no width. `options` is reserved
for future measurements and must be empty for now (any key is a `400` naming
it); `markers` is reserved for the time points such measurements will mark and
is always `[]`. Nothing is written.

```json
{"run_id": "9e4f65d4e8bb411db40f991810edd1d4", "probe": "/Vout",
 "values": [{"t": 5e-07, "value": 4.999999899998003}, {"t": 3e-06, "value": null}],
 "gate": {"t0": 2e-07, "t1": 1.2e-06, "min": 0.1431241799462084, "max": 4.999999900994137,
          "pp": 4.8568757210479285, "mean": 2.5632325038862294, "rms": 3.5292530819084997},
 "markers": []}
```

`csv` streams the samples with `t0 <= time <= t1` (default: the whole run) as
`text/csv` with a `time,<probe>` header, the same format and file name
(`Content-Disposition: attachment; filename="<kebab-name>_<type>_<probe>.csv"`, unsafe
probe characters replaced by `_`; the study name as it was when the study ran) as `spiceanalyst run`. A window with no samples gives
only the header. Nothing is written on the server. Repeat `probe` for several
columns, in order; `kind` is given once for all of them or once per probe (any
other count is a `400`). The file name then joins the probes with `_`:
`?probe=/Vin&probe=Q1:c&kind=voltage&kind=current` gives `time,/Vin,I(Q1:c)` in
`transient-analysis_tran__Vin_I_Q1_c_.csv`.

**AC runs.** An `ac` run is kept like a `tran` run and returns a summary with the sweep in
hertz and each probe's smallest and largest magnitude |A|:

```json
{"id": "bode", "name": "Bode", "status": "ok", "type": "ac",
 "run_id": "7d01…", "f0": 10, "f1": 1000000, "points": 101, "variation": "dec",
 "probes": {"voltage": {"/out": {"min": 0.001, "max": 0.99995}}, "current": {}}}
```

The server keeps each probe's real and imaginary parts, its magnitude, and its
phase in degrees unwrapped over the whole sweep: the first point lies in
(−180°, 180°] and each later point is within 180° of the one before. A sweep with
too few points per decade can unwrap wrongly where the phase changes fast.

The run endpoints take frequencies instead of times. Sending a time field
(`t0`, `t1`, `times`, `gate`, `options`) to an AC run, or a frequency field
(`f0`, `f1`, `frequencies`, `scale`) to a `tran` run, is a `400` naming it.
`GET /waveform` is a `400` for an AC run; use `POST /waveforms`.

`waveforms` takes `f0` and `f1` (default: the whole sweep) and `scale`, `log`
(the default) or `lin`. With `log` the decimation columns are equal in log10(f),
and `f0` must be above 0. Each trace returns `magnitude` (|A|, volts or amperes)
and unwrapped `phase` (degrees) on one `frequency` array. Decimation keeps both
quantities' extremes:

```json
{"run_id": "7d01…", "f0": 10, "f1": 1000000, "scale": "log", "decimated": false, "points": 101,
 "frequency": [10.0, 11.22, …],
 "traces": [{"probe": "/out", "kind": "voltage", "magnitude": [0.99995, …], "phase": [-0.57, …]}]}
```

`measure` takes up to 16 `frequencies` and returns
`{"run_id", "probe", "kind", "values": [{"f", "magnitude", "phase"}]}`. Values
are interpolated linearly in log10(f) (`scale` `log`, the default) or in f
(`lin`), and are `null` outside the sweep. There are no gate statistics.

`csv` takes `f0` and `f1` (default: the whole sweep) and writes the raw complex
response, never converted or unwrapped. The header is
`frequency,<probe>_re,<probe>_im` with two columns per probe, and the file is
named as for `spiceanalyst run`: `?probe=/in&probe=/out&f0=100&f1=1000` gives
`frequency,/in_re,/in_im,/out_re,/out_im` in `bode_ac__in__out.csv`.

`stimulus/functions` lists each function in SPICE order, as the UI's editor
uses it: `{"name", "points", "random", "params": [{"name", "label",
"required", "default", "fillable", "fill", "named"}]}`. `default` is the text
shown for an empty input (`"0"`, `"TSTEP"`, `"1/TSTOP"`, …); `fill` is what an
empty parameter is written as when a later one is set (`null` when it must be
set instead); `named` marks PWL's `r` and `td`.

`stimulus/preview` validates the stimulus and optional `DC` like a harness
source, runs that source alone through ngspice and returns `{"t0", "t1",
"points", "decimated", "time", "values", "random"}`, decimated to `width`
pixels (1-2000, default 200) like `waveform`. The window starts at 0 and comes
from the stimulus's own timing: one period for `PULSE` (`td + per`) and `SIN`
(`td + 1/f`), one modulation period for `SFFM`/`AM`, `td2 + 5·tau2` for `EXP`,
the point sequence (plus one repeat with `r`) for `PWL`, `200·nt` for
`TRNOISE` and `td + 50·ts` for `TRRANDOM`. Defaults that depend on the analysis
are written out as if TSTOP = 1ms and TSTEP = 1µs (for the preview only).
`random` is true for `TRNOISE`/`TRRANDOM`, whose preview is one random sample.
An invalid stimulus or an ngspice error is a `422` `{"error"}` with the
message. Nothing is written under the root and nothing is kept.

```json
{"t0": 0.0, "t1": 6e-06, "points": 1021, "decimated": true, "random": false,
 "time": [0.0, 6.768e-08, …], "values": [0.0, 0.0, …]}
```

```bash
curl -s 'http://127.0.0.1:8000/api/projects/config?path=basic_R_divider/basic_R_divider.kicad_sch'
curl -s 'http://127.0.0.1:8000/api/projects/netlist/status?path=basic_R_divider/basic_R_divider.kicad_sch'
curl -s -X POST http://127.0.0.1:8000/api/projects/netlist/export \
  -H 'Content-Type: application/json' -d '{"path": "basic_R_divider/basic_R_divider.kicad_sch"}'
curl -s -X POST http://127.0.0.1:8000/api/projects/run \
  -H 'Content-Type: application/json' \
  -d '{"path": "basic_R_divider/basic_R_divider.kicad_sch", "study_id": "op"}'
curl -s 'http://127.0.0.1:8000/api/projects/results?path=basic_R_divider/basic_R_divider.kicad_sch'
curl -s 'http://127.0.0.1:8000/api/sweeps/0e6c4f7d2b5a4c4e9f1d3a8b6c2e1f00?since=0'
curl -s -OJ 'http://127.0.0.1:8000/api/sweeps/0e6c4f7d2b5a4c4e9f1d3a8b6c2e1f00/files/parquet'   # saves step_tran.parquet
curl -s -X POST http://127.0.0.1:8000/api/sweeps/0e6c4f7d2b5a4c4e9f1d3a8b6c2e1f00/curves \
  -H 'Content-Type: application/json' \
  -d '{"probe": "/out", "points": [0, 1, 2], "width": 800, "t0": 0, "t1": 2e-3}'
curl -s -OJ 'http://127.0.0.1:8000/api/sweeps/7a1d0c2e9b8f4d6a8c3e5f1b2d4a6c80/curves/csv?probe=/out&point=0&point=1&point=2&column=R1'   # saves bode_ac__out_by_R1.csv
curl -s 'http://127.0.0.1:8000/api/runs/4bc2c58d83904e208d8cd995ee0b09e0/waveform?probe=/Vout&width=800&t0=0&t1=1e-6'
curl -s -X POST http://127.0.0.1:8000/api/runs/4bc2c58d83904e208d8cd995ee0b09e0/waveforms \
  -H 'Content-Type: application/json' \
  -d '{"traces": [{"probe": "/Vout"}, {"probe": "Q1:c", "kind": "current"}], "width": 800}'
curl -s -X POST http://127.0.0.1:8000/api/runs/4bc2c58d83904e208d8cd995ee0b09e0/measure \
  -H 'Content-Type: application/json' \
  -d '{"probe": "/Vout", "times": [5e-7, 3e-6], "gate": {"t0": 2e-7, "t1": 1.2e-6}}'
curl -s -OJ 'http://127.0.0.1:8000/api/runs/4bc2c58d83904e208d8cd995ee0b09e0/csv?probe=/Vout'   # saves transient-analysis_tran__Vout.csv
curl -s -OJ 'http://127.0.0.1:8000/api/runs/4bc2c58d83904e208d8cd995ee0b09e0/csv?probe=/Vin&probe=/Vout'   # saves transient-analysis_tran__Vin__Vout.csv
curl -s http://127.0.0.1:8000/api/simulator
curl -s http://127.0.0.1:8000/api/stimulus/functions
curl -s -X POST http://127.0.0.1:8000/api/stimulus/preview \
  -H 'Content-Type: application/json' \
  -d '{"stimulus": {"type": "PULSE", "params": {"v1": 0, "v2": 5, "td": "1u", "tr": "10n", "tf": "10n", "pw": "2u", "per": "5u"}}, "width": 96}'
```
