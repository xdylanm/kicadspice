## Why

The web UI's project picker lists every `.kicad_sch` under the root. In a hierarchical design that means every sub-sheet file (`dut.kicad_sch`) shows up beside the root, even though the intended pattern after `sheet-netlists` is to pick the root schematic and choose a sheet per study. KiCad's autosave copies (`_autosave-<name>.kicad_sch`) are listed too while they exist. KiCad itself defines a project by its `.kicad_pro`, so the picker should follow it.

## What Changes

- The project listing shows a `.kicad_sch` only when a `<name>.kicad_pro` sits beside it (a KiCad project's root schematic), or when a `<name>.json` config sits beside it (a schematic already set up for kicadspice).
- Sub-sheet files, autosave copies and other stray schematics without a `.kicad_pro` or config are no longer listed.
- A schematic that already has a config stays listed whether or not it has a `.kicad_pro`, so existing configs (including ones whose `project` is a sub-sheet file) keep working in the UI.
- A `.kicad_pro` without a matching `.kicad_sch` is not listed: there is nothing to export.
- Projects are still identified by the `.kicad_sch` path; the `GET /api/projects` response shape is unchanged. Opening a config directly by path still works for any `.kicad_sch` under the root.
- Not changed: the CLI, which takes whatever `project` a config names.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: the "Project listing" requirement changes which `.kicad_sch` files are listed.

## Impact

- `src/kicadspice/web/projects.py` (`list_projects`).
- `tests/test_web.py` listing tests.
- `docs/usage.md` (Web UI `--root` note and step 1) and `docs/api.md` (`GET /api/projects` note).
