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

`tstep` and `tstop` are required; `tstart` and `uic` are optional. Each time
value is a number or a single SPICE value string (e.g. `"1u"`, `"20m"`), and
`uic` is `true` or `false`. A `"tran"` study missing `analysis`, missing
`tstep`/`tstop` within it, or with a value that is not a single SPICE value
(e.g. `"1 u"`) is a config-level failure reported before any study runs.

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

An entry may instead (or also) carry `params`, an object of parameter names to
settings, for elements defined by parameters rather than a single value — e.g.
the potentiometer `XRV1` in `clk_pulse.cir`:

```json
"parameters": [{"ref": "XRV1", "params": {"POS": "0.3"}}]
```

`value` is applied first, then each `params` item in the order listed. Which
elements accept a value, params, or both is up to netlistmod; kicadspice does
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
that study with netlistmod's message). `ac` only affects the netlist; `op`
studies report the DC solution.

`parameters` is optional; a study without it runs unmodified. Each entry
must be an object with a non-empty `ref` and at least one of `value`, `params`,
`dc`, `ac` (`value`, `dc`, `ac` non-empty strings; `params` a non-empty object of non-empty strings).
A structurally malformed entry is a config-level failure reported before any
study runs.




## Test Harness Sources

Stimulus that is not part of the schematic (e.g. a signal generator on an
input) is declared per study as `sources`. The circuit netlist is never
changed; kicadspice generates a harness netlist next to its private copy of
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
Stimulus types and parameters (in SPICE order; `*` = required):

* `SIN`: `vo*`, `va*`, `f*`, `td`, `theta`, `phase`
* `PULSE`: `v1*`, `v2*`, `td`, `tr`, `tf`, `pw`, `per`

A malformed source is a config-level failure; an unknown net fails that study
only. `parameters` overrides apply to the circuit inside the harness.

Model libraries the circuit includes are read from the path written in its
netlist; kicadspice does not copy them or expand environment variables in
include paths.

## Web UI

`kicadspice serve` starts a browser UI for creating a project config, editing
`op` and `tran` studies, running them and plotting `tran` waveforms:

```bash
kicadspice serve --root ~/projects          # http://127.0.0.1:8000/
kicadspice serve --root ~/projects --port 9000
```

* `--root` is required: the UI lists every `.kicad_sch` under it and can read
  or write only files inside it. Simulation working files go in a private
  temporary directory outside the root, deleted when the server stops.
* The server listens on `127.0.0.1` only and has no authentication; there is
  no option to bind another interface.

In the UI:

1. Pick a project. If its schematic has no `<name>.json`, **Create config**
   writes one beside it, with a `project` entry and one empty `op` study.
2. The window has three panels, left to right: **Studies**, **Config** and
   **Workspace**. The studies panel lists the studies: **+ Add study…** creates
   an `op` or a `tran` study (a new `tran` study starts with `tstep` `1u` and
   `tstop` `1m`); tick checkboxes and use **Run selected**, use **Run all**, or
   the &#9654; button on a row. Status shows
   per study as each run finishes. The config panel edits the selected study.
   Drag a panel's right edge to resize it, or use &#171; to collapse it to a
   rail (click the rail to expand it). Widths and collapsed states are
   remembered by the browser.
3. Probes are chosen from the netlist's nets (type to autocomplete, or enter
   any text). Parameter rows take a `ref` (autocompleted from the netlist's
   components), an optional `value` and optional named `params`. For `V`/`I` refs the `value` field is replaced by DC and
   AC fields; if they are left on another kind of ref they are
   highlighted as a warning so you can clear them. If the
   `<name>.cir` netlist has not been exported yet, these are free text.
   For a `tran` study, **Analysis** edits `tstep`, `tstop` and `tstart` (any
   SPICE value, e.g. `10u`; clear `tstart` to remove it) and the **UIC**
   checkbox. Values you don't touch are saved exactly as loaded.
4. **Test harness sources** (op and tran studies): add rows with a name, a positive and
   a negative net (default `GND`) and a DC value (any SPICE value, e.g. `12` or
   `450m`). **Copy sources from…** merges another study's sources into this
   one; when names clash, choose Skip, Overwrite or Keep both (the copy gets
   `_copy1`, `_copy2`, ...). An unknown net, or a name whose `V<name>` clashes
   with a netlist element, is highlighted as a warning (not blocking). A source
   with a `SIN`/`PULSE` stimulus shows a badge; the stimulus is kept but cannot
   be edited here.
5. **Save** validates the config as `kicadspice run` does. If the file changed
   on disk since it was loaded, the save is refused and you can **Reload** or
   **Overwrite**. Running saves unsaved edits first, so a run always uses the
   file on disk.
6. Results appear in the **workspace** as tiles. Running an `op` study that
   has no tile adds a values tile at the bottom: a table of each probed net and
   its voltage. Running a `tran` study that has no tiles adds one **waveform
   tile** per probe, stacked. A failed study shows its error instead.
   Re-running updates the tiles in place. Tiles stay put while you select other studies, so results from
   several studies can be compared. Use &#9650;/&#9660; to reorder, &times; to
   close, drag the gap between tiles to resize, and **+ Add tile…** to bring a
   closed tile back (for a `tran` study, one probe at a time). Renaming a study
   keeps its tile; deleting it leaves the tile marked as removed until you
   close it.
7. Waveform tiles plot one probe against time. Tiles in the same **x-group**
   (`X1`, `X2`, ... in the tile header) share the time axis: zooming or panning
   one moves them all. The tiles a run adds share one group; use the header's
   group menu to move a tile into another group or a **New group**. Each tile's
   voltage axis is its own.

   | Gesture | Effect |
   |---|---|
   | wheel | zoom time around the pointer |
   | Shift+wheel | zoom voltage around the pointer |
   | drag | pan time (and voltage, once you have zoomed it) |
   | drag a cursor's handle | move that cursor |
   | Ctrl/Cmd+drag | zoom to the box |
   | double-click, or **Fit** | whole run; voltage fitted to the data |

   Re-running keeps the group's zoom. Long runs stay fast: the server sends at
   most about two samples per pixel column (the minimum and maximum of each),
   and full resolution once you zoom in far enough. Plots follow the system's
   light or dark theme.

   **Cursors and measurements.** Hovering over a plot shows a dashed line at
   that time in every tile of its group, with each tile's value. **X1|2** in a
   tile header shows the group's time cursors X1 and X2 (in every tile of the
   group, starting at a third and two thirds of the visible range); drag the
   labelled tabs at the top of the plot to move them. **Y1|2** shows that
   tile's own voltage cursors, moved by the tabs on the right edge. A readout
   strip under the plot shows X1 and X2 with the probe's value at each, ΔX,
   1/ΔX, Y1, Y2 and ΔY. X1–X2 is the measurement gate: the strip also shows
   the probe's min, max, peak-to-peak, mean and RMS over it, computed by the
   server from every sample (mean and RMS weighted by time). While you drag,
   values come from the plotted data and are marked `≈`; they become exact
   when you let go.

   **Export** in a tile header saves a **PNG** of the plot as shown (always in
   light colours, with its cursors and a title) or a **CSV** of every sample of
   the probe over the visible range, the whole run, or X1–X2 (offered while
   the X cursors are shown). Files are named like `kicadspice run`'s, e.g.
   `tran._Vout.csv`, and are downloaded by the browser; nothing is written on
   the server.
8. The workspace layout (tiles, probes, x-groups, order, heights) is kept by
   the browser for each project (never in the config file) and restored when
   you reopen the project. Results and zoom are not kept across reloads or
   server restarts: restored tiles say "Not run yet" until you run again, with
   their cursors off.

Runs from the UI write no CSV files; `kicadspice run` still does. Studies of
other types are shown read-only
(with their sources) and, like fields the UI does not know about
(`description`, extra `analysis` keys, ...), are kept unchanged when the config
is saved. Saving rewrites
the file with 4-space indentation.
