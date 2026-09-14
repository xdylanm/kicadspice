# Usage

## Prerequisites

* `ngspice` must be installed and available on `PATH`.


## Study Configuration

`kicadspice run` runs simulation studies defined in a structured JSON
configuration and reports each study's results:

```bash
kicadspice run study.json
kicadspice run --study dc study.json   # run only the study with id "dc"
kicadspice run --json study.json       # write results as JSON instead of text
kicadspice run --output-dir out study.json   # write tran CSV output to out/
```

A configuration declares a `project` (a `.kicad_sch` path) and one or more
`studies`. Two study types are supported: `"op"` (operating-point) and
`"tran"` (transient).

```json
{
    "project": "basic_R_divider.kicad_sch",
    "studies": [
        {
            "id": "dc",
            "name": "DC analysis",
            "type": "op",
            "probes": ["/Vout"]
        }
    ]
}
```

`project` is resolved to its netlist by convention: the same directory, with
the schematic's extension swapped for `.cir` (e.g. `basic_R_divider.kicad_sch`
resolves to `basic_R_divider.cir` alongside it). Each study adds `.op` to an
isolated temporary copy of that netlist, leaving the supplied file unchanged.

Every requested study runs and reports independently: a failure in one study
does not prevent others from running. The command exits with a nonzero status
if any requested study failed.

## Transient Analysis Studies

A study with `"type": "tran"` runs a `.tran` simulation instead and writes
each probe's waveform to its own CSV file. It requires an `analysis` object
with the transient timing parameters ngspice's `.tran` statement needs:

```json
{
    "project": "bjt_inverter.kicad_sch",
    "studies": [
        {
            "id": "tran",
            "name": "Transient analysis",
            "type": "tran",
            "probes": ["/Vout"],
            "analysis": {
                "tstep": 1e-8,
                "tstop": 5e-7,
                "tstart": 0,
                "uic": false
            }
        }
    ]
}
```

`tstep` and `tstop` are required; `tstart` and `uic` are optional. A `"tran"`
study missing `analysis`, or missing `tstep`/`tstop` within it, is a
config-level failure reported before any study runs.

For each probe, the command writes a CSV file with a `time,<probe>` header
row followed by one row per simulation time point. Files are named
`<study-id>.<sanitized-probe>.csv`, where every `/` or other
filesystem-unsafe character in the probe name is replaced with `_` (e.g.
probe `/Vout` in study `tran` writes `tran._Vout.csv`).

By default, CSV files are written to the configuration file's directory. Use
`--output-dir <dir>` to write them elsewhere instead:

```bash
kicadspice run --output-dir ./results study.json
```

In text output, a successful `"tran"` study lists the CSV file path written
for each probe; with `--json`, its `probes` object maps each probe name to
the written file path (instead of a voltage, as for `"op"` studies).

## Parameter Overrides

A study may declare a `parameters` list to override named components' values
before that study's simulation runs. Each entry is an object with a `ref`
(a component reference from the resolved netlist, e.g. `R1`) and a `value`
to set on it (e.g. `47k`):

```json
{
    "project": "basic_R_divider.kicad_sch",
    "studies": [
        {
            "id": "dc",
            "name": "DC analysis",
            "type": "op",
            "probes": ["/Vout"],
            "parameters": [{"ref": "R1", "value": "47k"}]
        }
    ]
}
```

Overrides apply only to the study that declares them, on a private copy of
the netlist, and do not affect other studies in the same configuration —
comparing behavior across a component value means declaring one study per
value. A `parameters` entry whose `ref` does not exist in the netlist is a
failure for that study only: other requested studies still run and report
their own outcome, and the command exits with a nonzero status.

`parameters` is optional; a study without it runs unmodified. Each entry
must be an object with non-empty `ref` and `value` fields — a malformed
`parameters` entry is a config-level failure reported before any study runs.



