## Context

`projects.py` confines the *request* path with `resolve_inside` (the schematic), then derives sibling paths from the resolved schematic: `_config_path` (`<name>.json`), `sheet_netlist_path` (`_spice/<name>[.<sheets>].cir`), `legacy_netlist_path`, and, through the config's `project`, `resolve_schematic` / `resolve_netlist` from `cli.py`. Those derived paths are used with `is_file()`, `read_text()` and `stat()`, all of which follow symlinks. `list_projects` already uses `_inside_file` for schematics and `.kicad_pro`, but not for `has_config` / `has_netlist`. `_export_paths` already refuses a config `project` whose schematic is outside the root (`BadRequest`, 400), but `_netlist_path` (netlist info, starter params) and `run_project_study` do not. The MCP server talks to the web server over HTTP; it treats a 404 on `GET /projects/config` as "no config yet" (hint, or create in `upsert_study`) and raises every other status. Its own file writes are the data files, into `mcp_results.data_dir(root, project)`, which confines only the project folder, not `_spice/data` below it.

## Goals / Non-Goals

**Goals:** every derived path the web server or MCP server reads, stats, writes or reports is confined to the root, using the same resolve-then-`is_relative_to` rule as `resolve_inside`; a config link that escapes is a clear, non-404 error.

**Non-Goals:**
- The CLI `kicadspice run` run by the user: it reads what the user points it at (absolute `project` paths are allowed there) and is unchanged.
- Hierarchical sheet files a schematic references (`schematic_files`, `list_sheets`): KiCad allows sheets outside the project folder, and only their names and mtimes are used. Left as is.
- `missing_netlist_message` in `kicad.py` (shared with the CLI) names an old netlist beside the schematic by existence only; its content is never read. The web paths that report a legacy netlist (`netlist_status_info`) are confined; the message text is left.
- Run scratch and sweep files live in the server's private scratch directory, not the root; unchanged.

## Decisions

**One helper, raising `PathError`.** `_confined(path, root)` resolves `path` (non-strict, so a dangling link resolves to its target) and raises `PathError("<rel> resolves outside the project root.")` when it is not under the resolved root; it returns the path unchanged otherwise. `rel` is the derived path relative to the root (e.g. `amp/amp.json`), or the file name when the derived path itself is outside (a config `project` pointing elsewhere). It is called at the top of every function that uses a derived path, before any existence check, so "missing" is never reported for an escaping link.

**Status: `PathError` (400), not a new 403/422.** `PathError` is what the server already answers for "outside the project root" (`resolve_inside`) and the existing `test_api_rejects_escaping_path` pins 400 for it; `_export_paths` uses 400 too. Alternatives: 422 (`InvalidConfig`) would blur it with a bad-content config; a new 403 class would be a second status for the same meaning. What matters for safety is that it is not 404: the page's recheck and the MCP `get_config` / `modify` / `create_config` only treat 404 (and 409) as "no config, may create", so any other status stops them, and the message reaches the user (page `fail()`, MCP `ToolError`). The MCP server needs no code change; tests pin the behaviour.

**Error, not "missing".** Reporting an escaping config as missing would make the page offer Create config and make `upsert_study` POST a create; `_write_config` would then `os.replace` over the link (safe for the outside file, but it silently destroys the user's link and hides the problem). An error naming the file tells the user what to fix.

**Listing: `_inside_file` for `has_config` and `has_netlist`.** An escaping config is not a config, so `has_config` is false and it does not by itself make a schematic a project (a `.kicad_pro` still does). Selecting such a project in the page shows "(no config)"; Create config then fails with the clear message. Alternative considered: report `has_config: true` so the page loads and shows the error at once — rejected because `has_config` would then claim a usable config, and the issue asks for `_inside_file` here.

**Netlist info stays soft, status/export are hard.** `netlist_info` already reports problems as `available: false` with a reason, and the page and MCP rely on that; an escaping netlist becomes one more reason (catch `PathError` there and in `_starter_params`). `netlist_status_info` / `export_project_netlist` / `project_sheets` go through `_export_paths`, which now also confines the netlist target, so they answer 400 and export writes nothing (kicad-cli's temporary file would otherwise be created inside a linked `_spice`).

**Config version watcher.** `config_version` confines too; the hub swallows exceptions from it, so an escaping config simply produces no `config` events (no hash of an outside file is ever published).

**MCP data folder.** `data_dir` resolves `<folder>/_spice/data` as a whole and raises `ApiError(400, ...)` when it escapes; `finish_single` / `follow_sweep` already turn that into `data_file: None` plus a `data_note`, so the run is not failed.

## Risks / Trade-offs

- [A user who deliberately links `<name>.json` or `_spice` to a folder outside the root (e.g. a shared configs directory) loses that] → the error says exactly which file and why; they can widen `--root` or link inside it. This is what "Root confinement" already requires.
- [Windows: `Path.resolve` follows symlinks and junctions] → same rule as `resolve_inside`, which already runs there; symlink tests skip where links cannot be created.
- [TOCTOU: a link swapped between the check and the read] → out of scope; the attacker would need local write access to the project at that moment, and writes never follow links (`os.replace`).
