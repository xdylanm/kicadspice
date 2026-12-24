# spiceanalyst user guide

## Contents

* [Overview](#overview)
* [Installation](#installation)
  * [Requirements](#requirements)
  * [Installing spiceanalyst](#installing-spiceanalyst)
  * [Upgrading from kicadspice](#upgrading-from-kicadspice)
  * [ngspice](#ngspice)
  * [kicad-cli](#kicad-cli)
  * [KiCad plugin](#kicad-plugin)
  * [Project layout](#project-layout)
* [Quick start](#quick-start)
* [Study Configuration and Batch Execution](#study-configuration-and-batch-execution)
  * [General structure](#general-structure)
  * [Config schema](#config-schema)
  * [Simulator Settings](#simulator-settings)
  * [Study definition](#study-definition)
  * [Analyses](#analyses)
  * [Probes](#probes)
  * [Parameter Overrides](#parameter-overrides)
  * [Parameter Sweeps](#parameter-sweeps)
  * [Test Harness Sources](#test-harness-sources)
  * [Other operations](#other-operations)
* [Web UI](#web-ui)
  * [Starting the web UI with `spiceanalyst serve`](#starting-the-web-ui-with-spiceanalyst-serve)
  * [Opening the UI for a project (`spiceanalyst ui`)](#opening-the-ui-for-a-project-spiceanalyst-ui)
  * [Launcher troubleshooting](#launcher-troubleshooting)
  * [Workflow](#workflow)
  * [Traces and plotting](#traces-and-plotting)
* [Agentic Interface (MCP)](#agentic-interface-mcp)
  * [Asking the agent to show things in the page](#asking-the-agent-to-show-things-in-the-page)

## Overview

spiceanalyst simulates KiCad schematics with ngspice. It reads the SPICE netlist that KiCad exports, keeps what to simulate (the *studies*) in a JSON config beside the schematic, and never changes the schematic. A study is an operating point (`op`), a transient analysis (`tran`) or an AC analysis (`ac`), with the nets and currents to probe and, if you want, parameters to override and sweep.

There are four ways to run it, all on the same config:

* **Command line.** `spiceanalyst run study.json` runs the studies, prints values and writes waveforms to CSV files. Use it in scripts and batch runs (see [Study Configuration and Batch Execution](#study-configuration-and-batch-execution)).
* **Web UI.** `spiceanalyst serve` or `spiceanalyst ui` opens a browser UI to edit studies, run them and plot the results (see [Web UI](#web-ui)).
* **KiCad plugin.** A button in KiCad that opens the web UI on the open project (see [KiCad plugin](#kicad-plugin)).
* **An agent.** `spiceanalyst mcp` lets an AI agent list, edit and run studies and read the results (see [Agentic Interface (MCP)](#agentic-interface-mcp)).

What spiceanalyst does not do:

* It supports single runs and parameter sweeps. Yield analysis (Monte Carlo and the like), optimization and training reduced-order models must be built on top of it, outside spiceanalyst, from runs and sweeps.
* Its plots cover the common traces of single runs and sweeps. More complex visualizations are built outside spiceanalyst, from the exported data (CSV and Parquet files, or the [HTTP API](api.md)).

## Installation

### Requirements

* Python 3.13 or later.
* ngspice 47 or later, the version spiceanalyst is tested with. With an older one, studies still run, but `spiceanalyst run`, the web UI and the MCP server warn about it.
* KiCad 9 or later, for `kicad-cli`, which exports the netlist without opening the
  schematic editor (see [Exporting the Netlist](#exporting-the-netlist)). An export with
  an older one fails and says so. Simulating
  needs only ngspice: if you export the netlist from the schematic editor yourself,
  you don't need `kicad-cli`.

### Installing spiceanalyst

```bash
uv tool install spiceanalyst       # recommended: installs the spiceanalyst command
pipx install spiceanalyst          # or with pipx
pip install spiceanalyst           # or into a virtual environment you have activated
spiceanalyst --version
```

`uv` fetches a suitable Python when yours is older than 3.13.

### Upgrading from kicadspice

spiceanalyst 0.2.0 is kicadspice 0.1.0 under a new name. Your configs and `_spice/` folders work as they are.

1. Stop its servers, then replace the package:

   ```bash
   kicadspice ui --stop --all        # while kicadspice 0.1.0 is still installed
   uv tool uninstall kicadspice
   uv tool install spiceanalyst
   ```

2. In KiCad's plugins folder, delete the old plugin's folder and copy in the new one (see [KiCad plugin](#kicad-plugin)).
3. Rename the environment variables you set: `KICADSPICE_EXE`, `KICADSPICE_KICAD_CLI` and `KICADSPICE_CACHE_DIR` now start with `SPICEANALYST_`.
4. Register the MCP server again (see [Agentic Interface (MCP)](#agentic-interface-mcp)) and remove the old entry: `claude mcp remove kicadspice`.
5. If a config has a `$schema` line, change it to the URL under [Config schema](#config-schema), so that your editor finds the schema. The config runs either way.

Panel sizes and plot layouts saved in the browser are not carried over.

### ngspice

spiceanalyst runs `ngspice` in batch mode. It uses the one named by `NGSPICE_EXE`, else the first one on `PATH`. Check the version with `ngspice -v`.

**Linux.** Many distributions ship an older ngspice than 47. Build the release from source (a C compiler and `make` are enough; this is what the project's CI does):

```bash
curl -fsSL -o ngspice.tar.gz "https://sourceforge.net/projects/ngspice/files/ng-spice-rework/47/ngspice-47.tar.gz/download"
tar xzf ngspice.tar.gz && cd ngspice-47
./configure --prefix="$HOME/ngspice" --disable-debug --with-x=no --without-readline
make -j"$(nproc)" && make install
export PATH="$HOME/ngspice/bin:$PATH"       # or: export NGSPICE_EXE="$HOME/ngspice/bin/ngspice"
```

**Windows.** Download `ngspice-47_64.7z` from the ngspice files on SourceForge (`ng-spice-rework/47`) and extract it, for example with 7-Zip, to `C:\ngspice`. Then do one of these:

* add `C:\ngspice\Spice64\bin` to your `PATH` (search for "environment variables" in Windows settings). spiceanalyst looks for `ngspice_con` before `ngspice`;
* or set `NGSPICE_EXE` to `C:\ngspice\Spice64\bin\ngspice_con.exe`.

Use the console build, `ngspice_con.exe`: the Windows `ngspice.exe` is a GUI program that opens a window on every run. Open a new terminal and check with `ngspice_con -v`.

### kicad-cli

spiceanalyst runs `kicad-cli` only to export netlists. When `KICAD_CLI` is set, it always uses that one. Otherwise it chooses one per project: the kicad-cli of the KiCad that started the plugin, `kicad-cli` on `PATH`, or one in KiCad's standard install folders, preferring one at least as new as the KiCad that saved the schematic (see "Which kicad-cli" under [Exporting the Netlist](#exporting-the-netlist)). Check one with `kicad-cli version`.

* **Linux.** Install KiCad 9 or later; the `kicad-cli` command is then on `PATH`. A package from your distribution may be older than 9; on Ubuntu, KiCad's own PPA (`ppa:kicad/kicad-10.0-releases`) has current releases. For an AppImage, see [Exporting the Netlist](#exporting-the-netlist).
* **Windows.** The KiCad installer doesn't put `kicad-cli` on `PATH`, but spiceanalyst finds it in KiCad's standard install folders: `<KiCad folder>\bin\kicad-cli.exe`, with `C:\Program Files\KiCad\<version>\bin` for an install for all users and `%LOCALAPPDATA%\Programs\KiCad\<version>\bin` for an install for the current user only. For KiCad installed elsewhere, or to always use one version, set `KICAD_CLI` to that file, for example `C:\Program Files\KiCad\10.0\bin\kicad-cli.exe`.
* **Path variables.** Each KiCad version keeps its own path variables (Preferences > Configure Paths), and `kicad-cli` reads those of its own version. A variable that a model library's path uses must be defined in the KiCad version whose `kicad-cli` you use.


### KiCad plugin

The `kicad_plugin/` folder in this repository is a KiCad 9+ plugin that adds an
**Open in spiceanalyst** button to KiCad's toolbar. It asks KiCad for the
project of the open board (or, failing that, the open schematic) and runs
`spiceanalyst ui <project>.kicad_pro`, so the UI opens on that project. It does
not contain spiceanalyst: install spiceanalyst as a command first (for example with
`uv tool install` or `pipx install`) and check that `spiceanalyst ui --help` works
in a terminal.

The button is in the PCB editor, so open the board even when you only work on
the schematic. On KiCad 11 it can be added to the schematic editor too (step 4).

To install it by hand:

1. Copy `kicad_plugin/` into your KiCad version's plugins folder under any name,
   for example `spiceanalyst`:

   | KiCad | Linux plugins folder                            | Windows plugins folder                                   | Button in                                   |
   |-------|-------------------------------------------------|----------------------------------------------------------|---------------------------------------------|
   | 9.0   | `~/.local/share/kicad/9.0/plugins/spiceanalyst/`  | `%USERPROFILE%\Documents\KiCad\9.0\plugins\spiceanalyst\`  | PCB editor                                  |
   | 10.0  | `~/.local/share/kicad/10.0/plugins/spiceanalyst/` | `%USERPROFILE%\Documents\KiCad\10.0\plugins\spiceanalyst\` | PCB editor                                  |
   | 11.0  | `~/.local/share/kicad/11.0/plugins/spiceanalyst/` | `%USERPROFILE%\Documents\KiCad\11.0\plugins\spiceanalyst\` | PCB editor; schematic editor too (step 4)   |

   (Tools > External Plugins > Open Plugin Directory opens the folder for the
   older kind of plugin, `scripting/plugins`; this plugin does not go there.)
2. Turn on Preferences > Preferences > Plugins > **Enable KiCad API**. On Linux
   that page also sets the Python interpreter KiCad builds plugin environments
   with (for example `/usr/bin/python3`); on Windows KiCad uses its own Python.
   Each KiCad version keeps its own preferences, so do this in every version
   you use.
3. Restart KiCad and open a board. The first time, KiCad builds the plugin's
   Python environment in the background and installs `kicad-python` into it,
   which needs a network connection and can take a minute; the button appears
   once that is done. Preferences > PCB Editor > Plugins lists the action and
   whether its button is shown.
4. Optional, **KiCad 11 only**: to have the button in the schematic editor as
   well, change `"scopes": ["pcb"]` to `"scopes": ["pcb", "schematic"]` in the
   copied `plugin.json` and restart KiCad. The button then works from either
   editor. Don't do this in KiCad 9 or 10: they show the button in the
   schematic editor but can't tell the plugin the project there, and after it
   has been used there KiCad 9 stops running the plugin from the PCB editor
   until KiCad is restarted.

KiCad started from a desktop menu often has a shorter `PATH` than your terminal
(on Linux it usually lacks `~/.local/bin`). The plugin therefore looks for
spiceanalyst in this order:

1. the `SPICEANALYST_EXE` environment variable, if set (the full path of the
   executable);
2. `spiceanalyst` on `PATH`;
3. the usual user install folders: `~/.local/bin` on Linux;
   `%USERPROFILE%\.local\bin`, `%APPDATA%\Python\Python313\Scripts` and
   `%LOCALAPPDATA%\Programs\Python\Python313\Scripts` on Windows.

The plugin also asks KiCad where its own kicad-cli is and passes that to
spiceanalyst as `SPICEANALYST_KICAD_CLI`. It is a preference, not an override like
`KICAD_CLI`: a project saved by a newer KiCad is still exported with a newer
kicad-cli when one is installed (see "Which kicad-cli" under [Exporting the Netlist](#exporting-the-netlist)). A
spiceanalyst server that is already running for the project's folder keeps the
environment it was started with, so it doesn't see a later KiCad's hint; it
still chooses kicad-cli for each project from `PATH` and the install folders.
Older KiCad or kicad-python versions that can't report it are handled as before.

When something goes wrong, the plugin shows an error dialog saying what
happened. On Linux it uses wxPython, which KiCad's packages install, or else
`zenity`. The full message is also written to `spiceanalyst-plugin.log` in the
system temp folder (`/tmp` on Linux, `%TEMP%` on Windows), which the dialog
names. The log records every run, successful or not (time, KiCad version,
whether the project came from the board or the schematic, its path, the
kicad-cli that KiCad reported and the launcher's output), and keeps only the
most recent ~64 KB. The messages are:

* **spiceanalyst not found.** Install it, or set `SPICEANALYST_EXE` where KiCad can
  see it (a user environment variable on Windows; on Linux, for example, in
  `~/.profile`, then log in again) and restart KiCad.
* **KiCad API not reachable.** Turn on **Enable KiCad API** (step 2) in this
  KiCad version and try again.
* **No board or schematic open** or **No project folder.** Open the project's
  board in the PCB editor (in KiCad 11 with step 4, the board or the schematic)
  from its KiCad project. A file opened on its own has no project folder; run
  `spiceanalyst ui path/to/project.kicad_pro` instead.
* **spiceanalyst could not open the project.** The dialog shows the launcher's
  error, the same one `spiceanalyst ui` prints in a terminal.
* **spiceanalyst could not open a browser.** The UI is running; the dialog shows
  the launcher's output with the URL to open yourself.
* **Clicking the button does nothing.** Check the log: it gains an entry for
  every run, so a click with no new entry means KiCad did not start the plugin.
  Restart KiCad; on KiCad 9 or 10, also undo step 4 if you made it.
* **No button.** Check that the plugin's folder holds `plugin.json` directly,
  that **Enable KiCad API** is on in this KiCad version (each version has its
  own setting), and that the action is ticked under Preferences > PCB Editor >
  Plugins. If it is not listed at all, the plugin's Python
  environment could not be built; start KiCad from a terminal with
  `KICAD_ENABLE_WXTRACE=1 WXTRACE=KICAD_API kicad` to see why.

### Project layout

Everything spiceanalyst generates goes in one `_spice/` folder beside the schematic,
so only the config sits next to the `.kicad_pro`:

```
my-project/
    my-project.kicad_pro
    my-project.kicad_sch
    my-project.json          # spiceanalyst config (edited by the web UI)
    _spice/
        my-project.cir       # exported netlist (and my-project.<sheet>.cir)
        data/                # `spiceanalyst run` output: CSV, Parquet
        lib/                 # optional: your libraries, referenced as lib/x.lib
```

spiceanalyst creates `_spice/` when it exports a netlist and `_spice/data/` when it
runs studies. It never creates `_spice/lib/` or a `.gitignore`. Web UI results
stay in the server's scratch folder, not in `_spice/`.

To keep the generated files out of git but keep libraries you put in `lib/`,
add these two lines to the project's `.gitignore` (a plain `_spice/` pattern
excludes the folder itself, and git cannot re-include a file inside an excluded
folder):

```
_spice/*
!_spice/lib/
```

To share model libraries between projects, keep them in a folder outside the
repository and reference them through a KiCad path variable (Preferences ›
Configure Paths), for example `SPICE_MODELS` set to `~/spice-models`, used as
`${SPICE_MODELS}/opamp.lib` in a symbol's `Sim.Library` field. (`~/spice-models`
is only an example. Don't call the variable `SPICE_LIB_DIR`: ngspice reads that
environment variable for its own files.) The **Export netlist** button and
`spiceanalyst export-netlist` use `kicad-cli`, which expands these variables from
your KiCad settings just as the schematic editor does (checked with KiCad 9.0.9),
so the exported `.include` is an absolute path.

**Long paths on Windows:** ngspice runs in the project's `_spice/` folder, and
Windows can't start a program in a folder whose path is longer than 258
characters, even with long paths enabled. A study in such a project fails with
"the project path is too long for ngspice on Windows"; move the project to a
shorter path.

**Netlist open in another program:** the export replaces `_spice/<name>.cir`
in one rename, which Windows refuses while another program holds the netlist
open (as some viewers do). The export then fails with one line naming the
netlist and saying it is open in another program; close it there and run again.
The previous netlist is kept and no temporary file is left.

**Netlists from older versions** were written beside the schematic
(`my-project.cir`). spiceanalyst no longer reads them: it reports the netlist as
missing, names the old file and says to export again or move it into `_spice/`.
Old files are never changed or deleted. `spiceanalyst run` used to write its CSV
files beside the config; pass `--output-dir` with the config's folder to get that back.

## Quick start

This takes two example projects from the repository from schematic to results: `bjt_inverter` (an NPN transistor inverter driven by a pulse source) for `op`, `tran` and a sweep, and `rc_lowpass` (an RC low-pass filter) for `ac`. Neither needs a model library. You need spiceanalyst, ngspice and kicad-cli installed (see [Installation](#installation)).

**1. Get the examples.** Copy the two folders out of a clone or a downloaded archive of the repository, and delete the config that comes with `bjt_inverter`, so you can create it yourself:

```bash
git clone https://github.com/xdylanm/spiceanalyst
mkdir quickstart
cp -r spiceanalyst/tests/assets/bjt_inverter spiceanalyst/tests/assets/rc_lowpass quickstart/
rm quickstart/bjt_inverter/bjt_inverter.json
```

(On Windows, copy the folders and delete the file in File Explorer.) Keep `rc_lowpass.json`: `rc_lowpass` has no `.kicad_pro`, so the UI lists it only through its config.

**2. Start the UI.**

```bash
spiceanalyst serve --root quickstart
```

Open `http://127.0.0.1:8000/` in a browser. It lists both projects. (`spiceanalyst ui quickstart/bjt_inverter/bjt_inverter.kicad_pro` or the [KiCad plugin](#kicad-plugin) opens a project directly.)

**3. Export the netlist and create the config.** Pick `bjt_inverter`, click **Create config** (it writes `bjt_inverter.json` with one `op` study) and click **Export netlist**. The copy already has a netlist in `_spice/`; the export replaces it with one made by your `kicad-cli`. See [Pick a project](#pick-a-project) and [Export netlist](#export-netlist).

**4. An `op` study.** Select the study. In its **Probes**, add the voltage probes `/Vb` and `/Vout`, then run it with the play button on its row. The input source is 0 V at time 0, so the transistor is off: `/Vb` is about 0 V (`2.35e-7`) and `/Vout` is 5 V. See [Probes, parameters and analysis](#probes-parameters-and-analysis).

**5. A `tran` study.** Click **+ Add study…** and choose `tran`. Set `tstep` to `1n` and `tstop` to `2u`, and probe `/Vin` and `/Vout`. Run it: the plot shows the input pulse and the inverted output, between about 0.14 V and 5 V. See [Transient Analysis Studies](#transient-analysis-studies) and [Traces and plotting](#traces-and-plotting).

**6. A sweep.** Copy the `tran` study with the copy button on its row. In the copy's **Parameters**, add `R1` (its value `47k` is filled in), open its axis cell, choose **New axis**, pick `list` and enter `22k, 47k, 100k`; probe `/Vout`. Run it: three curves, one per value of `R1`. The output's minimum rises from 0.11 V to 1.2 V as `R1` goes from 22k to 100k, because less base current reaches the transistor. See [Parameter Sweeps](#parameter-sweeps) and [Editing and running sweeps in the web UI](#editing-and-running-sweeps-in-the-web-ui).

**7. An `ac` study.** Go back to the project list and pick `rc_lowpass`. Run its `Bode` study: the plot shows the filter's gain, flat at 0 dB at low frequency, 3 dB down near 1 kHz and falling to about -60 dB at 1 MHz. Its source is a test harness source with an AC value (see [Test Harness Sources](#test-harness-sources)). See [AC Analysis Studies](#ac-analysis-studies).

**8. The same from the command line.** Running saves the config, so the files you just made work with `spiceanalyst run`. From the folder that holds the projects:

```bash
cd quickstart
spiceanalyst run bjt_inverter/bjt_inverter.json
spiceanalyst run --sweep bjt_inverter/bjt_inverter.json
spiceanalyst run --sweep rc_lowpass/rc_lowpass_sweep.json
```

```text
== Operating point (op) ==
/Vb: 2.35005e-07 V
/Vout: 5 V
== Transient (tran) ==
/Vin: bjt_inverter/_spice/data/transient_tran__Vin.csv
/Vout: bjt_inverter/_spice/data/transient_tran__Vout.csv
```

Results for `tran` and `ac` studies are CSV files in `_spice/data/`; a sweep also writes a Parquet file and a `.sweep.json` summary there. `rc_lowpass_sweep.json` ships with the example and sweeps the filter's `R1`. See [Study Configuration and Batch Execution](#study-configuration-and-batch-execution).

## Study Configuration and Batch Execution

### General structure

`spiceanalyst run` runs simulation studies defined in a structured JSON
configuration and reports each study's results:

```bash
spiceanalyst run study.json
spiceanalyst run --study "DC analysis" study.json   # run every study with this name
spiceanalyst run --study-id dc study.json            # run only the study with this id
spiceanalyst run --json study.json       # write results as JSON instead of text
spiceanalyst run --output-dir out study.json   # write tran CSV output to out/ (default: _spice/data/)
spiceanalyst run --sweep study.json      # run each study's sweep (see Parameter Sweeps)
```

A configuration declares a `project` (the project name) and one or more
`studies`.

Configs are read as UTF-8 on every platform; a UTF-8 byte order mark is
ignored, and a file in another encoding is rejected. Text files spiceanalyst
writes itself (configs saved by the UI, sweep sidecars, the test harness
netlist) are UTF-8 with LF line endings, so they are identical on Windows and
Linux. CSV files are UTF-8 with the usual `\r\n` row endings. The netlists in
`_spice/` are written by kicad-cli, so their line endings are KiCad's.

```json
{
    "$schema": "https://raw.githubusercontent.com/xdylanm/spiceanalyst/main/src/spiceanalyst/schemas/config-v1.schema.json",
    "format_version": 1,
    "project": "basic_R_divider",
    "studies": [
        {
            "id": "dc",
            "name": "DC analysis",
            "description": "Bias point with the divider unloaded",
            "type": "op",
            "probes": {"voltage": ["/Vout"], "current": ["R1", "V1"]}
        }
    ]
}
```

`format_version` is the config format (currently `1`). Leave it out and the config
is read as format 1. A config of a newer format is refused with a message to update
spiceanalyst, and spiceanalyst always writes its own format when it saves a config (see
[Config schema](#config-schema)).

`--study` matches the `name` exactly and runs every study with that name, in
config order (names need not be unique). `--study-id` runs the one study with
that `id`. Giving both is an error. A study's optional `description` is free
text, edited in the web UI; the command ignores it.

`probes` has two optional lists: `voltage` (net names) and `current` (see
[Current Probes](#probes)). The older form, a plain list of nets such as
`"probes": ["/Vout"]`, still works and means voltage probes only; the web UI
rewrites it in the object form the next time it saves the config.

`project` is the project name, relative to the config's folder (or absolute):
`basic_R_divider` means `basic_R_divider.kicad_sch`. `basic_R_divider.kicad_pro` is
accepted and means the same, and so is the legacy `basic_R_divider.kicad_sch`. Any other
value gets `.kicad_sch` appended (`amp.v2` means `amp.v2.kicad_sch`). A missing
schematic is an error, except for the legacy form. The netlist is found by convention:
the `_spice` folder in the schematic's directory, with the schematic's extension swapped
for `.cir` (e.g. `basic_R_divider` resolves to `_spice/basic_R_divider.cir`). Each study
adds `.op` to an isolated temporary copy of that netlist, leaving the supplied
file unchanged. See [Project layout](#project-layout).

Every requested study runs and reports independently: a failure in one study
does not prevent others from running. The command exits with a nonzero status
if any requested study failed.

```text
$ spiceanalyst run study.json
== DC analysis (op) ==
/Vout: 2.5 V
I(R1): 0.00025 A
I(V1): -0.00025 A
```

With `--json`, a study's `probes` nest by kind, like the config:
`"probes": {"voltage": {"/Vout": 2.5}, "current": {"R1": 0.00025, "V1": -0.00025}}`.
(Before current probes, `probes` mapped nets directly; scripts reading
`probes["/Vout"]` now read `probes["voltage"]["/Vout"]`.)

### Config schema

`spiceanalyst schema` prints the JSON Schema of the config format. An editor that reads it
checks the config as you type and offers completions. Point the config at it with a
`$schema` line (the web UI's Create config adds one); VS Code then needs nothing else:

```json
{
    "$schema": "https://raw.githubusercontent.com/xdylanm/spiceanalyst/main/src/spiceanalyst/schemas/config-v1.schema.json",
    "format_version": 1,
    "project": "amp",
    "studies": []
}
```

```bash
spiceanalyst schema > config.schema.json   # a copy for tools that need a local file
```

spiceanalyst does not use `$schema`, and a save keeps the one you wrote (it never adds
one; when it is spiceanalyst's own URL for another format, it is updated). It refuses keys it does not
know, so a typo does not silently drop a setting:

```text
Study 'Step' has an unknown key 'analysys'; did you mean 'analysis'?
```

The schema checks structure only (required fields, types, known keys). Whether a SPICE value
parses, frequency order, sweep rules and netlist lookups are checked by spiceanalyst when it runs.
`description` is free text at the top level and on a study. To keep your own data with a config,
put the spiceanalyst config inside your own file.

### Simulator Settings

An optional top-level `simulator` object holds ngspice settings that apply to
every study in the config:

```json
{
    "project": "binaryclockdiv",
    "simulator": {
        "compatibility": "psa",
        "options": {"reltol": "1e-4", "method": "gear", "itl1": 500, "klu": true}
    },
    "studies": [...]
}
```

`compatibility` sets ngspice's compatibility mode (`set ngbehavior=...`), which
some vendor models need before they load. It is one dialect flag, optionally
followed by `a` to apply it to the whole netlist instead of only to included
model files, or `a` alone:

| Flag | Dialect |
|---|---|
| `ps` | PSpice |
| `hs` | HSpice |
| `lt` | LTspice |
| `ltps` | LTspice and PSpice |
| `spe` | Spectre |
| `s3` | Spice3 |
| `ki` | KiCad |
| `eg` | EAGLE |

For example `psa` is PSpice for the whole netlist and `lt` is LTspice for
included files only. Any other value is rejected, because ngspice silently
ignores a mode it does not recognise.

`options` become one `.options` line in the simulated copy of the netlist
(the project's netlist file is never changed). Each setting is a number, a
single SPICE value (`1e-4`, `gear`, `{tol}`), or `true` for an option that takes
no value (`klu`). The example above adds
`.options reltol=1e-4 method=gear itl1=500 klu`. This line comes after any
`.options` already in the KiCad netlist, so a setting here wins over the same
setting there. ngspice reports an option name it does not know in its own
output; spiceanalyst does not check names against ngspice's list.

**Init files are not read.** Every run spiceanalyst starts writes its own
`.spiceinit` (holding only the compatibility mode, if any) beside the simulated
netlist, and ngspice reads only that one. A personal `~/.spiceinit`, one in
`SPICE_USERINIT_DIR`, or one beside the schematic no longer affects results.
(This is a change from earlier versions, where `~/.spiceinit` was read.) To
move a project's `.spiceinit` such as `set ngbehavior=psa` into the config, add
`"simulator": {"compatibility": "psa"}`. You can keep the file for KiCad's own
simulator.

### Study definition

Each entry of `studies` has an `id`, a `name`, an optional free-text `description` and a `type`:

| `type` | Runs | Result |
|---|---|---|
| `"op"` | `.op`, the operating point | each probe's value |
| `"tran"` | `.tran`, a transient analysis | each probe's waveform, as a CSV file |
| `"ac"` | `.ac`, a small-signal frequency sweep | each probe's complex response, as a CSV file |

More study types will follow.

### Analyses

An `op` study needs no `analysis`: it reports the operating point, with sources at their value at t = 0. A `tran` or `ac` study has an `analysis` object with the timing or frequency range.


#### Transient Analysis Studies

A study with `"type": "tran"` runs a `.tran` simulation instead and writes
each probe's waveform to its own CSV file. It requires an `analysis` object
with the transient timing parameters ngspice's `.tran` statement needs:

```json
{
    "project": "bjt_inverter",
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

`tstep` and `tstop` are required; `tstart` and `uic` are optional. Each time
value is a number or a single SPICE value string (e.g. `"1u"`, `"20m"`), and
`uic` is `true` or `false`. A `"tran"` study missing `analysis`, missing
`tstep`/`tstop` within it, or with a value that is not a single SPICE value
(e.g. `"1 u"`) is a config-level failure reported before any study runs.

For each probe, the command writes a CSV file with a `time,<probe>` header
row followed by one row per simulation time point. Files are named
`<kebab-name>_<type>_<sanitized-probe>.csv`. The study name is lower-cased with
each run of characters other than `a-z` and `0-9` replaced by one `-` (the
study id is used if nothing is left), and every `/` or other filesystem-unsafe
character in the probe name is replaced with `_`. For example, probe `/Vout` in
the study "Transient analysis" writes `transient-analysis_tran__Vout.csv`.

If two probes in one run would get the same file name (two studies named
`Check` that both probe `/out`), `_<id>` is added to each of those names:
`check_tran__out_a1.csv` and `check_tran__out_b2.csv` for ids `a1` and `b2`.
Run with `--study-id a1` alone, the name is `check_tran__out.csv`.

By default, CSV files are written to `_spice/data/` in the project schematic's
directory, which is created if needed. Use `--output-dir <dir>` to write them
elsewhere instead (that directory is created, and no `_spice/data/` is):

```bash
spiceanalyst run --output-dir ./results study.json
```

If the output folder can't be created, `run` prints one line naming it and the
likely cause and runs no study. On Windows, don't end a quoted folder with a
backslash: `--output-dir "C:\out dir\"` arrives as `C:\out dir"`. If a CSV file
can't be written, for example because it is open in Excel, that study fails with
a message naming the file; close it and run again.

In text output, a successful `"tran"` study lists the CSV file path written
for each probe; with `--json`, its `probes` object maps each probe to the
written file path, nested by kind as for `"op"` studies. A current probe's file
is named after its label: current `Q1:c` of the study "Step response" is written
to `step-response_tran_I_Q1_c_.csv` with the header `time,I(Q1:c)`.

#### AC Analysis Studies

A study with `"type": "ac"` runs a small-signal `.ac` sweep and writes each
probe's complex response to a CSV file. Something has to drive the circuit
with an AC magnitude: a harness source with `AC` (see "Test Harness Sources")
or a `V`/`I` part given `ac` in `parameters`. This is `tests/assets/rc_lowpass`:

```json
{
    "id": "bode",
    "name": "Bode",
    "type": "ac",
    "probes": {"voltage": ["/out"]},
    "sources": [{"name": "in", "type": "V", "nets": ["/in", "GND"], "DC": 0, "AC": 1}],
    "analysis": {"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}
}
```

`analysis` becomes `.ac dec 20 10 1Meg`. All four fields are required:

* `variation` is `dec` (points per decade), `oct` (points per octave) or `lin`
  (points in total).
* `points` is a whole number of at least 1.
* `fstart` and `fstop` are numbers or single SPICE values such as `"1Meg"`.
* `fstop` must be greater than `fstart`. A `dec` or `oct` sweep must start above
  0 Hz; a `lin` sweep may start at 0.

A bad value is a config-level failure that names the study and the field.

Each probe's CSV holds the raw complex response, one row per frequency, never
converted to magnitude or phase:

```text
frequency,/out_re,/out_im
10.0,0.9999002045725757,-0.009989267655685868
...
```

Files are named as for `tran` studies, with `ac` as the type, so the example writes
`bode_ac__out.csv`. The text and JSON output list the file paths as for `tran`.

Current probes in an `ac` study must be branch currents: a voltage source (a harness
source as `V<name>`, e.g. `Vin`, written as `I(Vin)_re,I(Vin)_im`), an inductor, or an
E or H source. ngspice has no AC current for other devices: resistors and capacitors
read 0, and transistor terminals read their DC operating point. So probing `R1` or
`Q1:c` fails that study with an error saying so. To see such a current, add a 0 V
voltage source in series in the schematic and probe that source.

The web UI plots magnitude and phase, with the phase unwrapped over the
whole sweep, so a response that falls through −180° keeps falling instead of
jumping by 360°. Unwrapping assumes the phase moves less than 180° between two
points. If a fast phase change looks wrong, add points per decade.

### Probes

A study's `probes` has two lists. `voltage` names nets as the netlist spells them (a label `Vout` on the root sheet is `/Vout`). `current` names elements.

#### Current probes

A `current` entry names an element of the circuit by its designator. A
transistor needs a terminal after a colon. Each current is shown and named
`I(<entry>)`, in amperes.

| Element | Entry | ngspice vector |
|---|---|---|
| voltage source, inductor, E and H sources | `V1`, `L1`, `E1`, `H1` | `i(v1)` (saved by default) |
| resistor, capacitor, B, F and G sources | `R1`, `C1`, `B1`, `F1`, `G1` | `@r1[i]` |
| current source | `I1` | `@i1[current]` |
| diode | `D1` | `@d1[id]` |
| bipolar transistor | `Q1:c`, `Q1:b`, `Q1:e` | `@q1[ic]`, … |
| MOSFET | `M1:d`, `M1:g`, `M1:s`, `M1:b` | `@m1[id]`, … |
| JFET | `J1:d`, `J1:g`, `J1:s` | `@j1[id]`, … |

A study's harness source `p12` is probed as `Vp12`. Subcircuit instances
(`X…`) and elements inside a subcircuit cannot be probed.

Nothing is inserted into the circuit. Currents are ngspice's own vectors: when
a probe needs one that is not saved by default, the simulated copy gets one
`.save all <vectors>` line (which keeps every default vector). A netlist that
has its own `.save` line therefore saves everything while current probes are
in use. If a device's model does not provide a terminal current (some MOSFET
models lack `ig` or `ib`), the study fails naming the probe.

Signs are ngspice's: a current is positive flowing into an element's first node
and out of its second, as written on its netlist line, and into a transistor at
the named terminal. A source that powers the circuit therefore reads negative:
in `basic_R_divider` (`V1 VCC 0 DC 5`, two 10kΩ resistors), `I(R1)` is
250µA and `I(V1)` is −250µA.

### Parameter Overrides

A study may declare a `parameters` list to override named components' values
before that study's simulation runs. Each entry is an object with a `ref`
(a component reference from the resolved netlist, e.g. `R1`) and a `value`
to set on it (e.g. `47k`):

```json
{
    "project": "basic_R_divider",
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

An entry may instead (or also) carry `params`, an object of parameter names to
settings, for elements defined by parameters rather than a single value — e.g.
the potentiometer `XRV1` in `clk_pulse.cir` (in `_spice/`):

```json
"parameters": [{"ref": "XRV1", "params": {"POS": "0.3"}}]
```

`value` is applied first, then each `params` item in the order listed. Which
elements accept a value, params, or both is up to netlistmod; spiceanalyst does
no checking of its own. If netlistmod refuses a setting (while editing) or
ngspice fails to run it, that study reports an error naming the `ref` and
parameter with the underlying reason, and other studies still run.

For a voltage or current source, an entry may also set its DC value and AC
magnitude with `dc` and `ac` (keys are case-insensitive):

```json
"parameters": [{"ref": "V1", "dc": "5", "ac": "1"}]
```

Within an entry, `value` is applied first, then `dc`, then `ac`, then `params`.
Whether `ref` can take them is up to netlistmod (e.g. `dc` on a resistor fails
that study with netlistmod's message). `ac` only matters to `ac` studies; `op`
studies report the DC solution. To set the AC phase too (in degrees), give `ac`
as an object:

```json
"parameters": [{"ref": "V1", "ac": {"mag": "1", "phase": "90"}}]
```

This writes `AC 1 90` on `V1`'s line. A plain string sets the magnitude only.

A KiCad potentiometer is exported as a top-level `.model` card used by an `A`
element (`.model __RV1 potentiometer( r=100k position=0.5 )`), which takes no
parameters on its own line. Target the model with `model` instead of `ref`
(see `tests/assets/attenuverters`):

```json
"parameters": [{"model": "__RV1", "params": {"position": "0.2"}}]
```

A model entry takes only `params` (no `value`, `dc` or `ac`); a name the card
doesn't list is added to it. Model names match case-insensitively. Only
top-level models in the exported netlist can be targeted, not models in
included libraries or subcircuits. A model shared by several elements changes
all of them. An unknown model, or a setting netlistmod refuses, fails only
that study, naming the model and parameter.

In the web UI, picking (or typing and leaving) a `ref` or model name fills the
entry's `params` from the netlist, with the settings as written (`XRV1` gives
`R` = `100k`, `POS` = `0.2`). Parameters the entry already has are kept and
never overwritten, and changing the `ref` or model only adds, never removes.
The restore icon button (tooltip "Restore params to netlist values"), just left of
the trash-can (delete) button, replaces the entry's params with exactly the netlist's (dropping
any others); **Ctrl+Z** undoes a reset (see "Undo and redo" in the web UI
section). Nothing is filled when a config is loaded or the netlist is
unavailable, and filled values are unsaved edits like any other.

#### `.param` entries

A circuit written with top-level `.param` variables (`R1 n1 n2 {n*R_base}`) can
be driven from a study with an entry that names a `param` and its `value`
(see `tests/assets/param_divider`):

```json
"parameters": [
    {"param": "R_base", "value": "10k"},
    {"param": "n", "value": "2"},
    {"ref": "R1", "value": "{n*R_base}"}
]
```

Entries apply in list order, to the study's private netlist copy (harness
netlists included), so a later entry can use a variable an earlier one set.
If the netlist already has a top-level `.param` of that name (any case), its
value is replaced; otherwise a new `.param` line is added after the last one
(or right after the title line when there is none). New variables therefore
come after the existing `.param` lines, and ngspice evaluates them in order.
A value that is an expression needs braces (`{n*2}`, not `n*2`); netlistmod
decides what it accepts and its reason is passed through in the study's error.
A value that fails in ngspice (say, an undefined name) fails only that study,
with ngspice's output. A `.param` entry takes only `param` and `value`.

In the web UI, a `.param` entry (badge **P**) is added from the parameter grid's
**+ new** row: pick a name labelled ".param", or type one the netlist doesn't
know. Its name picker suggests the netlist's `.param` names (minus those the
study already uses) and accepts any text; committing a name the netlist defines
fills an empty value with the netlist's. The restore button (tooltip "Restore value to netlist value") puts
the netlist's value back, and Ctrl+Z undoes it. A study added
in the UI, and the starter study of a newly created config, starts with one
`.param` entry per netlist `.param`; existing studies are never changed.

`parameters` is optional; a study without it runs unmodified. Each entry
must be an object with either a non-empty `ref` (and at least one of `value`, `params`,
`dc`, `ac`: `value`, `dc`, `ac` non-empty strings; `params` a non-empty object of non-empty strings),
a non-empty `model` with `params`, or a non-empty `param` with a non-empty string `value`
(exactly one of `ref`, `model`, `param`).
A structurally malformed entry is a config-level failure reported before any
study runs.

### Parameter Sweeps

A study may declare a `sweep`: it then runs once per point and its results are
written as one table, with the swept values as columns. Sweeps run only with
`--sweep`. Without it, the study runs once with its `parameters`, as if it had no
`sweep`, but the `sweep` is still validated.

```bash
spiceanalyst run --sweep study.json              # sweep every selected study that has a sweep
spiceanalyst run --sweep --jobs 4 study.json     # run up to 4 points at once
spiceanalyst run --sweep --force-sweep study.json  # allow sweeps of more than 100 points
```

```json
{
    "id": "wiper",
    "name": "RV1 wiper sweep",
    "type": "op",
    "probes": ["/YA"],
    "parameters": [{"model": "__RV1", "params": {"position": "0.2"}}],
    "sweep": [
        {"targets": [{"model": "__RV1", "param": "position"}], "start": 0, "stop": 1, "num": 11}
    ]
}
```

`sweep` is a list of axes. Each axis has `targets` (the settings it moves) and
one way of giving its values:

| Values | Gives |
|---|---|
| `"start"`, `"stop"`, `"step"` | start, start+step, ... up to and including `stop` (`step` may be negative) |
| `"start"`, `"stop"`, `"num"` | `num` (≥ 2) values from `start` to `stop`, evenly spaced; add `"scale": "log"` for even spacing on a log scale |
| `"values"` | a list, in any order: numbers, or SPICE text such as `"10k"` or `"{2*R}"`, written to the netlist as given |

`start`, `stop` and `step` are numbers or SPICE numbers (`"1k"`, `"1Meg"`).
Generated values are written to the netlist with up to 12 significant digits.

Several axes are nested: the points are every combination, with the first axis
outermost. An axis with several targets moves them together, so it needs a
`values` list holding one list per point (a "zipped" sweep):

```json
{
    "id": "nested",
    "name": "Wiper against input",
    "type": "op",
    "probes": ["/YA"],
    "parameters": [{"param": "vin", "value": "1"}],
    "sources": [{"name": "ina", "type": "V", "nets": ["/XA", "GND"], "DC": "{vin}"}],
    "sweep": [
        {"targets": [{"model": "__RV1", "param": "position", "name": "pos"}], "values": [0, 0.5, 1]},
        {"targets": [{"param": "vin"}], "values": [-5, 0, 5]},
        {"targets": [{"ref": "R5", "field": "value"}, {"ref": "R6", "field": "value"}],
         "values": [["10k", "10k"], ["4.7k", "22k"]]}
    ]
}
```

That study has 3 × 3 × 2 = 18 points: (pos 0, vin -5, R5 10k, R6 10k), (pos 0, vin -5,
R5 4.7k, R6 22k), (pos 0, vin 0, ...), and so on.

A log range:

```json
{
    "id": "load",
    "name": "Load resistance",
    "type": "op",
    "probes": ["/Vout"],
    "sweep": [{"targets": [{"ref": "RL", "field": "value"}], "start": "100", "stop": "1Meg", "num": 5, "scale": "log"}]
}
```

**Targets** name what a [parameters](#parameter-overrides) entry can set, without the
value. Each target's column name is its `name` if given, otherwise:

| Target | Sets | Column |
|---|---|---|
| `{"param": "vin"}` | a top-level `.param` | `vin` |
| `{"model": "__RV1", "param": "position"}` | a `.model` parameter | `__RV1.position` |
| `{"ref": "R5", "field": "value"}` | a component's value | `R5` |
| `{"ref": "V1", "field": "dc"}` (or `"ac"`) | a source's DC value (or AC magnitude) | `V1.dc` (`V1.ac`) |
| `{"ref": "X1", "param": "gain"}` | an element parameter, or a subcircuit instance override | `X1.gain` |

A target may also have a `label`: display text the web UI and the text summary use
for it, such as `{"model": "__RV8", "param": "position", "label": "Gain pot"}`. It
is trimmed, must be a non-empty single line, and need not be unique. It is never a
column or a key, so it is free of the rules for column names, and files keep the
column name. Configs that use `label` need this version or later.

Each point applies its values after the study's `parameters`, so a swept value
replaces the nominal one. Column names must be unique, and must not be `point`,
`time`, `frequency` or a probe's column.

**Turning an axis off.** Add `"enabled": false` to an axis to leave it out without
losing its values or its place. Its targets keep their nominal values, and it adds
no points and no columns. It is still validated, and its column names still have to
be unique. A study whose axes are all off runs as if it had no `sweep`, even with
`--sweep`. This study has 3 points, all with `vin` at 1:

```json
{
    "id": "pos_only",
    "name": "Wiper with vin held",
    "type": "op",
    "probes": ["/YA"],
    "parameters": [{"param": "vin", "value": "1"}],
    "sweep": [
        {"targets": [{"model": "__RV1", "param": "position"}], "values": [0, 0.5, 1]},
        {"targets": [{"param": "vin"}], "values": [-5, 0, 5], "enabled": false}
    ]
}
```

**Sweeping a harness source.** Write the source's value as a `.param` expression
(`"DC": "{vin}"`) and sweep that `.param`, as in the nested example above. The
`.param` needs a nominal value, from a `parameters` entry or the netlist, so that
the study also runs without `--sweep` (and in the web UI). Without one, ngspice
reports the undefined parameter.

**Point limit.** With `--sweep`, a selected study with more than 100 points
stops the command before any study runs; the message lists each such study and
its point count. `--force-sweep` runs them anyway.

**Failures.** A failure before any point runs (the netlist cannot be loaded, or
a `parameters` entry cannot be applied) fails the study. A failure in one point
(a value the netlist cannot take, a simulation that fails, a missing probe) is
recorded for that point and the other points still run. A target naming a
`ref`, `model` or `.param` the netlist lacks fails every point. The study's
status is `error` when it fails as a whole or every point fails. The command
exits nonzero when any study failed or any point failed.

#### Sweep output files

A swept study writes to the output directory, with `<stem>` the study's
`<kebab-name>_<type>` (plus `_<id>` when two swept studies would share it):

* `<stem>.parquet`: one row per point (`op`) or per point and sample (`tran`,
  `ac`), in point order. Failed points have no rows.
* `<stem>.sweep.json`: the study, its `sweep` as configured, each column's
  target (`columns[]` is `{"name", "label"?, "target"}`, with `label` when the
  target has one), and each point's values (as written to the netlist), `status`
  and `error`.
* `<stem>.csv`, for an `op` study only: the same table.

Swept `tran` and `ac` studies write no per-probe CSV files. The columns are:

```text
op:    point | <target columns> | <net> ... | I(<entry>) ...
tran:  point | <target columns> | time | <net> ... | I(<entry>) ...
ac:    point | <target columns> | frequency | <probe>_re | <probe>_im | ...
```

A target column holds numbers when every value of that target is a plain SPICE
number, and text otherwise (for example `"{2*R}"`). Each `tran` point keeps its
own time steps, so points may have different numbers of rows.

Load a table with pandas (or polars):

```python
import pandas as pd

df = pd.read_parquet("rv1-wiper-sweep_op.parquet")
df.plot(x="__RV1.position", y="/YA")

tran = pd.read_parquet("step-response-vs-r1_tran.parquet")
for r1, curve in tran.groupby("R1"):
    print(r1, curve["/out"].iloc[-1])
```

#### Sweep summary

A 1-D `op` sweep prints a table. Any other sweep lists its points:

```text
$ spiceanalyst run --sweep --study-id wiper sweep.json
== RV1 wiper sweep (op, sweep: 11 points) ==
__RV1.position  /YA
0               0.999993 V
0.1             0.799994 V
...
1               -0.999987 V
CSV: ./rv1-wiper-sweep_op.csv
Parquet: ./rv1-wiper-sweep_op.parquet
Sidecar: ./rv1-wiper-sweep_op.sweep.json
```

The text output names a target by its `label` when it has one (`Gain pot  /YA`,
`point 0: Gain pot=0, vin=1`); `--json`, Parquet and CSV always use the column name.

With `--json`, a swept study's entry has `id`, `name`, `status` and a `sweep`
object: `points`, `failed`, `files` (`parquet`, `sidecar`, and `csv` for `op`)
and `results`, each `{"point", "values", "status", "error"?}`.

### Test Harness Sources

Stimulus that is not part of the schematic (e.g. a signal generator on an
input) is declared per study as `sources`. The circuit netlist is never
changed; spiceanalyst generates a harness netlist next to its private copy of
the circuit, which `.include`s the circuit, declares the sources, and runs
the study's analysis:

```json
{
    "id": "tran",
    "name": "Transient analysis",
    "type": "tran",
    "analysis": {"tstep": 1e-6, "tstop": 20e-3},
    "sources": [
        {
            "name": "audio",
            "type": "V",
            "nets": ["/IN", "GND"],
            "DC": 0,
            "stimulus": {"type": "SIN", "params": {"vo": -4.5, "va": 4, "f": 8}}
        }
    ],
    "probes": ["/SHIFTED"]
}
```

This generates `Vaudio /IN GND DC 0 SIN(-4.5 4 8)`. Only `"V"` sources are
supported. `nets` is `[positive, negative]` and must exist in the circuit
(`GND`/`0` always do). `DC` is optional (default 0) and is a number or a SPICE
value string such as `"450m"` (netlistmod must read it as one bare value);
`stimulus` is optional. Sources work on `op` studies too, which is how to supply
supply rails that are excluded from the schematic's simulation:

```json
"sources": [
    {"name": "p12", "type": "V", "nets": ["/VBUS_+12", "GND"], "DC": 12},
    {"name": "n12", "type": "V", "nets": ["GND", "/VBUS_-12"], "DC": 12}
]
```

The harness emits `V<name>`, so a name must not collide with a component left
in the netlist (name `1` against an existing `V1`). The `DC` key must be
spelled `DC`; other spellings are ignored.

For `ac` studies, add `AC`: a magnitude, or `{"mag", "phase"}` with the phase in
degrees, each a number or a single SPICE value. `"AC": 1` writes
`Vin /in GND DC 0 AC 1`, and `"AC": {"mag": "500m", "phase": -90}` writes
`AC 500m -90`. `AC` is accepted in `op` and `tran` studies too, where ngspice
ignores it, so sources can be copied between study types. A source can have
both `AC` and a `stimulus`.
Stimulus types and parameters (ngspice manual §4.1, in SPICE order; `*` = required):

| Type | Parameters |
|---|---|
| `PULSE` | `v1*`, `v2*`, `td`, `tr`, `tf`, `pw`, `per`, `np` |
| `SIN` | `vo*`, `va*`, `f`, `td`, `theta`, `phase` |
| `EXP` | `v1*`, `v2*`, `td1`, `tau1`, `td2`, `tau2` |
| `PWL` | `points*` (a list of `[time, value]`), `r`, `td` |
| `SFFM` | `vo*`, `va*`, `fc`, `mdi`, `fm`, `td`, `phasem`, `phasec` |
| `AM` | `vo*`, `vmo*`, `vma`, `fm`, `fc`, `td`, `phasem`, `phasec` |
| `TRNOISE` | `na*`, `nt*`, `nalpha`, `namp`, `rtsam`, `rtscapt`, `rtsemt` |
| `TRRANDOM` | `type*`, `ts*`, `td`, `param1`, `param2` |

`EXTERNAL`, RF ports and PWL `file=` are not supported (import a PWL file in
the web UI instead). Each value is a number or a SPICE value string such as
`"1u"` (netlistmod must read it as one value); ranges and PWL time order are
not checked, so ngspice reports those when the study runs. A `PWL` stimulus
renders its points in order and `r`/`td` as named options:

```json
"stimulus": {"type": "PWL", "points": [[0, 0], ["1u", 5], ["4u", 0]], "params": {"r": 0, "td": "10u"}}
```

This generates `PWL(0 0 1u 5 4u 0) r=0 td=10u`. Parameters you leave out are
left off the line, so ngspice applies its defaults. Because the arguments are
positional, an empty parameter *before* one you set is written with a value
ngspice treats as its default (for example `0` for PULSE `td`/`tr`/`tf`, `90`
for SFFM `mdi`, `1` for AM `vma`). Where no such value exists the config is
rejected and names the parameter to set: PULSE `pw` and `per`, EXP `td2`, SFFM
and AM `fc` and `fm`, TRNOISE `nalpha` and `rtscapt`. (Before, every gap was
written as `0`, which silently gave PULSE a one-TSTEP pulse width.)

A malformed source is a config-level failure; an unknown net fails that study
only. `parameters` overrides apply to the circuit inside the harness.

Model libraries the circuit includes are read from the path written in its
netlist; spiceanalyst does not copy them or expand environment variables in
include paths.

### Other operations

#### Exporting the Netlist

spiceanalyst simulates `_spice/<name>.cir`, the SPICE netlist in the `_spice`
folder beside the schematic. You can export it from the KiCad schematic editor (File › Export › Netlist ›
SPICE), or let spiceanalyst run KiCad's command-line tool to do it:

```bash
spiceanalyst export-netlist basic_R_divider.kicad_sch    # writes _spice/basic_R_divider.cir
spiceanalyst run --export-netlist study.json             # export the project's netlist, then run
```

* kicad-cli ships with KiCad 9 and later. Simulation does not need it.
* **Which kicad-cli.** When the `KICAD_CLI` environment variable is set, that
  kicad-cli is always used. Otherwise spiceanalyst chooses one for each export,
  so one server can export projects saved by different KiCad versions. It
  looks, in this order, at:

  1. the kicad-cli of the KiCad that started the [KiCad plugin](#kicad-plugin)
     (passed as `SPICEANALYST_KICAD_CLI`);
  2. `kicad-cli` on `PATH`;
  3. KiCad's standard install folders: on Windows
     `%ProgramFiles%\KiCad\<version>\bin` and
     `%LOCALAPPDATA%\Programs\KiCad\<version>\bin`; on macOS
     `/Applications/KiCad*/KiCad.app`. (On Linux, only `PATH`.)

  It uses the first of 1 and 2 that is at least the KiCad version that saved
  the schematic (its newest sheet file), else the oldest standard install that
  is, which is the one of the same version when it is installed. For example,
  with KiCad 9.0's `bin` on `PATH` and KiCad 9.0, 10.0 and 11.0 installed, a
  project saved by KiCad 10.0 is exported with 10.0. When none is new enough,
  the first is used and its error says so (see below). When the schematic
  doesn't say which KiCad saved it, the first of 1 and 2 is used, or the newest
  standard install. A kicad-cli older than 9.0 is passed over when there is
  another; if it is the only one, or `KICAD_CLI` names it, the export fails with
  its version and path. Each kicad-cli's `kicad-cli version` is run at most once
  per spiceanalyst process (again if the file changes, or if it timed out).
* **KiCad AppImage.** An AppImage can take many seconds to start the first
  time. The web UI allows 20 s for `kicad-cli version` and shows **Checking
  kicad-cli…** meanwhile (see below). For quicker starts, extract the AppImage
  once and point `KICAD_CLI` at its kicad-cli:

  ```bash
  ./KiCad-10.0.9-x86_64.AppImage --appimage-extract    # writes ./squashfs-root
  export KICAD_CLI=$PWD/squashfs-root/usr/bin/kicad-cli
  ```

  If that kicad-cli doesn't run on its own (it may need the AppImage's
  libraries), point `KICAD_CLI` at a small wrapper script that starts the
  AppImage's own kicad-cli, and make the script executable:

  ```sh
  #!/bin/sh
  exec "$HOME/.local/bin/KiCad-10.0.9-x86_64.AppImage" kicad-cli "$@"
  ```
* **Path variables.** Each KiCad version keeps its own path variables
  (Preferences › Configure Paths), so one that a model library's path uses must
  be defined in every version you export with. Otherwise the export fails with
  "Simulation model library not found". An environment variable of the same name
  also works.
* The export runs `kicad-cli sch export netlist --format spice`, so the netlist
  is the same as the editor's export (including absolute `.include` paths). It
  **replaces** the existing `_spice/<name>.cir`, as KiCad does, so hand edits to
  the netlist are lost. `_spice/` is created when it is missing. The new file is written under a temporary name and renamed into
  place, so a failed export leaves the previous netlist untouched and prints
  kicad-cli's message.
* `run --export-netlist` stops without running any study if the export fails.
* A schematic saved by a newer KiCad than your `kicad-cli` may fail to load. The error then says so
  and names both versions, for example `opa_ckts.kicad_sch was saved by KiCad 11.0, but kicad-cli is
  from KiCad 10.0 ... Use kicad-cli from KiCad 11.0 or later (set KICAD_CLI to its path).`
  When `KICAD_CLI` is unset, it also lists the other kicad-cli it checked, with their versions.
* A netlist is **out of date** when the schematic, or any sub-sheet file it
  references, was saved after the netlist was written. The web UI flags this
  (see below). Changes to model libraries are not tracked.

#### Simulating one sheet of a hierarchy

To simulate part of a design, put it in its own sheet and give the study a
`sheet`: the sheet's **hierarchical path**, made of KiCad sheet names (not file
names) from the root down, such as `/dut/` or `/amp/bias/`. `dut`, `/dut` and
`/dut/` all mean the same sheet. Leave `sheet` out, or use `"/"`, for the whole
design.

```json
{
    "project": "slew",
    "studies": [
        {
            "id": "dut",
            "name": "DUT only",
            "type": "op",
            "sheet": "/dut/",
            "probes": {"voltage": ["/DUT_OUT"], "current": []},
            "sources": [{"name": "out", "type": "V", "nets": ["OUT", "GND"], "DC": 5}]
        }
    ]
}
```

```bash
spiceanalyst export-netlist slew.kicad_sch --sheet /dut/    # writes _spice/slew.dut.cir
spiceanalyst run --export-netlist study.json                 # exports each study's netlist once, then runs
```

* The sheet is exported as if it were the root, like KiCad's "current sheet as
  root" is meant to work: its components keep their references from the whole
  design, and unlabelled nets stay connected. Net names are relative to the
  sheet: a label `DUT_OUT` in the sheet is `/DUT_OUT`, not `/dut/DUT_OUT`.
  Global labels and power nets keep their names. Probes, parameters and
  sources use the sheet's names, and the sheet's ports become nets you drive
  with test harness sources.
* The netlist sits in the root schematic's `_spice` folder, named after the path:
  `/dut/` of `slew.kicad_sch` is `_spice/slew.dut.cir`, and `/amp/bias/` is
  `_spice/<root>.amp.bias.cir`. Characters other than letters, digits, `-` and `_` in
  a sheet name become `_`.
* Sheets inside the sheet are included. A sheet file placed more than once has
  one hierarchical path per placement, each with its own references.
* spiceanalyst exports from temporary copies of the sheet's files in the root's
  folder (hidden names ending in `.spiceanalyst-tmp.kicad_sch`, removed afterwards)
  and uses the root's `.kicad_pro`, so project text variables and
  `${KIPRJMOD}` work as in a whole-design export. Your schematic files are
  never changed.
* A sheet's netlist is out of date when the sheet's file, or a sheet inside it,
  is saved after it. Saving another part of the design doesn't mark it.
* A sub-sheet file can also be a config's `project` (for example
  `dut.kicad_sch`). If it is placed once in its design, spiceanalyst exports it as
  that sheet. If it is placed more than once, the export fails: use the root
  schematic as the project and set the study's `sheet` instead.
* Sheet exports need a project saved by KiCad 7 or later. Open and save a KiCad
  6 project in KiCad 9 first.

#### Library paths

A relative `.include` or `.lib` path in the netlist is resolved against the
netlist's folder, which is `_spice/`. So `.include "lib/local.lib"` finds
`_spice/lib/local.lib`, and `.include "lib/models/local.lib"` finds
`_spice/lib/models/local.lib`. A file beside the schematic is not found by a
relative path. Absolute paths and KiCad path variables such as `${KIPRJMOD}`
(expanded when KiCad exports the netlist) work unchanged. KiCad writes the path
of a `Sim.Library` field into the netlist as an absolute path, so only
hand-written relative includes depend on `_spice/`. Runs still write their
working files to a private temporary folder, not to the project.

A relative `.include` inside an included library is looked up in that library's
folder first (checked with ngspice 47): with `.include "lib/nested.lib"` in the
netlist and `.include "models/inner.lib"` in `nested.lib`, ngspice finds
`_spice/lib/models/inner.lib`, and failing that `_spice/models/inner.lib`.

If ngspice can't find a library, the study reports an error such as:

```
ngspice could not find the library file(s): jellybean.lib. Relative .include/.lib
paths are resolved against /path/to/project/_spice. Put the file(s) there or in its
lib/ sub-folder (e.g. /path/to/project/_spice/lib) and reference them relative to
the netlist (e.g. lib/<file>), or reference them by an absolute path or a KiCad
path variable (e.g. ${KIPRJMOD}, or a user path variable) in the symbol's
Sim.Library field and re-export the netlist.
Simulator output:
...
```

Copy the file into `_spice/lib/`, or point the symbol's `Sim.Library` field at
it and re-export the netlist. Relative file names written by a `.control` block
(such as `write out.raw`) are written to `_spice/`.

## Web UI

### Starting the web UI with `spiceanalyst serve`

`spiceanalyst serve` starts a browser UI for creating a project config, editing
`op`, `tran` and `ac` studies, running them, and plotting `tran` waveforms and
`ac` frequency responses:

```bash
spiceanalyst serve --root ~/projects          # http://127.0.0.1:8000/
spiceanalyst serve --root ~/projects --port 9000
```

* `--root` is required: the UI lists the projects under it and can read or
  write only files inside it. A project is a `.kicad_sch` with a `.kicad_pro`
  of the same name beside it (the root schematic of a KiCad project), or one
  that already has a `<name>.json` config. Sub-sheet files and KiCad autosave
  copies aren't listed. Simulation working files go in a private
  temporary directory outside the root, deleted when the server stops.
  A `<name>.json`, netlist or `_spice` folder that is a symbolic link to a
  place outside the root is refused with a message saying so: replace the
  link with a real file, or start the server with a root that contains its
  target. Links that stay inside the root work as the files they point to.
* The server listens on `127.0.0.1` only and has no authentication; there is
  no option to bind another interface.

### Opening the UI for a project (`spiceanalyst ui`)

`spiceanalyst ui` starts the web UI in the background (if it is not already
running) and opens your browser on a project, so there is no terminal to keep
open:

```bash
spiceanalyst ui                               # the project in the current folder
spiceanalyst ui boards/amp/amp.kicad_pro      # or a .kicad_pro / .kicad_sch file
spiceanalyst ui boards/amp                    # or a folder
spiceanalyst ui --no-browser boards/amp       # print the URL only
spiceanalyst ui --list                        # running servers: root<TAB>URL
spiceanalyst ui --stop boards/amp             # stop the server for that folder
spiceanalyst ui --stop --all                  # stop every server
```

* The server's root is the project file's folder (or the folder you name), and
  the page opens at `http://127.0.0.1:<port>/?project=amp.kicad_sch`. A folder
  with exactly one `.kicad_pro` (with its `.kicad_sch`) opens that project; a
  folder with several opens the project list. The `?project=` parameter takes
  any root-relative schematic path, and is removed from the address once the
  project is open. A path that is not a listed project shows a message instead.
* A second `spiceanalyst ui` for the same folder reuses the running server and
  opens another tab. A different folder gets its own server. The command prints
  the URL and exits; the server keeps running until you `--stop` it.
  `spiceanalyst serve` is unchanged (foreground) but is listed and stopped the
  same way.
* **When the server stops.** A page left open shows a banner. After a normal stop
  (`--stop`, Ctrl+C, the KiCad plugin) it says the server stopped and the tab can
  be closed: saved configs are kept in the project, run results shown in the page
  are not, and unsaved edits are lost. If the connection breaks without a stop
  (the server was killed), the page says the connection was lost, keeps retrying
  and shows how to start the server again; the banner goes away when the server
  for the same folder is back. If a server for another folder now uses the
  address, the page says so and asks you to reload.
* **Ports and layouts.** A new server uses the port that folder had last time,
  else 8000, else the next free port. Your saved workspace layouts live in the
  browser's storage for that address, port included, so keeping the port keeps
  the layouts. If another program takes the port, the folder gets a new one and
  starts with empty layouts.
* The registry of running servers is `servers.json` in the cache folder
  (`~/.cache/spiceanalyst`, or `$XDG_CACHE_HOME/spiceanalyst`; `%LOCALAPPDATA%\spiceanalyst` on
  Windows; set `SPICEANALYST_CACHE_DIR` to move it). It is readable only by you
  because it holds each server's stop token.

### Launcher troubleshooting

* **"The server exited before it answered" / "did not answer within 30 s".**
  The server's output is in `<cache>/logs/server-<id>.log` (replaced on each
  start); the error message gives the exact path. A missing dependency or a
  scratch directory inside the project root (`TMPDIR`) shows up there.
* **A server you cannot find.** `spiceanalyst ui --list` shows the ones that
  answer; a server that was killed leaves no entry. `--stop` ends a server
  normally, so its temporary files are removed.
* **The browser did not open.** The URL is still printed, with the reason when
  it is known; open it by hand. Use `--no-browser` on a machine without one. On
  Linux, a process started without the desktop's `DISPLAY` / `WAYLAND_DISPLAY`
  (by an app such as Claude, a service or a cron job) takes them from the user's
  session (`systemctl --user show-environment`) and opens the URL with
  `xdg-open`, which is also used when a display is set and `BROWSER` is not (so the
  browser's own messages stay out of the terminal); "no desktop session was found" means that session has no display
  either. A set `BROWSER` is used as it is, without that lookup. Over SSH no
  browser is opened on the remote desktop; with X forwarding (`DISPLAY` set)
  the browser opens through the forwarded display, as before.

### Workflow

#### Pick a project

Pick a project. If its schematic has no `<name>.json`, **Create config**
writes one beside it, with a `project` entry and one empty `op` study. For
a hierarchical design, pick the root schematic and choose a sheet per study
(see [Sheet](#sheet)).

#### The window and the studies panel

The window has three panels, left to right: **Studies**, **Config** and
**Workspace**. The studies panel lists the studies: **+ Add study…** creates
an `op`, `tran` or `ac` study (a new `tran` study starts with `tstep` `1u` and
`tstop` `1m`, a new `ac` study with a decade sweep of 20 points from `10` to
`1Meg`). Every new study gets a generated id that is never shown, and
each row shows the study's name and type; tick checkboxes and use **Run selected**, use **Run all**, or
the play-circle button on a row. Status shows
per study as each run finishes. The copy button (`content_copy`) beside a row's
delete button inserts a copy of the study right after it and selects it. The
copy is named `<name> (copy)`, or `<name> (copy 2)`, `(copy 3)`, ... with the
lowest free number (copying `X (copy)` gives `X (copy 2)`, never
`X (copy) (copy)`). Like run and delete, it is disabled while a run is in progress. It has the same type, analysis, probes, parameters, sweep
and sources but a new id, and starts unrun, unchecked and with an empty tab.
It is an unsaved edit, like any other. The config panel edits the selected study:
its name (which need not be unique) and an optional description. Click the
description to edit it in a multi-line box: leaving the box saves, Esc
cancels, Enter adds a line. An empty description is left out of the file.
Drag a panel's right edge to resize it, or use the panel-close button in its header to collapse it to a
rail (click the rail to expand it). Widths and collapsed states are
remembered by the browser.
Below the name and description, the study's settings are in sections:
**Analysis**, **Probes**, **Parameters** and **Test
harness sources**. Each title bar has a collapse toggle on the left and a
short summary (e.g. `.tran 1u 5m`, `(2V, 1I)`, `(3)`). The
copy icon on the right copies from another study; it is hidden when no
other study has anything to copy. Collapsed sections stay collapsed, for
every study and project, until you expand them. Copying into a collapsed
section expands it.

#### Probes, parameters and analysis

Probes are shown in two tables side by side, **Voltage** and **Current**. Voltage
probes are chosen from the netlist's nets, current probes from its current probe
entries (`R1`, `Q1:c`, …) and the study's harness sources (`V<name>`). Type to
autocomplete, or enter any text. Type in the blank row at the bottom (**+ net** /
**+ element**) and press Enter to add a probe; edit a cell to rename that probe in
place, or clear it to remove it (or use its **×**). Escape undoes an edit you haven't
committed. A name that is already a probe of that kind (compared case-insensitively)
is refused and the cell reverts. To add a probe between two others, hover the line
between their rows and click the **+** bubble. Probes can't be reordered. The **Copy
probes from…** icon adds another study's probes that this one lacks. **Parameters** is a grid with one line per setting:

```
::  E  XRV1     pos       =  0
::  E  R5       [value]   =  47k
::  E  V1       dc        =  5
                ac        =  1 ∠ 90
::  M  __RV1    position  =  0.2
::  P  R_base             =  10k
       + new
```

The badge says what an entry sets: **E** a part (`ref`), **M** a model
(`model`), **P** a `.param`. Type or pick a name in the **+ new** row to add
an entry. Suggestions are labelled part, model or .param. A new part starts with the value written on its netlist line (e.g. `[value] = 100k`), and a part or model with named parameters gets them filled in. A typed name becomes
whatever the netlist knows it as, or a `.param` if it knows nothing of it. Use
the badge to change an entry's kind. Kinds that would lose a setting are greyed
out, and an entry whose kind disagrees with the netlist is highlighted. A part's
`value` (shown as `[value]`, so it isn't confused with a param named `value`),
`dc` and `ac` are settings like its named params. `dc` and `ac` are suggested
for `V`/`I` refs and `[value]` for others. A `.param` has just its value. If they are left on the
wrong kind of ref they are highlighted. While an entry has focus, a
**+ param** line under it adds a setting. Names are suggested from the netlist
(any name is accepted), and a name the entry already has is refused. Clearing a
setting's text keeps its line (highlighted). An empty `value`, `dc` or `ac` is
left out when saving. The entry's restore and delete buttons appear at the
right of its target when you hover over it or tab to them. Drag an entry by its
`::` handle to reorder it, or focus the handle and press the up or down arrow
key. If the `_spice/<name>.cir` netlist has not been exported yet, names are free text.
The **Copy parameters from…** icon merges another study's entries into this one; an
entry for the same ref, model or `.param` name (any case) clashes, and you
choose Skip or Overwrite (replaced in place).
Value fields that accept a brace expression suggest the study's `.param` names:
type `{` and the names appear with their values (the study's `.param` entries,
then the netlist's own `.param`s), and typing a name filters them. With params
`n` and `m`, typing `{` in a source's DC field and picking `n` (↓ then Enter or
Tab, or a click) gives `{n}`, with the caret before the `}` so `*2` can follow.
Escape closes the list. The fields are source DC and AC, stimulus parameters and
PWL points, parameter grid values, `tran` `tstep`/`tstop`/`tstart`, `ac`
`fstart`/`fstop`, and sweep values. A `.param`'s own value field leaves out
its own name.
For a `tran` study, **Analysis** edits `tstep`, `tstop` and `tstart` (any
SPICE value, e.g. `10u`; clear `tstart` to remove it) and the **UIC**
checkbox. For an `ac` study, **Analysis** has the sweep (Decade, Octave or
Linear), `points` (labelled per decade, per octave or in total), `fstart` and
`fstop`. Values you don't touch are saved exactly as loaded. For an `op`
study, **Analysis** summarises as `.op` and notes that the operating point uses
the stimulus value at t = 0.

The **Type** select at the top of **Analysis** changes the study's type
(`op`, `tran` or `ac`) and replaces its `analysis` with the new type's
defaults (none for `op`). The analysis each type last had is remembered while
the page stays open, so `tran` → `ac` → `tran` brings back your `tran` settings;
reloading the page or opening another project forgets them, and only the current
type's analysis is saved. If the study has a result, you are asked to confirm:
its result is cleared and its tiles are removed (its tab stays, empty), and the
next run adds the tiles for the new type. The select is disabled while the study
runs. Changing to `ac` with current probes that an AC study cannot take (a
resistor or a transistor terminal, for example; only voltage sources, harness
sources, inductors, and E and H sources have an AC current) shows a banner
listing them, with **Delete invalid probes** and **Dismiss**. If no source of
the study has an AC value, a note reminds you that the AC response will be zero
unless a source in the schematic already has one: set an AC value on a harness
source, or as a source part's `ac` setting. **Ctrl+Z** undoes a type change and
brings back the result and tiles it cleared.

#### Test harness sources

**Test harness sources** (op, tran and ac studies): one table with the
columns name, + net, − net, DC, AC and ∠, one line per source:

```
name   + net       − net   DC    AC   ∠
p12    /VBUS_+12   GND     12
clk    /CLK        GND     0
  PULSE ▾  PULSE(0 5 1u …)  ~~~~  ⤢
+ source
```

Type a name in **+ source** to add one (negative net `GND`; focus moves to
its + net). Drag a source's ⠿ handle to reorder it (or focus the
handle and press ↑/↓), as with parameter entries. DC takes any SPICE value (`12`, `450m`); AC and its phase
(degrees) are used by `ac` studies. The **Copy sources from…** icon merges another study's sources into this
one; when names clash, choose Skip, Overwrite or Keep both (the copy gets
`_copy1`, `_copy2`, ...). An unknown net, or a name whose `V<name>` clashes
with a netlist element, is highlighted as a warning (not blocking). A source
with a stimulus has a second line with its function picker, a one-line
summary such as `PULSE(0 5 1u …)` (hover for the full text) and a
sparkline. For a DC-only source, click into any of its cells to show its
**DC only** picker and choose a function. The expand button opens one source at a time, below its lines: a grid of its parameters
in SPICE order (`*` required, the placeholder shows the default), with an
empty parameter that must be set highlighted. A `PWL` source edits a list
of time/value points; **Import…** reads a two-column text or CSV file in the
browser (separated by spaces, commas or semicolons; `*`, `#` and `;` lines
and one header line skipped; at most 10,000 points) and replaces the points,
keeping no reference to the file. The larger preview shows the time span and
min/max, or the validation/ngspice error (which does not block saving).
Previews are framed by the stimulus's own timing (for example one period),
and any default that depends on the analysis is assumed for TSTOP = 1ms
and TSTEP = 1µs, so `SIN(0 1)` previews as one 1kHz period; the run
itself uses the study's analysis. Values are saved as typed, untouched
values keep their JSON type, and switching function and back restores what
you entered. A stimulus type the UI doesn't know is shown as a badge and kept.

#### Simulator settings

**Simulator settings**, pinned to the bottom of the studies panel, shows a
summary such as `psa · 2 options` (or `defaults`). Select it to open the
config's `simulator` object inline above it (select it again to close);
the selected study stays in the config panel. Pick a dialect and tick
**Whole netlist (a)** for the compatibility mode, and add solver options
as name/value rows (leave the value blank for an option without one).
Clearing everything removes `simulator` from the file, and untouched
values are saved as loaded. A value the UI does not offer is shown as
`custom: <value>`, and saving it reports the validation error. Runs use
the saved config, so a run started after a settings edit saves first.

#### Export netlist

**Export netlist** in the header re-exports the project's `_spice/<name>.cir` with
kicad-cli (creating `_spice/` if needed). The UI re-checks the netlist every 5 seconds while the page is
visible, and when the window regains focus. When the netlist is missing, or
the schematic was saved after it, a banner says so and the button is
highlighted. If an old netlist of the same name sits beside the schematic,
the banner names it and says netlists now live in `_spice/` (export again, or
move it there). Nothing is exported until you click. After an export the
net and component pickers reload, and unsaved edits are kept. Without
a kicad-cli 9.0 or later the button is disabled and its tooltip says why (set
`KICAD_CLI` to point at it). The server checks kicad-cli in the
background when it starts (allowing 20 s for `kicad-cli version`, since a
KiCad AppImage can be slow to start) and again about once a minute. Until
that check answers, the banner says **Checking kicad-cli…** and the button
stays enabled: an export does not wait for the check. The kicad-cli version
shown is that of the default kicad-cli; an export may use another one,
chosen for the project's KiCad version (see "Which kicad-cli" under
[Exporting the Netlist](#exporting-the-netlist)).

#### Sheet

**Sheet**, below a study's description, appears when the design has
sheets. Pick the sheet the study simulates, or **Whole design**. The
pickers, the out-of-date banner and **Export netlist** then work on that
sheet's netlist (the button's tooltip names the file). When the study's
probes or sources name nets that the sheet's netlist doesn't have, a note
under the field counts them. A saved sheet that is no longer in the design
is shown as `(not found)`.

#### Save, live updates and undo

**Save** validates the config as `spiceanalyst run` does. If the file changed
on disk since it was loaded, the save is refused and you can **Reload** or
**Overwrite**. Running saves unsaved edits first, so a run always uses the
file on disk.

**Live updates.** An open page follows changes made elsewhere: a save in
another tab, an agent using the MCP server, or any program writing the
config file (an editor, `git checkout`). With no unsaved edits the page
reloads the config quietly within about a second, keeping the selected
study, tabs, tiles, results and runs, and shows "Config reloaded: changed on
disk"; the undo history is cleared, as on Reload. With unsaved edits the page
keeps them and shows the **Reload** / **Overwrite** banner at once, instead
of when you press Save. Results of runs started in another tab or by an
agent appear as if you had run them (a running sweep is followed). Your own
saves and runs never trigger any of this. After a server restart the page
reconnects and catches up; a tab hidden for 30 s closes its connection and
catches up when shown again. Browsers allow about six connections per server
across all tabs, so keep fewer than six spiceanalyst windows visible at once.
Runs of `spiceanalyst run` on the command line are not shown.

**Undo and redo.** Every change to the config is a step, and **Ctrl+Z**
(Cmd+Z on macOS) undoes the latest one; **Ctrl+Shift+Z** or **Ctrl+Y**
(Cmd+Shift+Z) redoes it. Steps are undone in the order they were made,
one at a time, and each shows a short message in the top bar:

```
Undone: remove probe I(R1)      Undone: edit tstop      Reapplied: delete study B
```

Removing or replacing something is a named step: deleting or copying a
study, changing its type, removing a probe, parameter entry, setting, source,
point, sweep axis, sweep row or solver option, **Delete invalid probes**, a
reset, a copy from another study (however a clash is resolved), and moving
an entry, source or axis. Any other change is an `edit` step named for the
field (`edit tstop`) or the study (`edit Bias`), made once the field is left
(or half a second after a checkbox or select changes), so typing `150k` is one
step. While a text field is focused, Ctrl+Z is the browser's own text undo.
Undoing a study delete brings the study back with its result, status, checked
state and tab (in its pane, with its tiles). Undoing back to the saved config
shows no unsaved changes. The history holds 100 steps and survives **Save**;
loading or reloading the config or opening another project clears it. It is not
available while a study runs, and it does not cover the workspace (tiles,
traces, layout).

#### Results and the workspace

Results appear in the **workspace** as tiles, in a **tab per study**. A
tab strip shows each study as `Bias · op`, with its run
status (spinning while it runs, a check after a successful run, an error
mark after a failed one). Tabs can't be closed. When the tabs don't fit,
the strip scrolls sideways.

**Panes.** The workspace can be split into **panes**, side by side or
stacked, like editor groups in VS Code, so you can look at two studies at
once. Each pane has its own tab strip, shows its own active tab below it,
and has its own **+ Add tile…** and split menu. Every study's tab is in
exactly one pane. Drag the line between two panes to resize them; panes
keep their proportions when the window is resized. The workspace is at
most 3 × 3 panes (counted separately from each tab's areas).

One pane is **active**: the one you last pressed (anywhere in it: a tab, a
tile control or a chart, which still does what it does), or the one whose
tab was last activated. Its strip has an accent line along its top. The
active pane's active tab is the study selected in the list: pressing a
pane, or clicking a tab, selects its study (unsaved edits are kept), and
selecting a study in the list activates its tab in whichever pane holds it
and makes that pane active. A study added in the UI gets its tab at the end
of the active pane's strip. Running a study brings its tab forward, in its
pane, as the run starts; **Run selected** and **Run all** bring the first
study's tab forward and then leave the tabs alone, so you can look at
another tab during the batch.

**Moving tabs.** Drag a tab to reorder its strip or to move it to another
pane. While you drag, the place it would go is highlighted:

| Drop on | Result |
|---|---|
| a pane's strip (a bar marks the spot) | the tab goes there among that pane's tabs |
| a pane's body (the whole pane lights up) | the tab goes to the end of that pane's strip |
| the left, right, top or bottom edge of a pane's body (half the pane lights up) | the pane splits in two, with the tab in a new pane on that side |
| the left, right, top or bottom edge of the workspace | the tab goes into a new pane along that whole edge |

The moved tab becomes active in its pane, and that pane becomes active. A
new pane takes an equal share of the split it joins. A pane disappears when
its last tab moves out (unless it is the only pane), and the others take
its space. Places that would change nothing (a pane's only tab onto its own
pane, say) or break 3 × 3 aren't offered. Escape, or letting go where
nothing is highlighted, cancels. A moved tab keeps its tiles, zoom, cursors
and selected traces. Moving or reordering tabs doesn't change the study
list or the config.

The **split menu** (the split-screen icon at the right end of each strip)
offers **Split right** and **Split down**, which move the pane's active tab
into a new pane beside or below it. They're disabled while the pane has one
tab, or when the split would break 3 × 3.

Running an `op` study whose tab has no tile adds a values tile at the end
of the tab's bottom-right area (see below): a table of each probed net's
voltage and each probed current, under Voltage and Current headings. Running
a `tran` or `ac` study whose tab has no tiles adds one **waveform tile** per probe,
voltages first, then currents (plotted in amperes, headed `I(<entry>)`). A failed study shows its error instead.
Re-running updates the tiles in place. A tab with no tiles says the study
hasn't run and has a **Run** button; a study of another type says it can't
be run from the UI. Each tile has a side bar on its left edge
with its run status and its controls: use the up and down arrows to reorder,
&times; to close, and drag the gap between tiles to resize. **+ Add tile…** at
the right of each pane's tab strip brings back a closed tile of that pane's
active tab's study: its values tile for an `op` study, or, for a `tran` or `ac` study, any probe
no chart in the tab shows (one at a time); it is disabled when every tile
is shown. When a tile is too
short for all its controls, the ones that don't fit move into the **…** menu
at the bottom of the side bar. Renaming a study renames its tab and
keeps its tiles (a values tile's title and a waveform tile's plot label show the study's name and type); deleting it
(after the confirmation) removes its tab and tiles.

**Areas.** Each tab can be split into areas, side by side or stacked,
like editor groups in VS Code. Each area stacks its tiles; the up and down
arrows reorder tiles within their area. To move a tile elsewhere, drag it by
the grip (⠿) at the top of its side bar, or by any empty part of the bar.
A tile stays in its own tab (no other tab or pane accepts it). While you drag, the place it would go is highlighted:

| Drop on | Result |
|---|---|
| the left or right edge of the tab | a new full-height column |
| the top or bottom edge of the tab (when it has columns) | a new full-width row |
| the left or right edge of an area | that area splits in two, side by side |
| inside an area | the tiles make room; the tile goes into that gap |

For example, dragging the last of three tiles to the right edge gives two
columns; dragging a tile to the bottom edge of a two-column tab gives
a row beneath both. A new area takes an equal share. Each tab is at
most 3 × 3: no line across it, either way, crosses more than 3 areas, so
places that would break this aren't offered. Escape, or letting go where
nothing is highlighted (a tab strip or another pane included), cancels. Drag the gaps between areas to resize
them. An area disappears when its last tile is moved out or closed. Tiles
added by a run or by **+ Add tile…** go at the end of the bottom-right
area of the study's tab. Waveform tiles in an area line up their value axes; other areas keep
their own (left and right axes separately).

#### Workspace layouts

The workspace layout (the panes and their sizes, which pane is active,
each pane's tabs in order and its active tab, and in each tab
the areas and their sizes, tiles, their traces, which
are hidden and which is selected, each tile's settings (grid, and an `ac` tile's units and
frequency axis), x-groups, order, heights) is kept by the browser for each project (never in the
config file) and restored when you reopen the project. Studies added to
the config outside the UI get empty tabs at the end of the active pane's
strip; tabs of studies removed outside the UI are dropped, along with any
pane left empty. A layout from before panes opens as a single pane with
its tabs in their order. A layout from before
study tabs opens as one tab per study, in config order, each holding its
study's tiles in the arrangement they had (an x-group shared by several
studies becomes one group per study). A
layout from before split areas opens as a single area, and one from before
charts held several traces opens with each tile's probe as its only trace. Results
come back after a reload, or when you reopen the project, for as long as the
server holds them (each study's latest result, until the server stops). Zoom
is not kept. After a server restart, restored tiles say "Not run yet" until
you run again, with their cursors off.

#### Other study types and CSV files

Runs from the UI write no CSV files; `spiceanalyst run` still does. Studies of
other types are shown read-only, with a note naming the type
(with their sources) and, like fields the UI does not know about
(the project-level `description`, extra `analysis` keys, ...), are kept unchanged when the config
is saved. Saving rewrites
the file with 4-space indentation.

#### Editing and running sweeps in the web UI

In the UI, every swept setting is a line of the study's **Parameters** grid, so
its nominal value is always visible. The cell just before a line's remove button
is its *axis cell*: blank means the setting is fixed, and a number is the axis
that sweeps it. Click it to choose an axis, **New axis** or **Fixed**. Lines on the
same axis move together (zipped). Putting a line with an empty value on an axis
fills the value from the netlist, and a swept line with an empty value can't be
saved.

```text
PARAMETERS (3)
  P vin              = 1      [1]
  M __RV1 position   = 0.2    [2]
  E R5    [value]    = 10k    [ ]     <- fixed

SWEEP  3 x 11 x 2 = 66 points
  :: [x] 1  [         ] vin                         [delete]
            [list v] [-5, 0, 5                  ]
  :: [x] 2  [Gain pot ] __RV1.position              [delete]
            [lin v] [0      ] [1      ] [11  ]
  :: [x] 3  R5, R6                                  [delete]
       [fold] list: (10k, 10k), (4.7k, 22k) 2pts
```

The **Sweep** section, after Parameters, lists the axes in order. Each axis has a
drag handle to reorder it, a checkbox icon to turn it off (saved as
`"enabled": false`), its number, and a delete button. A one-target axis shows a
**label** input, then its column name as read-only text (the label is saved as
`label`; clear it to go back to the column name). Its values are always open on
the line below: choose `lin`, `log` or `step` and fill in its range, or `list`
and type the values separated by commas (`1, 2.2, 4.7k`). An input that can't be
used, such as a `num` that isn't a whole number of at least 2, is highlighted.
Small numbers show in scientific notation (`1e-4`).

A zipped axis shows its targets' names joined. On the line below, its fold button
(under the checkbox) is followed by a summary such as
`list: (10k, 10k), (4.7k, 22k) 2pts` while folded. Zipped axes start folded when
a config loads, and one you have just made starts open. Open, it is a table with
one column per setting (a label input over the column name) and one row per
point. The title bar shows the point count, and is highlighted above 100 points,
the limit beyond which `--force-sweep` is needed.

The UI does not edit a target's `name` (the column name override). A `name` in the
config is shown as the column name and kept when you save; to set or clear one,
edit the config file.

Labels are display names. The role bar (family, x and slice menus), legend,
readout, plot titles, the points table and the axis menu show the label, with the
column name in tooltips where it differs. Edits show at once, before saving or
re-running. Data, exports, CSV headers and file names keep column names, and the
sidecar records the labels as they ran.

Renaming a swept line, changing its kind or removing it in the grid updates the
sweep to match. A target with no matching line, for example from a hand-written
config, is highlighted in the Sweep section, with a button that adds the line.

**Running.** A study with an enabled axis has two buttons in the study list:
**Run sweep** (the playlist icon) runs its sweep on the server, in the
background, as `spiceanalyst run --sweep` would, and **Run** (the play icon) runs
it once with its `parameters`, as `spiceanalyst run` without `--sweep` would. A
study whose axes are all off has only **Run**. A sweep uses the saved config as it was when
it started, so you can keep editing, saving, and running other studies while it
runs. A sweep of more than 100 points asks for confirmation first. While it runs,
the study's values tile shows `Point 4 of 9` with a progress bar, and its Run
sweep button becomes **Cancel**. Cancelling stops after the point that is running and
keeps the finished points. **Run all** and **Run selected** run the sweep of each
study that has one, one study at a time, waiting for each sweep to finish.

```text
Step . tran                                    [download]
Point 4 of 9  [#########.........]  [Cancel]
point | R1    | status
    0 | 1k    | ok
    1 | 2k    | ok
    2 | 4k    | ok
```

**Results.** The values tile lists one row per point: its swept values, its
status (or error), and, for an `op` study, each probe's value. The table is for
reading only: clicking a row does nothing. What a waveform tile plots is chosen on
the tile itself. If you edit the study after it ran, the tile says the results are
from an earlier version.

**Families of curves.** A waveform tile of a `tran` or `ac` sweep has a role bar
above its plot:

```text
[/out v] |V| ∠   family: [R1 v] [All v]  showing 13 of 25   slice: [C1 v] < 10n >
```

- The bar starts with the probe whose curves are drawn: the tile's selected
  trace. When the tile has several traces, it is a list: choose another to plot
  its family. To take a trace off the tile, untick it under **Traces** in the side
  bar; the family stays as it is. On an AC tile, its `|V|` and `∠` toggles hide the magnitude or phase
  curves, e.g. to see just the magnitudes.

- **family** is the axis whose values become the curves: the tile draws its
  selected trace once per family value. It starts as the sweep's first axis.
- **slice** holds each other axis at one value. Step it with `<` and `>`, which
  move through the values that have finished and stop at the ends. Tiles in the
  same x-group step their slices together.
- Choosing a slice's axis in the family menu (or the family's axis in a slice
  menu) swaps the two: the old family axis becomes a slice at the selected
  curve's value. A zipped axis is one entry, named after its columns.
- Long values are shortened to 3 decimal places (`0.56234132519` shows as
  `0.562`); hover for the full value. Exports keep full values.
- **none** in the family menu plots a single point, the one at the slice values,
  with the tile's own traces, readout and exports, as before. The head label names
  it, e.g. `Step · tran · point 4: R1=2k, C1=100n`.

The subset menu after the family chooses which values to draw: **All**, **Every
nth** (which always keeps the first and last value), a **Range** from one value
to another, or a **Pick** list of checkboxes. All draws at most 20 curves: past
that it draws every nth value and says `showing 13 of 25`. Other subsets draw up
to 200.

In family view, the tile draws only its selected trace; its other traces are kept
and come back with family `none`. Ticking another probe under **Traces** switches
the family to `none` first, then adds the trace, so you see all the traces at the slice values. Curves appear as
their points finish while the sweep runs. A point that failed draws no line, and
its legend entry is struck through, with the error in its tooltip.

**Colours and legend.** By default a numeric family is coloured by rank on a
viridis gradient, clipped at the end that would vanish against the theme's
background. A text family uses the 8 trace colours, then repeats them dashed, then
dotted. Choose **Curve colours** (gradient or categorical) in the tile's settings.
Up to 8 curves get a chip each in the legend; a gradient family with more gets a
colour bar with its first and last value and a mark per curve.

**Highlight and readout.** The selected curve is drawn thicker than the rest; it is
the first one that finished, until you click another curve, chip or mark. Moving the
pointer over curves doesn't change it. The selected curve is the one the cursors,
the readout and its gate statistics measure, and the readout row names it, e.g.
`R1=2k`.

**Export.** In family view, a tile exports **PNG** (with its legend; a colour bar
for big families) and, for a `tran` sweep, the sweep's **Parquet** table, the
format for curves of differing lengths, once the sweep has ended. An `ac` family
exports **CSV**: one table with a column pair (real, imaginary) per curve, e.g.
`bode_ac__out_by_R1.csv`, over the visible range, the whole sweep or between the X
cursors.

A tile's family, slices, subset and colours are saved with the workspace layout
and come back when you reopen the project.

**Sweep plots for `op` studies.** An `op` sweep can plot its probes against a
swept value. While the study has an enabled sweep axis, or its latest result is a
sweep, **+ Add tile…** lists each probe as a sweep plot, e.g. `/out (sweep plot)`.
Running the study adds only the values tile, so add the plots you want once.

```text
[/out v]   x: [R1 v] [linear v]   family: [C1 v] [All v]   slice: [V1 v] < 5 >
```

- **x** is the swept axis along the plot's x axis. It starts as the sweep's first
  axis, and the family as its second (or none). Choosing an axis that has another
  role swaps the two. A one-axis sweep shows only x.
- The scale menu next to it picks **linear**, **log** (when every value is
  positive) or **ordinal**, which spaces the values evenly and labels each one. A
  zipped or text axis is always ordinal.
- **family** and **slice** work as above. With family `none`, the tile draws each
  of its traces (add more under **Traces**) as one curve at the slice values.
- Points are joined by straight lines, with a marker at each. A failed point has
  no marker and breaks the line.
- The X and Y cursors work as on other plots. The readout shows the selected
  curve's (or trace's) value at X1 and X2: exact at a point, and marked `≈`
  between two points, where it is read off the line. An X cursor dragged within a
  few pixels of a point snaps onto it, a Y cursor snaps to a nearby point's value,
  and the hover crosshair snaps to a nearby point the same way. On an ordinal
  axis, the X cursors and the crosshair sit on the values and there is no ΔX.
- Tiles in one x-group share their slices. They share zoom and X cursors only
  with the tiles in the group that have the same x axis and scale.
- **Export** gives the **PNG** as shown, or a **CSV** over the visible range, the
  whole sweep or between the X cursors: the x value, then one column per curve,
  e.g. `bias_op__out_vs_R1_by_C1.csv` with header `R1,/out C1=1n,/out C1=10n`. A
  failed point leaves its cell empty; nothing is interpolated.

**Downloads.** Once the run has ended, the values tile's download menu offers
the files `spiceanalyst run --sweep` writes, with the same names: the Parquet table,
the `.sweep.json` sidecar and, for an `op` study, the CSV. A cancelled run's files
hold the points that ran. Results stay in the server's memory until the study runs
again or the server stops; nothing is written to the project. Reloading the page
or switching to another project doesn't lose them: reopening the project shows
them again, and a sweep that is still running keeps going on the server and is
followed again, with its Cancel button.

### Traces and plotting

Waveform tiles (charts) plot one or more traces against time. Tiles in the same **x-group**
(`X1`, `X2`, ... shown as a badge in the tile's left side bar) share the time
axis: zooming or panning one moves them all. The tiles a run adds share one
group; use the badge's menu to move a tile into another group of its study
or a **New group**. Groups are numbered within each tab. Switching tabs
keeps each tab's zoom, cursors and plots; a hidden tab fetches nothing
until it is shown. Each tile's value axes are its own. The side bar also holds the
run status, **Fit**, the cursor toggles, **Export**, **Traces**, **Tile settings**
(the sliders icon), and move up, move down and close. Tile settings turns
the tile's grid off or on; for an `ac` tile it also holds the units (see
below). The label at the top left of the plot shows the study, as
`Step · tran`, then the pointer position (`—, —` while the pointer is elsewhere); the
chips are stacked one per row at the top right, like a legend.

**Traces.** A run adds one trace per tile; a chart can hold more, all from
its study, each in its own colour. **Traces** in the side bar (the pulse icon)
opens a checklist of the study's probes: the chart's traces first, ticked, then
the others. Click an entry to add or remove that trace; the list stays open
and entries stay where they are until you reopen it, so you can change several.
Type in **Filter** to narrow the list (e.g. `out` for `/out` and `/out2`);
Enter toggles the first match. The chart's last trace can't be unticked.

```
[Filter      ] [<]       <- open as a panel
✓ /out
─────────────
  /in
  I(L1)
```

The panel button docks the list in the tile, left of the plot, which narrows
to make room (on a narrow tile the panel sits over the plot instead). Close it
with its × or with **Traces**, which shows as on while the panel is open. The
panel stays open across reloads. When the side bar is too short for
**Traces**, the **…** menu has **Traces…**, which opens the panel. Hiding a
trace stays on its chip. Each chip names its probe in the trace's colour:

| On a chip | Effect |
|---|---|
| click | select the trace (outlined); Y cursors, Shift+wheel and the crosshair's horizontal line use it |
| eye button | hide or show the trace (a hidden trace is dimmed and left out of fitting, the readout and export) |
| &times; | remove the trace (the next one is selected; removing the last closes the chart) |
| drag onto another chart of the same study | copy the trace there (charts that can take it are outlined; Escape cancels) |

Voltages and currents in one chart get separate axes: the first trace's
unit on the left, the other on the right, e.g. `/out` in volts on the left
and `I(L1)` in amperes on the right. An axis whose traces are all hidden is
hidden. A trace the latest run didn't record draws no line and its chip
says so.

| Gesture | Effect |
|---|---|
| wheel | zoom time around the pointer |
| Shift+wheel | zoom the selected trace's axis around the pointer |
| drag | pan time (and each value axis you have zoomed) |
| drag a cursor's line or label | move that cursor |
| Ctrl/Cmd+drag | zoom time and every shown value axis to the box |
| double-click, or **Fit** | whole run; each value axis fitted to its traces |

Re-running keeps the group's zoom. Long runs stay fast: the server sends at
most about two samples per pixel column (the minimum and maximum of each),
and full resolution once you zoom in far enough. Plots follow the system's
light or dark theme.

**Cursors and measurements.** Hovering over a plot shows a dashed crosshair:
a vertical line at that time in every tile of its group, and in each tile a
horizontal line at the selected trace's value there. The label at the top
left shows that position, for example `400µs, 1.25V`, after a ring in the
selected trace's colour. The **X cursors**
button in the side bar shows the group's time cursors X1 and X2 (in every
tile of the group, starting at a third and two thirds of the visible
range); the **Y cursors** button shows that tile's own value cursors Y1 and
Y2, on the selected trace's axis (selecting a trace on the other axis moves
them there). Cursors are drawn dimmed with a label beside each line. Drag a cursor
anywhere along its line, or by its label, to move it; the cursor under the
pointer is highlighted and the crosshair is hidden while it is. A readout
strip under the plot covers the selected trace. Its first line shows X1,
X2, ΔX, 1/ΔX, Y1, Y2 and ΔY; the second starts with the trace's name and
shows its values at X1 and X2. X1–X2 is the measurement gate: the second
line also shows the trace's min, max, peak-to-peak, mean and RMS over it,
computed by the server from every sample (mean and RMS weighted by time).
While you drag, values come from the plotted data and are marked `≈`; they
become exact when you let go. Select another trace to read it instead.

**Export** in a tile's side bar saves a **PNG** of the plot as shown (always in
light colours, with its dimmed, labelled cursors, a title, for several
traces a key, and the cursor readout below the plot while it is shown) or a **CSV** of every sample of
the visible traces (one column each) over the visible range, the whole run, or X1–X2 (offered while
the X cursors are shown). Files are named like `spiceanalyst run`'s, e.g.
`step-response_tran__Vout.csv` for the study "Step response" (the PNG title
is `Step response (tran) — /Vout`), without the `_<id>` clash suffix, and are downloaded by the browser; nothing
is written on the server. Several traces join their names:
`step-response_tran__Vin_I_L1_.csv` with header `time,/Vin,I(L1)`.

**AC tiles (Bode plots).** A tile of an `ac` study plots each trace's
magnitude (solid) against the left axis and its unwrapped phase (dashed, same
colour) against the right axis, over frequency. Everything above works the
same along the frequency axis: x-groups, zoom, pan, crosshair, cursors,
trace chips and export. The differences:

* **Tile settings** sets, for that tile only:
  * the magnitude: `|A|` (V or A), dB (shown as dBV for voltages and dBA for
    currents) or dBm, with a reference impedance (default 50 Ω, e.g. `600`
    or `1k`) that the axis title shows, as in `dBm (50Ω)`;
  * the phase: degrees or radians;
  * the frequency axis: logarithmic (the default for `dec` and `oct` sweeps)
    or linear;
  * the grid.

  Changing units redraws at once, without running again. 1 V into 50 Ω reads
  about 13dBm.
* On a log axis, the wheel zooms around the pointer's frequency and dragging
  pans by a constant ratio. The X cursors start at a third and two thirds of
  the decades shown. Grid lines stay on round frequencies as you zoom: labels
  at each decade, then at 1, 2 and 5 times it below about a decade, and on
  every line when zoomed in further.
* Each chip has **|V|** (or **|I|** for a current) and **∠** buttons that hide
  or show the magnitude or the phase of the trace; a hidden part's button is
  dimmed.
* All traces in an AC tile are of one kind (all voltages or all currents), so
  **Traces** and trace drags offer only that kind.
* The crosshair label shows frequency, magnitude and phase, e.g.
  `1kHz, -3.01dBV, -45°`.
* The readout's first line shows X1, X2, their ratio, and the decades
  between them (log axis) or ΔX (linear). The selected trace's line shows
  its magnitude and phase at X1 and X2, then Y1, Y2 and ΔY, since the Y
  cursors sit on that trace's axis. There are no gate statistics.
* **Export → CSV** writes the raw complex response (`frequency,/out_re,/out_im`)
  over the visible range, the whole sweep or X1–X2, whatever units the tile
  shows.

## Agentic Interface (MCP)

`spiceanalyst mcp [PATH]` serves the Model Context Protocol on standard input and
output, so an agent (Claude Code, or any MCP client) can read a project, change
its studies, run them and measure the results. `PATH` is resolved as for
`spiceanalyst ui`: a `.kicad_pro` or `.kicad_sch` file or a folder; its project
becomes the default one. The tools call the same background server the UI uses
(started detached if none runs; a browser tab is opened only by `ui_action`, below), so what the agent
saves or runs shows up in the open page.

Register it with the client:

```bash
claude mcp add spiceanalyst -- spiceanalyst mcp /path/to/project
```

or, in a generic client's configuration:

```json
{"mcpServers": {"spiceanalyst": {"command": "spiceanalyst", "args": ["mcp", "/path/to/project"]}}}
```

| Tool | What it does |
| --- | --- |
| `list_projects()` | the root, the default project and each project's `path`, `has_config`, `has_netlist` |
| `get_config(project?)` | the study configuration and `has_config`; a project with no config yet gives `has_config: false`, `config: null` and a hint to add a study with `upsert_study` |
| `netlist_info(project?, sheet?)` | nets, components, current probe entries, models, params and values, with the netlist's `status` (`missing`, `stale`, `current`); when it cannot be read, the reason instead |
| `export_netlist(project?, sheet?)` | export with kicad-cli; returns `status` and `netlist` |
| `create_config(project?)` | create the config as the UI does, with the starter `op` study; lists its studies; an existing config is left as it is (`created: false`) |
| `upsert_study(study, project?)` | add a study, or replace the one with the same `id` in place; when there is no config, creates one holding only this study (`created_config: true`, `studies`) |
| `delete_study(study_id, project?)` | remove a study |
| `set_simulator(simulator, project?)` | set the `simulator` object; `null` or `{}` removes it |
| `run_study(study_id, project?, wait?, timeout?, force?, nominal?)` | run a saved study (a swept one as a sweep unless `nominal`); returns a `run_id` and the summary |
| `run_status(run_id, wait_seconds?)` | `running`, `done` or `cancelled`, with sweep progress, and the summary once ended |
| `measure(run_id, probe, kind?, point?, times?, gate?, frequencies?, scale?, magnitude?)` | values at times and gate statistics (`tran`), or magnitude and phase (deg) at frequencies (`ac`); `point` selects a sweep point; `ac` only: `scale` `log` (default) or `lin` is how values are interpolated between frequency points, `magnitude` `abs` (default, V or A) or `db` (20·log10, dBV or dBA) |
| `ui_actions()` | the catalogue of things the page can be asked to do (read-only) |
| `ui_state(project?)` | what each open page shows, with the ids of its tiles (read-only; no `project`: every page) |
| `ui_action(action, project?, study?, tile?, params?)` | do one of those things in the page(s) showing the project |

`project` is the schematic's path relative to the root, as `list_projects`
gives it; it can be left out when there is a default or only one project.
Configs are changed one study at a time and validated by the server exactly as
the UI does, so an invalid study fails with a message naming the study and the
field, and the file is left alone. When the user has unsaved edits to the same
project in the UI, the answer says so (`notice`).

When the netlist is `missing` or `stale`, `netlist_info` adds a `hint` telling
the agent to call `export_netlist`; when kicad-cli is unavailable, the hint says
so instead and asks for the netlist to be exported from KiCad (Export › Netlist ›
SPICE) or for `KICAD_CLI` to be set. For a `sheet` that names no sheet of the
design, the hint gives the `problem` and says to fix the sheet path instead. A
`run_study` refused for a missing netlist carries the same hint.

Example (a blocking run, then a measurement):

```text
run_study  {"study_id": "step"}
-> {"run_id": "a1b2c3d4", "state": "done", "status": "ok",
    "study": {"id": "step", "name": "Step response", "type": "tran"},
    "x": {"quantity": "time", "unit": "s", "start": 0, "stop": 0.002, "points": 412},
    "signals": [{"name": "/out", "kind": "voltage", "unit": "V", "min": 0, "max": 0.98}],
    "data_file": {"path": ".../rc/_spice/data/step-response_tran_step.csv", "format": "csv", "columns": ["time", "/out"]}}
measure    {"run_id": "a1b2c3d4", "probe": "/out", "times": [0.001]}
```

An `ac` run measured in dB:

```text
measure    {"run_id": "e5f6a7b8", "probe": "/out", "frequencies": [1000], "magnitude": "db"}
-> {"run_id": "e5f6a7b8", "probe": "/out", "kind": "voltage", "magnitude": "db", "unit": "dBV", "phase_unit": "deg",
    "values": [{"f": 1000, "magnitude": -3.0, "phase": -45.0}]}
```

A run returns a summary, never samples: the x axis, each signal's unit and
range (`op`: its values), and, for a sweep, the point counts, the swept values
and any failed points. With an ngspice older than 47 it also has a `warning`. The data is written to the project's `_spice/data/`
folder, where `spiceanalyst run` writes: a `tran` or `ac` run as one CSV
`<name>_<type>_<study id>.csv` (`time` or `frequency` first, then a column per probe; `ac`
has `_re` and `_im` columns), a sweep as the files `spiceanalyst run --sweep`
writes (`.parquet`, `.sweep.json`, and `.csv` for `op`). A later run of the same
study replaces them. With `wait` false, or when `timeout` (default 120 s) passes,
the call returns `state` `running` and the `run_id`; follow it with `run_status`
(`wait_seconds` up to 60). Run ids last only for the MCP session, and a
`measure` after the study was run again (from the UI too) fails saying the
result was replaced.

### Asking the agent to show things in the page

`ui_action` does in the open page what you do with the mouse, for viewing and
running: select a study, add or close a plot tile, add, remove, show or hide a
trace, switch an `ac` plot between `abs`, `db` and `dbm` (and `deg`/`rad`, `log`/`lin`),
fit, and run, run the sweep or cancel it. It never changes the config (that stays
with `upsert_study`) and never enters the undo history; layout changes are kept
as your own clicks are. Every page showing the project follows; a `run` goes to
one page only (the others show the result as usual). A page in a background tab
catches up viewing actions when you show it; a `run` is refused there. When no page
shows the project, a browser tab is opened on it and the action is applied once
it connects (a slow browser gets up to 60 s; a further action in that time waits for the same tab instead of opening another; if no browser can be opened, the answer gives the URL and the reason at once; a server started by the Claude desktop app on Linux, which passes no `DISPLAY`, still opens the browser, as `spiceanalyst ui` does). A run started this way never saves the config: it is refused while
the page has unsaved edits, and a sweep over the point limit needs `force`.

"Show me the Bode plot" becomes:

```text
ui_action {"action": "select_study", "study": "bode"}
-> {"summary": "opened a browser; shown in 1 page", "pages": [{"page_id": "...", "status": "applied"}]}
ui_action {"action": "add_tile", "study": "bode", "params": {"traces": [{"probe": "/out"}]}}
-> {"summary": "shown in 1 page", "pages": [{"status": "applied", "tile": "5b1c..."}]}
ui_action {"action": "set_ac_units", "tile": "5b1c...", "params": {"magnitude": "db"}}
ui_action {"action": "fit", "tile": "5b1c..."}
```

`ui_state` lists what is there, so the agent can address tiles by id:
`{"pages": [{"page_id", "project", "connected", "view": {"selected_study", "unsaved",
"studies", "panes", "tiles": [{"id", "kind", "study", "title", "traces", "ac"}]}}]}`.

Use `run_study` to run and read the results without a page; use `ui_action`
`run` when you want to watch the run in the page.
