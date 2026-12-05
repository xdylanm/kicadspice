## Why

Parameters take the most height in the config panel, and the layout wastes it. Each entry is a bordered box with a target row, a value/DC/AC row and one row per param, so `XRV1: pos=0` takes three lines. The three entry kinds (part, model, `.param`) each have their own layout and their own add button. Entries also can't be reordered (#52), though their order matters: later entries apply after earlier ones.

This is change 3 of the four-part config panel redesign, after `section-chrome` and `probe-tables`. It uses option A from the explore session: a flat grid with one line per setting, as a sibling of the probe tables.

## What Changes

- **Grid layout.** The Parameters section becomes one grid with the columns *handle | kind | target | setting = value | remove*.
  - Every setting is one line, and an entry's target shows only on its first line.
  - `XRV1: pos=0` takes one line.
  - There are no bordered boxes, only thin separators between entries. Text is 12px, like the probe tables.
- **value, dc and ac become setting names.** On a part entry, they are settings like any named param.
  - The setting picker offers `value` for parts other than V/I, `dc` and `ac` for V/I parts, and the part's netlist param names.
  - Settings show in the order they're applied: `value`, `dc`, `ac`, then params in order.
  - An `ac` line holds a magnitude and a phase (`ac = 1 ∠ 90`).
  - The current warnings are kept, now on the affected line: a stored `value` on a V/I part, `dc`/`ac` on a part that isn't a source, and a blank name or setting.
- **Kind badges.** Every entry shows a fixed-width badge: `E` (element/part ref), `M` (model) or `P` (`.param`), each with a tooltip.
  - The badge is a small picker for changing the entry's kind.
  - A kind is disabled when switching to it would drop one of the entry's settings.
  - When the netlist says the target is another kind, the entry is highlighted as a warning.
- **One add row.** The three **+ Add …** buttons are replaced by a blank row at the bottom of the grid.
  - Its target picker offers one combined list of the netlist's unused part refs, models and `.param` names, each labelled with its kind.
  - Picking a suggestion creates an entry of that kind. Typed text creates the kind the netlist resolves it to, or `P` when it matches nothing.
  - Autopopulation and the `.param` value fill-in work as they do today.
- **Adding settings.** While focus is inside a part or model entry, a blank "+ param" line shows under it. The **+ param** buttons go away.
- **Entry actions.** The entry's reset (`restore_page`) and delete (`delete`) buttons show at the right of its target cell while the entry is hovered or has focus. They stay in the tab order.
- **Reordering entries (#52).**
  - Each entry has a drag handle (`drag_indicator`). Dragging it shows a horizontal bar where the entry will drop.
  - With focus on the handle, ArrowUp and ArrowDown move the entry one place.
  - Settings within an entry are not reorderable.
- **Empty value, dc and ac.** Clearing one of these keeps its line, highlighted as missing a setting, instead of removing it while you type. An empty `value`, `dc` or `ac` on a part entry is omitted when saving, so the saved config is the same as clearing gives today.

The config format, CLI, copy-parameters and the reset undo history don't change. The server's netlist info gains one field, each component's value, so a new part entry can start with it.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`:
  - modifies "Netlist introspection for pickers" to also return component values;
  - adds the requirements "Parameter grid", "Parameter entry kinds" and "Reordering parameter entries";
  - modifies "Editing and running op and tran studies", "Model parameter editing", "Parameter autopopulation", ".param entry editing", "AC values on parts and sources" and "Material Symbols icons for icon-only controls", which reference the removed add buttons, the value/DC/AC inputs and the param rows.

## Impact

- `src/kicadspice/web/projects.py`: the netlist info also returns each component's value as written (`values`), so a new part entry can start with it. `docs/api.md` documents the field.
- `src/kicadspice/web/static/app.js`: the parameters template is replaced by a `ParameterGrid`, and the three add buttons are removed.
- `src/kicadspice/web/static/editors.js`:
  - pure helpers for the grid's lines (listing settings, rename, set, add, remove, the kind each name resolves to, the allowed kinds, converting an entry's kind, moving an entry);
  - the `ParameterGrid` component;
  - an optional `notes` prop on Combo, for labelling each suggestion's kind;
  - `withoutBlankParameters` also drops empty `value`/`dc`/`ac` on part entries.
- `src/kicadspice/web/static/app.css`: grid, badge, drag bar and hover-action styles. The `.param` box styles stay, because the harness sources still use them.
- `tests/test_web.py`: replaces the param template tests, and adds Node tests for the helpers.
- `docs/usage.md`: the Parameters part of the web UI walkthrough.
- No new icons: `drag_indicator`, `restore_page`, `delete` and `remove` are already vendored.
