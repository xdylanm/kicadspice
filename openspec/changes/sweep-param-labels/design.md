## Context

The proposal (see proposal.md, Why) describes the problem. These facts about the current code shape the approach:

- **The editable field is `name`.** The "parameter name field" in the Sweep section (`SweepEditor` in `web/static/editors.js`) is an input bound to the target's optional `name`. `name` overrides the target's output column name (`sweep.column_name` in Python, `columnName` in `sweep.js`), and the input's placeholder is the generated name (`generatedName`, e.g. `__RV8.position`). The `__RV8.position` in the issue sketch is therefore the generated column name. The field never chose *which* setting is swept: the target is picked by the parameter grid's axis cell, and renaming a grid line retargets it (`retarget`).
- **`name` has strict rules.** It is validated as a non-empty string. It must be unique across the sweep and must not be `point`, `time`, `frequency` or a probe column (`validate_sweep` and `nameClashes`). It becomes the key of the Parquet and CSV columns, of `--json` `values`, of sidecar `points[].values`, of the stored tile roles (`family.js` axis `key` = first column) and of the curve and CSV resources' `column` parameter.
- **Axis display names come from one place.** All plot-side naming goes through `family.js` `sweepAxes()`, which builds `{key, columns, name}` from the ran study's `sweep` (`ranStudyOf`), with `name = columns.join(", ")`. `workspace.js` then uses `axis.name` both for display (role bar, legend, colour bar, readout, head label and PNG titles) and in one data export: the op sweep plot CSV's series header `<probe> <family>=<value>`.
- **The points table and text output use column names directly.** The points table headers come from `Object.keys(results[0].values)`. The CLI's `_op_table` uses the column name both as the header and as the lookup key.
- **Icons.** They are SVG paths in `web/static/icons.js`, rendered by `<Icon name>`. `tests/test_web.py` pins the exact icon set (`SPEC_ICONS`) and checks that `vendor/VERSION.txt` credits every icon. `check_box` and `check_box_outline_blank` are not in the set yet.
- **Folding today.** Every axis starts folded on load, except those made in the session (`newAxes`), and the fold toggle sits in the head row.

## Goals / Non-Goals

**Goals:**
- A per-target, display-only label that never changes data keys, so labels can be added or changed without breaking stored tile roles, exported files or downstream scripts that read the Parquet and CSV files.
- One display-name rule shared by Python and JS: `label.strip()` when it is present, else the column name.
- Implement the issue's layout, keeping keyboard and screen-reader behaviour.

**Non-Goals:**
- Labels for probes or for non-swept parameters.
- Migrating existing `name` values to `label`.
- Changing how a target's setting is chosen. That stays in the parameter grid.

## Decisions

### 1. Schema: a new optional `label` on each target, next to `name`
`{"model": "__RV8", "param": "position", "label": "Gain pot"}`. Validation in `_target_problem` adds `label` to the optional keys, alongside `name`. A `label` must be a string that is non-empty after trimming and has no line break. The UI saves it trimmed. Python and JS trim it again when they show it, so a hand-written `" Gain pot "` still works. Labels are not unique-checked and are not checked against reserved or probe names, because they never become keys. `kicadspice run --sweep` accepts them through the same `validate_sweep` path, and the web server validates with the same function.

- *Per target, not per axis.* A zipped axis's targets are different settings, each with its own column, so each needs its own label. The axis name is the targets' labels joined, which is the same rule as the column names joined today.
- *Alternative considered: reuse `name` as the label.* The label input would edit `name` and the generated name would be shown read-only. This needs no schema change, but the label would remain a column key. It would then have to be unique and avoid `point`, `time`, `frequency` and probe names. Relabelling would rename Parquet and CSV columns and break stored tile roles, which are keyed by column name. Text such as `Gain pot (V)` would become a column header in every export. This was rejected because it conflicts with "data exports keep stable keys". **This is the main open question for the user** (see Open Questions).

### 2. `name` stays, but the UI no longer edits it
The issue asks that the property name be shown, not edited. The read-only text shows the **column name**: `name` when it is set, so a hand-written override isn't hidden, and the generated name otherwise. Its tooltip also gives the generated name when a `name` is set. The UI preserves `name` across edits: `assignLine` and `retarget` already carry `name`, and must now also carry `label`.

To change the column name, the user edits the config file. A clash that the UI could previously fix by typing (for example a `.param` named `time`) is still highlighted, and its tooltip now says to change `name` in the config file. Making the field read-only does not remove any way to change *which* setting an axis targets. That has always been done in the parameter grid (axis cell, or by renaming the line), and moving a target is Fixed followed by putting the line on an axis.

### 3. Exports keep column names; the sidecar records labels
The Parquet and CSV columns, `--json` `values`, sidecar `points[].values`, the curve and CSV resources and their `column` parameters, client-built CSV headers and download file names all stay keyed by column name. The sidecar's `columns` entries gain `"label"` when it is set: `{"name", "label"?, "target"}`, where `target` drops both `name` and `label`. The sidecar's `sweep` already holds the configured axes, so labels are there too.

- *Why:* column names are stable identifiers that scripts and the stored tile roles depend on. Labels are free text that can change at any time and need not be unique, so they can't be keys. The sidecar is the metadata file, so a reader that wants labels has them without parsing `sweep`.
- *PNG titles* use labels, because a PNG is a picture for people. *CSV series headers* (op sweep plot CSV `<probe> <family>=<value>`) use column names, because a CSV is data. This is stated in the spec.

### 4. One display-name helper per language
- **Python:** `display_name(target) -> str` in `sweep.py` returns `target["label"].strip()` when it is present, else `column_name(target)`. `render_sweep_text` uses it for the point lines and for the `_op_table` header, which now takes the display name and the column key separately. `--json` is unchanged.
- **JS:** `displayName(target)` in `sweep.js`, mirroring the Python helper. `family.js` `sweepAxes()` keeps `name` as the column-joined string, still used for CSV series headers, and adds `label`, the display names joined with `, ` and resolved as in Decision 5. Display sites in `workspace.js` switch from `axis.name` to `axis.label`. These are the role bar menus and steppers, legend, colour bar, readout, head label and PNG titles. The xy CSV header (around `workspace.js` 2867, the series `name`) keeps `axis.name`. The fallback axes that `sweepAxes` builds from point keys (when there is no ran study) use the column as the label.
- **Points table:** headers use the same `nameOf` resolver as the plots (Decision 5). The tooltip shows the column name when the two differ.
- **Parameter grid axis menu note:** `editors.js` (the `note:` for "Axis <n>") uses `displayName` from the current config.

### 5. Display names resolve live by column name: the current config first, then the run, then the column
Labels are presentation only, so a label edit should show at once. The workspace already receives the in-memory config (`<Workspace :studies="config.studies">`, with unsaved edits, reached through `studyOf(tile)` and `studyById`). The study as it ran is available through `ranStudyOf(id)`, parsed from `ranWith`, and its targets carry the `label` that the sidecar records in `columns[].label`.

For a column `c` of study `id`, the display name is:
1. the target in the current study (`studyById(id).sweep`, all axes, enabled or not) whose `columnName` is `c`: its `displayName` (its label, else `c`);
2. otherwise the target in `ranStudyOf(id)` with that column name: its `displayName`;
3. otherwise `c`.

Only names are resolved this way. Axes, values, keys, roles, slices, exports and file names still come from the run and are keyed by column name. Matching by column name (rather than, for example, by target key) is deliberate: the column is the run's identity for an axis. A target whose `name` was changed since the run is a different column, so it falls back to the run's label.

**Implementation shape.**
- A pure helper in `family.js`: `displayNames(currentStudy, ranStudy) -> (column) => string`. It builds two column → display-name maps and looks up current, then ran, then the column.
- `sweepAxes(ranStudy, points, nameOf = (c) => c)` gains `label: columns.map(nameOf).join(", ")`.
- `workspace.js` builds `nameOf` from `studyById(id)` and `ranStudyOf(id)` in the same computed or method that calls `sweepAxes`, so Vue reactivity re-renders the names when the in-memory config changes. The points table headers use the same `nameOf`.
- The cost is one map per study per render, which is negligible.

**Alternatives considered.**
- *Names as they ran only.* This is simpler, but a label edit would need a re-run to show. That is wrong for presentation-only data.
- *Current config only.* Columns removed from the config would lose their labels.

### 6. Sweep section layout
```
:: [☑] 1  [label         ]  __RV8.position              [🗑]     one-target: always open
          [lin v] [start   ] [stop    ] [num  ]
:: [☑] 2  Rload, C1                                     [🗑]     zipped, folded
   [⤢]    list: (1k, 1n), (2k, 2n), (3k, 3n), … 4pts
```
- **Axis number kept.** The sketch omits it, but the parameter grid's axis cells and the "Axis <n>" menu refer to axes by number, so it stays as a small accent-coloured number.
- **Enable toggle.** `<button type="button" role="checkbox" :aria-checked="…" aria-label="Enable axis n">` with `<Icon :name="on ? 'check_box' : 'check_box_outline_blank'"/>`. A native `<button>` gives Tab focus, and Enter and Space both produce a click. `role="checkbox"` with `aria-checked` keeps the screen-reader semantics. The section's `.saxis.off` dimming rule must exempt the toggle (`.saxis-on`) and the fold toggle, as it does today.
- **One-target axes** (including `list`) are always open: the second row is always rendered, and `isOpen`, `newAxes` and the toggle apply only to zipped axes. The issue names lin, log and step. A one-target list is also a single row, so folding it would hide only one input. It is treated like the others.
- **Zipped axes.**
  - The head row shows the targets' display names joined, read-only, with a tooltip listing `label (column)` pairs.
  - The second row starts with the fold toggle, in the column under the enable toggle, using the `expand_content` and `collapse_content` icons already used by the fold toggle.
  - Folded, the toggle is followed by the summary. Open, it is followed by the table, whose column headers stack a label input over the read-only column name.
  - Folding starts closed on load. An axis that becomes zipped in the session (from `assignLine` onto an existing axis) is marked open, through the existing `markNewAxis` mechanism or an equivalent call.
- **Zipped summary.** `axisSummary` for several targets returns `list: (a1, b1), (a2, b2), (a3, b3)[, …] <n>pts`, using `displayValue` for each item. It shows the first 3 rows, matching the one-target list summary, and replaces today's bare `<n>pts`.
- **Label input.** A placeholder of `label`, and `aria-label="Label of <column name>"`. On `change` it calls `setTargetLabel(target, text)`, which trims the text, sets `label` or deletes it when the text is empty, and resets the input's value to the saved one, the same pattern as `setName`. `setTargetName` and `setName` are removed from the editor (`setTargetName` can stay in `sweep.js` if tests use it, but it is not wired up).
- **Column-name text.** `<span class="saxis-col">` carries the clash or unlinked warning class and tooltip that the name input carried, and is followed by the existing "Add parameter" button when the target is unlinked.

### 7. Icons
Add `check_box` and `check_box_outline_blank` (Material Symbols Outlined, weight 400, 24 px, viewBox `0 -960 960 960`) to `icons.js`, taking the path data from the same Material Symbols source as the vendored set. Add them to the credit line in `vendor/VERSION.txt` and to `SPEC_ICONS` in `tests/test_web.py`. The icon-usage test scans only `app.js` and `workspace.js`. Extend it to `editors.js`, so that the Sweep section's icons are checked.

## Risks / Trade-offs

- [Users who relied on typing a column name in the UI lose that ability.] → The config file still supports `name`, existing values are shown and kept, and the docs explain both keys. This is flagged to the user as the main decision.
- [Labels and column names can both be shown, which may confuse users about which is used in files.] → The docs state that files use column names, and tooltips show the column name wherever a label replaces it.
- [A plot's names can disagree with its sidecar after a label edit.] → This is intended: the sidecar records the labels as they ran. Data and keys still agree, because both use column names. The docs say so.
- [An unsaved label edit changes plot names, so a PNG exported before saving carries the unsaved label.] → This is acceptable. A PNG is a picture of the screen as shown.
- [Duplicate labels make two axes look the same in a menu.] → This is allowed, because keys stay distinct. The column name is in each element's tooltip. Uniqueness is not enforced, to keep labels free-form.
- [A screen reader may announce both the button and the checkbox role.] → Use `role="checkbox"` on a `<button>`. The role overrides the button semantics, and this pattern is widely supported. Verify it in the manual check.

## Migration Plan

None is needed. `label` is optional and additive. Configs and sidecars without it behave as before. Older kicadspice versions reject a config that has `label`, because unknown target keys fail validation, so a config that uses labels needs this version or later. This is noted in the docs.

## Open Questions

- **(For the user) New `label` key versus reusing `name`.** This design adds `label` and makes `name` config-file-only, which keeps exports stable. If the user would rather the label *be* the column name (one concept, no schema change, but labels must be unique and valid column names, and relabelling renames data columns), Decisions 1–3 and both spec deltas change.
- **(Minor) Axis number.** The sketch omits it, but the design keeps it for cross-reference with the grid's axis cells. It is easy to drop if the user prefers the sketch exactly.
