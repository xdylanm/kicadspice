## Context

The plugin (`kicad_plugin/plugin.py`) runs in KiCad's plugin environment with kicad-python (kipy) 0.9.3. It calls `KiCad().get_board().get_project()` and builds `<path>/<name>.kicad_pro` from the project specifier. kipy's `KiCad.get_open_documents(DocumentType)` lists open documents of a type, and `KiCad.get_project(document)` gives a `Project` with the same `name` and `path` for any document, a schematic included. KiCad 9's plugin schema (`api.v1.schema.json`) already allows `schematic` in `scopes`; KiCad 9 and 10 have no schematic API, so a request for open schematics fails there.

## Goals / Non-Goals

**Goals:** the button in KiCad 11's schematic editor; the project found from whichever editor is open; clear per-version setup docs.

**Non-Goals:** checking whether the API is enabled from kicadspice itself; a separate schematic-only action; symbol or footprint editor scopes.

## Decisions

- **One action with two scopes** rather than a second action: one button identity and one set of icons, and the spec already expected adding the scope to be the only manifest change.
- **Board first, then schematic.** KiCad doesn't tell the plugin which editor ran it. In one KiCad instance the board and the schematic belong to the same project, so the order only matters when one of them is missing. Board first keeps KiCad 9 and 10 exactly as today.
- **A failed schematic query is "none open".** Any exception from listing schematics (KiCad 9 and 10 answer with an API error) is treated as no schematic, so the user sees the same "nothing open" message on every version.
- **Testing without KiCad.** The project lookup takes the kipy `KiCad` object (and the document-type values) as parameters so tests can pass a fake: board only, schematic only, board failing then schematic, schematic query raising, nothing open.

## Risks / Trade-offs

- [KiCad 10's plugin schema rejects the `schematic` scope and drops the plugin] → KiCad 9's schema accepts it and the schema version is unchanged in 10; the user's re-test in KiCad 9 and 10 confirms the PCB button still appears before merge.
- [A nightly KiCad 11 behaves differently from 11.0 final] → recorded in #95, which already asks for a re-check against 11.0 final.
