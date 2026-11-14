## 1. Config shape

- [ ] 1.1 Add `probe_lists(study)` to normalise `probes` (list or `{voltage, current}` object) and use it wherever `probes` is read. Verify with unit tests for both forms and a missing key.
- [ ] 1.2 Validate `probes` in `validate_config`: list of non-empty strings, or an object with only `voltage`/`current` lists of non-empty strings. The diagnostic names the study and key. Verify with tests for `{"current": "R1"}`, `{"power": [...]}` and `["/Vout"]`.

## 2. Current resolution (CLI core)

- [ ] 2.1 Create `kicadspice/currents.py` with the element-type table from design.md. It provides:
  - entry parsing (`ref[:terminal]`)
  - resolution against a netlistmod `Netlist` plus the harness source names
  - the `I(<entry>)` label
  - the netlist's probe-entry list

  Verify with unit tests for each error: unknown ref, unsupported type (`XU1`), missing terminal (lists `Q1:c/b/e`), bad terminal, terminal on a two-terminal element.
- [ ] 2.2 Resolve current probes in `_prepare_netlist`. Add `.save all …` through `netlist.directives.add` only when a vector needs it, then read `i(<vector>)` from the raw file in `run_operating_point` and `simulate_transient`. Both return `{"voltage": …, "current": …}`. Verify with a test that the saved copy's `signature()` equals the source netlist's.
- [ ] 2.3 Make an absent current vector fail the study with an error naming `I(<entry>)`. Verify with a test using a MOSFET model or a vector ngspice leaves out.
- [ ] 2.4 Add ngspice-backed tests:
  - `basic_R_divider`: `I(R1)` = 250 µA and `I(V1)` = −250 µA in op.
  - `bjt_inverter`: tran `Q1:c`/`Q1:b`.
  - A tmp_path netlist with C, L, I, D, M, J, B, E, F, G, H: every entry in the table produces a value.
  - A harness source current (`V<name>`).

  Verify that the tests run (not skipped) with ngspice 47.

## 3. CLI output

- [ ] 3.1 Nest `--json` `probes` as `{voltage, current}` for op values and tran CSV paths, and update text output to print voltages then `I(<entry>)` currents in A. Verify by updating the existing output tests and adding a current case.
- [ ] 3.2 Write tran CSVs for currents as `<study>.I_<entry>_.csv` with header `time,I(<entry>)`. Verify with a test that checks `tran.I_Q1_c_.csv`.

## 4. Server

- [ ] 4.1 `load_project_config`: return list-form `probes` as `{"voltage": list, "current": []}` without writing the file. `create_config`: write `{"voltage": [], "current": []}`. Verify with tests that load leaves the file's bytes and version unchanged, and that a save after load writes the object form.
- [ ] 4.2 `netlist_info`: add `currents` (probe entries, transistors expanded per terminal, no `X…`). Verify with tests on `basic_R_divider` and `bjt_inverter`.
- [ ] 4.3 Run store and routes:
  - Keep runs per kind.
  - Nest the tran summary `probes` by kind.
  - Add `kind` (default `voltage`, invalid → 400) to the waveform, measure and CSV routes.
  - Return `kind` in their responses.
  - Use the `I(<entry>)` label for the CSV header and file name.

  Verify with route tests for a current probe, a wrong-kind "not found", and an invalid kind.

## 5. Web UI

- [ ] 5.1 Probes editor: **Voltage** and **Current** sub-headings with separate chip lists and pickers. The current picker suggests `currents` plus `V<name>` harness sources, and accepts free text. Verify in the browser that adding `R1` under Current saves `"current": ["R1"]`.
- [ ] 5.2 Values tile: Voltage and Current sub-tables with V/A units and SI prefixes, omitting an empty kind. Verify in the browser with an op study probing `/Vout` and `R1`.
- [ ] 5.3 Waveform tiles:
  - Store `{probe, kind}`, with a missing `kind` loaded as voltage.
  - Add tiles voltages first, then currents.
  - Head current tiles `I(<entry>)`.
  - Pass `kind` to the waveform, measure and CSV requests.
  - Use an ampere axis, readouts and measurements.
  - Name PNG/CSV exports after the label.

  Verify in the browser with a tran study probing `/out` and `L1` (or `Q1:c`), including the CSV export name and a reload restoring both tiles.

## 6. Docs and wrap-up

- [ ] 6.1 Document in `docs/usage.md`:
  - the probes object and list migration
  - current entry syntax and the supported-element table
  - the sign convention with the `I(V1)` = −250 µA example
  - the JSON output change

  Document `kind` and the nested results in `docs/api.md`. Verify by reading both docs against the specs.
- [ ] 6.2 Run the full test suite with ngspice 47 on PATH and `openspec validate add-current-probing --strict`. Verify that both pass.
