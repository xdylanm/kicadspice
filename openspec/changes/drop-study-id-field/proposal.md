## Why

A study's `id` is an internal key, but the web UI shows it in the study list, makes the user type and maintain it in the editor, and shows it on tiles and in exported file names. Issue [#24](https://github.com/xdylanm/kicadspice/issues/24) asks for the UI to generate a hidden unique ID for each study, to show only the name and type, and to offer a per-study description in place of the ID field. The CLI is updated to match, so people select studies and read output by name, not by ID.

Source: https://github.com/xdylanm/kicadspice/issues/24

## What Changes

- **Web UI hides the study ID everywhere.** The study list shows each study's name and type badge (now for every study, including `op`), with no ID tag. The editor has no ID field. Tile headers, the add-tile menu, PNG titles, the delete confirmation and button tooltips use the name and type, not the ID.
- **Generated IDs.** A study added in the UI gets a random ID of 8 lowercase base36 characters (e.g. `k7q2m9xd`), regenerated if it collides with an existing ID in the config. Existing IDs are kept as they are, and the IDs in a config must still be unique.
- **Duplicate names allowed.** Two studies can share a name. Nothing is validated and no warning is shown.
- **Per-study description.** The editor gains an optional `description` for the selected study, shown as text that can be clicked to edit:
  - With a description: the text, plus a dim "(click to edit)" hint.
  - Without one: a dim "Add a description..." hint.
  - Clicking it opens a multi-line textarea. Leaving the textarea saves the edit, Esc cancels it, and Enter inserts a new line.
  - An empty description is left out of the file.
  - The CLI ignores the field. The project-level `description` is unchanged.
- **BREAKING (CLI):** `kicadspice run --study <name>` now selects by **name** and runs every study with that name. The new `--study-id <id>` selects one study by ID. The two flags can't be used together.
- **BREAKING (CLI):** the text output header changes from `== <name> (<id>) ==` to `== <name> (<type>) ==`.
- **BREAKING (CLI and UI export):** transient CSV files are named `<kebab-name>_<type>_<probe>.csv` instead of `<id>.<probe>.csv`, e.g. `transient-analysis_tran__Vout.csv`. If two studies in one CLI run would write the same file, `_<id>` is added to their names. Web UI CSV and PNG exports use the same pattern, without the ID suffix.
- Unchanged: `kicadspice run --json` and the web API still carry `id`, and tiles, runs and the server still key studies by ID.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `cli-node-voltage`: study selection (`--study` by name, new `--study-id`, mutually exclusive), the validation failures for unmatched selections, the text output header, and CSV file naming.
- `web-ui`:
  - Study editing (no ID field, generated IDs, description editor, name and type in the list)
  - Tile headers (name and type instead of ID)
  - Tile lifecycle (no more ID renames)
  - Waveform export names and PNG titles

## Impact

- `src/kicadspice/cli.py`:
  - Argument parsing: `--study` and `--study-id` in a mutually exclusive group
  - Study selection
  - Text report header
  - CSV naming: a kebab-case helper and collision handling
- `src/kicadspice/web/runs.py`: the CSV download name.
- `src/kicadspice/web/static/app.js`:
  - Study list, editor and description editor
  - ID generator; remove `renameStudy`
  - Add-tile labels and confirm dialogs
- `src/kicadspice/web/static/workspace.js`: tile headers, PNG title and export names.
- `src/kicadspice/web/static/app.css`: dim hint text and the description editor.
- `tests/`: CLI selection, header and CSV naming tests, plus web export-name tests.
- `docs/usage.md`, `docs/api.md`: `--study`/`--study-id`, output header, CSV names, description, export names.
- No new dependencies, and no change to netlist handling.
