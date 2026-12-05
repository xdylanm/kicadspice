## Context

See proposal.md (Why) for the KiCad behaviour. Two facts were checked against the `slopes-module/hardware/slew` project with kicad-cli 9.0.9:

- `dut.kicad_sch` exported on its own merges every unlabelled net into `/_NO_NET_`. Adding to each symbol's `instances` block a second `(path "/<dut file uuid>" (reference …) (unit …))` entry, with the reference the symbol has under `/<slew root uuid>/<dut sheet-symbol uuid>`, gives a netlist that matches the `/dut/` part of the full export exactly (`Net-_R44-Pad2_`, `Net-_U4-+_`, `/DUT_OUT`).
- A copy named `.dut.<token>.kicadspice-tmp.kicad_sch` exports correctly. kicad-cli refuses a file that doesn't end in `.kicad_sch`. Copying `slew.kicad_pro` beside the copy as `<copy stem>.kicad_pro` still exports correctly, and kicad-cli writes no other files (`.kicad_prl`, caches) next to it.

Today `kicad.export_netlist(schematic, netlist)` is the only export path. It is used by `kicadspice export-netlist`, `run --export-netlist` and the web export. `cli.resolve_netlist(config_path, project)` maps one config to one netlist, and the web code (`_netlist_path`, `_export_paths`) does the same. kicadspice reads schematics only with the `_SHEETFILE` regex. CI has no KiCad, so tests that need real exports are `needs_kicad` and are skipped there.

## Goals / Non-Goals

**Goals:**
- One mechanism, a patched copy of a subtree, serves explicit hierarchical paths at any depth and the automatic sub-sheet case.
- The rest of kicadspice keeps working on "a netlist file". The only new idea anywhere else is that the netlist is chosen per study.

**Non-Goals:**
- Simulating several sheets together, or a sheet with its parent's surroundings. A study gets one sheet as its root.
- Editing or merging netlists. The netlist-editing boundary (netlistmod) is untouched. Only schematic copies are edited.
- KiCad 6 schematics for sheet exports (see the spec's "Supported schematic format").
- Fixing KiCad's own GUI "current sheet as root" export.

## Decisions

### 1. Patch a copy of the subtree, and don't filter the full netlist

The alternative, exporting the whole design and keeping the sheet's lines, would mean kicadspice parsing and rewriting netlist output. That breaks "the exported netlist is KiCad's output as is" and the netlistmod boundary. It would also keep the parent's net names, where a sheet export should have names relative to the sheet. Patching the input leaves KiCad as the only producer of netlists.

### 2. The rewrite rule

Let **P** be the instance path of the placement being exported: `/<root file uuid>/<sheet-symbol uuid>/…`, one sheet-symbol uuid per level of the hierarchical path. Let **U** be the top-level `uuid` of that sheet's file. The subtree is the sheet's file plus every file reachable from it through `Sheetfile`.

For every file in the subtree, make one copy. In every `(instances (project N (path X …)…))` block in the copy, on both symbols and sheet symbols, for each `path` whose X is P or starts with `P/`, add a sibling `path` node that is identical except that X becomes `/U` followed by the rest of X after P. Existing entries are kept, so the copy is a strict superset of the original. In each copy, set every `Sheetfile` value to the file name of the copy of the file it references.

At depth 1 this is exactly the entry that was checked by hand. At greater depths, nested sheet symbols get their `(page …)` entries rewritten by the same rule, so KiCad sees a consistent hierarchy rooted at U. **This needs checking early**: the first implementation task builds the fixture and confirms a depth-2 export with kicad-cli before anything else depends on it.

A file placed more than once inside the subtree is still copied once: all of its matching paths are rewritten in that one copy. Copies are independent of the originals, so a file that is also used outside the subtree is not affected.

### 3. Where the copies go: the root's directory, with flat names

All copies of one export go in the root schematic's directory as `.<original stem>.<token>.kicadspice-tmp.kicad_sch`, where `token` is random for each export. The root's `.kicad_pro`, if there is one, is copied as `.<sheet stem>.<token>.kicadspice-tmp.kicad_pro`. That way `${KIPRJMOD}`, project text variables and relative library paths resolve as they do in a whole-design export. The random token keeps two exports running at once (CLI and web) from colliding. Everything is removed in a `finally`.

Original sheet files are found the way `schematic_files` already does: relative to the referencing file's directory. Because every copy sits in one directory and its `Sheetfile` values are rewritten to bare copy names, the copies don't depend on how KiCad resolves sub-directories.

The alternative, placing each copy beside its original, would give a sheet in a sub-directory the wrong `${KIPRJMOD}`.

The project listing and `schematic_files` skip any name ending in `.kicadspice-tmp.kicad_sch`.

For the automatic sub-sheet case, the root is unknown. The copies go beside the file, and a `.kicad_pro` is copied only when exactly one exists in that directory.

### 4. Finding P

- **Explicit hierarchical path:** start with `/<root uuid>`. For each sheet name, find the sheet symbol in the current file whose `Sheetname` property matches (KiCad 9 writes `Sheetname`; older files write `Sheet name`; both are accepted). Append its `uuid` and follow its `Sheetfile`.
- **Automatic sub-sheet:** collect the instance paths of the symbols placed directly in the file. If any equals `/<own uuid>`, the file is a root and is exported as it is. If none exist, it is exported as it is. If there is exactly one distinct path, that is P. If there are several, fail (see the spec).
- **A study `sheet` on a project that is itself a sub-sheet file:** take the automatic P, then append sheet uuids as for an explicit path. This falls out of the two rules above with no special case.

### 5. A small s-expression reader, written in kicadspice

The new module `kicadspice/schematic.py` tokenizes `.kicad_sch` files (parentheses, quoted strings with `\` escapes, bare atoms) into nodes that record their start and end character offsets. Patching inserts text at those offsets, so the file is never re-serialized: the rest of the file stays byte-identical, and diffs and debugging stay readable. The module provides helpers to find the root uuid, the sheet symbols (name, uuid, file), the instance `path` nodes and the `Sheetfile` values. `schematic_files` and the sheet listing switch to it. This is a reader for schematics, not netlists, so it doesn't duplicate netlistmod.

The alternative was a library such as `sexpdata`. It's a new dependency, it doesn't keep offsets, and the grammar is small.

### 6. Netlists chosen per study, by name only

`resolve_netlist(config_path, project, sheet=None)` builds the file name from the root's base name and the sanitized sheet names (spec: "Sheet netlist names"). It doesn't read the schematic, so running without `--export-netlist` stays as cheap as today. `kicadspice run` groups the selected studies by canonical hierarchical path, exports and checks each group's netlist once, and loads each netlist for its studies. Two different paths that sanitize to the same name are rejected before any study runs.

### 7. Web API shape

- `GET /api/projects/netlist`, `GET /api/projects/netlist/status`: optional `sheet` query parameter.
- `POST /api/projects/netlist/export`: optional `sheet` in the body.
- New `GET /api/projects/sheets?path=…`: `[{ "path": "/", "file": "hier.kicad_sch" }, { "path": "/amp/", "file": "amp.kicad_sch" }, …]`, with `"missing": true` on a sheet whose file isn't found.
- The status response gains the `netlist` file it refers to (already present) and, when the hierarchical path doesn't resolve, a `problem` message. In that case the status is `missing` when the netlist doesn't exist and `stale` when it does, so the banner prompts an export, which then shows the resolution error.

The UI passes the selected study's unsaved `sheet` to all of these. The Sheet field's missing-net notice is worked out in the browser from the netlist information it already loads: voltage probes and source nets compared with the nets.

## Risks / Trade-offs

- [The depth-2 rewrite rule is untested] → First task: build the hierarchical fixture and confirm `/amp/` and `/amp/bias/` exports against the full export with kicad-cli, before the CLI and UI work. If KiCad needs more, for example `sheet_instances` in the copied root, the change stays inside the patch step.
- [Stale instance entries] KiCad can leave `instances` paths for placements that were deleted, which would make the automatic case report "placed more than once" → The message points to the root schematic and hierarchical path, which doesn't depend on stale entries. The automatic case is a convenience.
- [A sheet file shared across KiCad projects] has paths under several `project` names, so the automatic case calls it ambiguous → Accepted. The same remedy applies.
- [The KiCad file format changes] → The reader looks only at `instances`, `path`, `uuid`, `Sheetname`/`Sheet name` and `Sheetfile`. `needs_kicad` tests catch a changed format whenever they run against a newer kicad-cli. Format-level unit tests use the committed fixture and run in CI.
- [Temporary files beside the user's schematic] → Hidden names, a random token, removal in `finally`, and filtering in the listing and out-of-date checks. A hard kill can still leave a file behind. The listing ignores it, and the next export doesn't reuse its name.
- [CI has no kicad-cli] → The patching logic is tested at the text level: parse the copies and assert the added paths and rewritten `Sheetfile` values. These tests run in CI. End-to-end netlist checks are `needs_kicad`.

## Migration Plan

Additive. Configs without `sheet` resolve, export and run exactly as before. Rolling back means removing the `sheet` field from configs. No data migration.

## Test fixture

The user draws `tests/assets/hier/` in KiCad 9. Requirements:

- **Files:** `hier.kicad_pro`, `hier.kicad_sch` (root), `amp.kicad_sch`, `bias.kicad_sch`, `channel.kicad_sch`, all in the one directory. Simulation models come only from KiCad's built-in simulation library (no external `.lib`), so the fixture runs anywhere.
- **Root `hier.kicad_sch`:** places sheets named `amp` (file `amp.kicad_sch`), `ch1` and `ch2` (both file `channel.kicad_sch`). It has a voltage source `V1` on a global label `VIN` to `GND`, and a resistor `R1` on the root connected to `amp`'s hierarchical pin, so that the full netlist has a connection made outside `amp`.
- **`amp` sheet:** a hierarchical label `IN` (input, wired to the sheet pin on the root), at least two unlabelled nets between at least three resistors and/or a capacitor, a local label `OUT` on one net, and the global label `VIN` on a component pin. It places a sheet named `bias` (file `bias.kicad_sch`) through one hierarchical pin `BIAS`.
- **`bias` sheet:** a hierarchical label `BIAS`, two resistors forming a divider from `VIN` (global label) to `GND`, with the divider's midpoint on `BIAS` and one unlabelled net of its own (e.g. a series resistor).
- **`channel` sheet:** one resistor between a global label (e.g. `VIN`) and `GND` through an unlabelled net and a second component. Annotate so the resistor is `R11` in `ch1` and `R21` in `ch2`. Use per-sheet annotation, or set the references by hand.
- **Annotation:** every symbol annotated with no `?` references, and ERC clean apart from expected warnings.
- **Check:** `kicad-cli sch export netlist --format spice hier.kicad_sch` writes a netlist with no `_NO_NET_` and no `NC-` nets. Commit `hier.cir` beside it.
