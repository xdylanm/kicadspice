# Usage

## Prerequisites

* `ngspice` must be installed and available on `PATH`.


## Operating-Point Studies

`kicadspice run` runs simulation studies defined in a structured JSON
configuration and reports each study's results:

```bash
kicadspice run study.json
kicadspice run --study dc study.json   # run only the study with id "dc"
kicadspice run --json study.json       # write results as JSON instead of text
```

A configuration declares a `project` (a `.kicad_sch` path) and one or more
`studies`. Only the `"op"` (operating-point) study type is currently
supported.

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

