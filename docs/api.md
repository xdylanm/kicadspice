# HTTP API

Served by `kicadspice serve` under `/api` (interactive docs at `/api/docs`).
A project is identified by the root-relative POSIX path of its `.kicad_sch`
(`path`); its config is the sibling `<name>.json`. Errors are
`{"error": "<message>"}`: `400` for a path outside the root, a bad
waveform/CSV window or a bad measure request, `404` for a missing schematic/config/study/run/probe, `409`
for an existing config or a save conflict, `422` for an invalid config (or a
`width` out of range).

| Request | Response |
|---|---|
| `GET /api/info` | `{"root"}`: the resolved `--root` (the UI keys its stored layouts by it) |
| `GET /api/projects` | `[{"path", "has_config", "has_netlist"}]` |
| `POST /api/projects` `{"path"}` | `201 {"config", "version"}`: creates `<name>.json` with one empty `op` study |
| `GET /api/projects/config?path=` | `{"config", "version"}` |
| `PUT /api/projects/config?path=` `{"config", "version", "overwrite"?}` | `{"version"}`; validates first; `409` when `version` is stale unless `overwrite` |
| `GET /api/projects/netlist?path=` | `{"available": true, "nets", "components"}` or `{"available": false, "reason"}` |
| `POST /api/projects/run` `{"path", "study_id"}` | `op`: one study result as printed by `kicadspice run --json`, `{"id", "name", "status", "probes" \| "error"}`. `tran`: a run summary (below) or `{"id", "name", "status": "error", "error"}` |
| `GET /api/runs/{run_id}/waveform?probe=&width=&t0=&t1=` | one probe's samples in a time window (below) |
| `POST /api/runs/{run_id}/measure` `{"probe", "times"?, "gate"?, "options"?}` | values at times and gate statistics (below) |
| `GET /api/runs/{run_id}/csv?probe=&t0=&t1=` | one probe's full-resolution samples as a CSV download (below) |

`version` is an opaque token (the config file's mtime in nanoseconds); send
back the one you last received. `run` executes the study as saved on disk.

A `tran` run writes no CSV files. The server keeps its data in memory as the
study's latest run (a new run of the study discards the previous one; all runs
are lost when the server stops) and returns a summary:

```json
{"id": "tran", "name": "Transient analysis", "status": "ok", "type": "tran",
 "run_id": "4bc2c58d83904e208d8cd995ee0b09e0", "t0": 0, "t1": 2e-06, "points": 283,
 "probes": {"/Vin": {"min": 0, "max": 1}, "/Vout": {"min": 0.143, "max": 5.0}}}
```

`waveform` returns `{"run_id", "probe", "t0", "t1", "decimated", "points",
"time", "values"}` for `t0 <= t <= t1` (seconds; default: the whole run), drawn
`width` pixels wide (1-10000). `points` counts the run's samples in the window.
With at most `2 × width` of them, every sample is returned (`decimated` false);
otherwise each pixel column's minimum and maximum sample, in time order
(`decimated` true). The nearest sample outside each edge is included so a line
reaches the edges. An unknown or replaced `run_id`, or a probe the run did not
record, is a `404`.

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
(`Content-Disposition: attachment; filename="<study>.<probe>.csv"`, unsafe
characters replaced by `_`) as `kicadspice run`. A window with no samples gives
only the header. Nothing is written on the server.

```bash
curl -s 'http://127.0.0.1:8000/api/projects/config?path=basic_R_divider/basic_R_divider.kicad_sch'
curl -s -X POST http://127.0.0.1:8000/api/projects/run \
  -H 'Content-Type: application/json' \
  -d '{"path": "basic_R_divider/basic_R_divider.kicad_sch", "study_id": "op"}'
curl -s 'http://127.0.0.1:8000/api/runs/4bc2c58d83904e208d8cd995ee0b09e0/waveform?probe=/Vout&width=800&t0=0&t1=1e-6'
curl -s -X POST http://127.0.0.1:8000/api/runs/4bc2c58d83904e208d8cd995ee0b09e0/measure \
  -H 'Content-Type: application/json' \
  -d '{"probe": "/Vout", "times": [5e-7, 3e-6], "gate": {"t0": 2e-7, "t1": 1.2e-6}}'
curl -s -OJ 'http://127.0.0.1:8000/api/runs/4bc2c58d83904e208d8cd995ee0b09e0/csv?probe=/Vout'   # saves tran._Vout.csv
```
