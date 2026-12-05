## Why

A common way to simulate part of a design is to move that part into its own sheet of a hierarchical schematic and simulate only that sheet. KiCad cannot export a usable netlist for a nested sheet today (#67). Exporting with "current sheet as root" in eeschema leaves every pin unconnected. Running `kicad-cli` on the sheet's own `.kicad_sch` merges every unlabelled net into one node, `/_NO_NET_`. Both happen because each symbol stores its reference under its hierarchical path from the root schematic. Exported on its own, the sheet has a different root path, so KiCad finds no instance data for its symbols. kicadspice can fix this by giving KiCad a patched copy of the sheet that has instance data for itself as root. A study can then name the sheet it simulates.

## What Changes

- A study MAY name a sheet by its **hierarchical path**: the names of the sheets from the root down, e.g. `/dut/` or `/dut/bias/`. These are KiCad's sheet names, not file paths. With no hierarchical path, or `/`, the study simulates the whole design, as it does today.
- kicadspice exports a sheet's netlist by writing temporary copies of the sheet's file and every sheet file below it. In the copies, each instance entry under the sheet's path gets a second entry rewritten as if the sheet were the root. kicadspice then runs `kicad-cli` on the copies and deletes them. The user's schematic files are never modified, and the netlist is still KiCad's output, unedited.
- Sheets nested below the exported sheet are supported. When a sheet file is placed more than once, each placement has its own hierarchical path, references and netlist.
- A sheet's netlist sits beside the root schematic and is named after the hierarchical path: `/dut/` of `slew.kicad_sch` exports to `slew.dut.cir`. The whole design still exports to `slew.cir`.
- When a config's `project` is itself a sub-sheet file (e.g. `dut.kicad_sch`), its export is patched automatically if the file is placed exactly once. When it is placed more than once, the export fails and tells the user to open the root schematic and set the study's hierarchical path.
- `kicadspice run` resolves, checks for out-of-date status and (with `--export-netlist`) exports each study's own netlist. `kicadspice export-netlist` gains `--sheet <hierarchical path>`.
- In the web UI, each study gets a **Sheet** picker listing the design's hierarchical paths. The net and component pickers, the out-of-date banner and the Export netlist button follow the selected study's sheet.
- kicadspice reads `.kicad_sch` files with an s-expression reader instead of regexes. This covers following sheet file references, listing sheets and finding instance data.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `netlist-export`: export a sheet by hierarchical path, the naming rule for sheet netlists, automatic patching when the project is a sub-sheet file, out-of-date status per sheet netlist, and `export-netlist --sheet`.
- `cli-node-voltage`: a study's optional hierarchical path (`sheet`), and resolving the netlist per study instead of per config.
- `web-ui`: the per-study Sheet picker and the sheet listing, pickers and source warnings driven by the study's sheet netlist, netlist status and export per study, and leaving kicadspice's temporary schematic copies out of the project listing.

## Impact

- `src/kicadspice/kicad.py`: sheet export, patched copies, sub-sheet detection, out-of-date status per sheet.
- New `src/kicadspice/schematic.py`: s-expression reader for `.kicad_sch` (sheets, hierarchical paths, instance data, span-preserving insertion).
- `src/kicadspice/cli.py`: `sheet` validation, netlist resolution per study, `export-netlist --sheet`, `run --export-netlist` for each distinct sheet.
- `src/kicadspice/web/projects.py`, `server.py`, `static/app.js`, `editors.js`: `sheet` query parameters on the netlist, status and export endpoints, a new sheet-list endpoint, and the Sheet picker.
- Tests: a new hierarchical KiCad fixture in `tests/assets`, unit tests for patching that run without KiCad, and `needs_kicad` export tests.
- Docs: `docs/usage.md` (hierarchical paths, sheet netlists, which project settings a sheet export uses) and `docs/api.md` (endpoint parameters).
- Compatibility: configs without `sheet` behave exactly as before. No new runtime dependency.
