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
* Waveforms are plotted in the browser UI (`kicadspice serve`), using uPlot (vendored)
    * the server keeps each run's full-resolution data and sends only what a plot can show (min/max per pixel column), so long runs stay responsive
    * supersedes the standard wave-view plotter
    
## Continuous integration

Every pull request to `main` runs the test suite via GitHub Actions (`.github/workflows/ci.yml`). The `test` job runs everything except the tests that need KiCad; the `kicad` job runs those on Linux, once each for KiCad 9.0, 10.0 and 11.0 (see [Testing KiCad versions](#testing-kicad-versions)). `test (windows)` and `kicad (windows)` do the same on Windows, with the official Windows builds of ngspice (`ngspice_con`) and KiCad. On Windows a pull request runs only KiCad 10.0, the latest stable; a push to `main` runs all three. The Windows KiCad builds are pinned in `ci.yml` (`KICAD_WINDOWS`) and bumped by hand, while Linux follows each version's latest release. By convention, changes merge to `main` only through a pull request whose checks have passed; this is not yet enforced by branch protection (planned once the repo is public). Reproduce locally with:

```bash
pip install -e ".[dev]" && pytest
```

The dev extra installs [`openjellybean`](https://pypi.org/project/openjellybean/) (>= 0.6.0), the SPICE model library used by the `clk_pulse` test asset. The simulation tests also need **ngspice 47 or later** (the library's VDMOS models require it; Ubuntu's packaged ngspice is older, so CI builds 47 from source on Linux and uses the official 47 build on Windows). With an older or missing ngspice, those tests are skipped with a reason; in CI a skip fails the job. The web tests also need **Node.js**, to run the page's JavaScript modules; CI uses Node 24.

Tests resolve the library from `OPENJELLYBEAN_LIB` if set (e.g. to test a working copy of openjellybean), otherwise from the installed package. Each simulation test runs on a temporary copy of the asset whose `jellybean.lib` include is rewritten to that path, so the checked-in netlist (in each asset's `_spice/` folder) needs no machine-specific path (any `.include` ending in `jellybean.lib` is substituted). To use a non-default ngspice, set `NGSPICE_EXE`. On Windows, kicadspice looks for `ngspice_con` on PATH before `ngspice`, because the Windows `ngspice.exe` is a GUI program that opens a window on every run; if you set `NGSPICE_EXE` there, point it at `ngspice_con.exe`.

### Testing KiCad versions

The tests marked `kicad` run the real `kicad-cli`, once per supported KiCad version (9.0, 10.0 and 11.0). Name each version's `kicad-cli` in its own environment variable:

| Variable | KiCad version |
|---|---|
| `KICAD_CLI_9_0` | 9.0 |
| `KICAD_CLI_10_0` | 10.0 |
| `KICAD_CLI_11_0` | 11.0 |

```bash
export KICAD_CLI_10_0=~/.local/bin/kicad-cli-k10
pytest -m kicad                    # every version that is available
pytest -m kicad -k kicad-10.0      # one version
pytest -m "not kicad"              # none
```

* The tests check the X.Y of the X.Y.Z that `kicad-cli version` prints. If a variable is set and its `kicad-cli` is missing, doesn't run or is another version, the tests **fail**.
* When a version's variable is unset, `KICAD_CLI` or the `kicad-cli` on PATH is used if it is that version. Otherwise that version is **skipped**, with a reason.
* A release candidate or nightly build can print the same version as the release (11.0.0-rc1 prints `11.0.0`), so check which build you installed.
* The tests set `OPENJELLYBEAN_DIR` to the model library's folder, so it needn't be defined in each KiCad version's settings.

**Workflow tests.** `tests/test_workflows.py` runs the standard workflow end to end in each mode: `kicadspice run`, `serve`, `ui` (started by the KiCad plugin's launcher code) and `mcp`. Each test copies the `opa_ckts` project saved by that KiCad version (`tests/assets/opa/<linux or windows>/<version>/`), exports its netlists, runs `op` at the root, `tran` on the Active Rectifier sheet and `ac` on the Inverting Sum sheet, and compares the results with the circuit's calculated values. Keep those projects as KiCad saves them, with no `_spice` folder or study config. On a platform with no saved project, that version is skipped.

```bash
pytest tests/test_workflows.py                  # every mode and available version
pytest tests/test_workflows.py -k "mcp and kicad-11.0"
```

They don't click the plugin's button in KiCad or use the page in a real browser, so check those by hand.

**AppImages.** An AppImage has no separate `kicad-cli` file, so give each version a wrapper script and make it executable (`chmod +x`). For example, `~/.local/bin/kicad-cli-k10`:

```sh
#!/bin/sh
exec "$HOME/.local/bin/kicad-10.0.9-x86_64.AppImage" kicad-cli "$@"
```

**CI.** Each `kicad` job installs its version from KiCad's Ubuntu package archive (`ppa:kicad/kicad-<version>-releases`), so it tests the latest release published there. A skipped test fails the job.

**Windows.** Point each variable at that version's `bin\kicad-cli.exe`, for example `%LOCALAPPDATA%\Programs\KiCad\10.0\bin\kicad-cli.exe`.
