## Context

`get_config` calls `GET /api/projects/config`. The web server answers 404 both when the schematic does not exist (`Schematic '…' does not exist.`) and when the schematic exists but its `<name>.json` does not (`<name>.json does not exist.`); a path outside the root or not ending in `.kicad_sch` is a 400. The MCP `guarded` wrapper turns any `ApiError` into a tool error. `upsert_study` already treats a 404 on read as "no config yet" and creates one, which then fails with the schematic's own 404 when the schematic is missing.

## Goals / Non-Goals

**Goals:**
- A missing config is a normal `get_config` result, distinguishable from an unknown project.

**Non-Goals:**
- Changing the web API or `upsert_study`'s config creation (#113 changes that).
- Changing `netlist_info` (#111) or `list_projects`.

## Decisions

- **Tell the two 404s apart in the MCP server by checking the schematic on disk.** On a 404 from `GET /api/projects/config`, `get_config` resolves the project path under the root (refusing anything that lands outside it) and returns the `has_config: false` result only when that schematic is a file; otherwise it re-raises the 404 as before. The MCP server already reads the root directly (data files under `_spice/data/`), and the 400 for paths outside the root or non-schematics comes before this check.
  When something already exists at `<name>.json` (a directory, say), the 404 is re-raised too, since `upsert_study` could not create the config there; a dangling symlink counts as no config, as `list_projects` reports it. A config that exists but cannot be read or parsed is not a 404 and stays an error.
  - *Alternative: match the server's message text* — brittle; a wording change would silently turn missing configs back into errors, or unknown projects into `has_config: false`.
  - *Alternative: a new API status or field for "no config"* — would change the web API and the UI's handling for a case the MCP layer can settle on its own.
  - *Alternative: consult `GET /api/projects`* — that list leaves out schematics with neither a `.kicad_pro` nor a config, yet `upsert_study` can create a config for them, so it would misreport them as unknown.
- **Result shape:** `{"project", "has_config": false, "config": null, "hint"}`; a config that exists gives `{"project", "has_config": true, "config"}`. `config` is always present so a client can read it without a key check; `has_config` mirrors `list_projects`' field of the same name.
- **Hint wording:** "<name>.json does not exist yet. Add a study with upsert_study; it creates the config." It names the tool without describing what the created config contains, so it stays true when #113 changes how the config is created.

## Risks / Trade-offs

- [The schematic is deleted between the API call and the disk check] → the call reports the schematic's absence as an error, which is correct at that moment.
- [Adding `has_config: true` to existing results] → additive key; existing clients that read `config` are unaffected.
