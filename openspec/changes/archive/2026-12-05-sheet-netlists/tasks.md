## 1. Fixture and rewrite-rule check

- [x] 1.1 Add `tests/assets/hier/`: root `hier.kicad_sch` (+ `hier.kicad_pro`) placing `amp` (`amp.kicad_sch`, which places `bias` from `bias.kicad_sch`) and `ch1`/`ch2`, both from `channel.kicad_sch`. `amp` has unlabelled nets, a local label `OUT` and a hierarchical label. The `channel` placements annotate its resistors `R11`/`R21` (`ch1`) and `R12`/`R22` (`ch2`). The user draws it in KiCad 9 from the fixture requirements in design.md. Verify that `kicad-cli sch export netlist --format spice hier.kicad_sch` connects everything, with no `_NO_NET_` and no `NC-` nets.
- [x] 1.2 Before writing library code, check the design's rewrite rule by hand (a throwaway script outside the repo) on `/amp/` and `/amp/bias/`. Verify that each sheet export's connectivity and references match the matching part of the full `hier` export. Record any extra KiCad requirement in design.md before continuing.

## 2. Schematic reader

- [x] 2.1 Add `src/kicadspice/schematic.py`: an s-expression tokenizer and parser for `.kicad_sch` whose nodes record their start and end offsets (quoted strings with escapes, bare atoms). Verify with unit tests covering escaped quotes, nested lists and exact offsets.
- [x] 2.2 Add helpers: the root uuid; sheet symbols as (name from `Sheetname` or `Sheet name`, uuid, `Sheetfile`); instance `path` nodes; detection of the KiCad 6 `symbol_instances` format. Verify with unit tests on `hier` and a minimal KiCad 6 text sample.
- [x] 2.3 Switch `kicad.schematic_files` to the reader, and skip `*.kicadspice-tmp.kicad_sch`. Verify that the existing out-of-date tests in `tests/test_kicad.py` still pass and that a new test ignores a temporary copy.

## 3. Hierarchical paths and naming

- [x] 3.1 Normalize and resolve hierarchical paths (short forms, root, exact case) to (instance path P, sheet file). Errors give the path, the missing name and the available sheet names, or say a name is not unique. Verify with unit tests on `hier` for every scenario in the netlist-export "Hierarchical paths" requirement.
- [x] 3.2 Add the sheet netlist naming function (root stem, `.`-joined sanitized sheet names, `.cir`). Verify with unit tests for `/dut/`, `/amp/bias/` and `/Input stage/`.
- [x] 3.3 Add the sheet listing (depth first, siblings by name, missing files marked and not descended into). Verify with unit tests on `hier` and `basic_R_divider`.

## 4. Patched export

- [x] 4.1 Build the patched subtree copies in the root's directory, following design decisions 2 and 3: added `path` entries, rewritten `Sheetfile` values, a random token, and a copied `.kicad_pro`. Insert at offsets only. Verify with text-level unit tests (these run in CI without KiCad): every original byte is kept, the expected `/U…` paths are added for `/amp/` and `/amp/bias/`, and `Sheetfile` values point at the copies.
- [x] 4.2 Extend `export_netlist` with an optional hierarchical path. It runs kicad-cli on the patched top copy, writes through the existing temp-and-rename path, and removes all copies in `finally`. Resolution or format errors fail before kicad-cli runs. Verify with `needs_kicad` tests for the scenarios in "Export a sheet's netlist": unlabelled nets, the renamed label, nested and deeper sheets, per-placement references (`R11`/`R21` vs `R12`/`R22`). Also verify with tests that use the fake kicad-cli that schematic files are unchanged and no temporary file remains on success or failure.
- [x] 4.3 Add automatic sub-sheet detection to whole-design exports, following design decision 4. Verify with tests: `amp.kicad_sch` exported on its own matches the `/amp/` export (`needs_kicad`); `channel.kicad_sch` fails with the "placed more than once" message and kicad-cli is not run; `basic_R_divider` is unchanged.
- [x] 4.4 Make `netlist_status` take a hierarchical path, so the files are the sheet's subtree. Verify with the two new out-of-date scenarios in the spec delta.

## 5. CLI

- [x] 5.1 Validate `sheet` (a string when present). Make `resolve_netlist` take the study's hierarchical path. In `run`, group the selected studies by canonical path, check every needed netlist exists (naming each missing one), and reject two paths with the same netlist name. Verify with `tests/test_cli.py` cases for each scenario in the cli-node-voltage delta.
- [x] 5.2 Make `run --export-netlist` export each distinct netlist once before any study runs, and add `export-netlist --sheet`. Verify with fake-kicad-cli tests that count the exports, and with a `needs_kicad` test that writes `hier.amp.bias.cir`.

## 6. Web server

- [x] 6.1 Add the optional `sheet` to the netlist information, status and export endpoints. Add `GET /api/projects/sheets`. Add the `problem` message for paths that don't resolve. Make `run_project_study` use the study's sheet netlist. Leave temporary copies out of the project listing. Verify with `tests/test_web.py` cases for the "Sheet listing", "Pickers follow the study's sheet", "Netlist export and out-of-date flag" and "Project listing" scenarios.

## 7. Web UI

- [x] 7.1 Add the Sheet field below the Description, following "Study sheet picker": "Whole design" plus the listed paths, hidden for flat projects, "(not found)" with a tooltip, and the missing-net notice. Verify in the browser preview on `hier`: picking `/amp/` sets `sheet` as an unsaved edit, and the panel order matches "Config panel sections".
- [x] 7.2 Pass the selected study's (unsaved) `sheet` to the netlist information, status and export calls. Reload the pickers and re-check the status when the study or its sheet changes, and show the target file in the Export button's tooltip. Verify in the browser preview: a study on `/amp/` offers `/OUT`, Export writes `hier.amp.cir` only, and switching to a whole-design study shows `hier.cir`'s nets and status.

## 8. Docs and final check

- [x] 8.1 Update `docs/usage.md`: hierarchical paths vs file paths, the `sheet` study field with an example, sheet netlist names, `export-netlist --sheet`, automatic handling of sub-sheet files and the "placed more than once" remedy, and the use of the root's `.kicad_pro`. Update `docs/api.md` with the new parameters and endpoint. Verify that the examples match the implemented behaviour.
- [x] 8.2 Run the full test suite with kicad-cli and ngspice 47 available, so the `needs_kicad` tests run. Then export and run a study on `/dut/` of `slopes-module/hardware/slew` (without modifying that project's files), and check that `slew.dut.cir` matches the `/dut/` part of `slew.cir`.
