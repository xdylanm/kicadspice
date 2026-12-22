## Context

The plugin (`kicad_plugin/plugin.py`) runs in KiCad's plugin environment with kicad-python (kipy) 0.9.3. It calls `KiCad().get_board().get_project()` and builds `<path>/<name>.kicad_pro` from the project specifier. kipy's `KiCad.get_open_documents(DocumentType)` lists open documents of a type, and `KiCad.get_project(document)` gives a `Project` with the same `name` and `path` for any document, a schematic included. KiCad 9's plugin schema (`api.v1.schema.json`) already allows `schematic` in `scopes`; KiCad 9 and 10 have no schematic API, so a request for open schematics fails there.

## Goals / Non-Goals

**Goals:** the button in KiCad 11's schematic editor (as an opt-in edit of `plugin.json`, see Decisions); the project found from whichever editor is open; clear per-version setup docs.

**Non-Goals:** checking whether the API is enabled from kicadspice itself; a separate schematic-only action; symbol or footprint editor scopes.

## Decisions

- **One action with two scopes** rather than a second action: one button identity and one set of icons, and the spec already expected adding the scope to be the only manifest change.
- **Board first, then schematic.** KiCad doesn't tell the plugin which editor ran it. In one KiCad instance the board and the schematic belong to the same project, so the order only matters when one of them is missing. Board first keeps KiCad 9 and 10 exactly as today.
- **A failed schematic query is "none open".** Any exception from listing schematics (KiCad 9 and 10 answer with an API error) is treated as no schematic, so the user sees the same "nothing open" message on every version.
- **Testing without KiCad.** The project lookup takes the kipy `KiCad` object (and the document-type values) as parameters so tests can pass a fake: board only, schematic only, board failing then schematic, schematic query raising, nothing open.

- **Re-test findings (KiCad 9, 10).** Both versions show the button in the schematic editor as well, but answer neither schematic nor project document queries ("no handler available"). From the schematic editor the board query still works while the PCB editor has the board open; with the PCB editor closed, KiCad 9 reports a board whose project has no folder. So a project with no folder or name counts as no board, and on a KiCad older than 11 (read with `get_version()`) the "nothing open" message says to open the board in the PCB editor.
- **A run log, not just a failure log.** After the PCB editor is closed and reopened, KiCad 9 shows the button but clicking it does nothing, although the API still reports the board. To tell "KiCad never started the plugin" from "the plugin ran but the browser didn't open", every run appends an entry to `kicadspice-plugin.log` (bounded: older entries dropped past ~64 KB). The launcher exits 0 when it can't open a browser and says so on standard error (`could not open a browser … open <url> yourself`); the plugin shows that as an error dialog instead of nothing.

- **PCB scope by default, schematic scope opt-in (second re-test).** With `["pcb", "schematic"]`, KiCad 9 and 10 also show the button in the schematic editor, and after it has been used there (or the PCB editor has been closed and reopened while it was declared) KiCad 9 no longer starts the plugin from the PCB editor until restarted: a watcher saw no plugin process for the clicks while the API still reported the board. The same close-and-reopen sequence with the PCB-only manifest works. One manifest can't declare scopes per KiCad version, so the shipped `plugin.json` keeps `["pcb"]`, and the docs give KiCad 11 users an optional edit to `["pcb", "schematic"]` with a warning against it on 9 and 10. `plugin.py` keeps the board-then-schematic lookup, so the edit is all that is needed. An install command that writes the manifest per KiCad version is left to a separate enhancement.

## Risks / Trade-offs

- [A KiCad 9 or 10 user applies the KiCad 11 edit] → the docs warn against it next to the edit; the run log shows a click KiCad never ran (no entry).
- [KiCad 10's plugin schema rejects the `schematic` scope and drops the plugin] → KiCad 9's schema accepts it and the schema version is unchanged in 10; the user's re-test in KiCad 9 and 10 confirms the PCB button still appears before merge.
- [A nightly KiCad 11 behaves differently from 11.0 final] → recorded in #95, which already asks for a re-check against 11.0 final.
