## Context

Probes are node names today. `simulate_transient` and `run_operating_point` in `cli.py` read `V(<net>)` from the raw file. The run store (`web/runs.py`), the waveform, measure and CSV routes, and the workspace tiles key on that one string.

A batch ngspice run with no `.save` line already writes every node voltage, plus the branch current of every voltage source, inductor and E/H source. Checked on ngspice 47, these come out as `i(v1)`, `i(l1)`, `i(e1)` and `i(h1)`.

Other device currents come out only if they are named in a `.save` line. A `.save` line switches off the default set unless it includes `all`. A requested vector comes out as `i(@r1[i])`, `i(@q1[ic])` and so on. A name ngspice does not recognise gets a warning and no vector, and the run carries on.

netlistmod 0.9 parses `.save` as a `SaveDirective`. `directives.add(".save all @r1[i]")` leaves `Netlist.signature()` unchanged, so the copy keeps the topology rule.

## Goals / Non-Goals

**Goals:**
- One table that maps an element type and terminal to its ngspice vector, used by the CLI and the server alike.
- No new parsing. Element types come from netlistmod, and kicadspice writes only the `.save` text.
- Keep one probe string per tile and per API call, plus a `kind`, so the run-data code changes very little.

**Non-Goals:**
- Subcircuit pin currents, and elements inside a subcircuit. These would need ngspice's `.probe`, or `@x.x1.r1[i]` vectors that netlistmod's element list can't name.
- Choosing per-model vector names. For example, BSIM level-specific parameters are left alone. A vector the model doesn't provide surfaces as the "absent from the results" error.

## Decisions

### 1. Config shape and migration
`probes` becomes `{"voltage": [...], "current": [...]}`, as the user asked. A list is still accepted and normalised to `{"voltage": list, "current": []}`.

- **The CLI** normalises in memory and never writes the config.
- **The server** normalises in `load_project_config` before returning it. The UI therefore only ever sees the object form, and its next save writes the object form. Loading never writes, which keeps the "config changed on disk" check (the version stamp) meaningful.
- **One helper**, `probe_lists(study) -> (voltages, currents)`, is the only reader of `probes`. Every other module calls it.

*Alternative:* rewrite the file on load. Rejected, because a read would then cause a write that the user never asked for.

### 2. Current entry grammar and labels
An entry is `<designator>` or `<designator>:<terminal>`. `:` is used because `.` already means hierarchy in ngspice vector names. The display label is `I(<entry>)`. It is used in text output, tile headers, the CSV header and the CSV/PNG file name (through the existing `sanitize_probe_name`).

APIs and the run store identify a probe by `(kind, entry)`, so a net literally named `R1` and a current probe `R1` can't collide.

### 3. Vector table (new module `kicadspice/currents.py`)
The module is keyed by netlistmod element class:

| netlistmod type | entry | ngspice vector | needs `.save` |
|---|---|---|---|
| VoltageSource, Inductor, Vcvs (E), Ccvs (H) | `X1` | `i(x1)` | no |
| Resistor, Capacitor, BehavioralSource, Cccs (F), Vccs (G) | `X1` | `@x1[i]` | yes |
| CurrentSource | `I1` | `@i1[current]` | yes |
| Diode | `D1` | `@d1[id]` | yes |
| BipolarTransistor | `Q1:c/b/e` | `@q1[ic/ib/ie]` | yes |
| Mosfet | `M1:d/g/s/b` | `@m1[id/ig/is/ib]` | yes |
| Jfet | `J1:d/g/s` | `@j1[id/ig/is]` | yes |

The raw-file name to read is `i(<vector>)`. `RawData.get_wave` is already case-insensitive. Harness sources are not in the netlistmod netlist. A current entry matching `V<name>` of a study source therefore resolves to the voltage-source row, without a lookup.

Resolution happens in `_prepare_netlist`, after the parameter edits. It returns the raw names to read and adds `.save all <vectors…>` only when some vector needs it.

Each class in the table is checked against the installed netlistmod, and ngspice 47 has produced each vector. Task 2.4 pins this with tests.

*Alternative:* `.options savecurrents`. It saves every device current, at a cost in file size and memory on large circuits. It doesn't cover E/H/V branch naming either, and it changes behaviour for netlists that have their own `.save`.

### 4. Results shape
`run_operating_point` and `simulate_transient` return `{"voltage": {net: …}, "current": {entry: …}}`.

- **CLI JSON** uses this as it is.
- **Text output** prints voltages, then currents with `I(...)` labels, `V`/`A` units and SI prefixes.
- **The run store** keeps one dict per kind.
- **The run summary** nests `probes` by kind.
- **`waveform`, `measure` and `csv`** take `kind`, defaulting to `voltage`. An existing UI build or script that sends no `kind` keeps working for voltages.

### 5. UI
- **`netlist_info`** adds `currents`: the probe entries computed from the table. Transistors expand to one entry per terminal.
- **The probes editor** (`editors.js`) has two chip lists under the **Voltage** and **Current** sub-headings. Each list has its own combo box. The Current list's suggestions are `currents` plus `V<name>` for each source of the study.
- **Values tiles** render two sub-tables.
- **Waveform tiles** store `{probe, kind}`. A missing `kind` in stored layouts means `voltage`. `plot.js` picks the unit from `kind`, and the SI formatter takes a unit argument in place of the hard-coded `V`.

## Risks / Trade-offs

- **[`.save all` with a netlist's own `.save`]** If the KiCad netlist already has a `.save` line without `all`, adding `all` widens what is saved. That costs a bigger raw file and changes no results. → This is accepted and noted in usage.md.
- **[Model-dependent MOSFET vectors]** Some models lack `ig`/`ib`. → ngspice warns and leaves the vector out, and the study fails naming `I(M1:g)`. The message says the device model does not provide that current.
- **[BREAKING JSON output]** Scripts reading `probes.<net>` break. → This is called out in the proposal and in docs/usage.md. The project is pre-1.0.
- **[Harness source naming]** `Vp12` relies on the harness rendering `V<name>`. → One helper produces both the rendered name and the probe entry.

## Migration Plan

Configs need no action. A list-form `probes` keeps working in the CLI. The UI writes the object form on the next save. Rollback is safe in one direction only: an older kicadspice rejects object-form `probes`.
