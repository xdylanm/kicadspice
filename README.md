# KiCad + SPICE

A library for interactive SPICE simulation with KiCad and ngspice.

## Principles

* KiCad manages the symbol libraries with associated models
    * models can be maintained in a separate folder/repo; paths should be portable and use KiCad project variables
    * custom/derived symbol libraries in KiCad format maintain the connection between symbol and model, including pin assignments 
* ngspice is the simulator. It is treated as an engine only (runs in batch mode, other tools pre-process netlist inputs and post-process raw outputs)
* A separate simulation project configuration connects the global simulation settings and the schematic file (one to one)
    * a simulation project may contain one or more studies; each study may have independent simulation settings (e.g. a DC operating point study, a transient analysis study, etc.)
    * a simulation project and studies may describe additional directives to exclude symbols from simulation, apply sources, parameterize values, isolate a sub-circuit, etc.. 
        * example: isolate a sub-circuit; define a test harness; sweep parameterized component values; make a decision based on analysis
        * maintain the schematic as a symbolic description of the physical circuit that is 1:1
        * different simulation "views" (studies) reference the circuit without modifying its topology. 
        * In the future, *if* a later version of KiCad supports dynamic interaction with the schmematic via API, the controller could use the KiCad schematic viewer to display/edit the configurations of different studies -- don't assume that will be the case though.
* No back annotation to the schematic until the protobuf interface to KiCad schematics is complete (KiCad 11?)
    * manual netlist export from the KiCad schematic editor is required; the controller can watch the netlist file for updates; netlist consistency checks at each update
    * probing is handled in the controller, manual net naming where required in the KiCad schematic: this becomes the interface contract between schematic and controller
    * parameterization and parametric sweeps are managed by the controller; the KiCad netlist is treated as a single nominal configuration
    * updated component annotations (e.g. R14 -> R5) will break parameter substitutions; this is a documented limitation
* netlistmod (https://pypi.org/project/netlistmod/) is the netlist editing layer of the controller
    * takes the nominal netlist as input (Netlist.load)
    * manages pre-processing of the netlist to update simulation configuration, parameter substitution, etc.
    * adequate consistency checks are required (e.g. all devices have models, ground is correctly set to net 0, etc.)
* yaml2plot (https://github.com/Jianxun/yaml2plot) is used for waveform visualization
    * supersedes the standard wave-view plotter
    
## Continuous integration

Every pull request to `main` runs the test suite via GitHub Actions (`.github/workflows/ci.yml`, job `test`). By convention, changes merge to `main` only through a pull request whose `test` check has passed; this is not yet enforced by branch protection (planned once the repo is public). Reproduce locally with:

```bash
pip install -e ".[dev]" && pytest
```

Tests that need `ngspice` plus the external `openjellybean` model library skip when it is unavailable (as in CI).
