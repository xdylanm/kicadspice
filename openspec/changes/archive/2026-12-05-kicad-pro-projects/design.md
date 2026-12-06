## Context

`list_projects` globs `*.kicad_sch` under the root and drops kicadspice's temporary copies and anything that resolves outside the root (symlinks). A project's identity everywhere else (config, netlist, status, export, run endpoints, browser-stored layout) is the root-relative `.kicad_sch` path. See proposal.md for why the listing changes.

## Goals / Non-Goals

**Goals:**
- Filter the listing with a cheap, file-name-only rule that matches how KiCad defines a project.
- Keep every existing config reachable from the picker.

**Non-Goals:**
- Changing project identity from `.kicad_sch` to `.kicad_pro`, or the API shape.
- Reading `.kicad_pro` contents or parsing schematics to tell roots from sub-sheets.
- Restricting the other endpoints to listed schematics.

## Decisions

- **Rule: sibling `.kicad_pro` or sibling `.json`.** KiCad names the root schematic after its `.kicad_pro`, so a stem match identifies the root without opening any file. Autosaves (`_autosave-x.kicad_sch`) and sub-sheets have no matching `.kicad_pro`, so they fall out with no special-casing. The `.json` clause keeps configs that predate a `.kicad_pro` (such as the `rc_lowpass` asset) or that name a sub-sheet file as `project`.
  - *Alternative: glob `*.kicad_pro` and map to `.kicad_sch`.* Equivalent for KiCad projects but needs a second pass to pick up config-only schematics; the single `.kicad_sch` glob with a filter is simpler.
  - *Alternative: parse each schematic and drop files that another schematic references as a sheet.* Correct without `.kicad_pro`, but reads every file on each listing and still lists autosaves.
  - *Alternative: drop names starting with `_autosave-`.* Fixes only half the problem.
- **Keep the temporary-copy and symlink checks.** A temporary copy has a `.kicad_pro` copied beside it during an export, so the temporary-copy check is still needed; the symlink check is unchanged.
- **The `.kicad_pro` must be a regular file inside the root**, checked the same way as the schematic, so a symlinked `.kicad_pro` pointing outside the root doesn't qualify a schematic.
- **No API change.** The listing entries stay `{"path", "has_config", "has_netlist"}`; the UI needs no change.

## Risks / Trade-offs

- [A project whose root schematic name differs from its `.kicad_pro` stem isn't listed] → KiCad always names them alike; creating a config by hand (or through the CLI) makes it listed.
- [A user who opened a sub-sheet in the picker before and never created a config loses it from the list] → intended; they pick the root and set the study's sheet.
