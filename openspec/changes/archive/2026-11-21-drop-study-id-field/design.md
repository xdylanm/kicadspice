## Context

See proposal.md (Why). Today `id` is how everything finds a study:
- **CLI:** `select_studies` in `cli.py` matches `--study` against `id`, `render_text` prints `== name (id) ==`, and `_write_tran_csv` writes `<id>.<probe>.csv`.
- **Server:** `RunStore` keeps runs by `(project, id)`. A run records `{"id", "name"}`, and `Run.csv_name` (`web/runs.py`) builds the download name from the ID.
- **UI:** `app.js` keys the list, checkboxes, statuses, results and selection by ID. Tiles refer to `tile.study = <id>`, and `renameStudy` and `renameStudyTiles` keep all of these in step when the ID is edited. `workspace.js` builds PNG and CSV download names with `exportName(id, probe, ext)` → `<id>.<probe>.<ext>`.

There's no JavaScript test runner. UI behaviour is covered by pytest tests of the server and API (`tests/test_web.py`), plus manual checks in the browser.

## Goals / Non-Goals

**Goals:**
- Keep `id` as the one internal key, but never show it in the UI.
- One file-name rule, shared by the CLI, the server and the browser.

**Non-Goals:**
- Migrating or rewriting existing IDs.
- Validating or showing descriptions in the CLI, or editing the project-level `description`.
- Adding keys to `kicadspice run --json` output or the web API responses.

## Decisions

### 1. The ID stays the internal key; only display changes
Everything that keys by ID (selection, statuses, results, tiles, `RunStore`, workspace layout in `localStorage`) stays as it is. Since IDs can no longer be edited, `renameStudy`, `moveKey` (if unused afterwards) and `renameStudyTiles` are removed.
*Alternative:* key by name. Rejected, because names can repeat and change.

### 2. ID generator: 8 base36 characters from `crypto.getRandomValues`
`newStudyId(taken)` in `app.js` does the following:
- Fills a `Uint8Array(8)` and maps each byte to `"0123456789abcdefghijklmnopqrstuvwxyz"[b % 36]`. The slight modulo bias doesn't matter here.
- Loops until the result isn't in `taken` (the set of current study IDs).

It replaces `uniqueId()` (`study<n>`). The 8 characters give about 41 bits of randomness, and collisions are checked anyway because uniqueness only needs to hold within one config.
*Alternatives:* UUID (long, and ugly in `--study-id`) and a timestamp (not random). The user chose this one.

### 3. A single file-name rule, implemented twice (Python and JS)
In `cli.py`:
- `kebab_name(name, fallback)`: `re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")`, or `sanitize_probe_name(fallback)` when the result is empty.
- `study_file_stem(study)` → `f"{kebab_name(study['name'], study['id'])}_{study['type']}"`.

`Run.csv_name` imports these. The run records `type` alongside `id` and `name` in its head, or the server passes `"tran"`, since only tran studies make runs. Either way, the API response keeps its current keys.

`workspace.js` gets the same `kebabName` and changes `exportName(study, probe, ext)` to take the study object and return `${kebabName(name, id)}_${type}_${sanitizeName(probe)}.${ext}`. The browser sets the download name itself (`a.download`), so the server's `Content-Disposition` name only matters for direct API clients.

`str.lower()` and JS `toLowerCase()` differ on a few non-ASCII characters. That's harmless: both results are then reduced to `[a-z0-9-]`, and the rest becomes `-`.

### 4. Avoiding CSV clashes in the CLI
Before running, `report_run` works out every planned CSV name for the selected `tran` studies (stem + sanitized probe label, for each voltage and current probe). Any name that two or more probes would share gets `_<sanitized id>` added for each of those probes. `_write_tran_csv` then takes the final file name instead of the study ID.

The names are planned from the config, not from which runs succeed, so a file's name doesn't depend on whether another study failed.

The browser exports one file at a time and the browser handles duplicate downloads itself, so UI exports never get the ID suffix.

### 5. CLI flags
`--study NAME` and `--study-id ID` go in an argparse mutually exclusive group, so argparse reports the clash with exit status 2.

`select_studies(studies, name=None, study_id=None)`:
- With a name, it returns every exact match in config order, or raises `ConfigError("No study named …")`.
- With an ID, it returns the one match, or raises `ConfigError("No study with id …")`.

`render_text` needs each study's type for the header. It gets it by passing the selected studies, or a map from ID to type, alongside the results. Adding `type` to the result dicts would change the `--json` output.

### 6. Description editor
- **Placement:** in the editor, between Name and Probes.
- **State:** `editingDescription` (a bool) and `descriptionDraft`.
- **Display:**
  - A clickable element (`role="button"`, `tabindex="0"`, and Enter or Space opens it from the keyboard) with `white-space: pre-wrap`.
  - The study's text, then a `<span class="hint">` "(click to edit)".
  - With no text, just the hint "Add a description...".
- **Editing:** clicking swaps it for a `<textarea>` that gets focus on `nextTick`.
  - `@blur` commits: a trimmed-empty draft deletes `study.description`; otherwise the draft is stored as typed, and only if it changed, so a no-op blur doesn't mark the config dirty.
  - `@keydown.esc` discards: it sets a flag so the blur that follows doesn't commit, then closes the editor.
  - Enter keeps its default behaviour (a new line).
- **Selection:** changing the selected study closes the editor without committing.
- **Styling:** `.hint` uses the existing muted colour variable, the same one `.muted` uses. The description text uses the normal field text colour.

### 7. Study list and other labels
- **List row:** shows `name` and a `.badge` with `type` for every study. The `<small>{{ s.id }}</small>` and the "badge only for tran or non-runnable" condition are removed.
- **Labels by name:**
  - Checkbox `aria-label`, run and delete tooltips, the delete `confirm()` text, and copy-source options use `s.name`.
  - The add-tile labels become `name (type)`.
  - Tile headers swap `<small>{{ tile.study }}</small>` for the study's type.
  - The PNG title becomes `name (type) — probe`.
- **Empty names:** where a name is empty, the label falls back to "Untitled". It never falls back to the ID.

## Risks / Trade-offs

- **CSV names change for existing CLI users.** Scripts that read `<id>.<probe>.csv` will break. → Documented as BREAKING in the proposal and in `docs/usage.md`.
- **Duplicate names can't be told apart in the UI.** Two studies with the same name and type look identical in the list, on tiles and in exports. → The user accepted this; the type badge helps when the types differ.
- **The server's download name can go stale.** It uses the name from when the study ran, while the browser uses the current name, so they can differ after a rename. → The browser's name is the one users see, so the spec allows the server name to differ.
- **The kebab-case rule lives in Python and in JS.** The two copies could drift. → Comments in each point to the other, and Python tests pin the rule's examples. The JS copy follows the same examples, checked by hand.

## Migration Plan

None for data: existing configs load and save unchanged, and IDs are kept. Users of `--study <id>` switch to `--study-id <id>`, or to `--study <name>`.
