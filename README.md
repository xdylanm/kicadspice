# KiCad + SPICE

A library for interactive SPICE simulation with KiCad and ngspice.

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
KiCad net names, including hierarchical names such as `/sub/Vin`, are passed
to the simulator unchanged.

Every requested study runs and reports independently: a failure in one study
does not prevent others from running. The command exits with a nonzero status
if any requested study failed.

`ngspice` must be installed and available on `PATH`.

## Principles

* KiCad manages the symbol libraries with associated models
    * models can be maintained in a separate folder/repo; paths should be portable and use KiCad project variables
    * custom/derived symbol libraries in KiCad format maintain the connection between symbol and model, including pin assignments 
* ngspice is the simulator. It is treated as an engine only (runs in batch mode, other tools pre-process netlist inputs and post-process raw outputs)
* A separate simulation project configuration connects the global simulation settings and the schematic file (one to one)
    * a simulation project may contain one or more studies; each study may have independent simulation settings (e.g. a DC operating point study, a transient analysis study, etc.)
* No back annotation to the schematic until the protobuf interface to KiCad schematics is complete (KiCad 11?)
    * manual netlist export from the KiCad schematic editor is required; the controller can watch the netlist file for updates; netlist consistency checks at each update
    * probing is handled in the controller, manual net naming where required in the KiCad schematic: this becomes the interface contract between schematic and controller
    * parameterization and parametric sweeps are managed by the controller; the KiCad netlist is treated as a single nominal configuration
    * updated component annotations (e.g. R14 -> R5) will break parameter substitutions; this is a documented limitation
* spicelib (https://github.com/nunobrum/spicelib) is the basis of the controller
    * takes the nominal netlist as input (SpiceEditor)
    * manages pre-processing of the netlist to update simulation configuration, parameter substitution, etc.
    * adequate consistency checks are required (e.g. all devices have models, ground is correctly set to net 0, etc.)
* yaml2plot (https://github.com/Jianxun/yaml2plot) is used for waveform visualization
    * supersedes the standard wave-view plotter
    