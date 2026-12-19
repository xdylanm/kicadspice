## 1. Resolving the project

- [x] 1.1 Rewrite `cli.resolve_schematic` per design decision 1:
  - a value ending in `.kicad_sch` is used as it is, with no new check;
  - a value ending in `.kicad_pro` resolves to the sibling `.kicad_sch`;
  - any other value has `.kicad_sch` appended to the whole value;
  - for the last two forms, a missing schematic raises `ConfigError` naming the expected schematic and the `project` value.

  Update the docstrings of `resolve_schematic` and `resolve_netlist`. Verify with new unit tests in `tests/test_cli.py` covering:
  - the bare name, `.kicad_pro` and `.kicad_sch` forms;
  - `amp.v2` → `amp.v2.kicad_sch`;
  - `amp.KICAD_PRO` → `amp.KICAD_PRO.kicad_sch`;
  - a relative path such as `../board/board`, and an absolute path;
  - the missing-schematic error for a bare name and for `.kicad_pro`;
  - no error for a missing legacy `.kicad_sch`.
- [x] 1.2 Add `kicadspice run` tests in `tests/test_cli.py`, using copies of `basic_R_divider` and `hier`:
  - `"project": "basic_R_divider"` and `"project": "basic_R_divider.kicad_pro"` run and write to `_spice/data/`;
  - with `--export-netlist` (fake kicad-cli, as the existing export tests do), the schematic handed to the exporter is the `.kicad_sch`;
  - a `sheet` study with `"project": "hier.kicad_pro"` resolves `_spice/hier.<sheet>.cir`;
  - a bare name whose schematic is missing fails with status 1 before running any study and before the exporter is called, and the message names the schematic.

- [x] 1.3 Make `validate_config` reject a `project` that is not a string or is empty or whitespace only, naming the field. The message is the same in the CLI and in a web UI save. Verify with tests in `tests/test_cli.py` for `""`, `"  "` and `5`, and a `tests/test_web.py` save test.

## 2. Web UI

- [x] 2.1 In `web/projects.py`, make `_export_paths` turn a `ConfigError` from `resolve_schematic` into `InvalidConfig`. Verify with a `tests/test_web.py` test: a config naming a project whose schematic is missing makes `GET /api/projects/netlist/status` and `POST /api/projects/netlist/export` return 422 with the message, not 500.
- [x] 2.2 Make `create_config` write `schematic.stem` as `project`. Update the assertions at `tests/test_web.py:91` and `tests/test_web.py:1850` to the bare name. Verify that `test_create_config_is_valid_and_runnable_by_cli` still runs the created config with `kicadspice run`.
- [x] 2.3 Add a `tests/test_web.py` test for a config with `"project": "<name>.kicad_pro"`. Netlist status, the netlist the parameters panel reads, and Export netlist (fake kicad-cli) all use `<name>.kicad_sch`. Also check that loading and saving a config with a legacy `.kicad_sch` value keeps the value unchanged.

## 3. Documentation

- [x] 3.1 Update `docs/usage.md`:
  - describe `project` as the project name in the config reference (currently "a `.kicad_sch` path");
  - change the config examples to bare names (`basic_R_divider`, `slew`, `binaryclockdiv`, `bjt_inverter`, and the others the file has);
  - add a short note on the accepted `.kicad_pro` and legacy `.kicad_sch` forms and the append rule (`amp.v2` → `amp.v2.kicad_sch`).

  Verify with `grep -n '"project"' docs/usage.md`: no example uses an extension, apart from the note.

## 4. Check

- [x] 4.1 Run the full suite with ngspice 47. Expected: all tests pass and none are skipped.
- [x] 4.2 Run `openspec validate project-name --strict`. Expected: the change is reported valid.
- [x] 4.3 Manual check in the web UI:
  - create a config for a project and confirm the file says `"project": "<name>"`;
  - edit a config to `"<name>.kicad_pro"`, then run Export netlist and confirm it succeeds.
