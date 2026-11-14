## Why

Studies can only probe node voltages, so supply current, a transistor's collector current or the ripple current in an inductor can't be seen without editing the schematic (GitHub issue #20). ngspice can report these currents without changing the circuit, so we can add current probing while keeping the rule that a simulated copy never changes topology. We won't insert 0 V sense sources, because netlistmod forbids that topology change.

## What Changes

- **BREAKING (config shape, migrated automatically):** a study's `probes` becomes an object with two lists: `{"voltage": ["/V_IN", "netb"], "current": ["R1", "V1"]}`. Either list may be omitted.
  - The old form, a plain list of nets, is still accepted everywhere and read as voltage probes.
  - The web UI shows a loaded config in the new form and writes the new form on the next save. The CLI never rewrites a config.
- Current probe entries name an element of the simulated circuit: a component in the netlist, or a harness source (`V<name>`).
  - A two-terminal element is written as its designator (`R1`, `C3`, `L1`, `V1`, `D2`).
  - A transistor needs a terminal: `Q1:c`, `Q1:b`, `Q1:e`, `M1:d`, `M1:g`, `M1:s`, `M1:b`, `J1:d`, `J1:g`, `J1:s`.
  - Which elements are supported is decided from netlistmod's element types.
  - An unsupported or unknown element, such as a subcircuit instance `X…`, fails that study with an explanation.
- Currents are read from ngspice's own vectors. Branch currents of voltage sources, inductors and E/H sources are already saved. Other device currents (`@r1[i]`, `@q1[ic]`, …) are requested with one `.save all …` line, added to the simulated copy through netlistmod. The topology stays unchanged and nothing is inserted into the circuit.
- Current results are in amperes, with ngspice's sign convention: positive into the element's first terminal, or into the named transistor terminal.
- CLI output:
  - `--json` results nest like the config: `"probes": {"voltage": {...}, "current": {...}}`.
  - Text output labels currents `I(<entry>)` and gives them in A.
  - Transient CSVs for currents are named after `I(<entry>)`, for example `tran.I_R1_.csv` with header `time,I(R1)`.
- Web UI:
  - The probes editor has **Voltage** and **Current** sub-headings. The current picker offers the netlist's current-probe entries and the study's harness sources, and any text is accepted.
  - Values tiles show voltages and currents under matching sub-headings, with units.
  - Waveform tiles plot currents with an ampere axis.
- Run-data APIs (waveform, measure, CSV) take a `kind` (`voltage` by default, or `current`) next to `probe`. A tran run summary's `probes` nests by kind. Saved workspace layouts record each waveform tile's kind, and older layouts load as voltage tiles.

## Capabilities

### New Capabilities
- `current-probing`: covers four things:
  - the `probes` object and how the old list is read
  - which elements can be probed for current and how terminals are named
  - how currents are obtained without changing the circuit
  - units and sign convention

### Modified Capabilities
- `cli-node-voltage`:
  - The `probes` shape in the study config and its validation.
  - The per-study failure for a current probe that can't be resolved.
  - The text and JSON output layout.
  - CSV naming for current probes.
- `web-ui`:
  - A new config's empty `probes`.
  - Migration on load.
  - Current-probe entries in netlist introspection.
  - The probes editor sub-headings.
  - Values and waveform tiles showing currents.
  - Run summary nesting.
  - `kind` on the waveform, measure and CSV APIs.
  - Layout persistence of the tile kind.

## Impact

- **Code:**
  - `cli.py`: config validation, probe resolution and `.save` injection, output rendering.
  - `web/projects.py`: create, load-migration and netlist info.
  - `web/runs.py` and `web/server.py`: the run store keyed by kind, and the `kind` query/body parameters.
  - `web/static/` (`app.js`, `editors.js`, `workspace.js`, `plot.js`): probe editor, tiles, units.
- **Tests:** new ngspice-backed tests for each supported element type, plus migration and validation tests. An existing test asset may get a transistor circuit.
- **Docs:** `docs/usage.md` (probe syntax, supported elements, sign convention) and `docs/api.md` (`kind`, nested results).
- **Compatibility:**
  - Configs with list-form `probes` keep working.
  - Scripts reading `kicadspice run --json` must read `probes.voltage` instead of `probes`.
- **Non-goals:**
  - Currents into subcircuit pins (`X…`), or into elements inside a subcircuit.
  - ngspice's `.probe`, which inserts sense sources internally.
  - Power or other derived quantities.
