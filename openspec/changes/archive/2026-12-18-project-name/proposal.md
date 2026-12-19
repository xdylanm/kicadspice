## Why

A config whose `project` names the `.kicad_pro` (`"project": "amp.kicad_pro"`) passes validation and runs studies, but exporting its netlist fails with kicad-cli's "Failed to load schematic", which hides the cause (issue #97). `project` is treated as a schematic path and handed to kicad-cli as it is. Yet the `.kicad_pro` is the file people think of as "the project": the PCB editor plugin and `kicadspice ui` pass it around. kicadspice's own files are already named after the project: `<name>.json`, `_spice/<name>.cir`.

## What Changes

- A config's `project` is the **project name**, written without an extension: `"project": "clk_pulse"`, optionally with a relative or absolute path (`"../board/board"`). It resolves to the root schematic `<name>.kicad_sch`. This is the form that docs and new configs use.
- Two other forms are accepted:
  - `clk_pulse.kicad_sch`: legacy, used as it is, unchanged in behavior;
  - `clk_pulse.kicad_pro`: resolves to the sibling `clk_pulse.kicad_sch`.
- Any other value has `.kicad_sch` appended to the whole value: `"amp.v2"` resolves to `amp.v2.kicad_sch`. No value is rejected for its extension.
- When a bare name or a `.kicad_pro` resolves to a schematic that does not exist, kicadspice reports a clear error naming the expected `<name>.kicad_sch`, before kicad-cli runs. This applies to `run`, `run --export-netlist` and the web UI's netlist status and export. A legacy `.kicad_sch` value gets no new check.
- The web UI's "create config" writes the bare name (the schematic's stem) instead of the schematic's file name.
- Existing configs are not rewritten when loaded or saved.
- `docs/usage.md` describes `project` as the project name, noting that the `.kicad_sch` and `.kicad_pro` forms are also accepted.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `cli-node-voltage`:
  - "Structured study configuration command" changes how `project` is described: a project name, not a `.kicad_sch` path.
  - "Netlist resolution from project convention" resolves the netlist from the schematic that `project` names, and fails clearly when that schematic is missing.
  - A new requirement, "Project name in a configuration", defines the three forms and the append rule.
- `web-ui`: "Create a project config" writes the bare project name as `project`.

## Impact

- `src/kicadspice/cli.py`: `resolve_schematic` (the only place `project` is interpreted) and its callers in `run` (netlist planning, export, default output folder).
- `src/kicadspice/web/projects.py`: `create_config`, plus the netlist lookups that already go through `resolve_schematic` / `resolve_netlist`.
- Tests: a new resolver test module or additions to existing ones, and the web create-config test.
- `docs/usage.md`: the config reference and its examples.
- No new dependencies. Existing configs, the `export-netlist` command (which takes a schematic path) and the launcher are unaffected.
