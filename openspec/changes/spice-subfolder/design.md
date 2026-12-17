## Context

See proposal.md for motivation. Today every netlist path comes from one function, `kicad.sheet_netlist_path(schematic, sheet)`, which returns `<stem>.cir` / `<stem>.<sheets>.cir` beside the schematic. Callers:

- `kicad.export_netlist` (default target) and `kicad.netlist_status` (default target). `_run_export` writes a hidden temporary netlist beside the target and renames it over the target.
- `cli.resolve_netlist` → `plan_netlists` / `report_run`, and `web/projects.py` (`_netlist_path`, `_export_paths`, `run_project_study`).
- One caller bypasses it: `web/projects.py` `list_projects` computes `has_netlist` as `schematic.with_suffix(".cir")`.

The ngspice working directory (`search_dir`) is `netlist_path.parent.resolve()` in `cli.py` (op ~249, tran ~289, ac ~343; sweeps reuse these functions); it follows the resolved netlist, so it becomes `_spice/` automatically. `ngspice._failure` builds the missing-library message from `search_dir`.

`report_run` uses `effective_output_dir = Path(output_dir) if output_dir else config_path.parent`. The web UI runs tran/ac in the run store's scratch directory and op in a temporary directory; `run_study(..., config_path.parent, ...)` for op writes no files.

Sheet exports copy the sheet's schematic files into the root schematic's folder (hidden `.kicadspice-tmp.kicad_sch` copies) so kicad-cli sees the `.kicad_pro`; only the netlist target moves.

A quick check on this machine (kicad-cli 9.0.9): a relative `Sim.Library` (`jellybean.lib`) is written to the exported netlist as an **absolute** path resolved against the project folder, and `${OPENJELLYBEAN_DIR}` is expanded both from the environment and, when the environment lacks it, from the user's KiCad *Configure Paths* entry in `kicad_common.json`. So netlists exported by KiCad carry absolute include paths, and the `_spice/` move mainly affects hand-written relative includes (and the checked-in test netlists, which were hand-edited to `.include "jellybean.lib"`). Tasks 7.1–7.2 make these observations formal.

## Goals / Non-Goals

**Goals:**
- One place decides where netlists live; every reader/writer uses it.
- Projects with netlists in the old place get a clear, actionable message instead of a silent miss.
- Default CLI output lands in the same ignorable folder as the netlists.

**Non-Goals:**
- No fallback to, migration of, or deletion of old netlists.
- No `.gitignore` creation, no creation of `_spice/lib/`.
- No change to where the web UI keeps run results (scratch directory) or to where the config lives.
- No change to the relative-include rule itself (still the netlist's folder).
- No configurable folder name.

## Decisions

### D1. Netlists live only in `_spice/` (user decision)
`sheet_netlist_path` returns `schematic.parent / "_spice" / <same name as today>`. There is no fallback to the old location. Rationale (from the user): the web UI's export button writes to the right place; manual KiCad exports are occasional; a future KiCad 11 gRPC link will target `_spice/` too. A fallback would keep two possible sources of truth and make the stale check ambiguous. Add a module constant `SPICE_DIR = "_spice"` in `kicad.py` and use it everywhere (including the CLI's default output dir).

*Alternative considered:* read `_spice/` first, then the sibling. Rejected by the user for the reasons above.

### D2. Export creates `_spice/` (user decision)
`_run_export` calls `target.parent.mkdir(parents=True, exist_ok=True)` before kicad-cli runs, so the temporary `.<name>.tmp` file is created inside `_spice/` and the atomic rename stays within one directory. This covers `kicadspice export-netlist`, `run --export-netlist` and the web UI (all go through `export_netlist`). If kicad-cli then fails, an empty `_spice/` may remain; that is acceptable (it holds nothing and is where the next export goes). Only `_spice/` is created; nothing else.

### D3. Old-netlist hint (user decision)
Add `kicad.legacy_netlist_path(schematic, sheet) -> Path` (the pre-change path: same name, beside the schematic) and `kicad.missing_netlist_message(netlist, schematic, sheet) -> str`, which returns `"<netlist> does not exist."` plus, when the legacy file exists, a sentence like `"Found <old>.cir beside the schematic: netlists now live in the _spice folder. Export the netlist again, or move <old>.cir into _spice/."` Both are used by:
- `cli.resolve_netlist` (ConfigError when `must_exist`), and the `missing` list in `report_run`, so the CLI error names the old file;
- `web/projects.py` `_netlist_path` (whose ConfigError reason becomes the netlist-unavailable notice);
- `web/projects.py` `netlist_status_info`, which adds `"legacy": "<root-relative path>"` when status is `missing` and the old file exists; `app.js` shows it in the "No netlist yet" banner.
The old file is never read, so it can't be mistaken for the current netlist and never affects `netlist_status`.

### D4. Config stays beside the schematic; `_spice/` beside the project schematic (user decision)
`_config_path` is unchanged. `_spice/` is in the folder of the schematic the netlist is exported from: the config's `project` schematic (the root schematic, same folder as its `.kicad_pro`). A sub-sheet file used as a project gets `_spice/` in its own folder, which is normally the same folder.

### D5. Default output directory: `<resolved project schematic's folder>/_spice/data/`
`report_run` uses `resolve_schematic(config_path, data["project"]).parent / SPICE_DIR / "data"` when `--output-dir` is not given, and `mkdir(parents=True, exist_ok=True)` it at the same point it creates the output directory today (after the netlist checks pass, so a config error creates nothing). `--output-dir` still wins and creates only the directory it names.

**Why the schematic's folder rather than the config's folder:** `_spice/` is defined by the schematic (D4), and the netlists are already there. Using the schematic's folder keeps every generated file of a project in one `_spice/` folder, so one ignore pattern covers it. A config kept elsewhere (another folder, or `project` given as an absolute or `../` path) would otherwise sprout a second `_spice/` next to the config, possibly in a directory that isn't set up to ignore it. The two are the same folder in the normal layout (config beside the schematic, which the web UI always creates), so the choice only matters for the unusual layouts, where following the netlists is the least surprising. The schematic file need not exist (only its path is used, as for netlist resolution).

*Alternative considered:* `config_path.parent / "_spice" / "data"` — simpler to explain as "beside the config", but splits one project's generated files across two `_spice/` folders when configs live elsewhere.

### D6. Web UI run results unchanged (user decision)
They stay in the run store's scratch directory. `run_project_study`'s op call keeps passing `config_path.parent` (op writes no files); no change.

### D7. Relative include rule unchanged; `_spice/lib/` convention (user decision)
The ngspice working directory remains the netlist's folder (`netlist_path.parent.resolve()`), now `_spice/`. Verify every `search_dir` site (cli op/tran/ac, which sweeps and the web UI reuse) still derives from the resolved netlist rather than the schematic or config. `ngspice._failure` changes its advice to: put the file in `<search_dir>` or its `lib/` sub-folder (e.g. `<search_dir>/lib/`) and reference it relative to the netlist (e.g. `lib/<file>`), or reference it by an absolute path or a KiCad path variable (e.g. `${KIPRJMOD}`, or a user path variable such as `${SPICE_MODELS}`) in the symbol's `Sim.Library` field and re-export. The message names `search_dir` itself (no `_spice` hard-coding in `ngspice.py`, which doesn't know about projects). kicadspice never creates `lib/`.

### D8. Ignoring and shared libraries: documentation only (user decision)
No `.gitignore` is written. docs/usage.md gets a "Project layout" section showing the tree from the issue, and explains:
- To ignore everything generated but keep relative-path libraries: `_spice/*` then `!_spice/lib/` (a plain `_spice/` pattern excludes the directory itself, and git cannot re-include a file under an excluded directory).
- Recommended: keep model libraries in a shared folder outside the repo and reference them through a KiCad path variable (Preferences → Configure Paths), e.g. `SPICE_MODELS` → `~/spice-models`, used as `${SPICE_MODELS}/opamp.lib` in `Sim.Library`. `~/spice-models` is only an example. Do not name the variable `SPICE_LIB_DIR`: ngspice reads that environment variable for its own files.
- What a relative `.include` now means (`lib/x.lib` → `_spice/lib/x.lib`), and that `.control`-block relative writes land in `_spice/`.

### D9. Test assets
Move each asset netlist into `<asset>/_spice/` with `git mv` (including `tests/assets/hier/hier.cir`; any sheet netlists checked in move too). `tests/assets/relative_include`: the three netlists go to `_spice/`; `local.lib` → `_spice/lib/local.lib`, `models/local.lib` → `_spice/lib/models/local.lib`; includes become `lib/local.lib` and `lib/models/local.lib` (`missing.lib` stays). The gitignored local `jellybean.lib` copies beside some schematics are not tracked; the tracked netlists keep `.include "jellybean.lib"`, which `tests/support.localize_library` rewrites to an absolute path anyway. `localized_project` copies `<name>.kicad_sch` and writes the localized netlist to `destination/_spice/<name>.cir`. Fake kicad-cli (`FAKE_EXPORT`) keeps reading `<IN stem>.src.cir` beside the schematic (its own fixture convention) and writes `$OUT`, which is now inside `_spice/`.

## Risks / Trade-offs

- [Existing users' projects stop finding their netlists] → the old-netlist hint names the file and the fix; one export (button or CLI) fixes it. Called out as BREAKING.
- [Scripts that expect CSVs beside the config] → BREAKING note in docs; `--output-dir .` restores the old behaviour.
- [Hand-written relative includes that pointed beside the schematic now resolve in `_spice/`] → error message points at `_spice/lib/`; docs explain; KiCad's own exports use absolute paths, so they are unaffected.
- [Empty `_spice/` left after a failed first export] → harmless; documented as expected.
- [Test churn across ~17 modules] → path construction centralized in `tests/support.py` helpers where practical; run the whole suite with ngspice 47.

## Migration Plan

Users re-export from the web UI or `kicadspice export-netlist`, or move `<name>*.cir` into `_spice/`. Old files can be deleted by hand. Rollback is reverting the change; netlists in `_spice/` would then be ignored the same way.

## Open Questions

- Whether a relative `.include` *inside an included library* resolves against that library's folder or the working folder in ngspice 47 (task 7.1). The answer only affects documentation and a test asset, not the design.
- Whether `kicad-cli` expands user-defined path variables everywhere the schematic editor does (task 7.2). Observed yes on kicad-cli 9.0.9 locally; to be confirmed and documented.
