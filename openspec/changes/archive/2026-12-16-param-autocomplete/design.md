## Context

Where a brace expression is accepted today (checked against the validators and specs):

| Field | Validation | Expression? |
|---|---|---|
| Source `DC`, `AC` mag/phase | `harness.py` `_validate_dc`/`_validate_ac` → `is_bare_value` (netlistmod parses `V1 a 0 DC <text>`) | yes: `is_bare_value("{2*n}")` is true |
| Stimulus `params`, PWL `points` | `harness.py` `_is_value` → `is_bare_value` | yes |
| Parameter entries: part `value`/`dc`/`ac`, part and model `params`, `.param` `value` | applied by netlistmod (`cli.py` `_apply_parameter`); spec "`.param` entries" says netlistmod "accepts an expression only in braces" | yes |
| `tran` `tstep`/`tstop`/`tstart`, `ac` `fstart`/`fstop` | `cli.py` `_validate_tran_analysis`/`_validate_ac_analysis` → `is_bare_value`; `spice_number` is `None` for a brace value, so the range checks are skipped | yes; ngspice 47 runs `.tran {ts} {tp}` and `.ac dec 5 {f1} {f2}` (checked) |
| Sweep `values` items | `sweep.py`: "a non-empty single-line string … written to the netlist as given"; parameter-sweeps scenario "Expression values pass through" (`"{2*R}"`) | yes |
| Sweep `start`/`stop`/`step`/`num` | `sweep.py` `_number`: a number or one SPICE number | no |
| `ac` `points`, `variation` | integer / enum | no |
| `simulator.options` settings | simulator-settings spec allows `{tol}` | yes, but config-wide (see Decisions) |

All value inputs are plain `<input>`s with `@input` handlers (sources, stimulus, PWL points, analysis in `app.js`; grid values in `editors.js`) except the sweep editor's, which use `@change` (they commit on blur). The `Combo` component in `editors.js` is a whole-field picker: it filters on the whole text and replaces the whole text on pick, so it cannot be used as is for a token inside an expression, but its list markup, positioning (`fitBox`), keyboard scroll, elided-item tip and CSS (`.combo`, `.combo-list`, `.note`, `.up`) are what this feature needs.

Param names the client already has: `study.parameters` entries with a `param` key, and the netlist endpoint's `param_defs` (top-level `.param` name → value, for the study's sheet; already used by `addStudy` and `paramDefs()` in `editors.js`).

## Goals / Non-Goals

**Goals:**
- One reusable input component for every expression field, with the caret/token logic in a pure, Node-testable module.
- No change to what any field stores or how it validates; picking is equivalent to typing.

**Non-Goals:**
- Built-in ngspice functions (`sqrt`, `max`, `pwr`, …) and operators: a follow-up can add them as a second group of suggestions.
- Expression validation or highlighting of unknown names.
- Simulator options, subcircuit-local or library `.param`s, and names only set by a sweep target that has no grid entry.
- Explicit open (Ctrl+Space) and `}` over-typing.

## Decisions

**1. Pure helper module `static/expr.js` (no Vue).** Like `sweep.js`, it holds plain functions so `tests/` can import it through `_node` (`tests/test_web_family.py`):
- `exprContext(text, caret)` → `{ start, end, prefix } | null`: scan back from the caret; a `}` before any `{` means outside a brace → `null`. Inside, `start` is the start of the run of `[A-Za-z0-9_]` before the caret and `end` the end of that run after the caret. `prefix = text.slice(start, caret)` must be empty or match `^[A-Za-z_][A-Za-z0-9_]*$`, else `null` (so `{2` gives nothing). Return `null` when `prefix` is empty and `text[caret-1] !== "{"` (after an operator or space the list stays closed until a name character is typed).
- `matchNames(names, prefix)` → the `{ name, value }` items whose name starts with `prefix`, case-insensitively, order kept.
- `insertName(text, ctx, name)` → `{ text, caret }`: replace `[start, end)` with `name`; scan forward from the new end: if a `}` comes before a `{` or the end of the text, insert nothing, else insert `}` after the name. `caret` = after the name.
- `paramsInScope(study, paramDefs, exclude)` → `[{ name, value }]`: study `.param` entries (non-blank, trimmed) in order, then netlist names not already present, case-insensitive de-dup keeping first spelling; value = last study entry's value for that name, else the netlist's; `exclude` drops one name (the `.param` entry's own).

*Alternative:* put these in `editors.js`. Rejected: it imports Vue from a browser path, which the Node tests avoid; `family.js`/`sweep.js` set the precedent.

**2. A new `ExprInput` component, sharing list behaviour with `Combo`.** Factor `Combo`'s list-only methods (`activeItem`, `scrollToItem`, `fitBox`, `showTip`, `hideTip`, `hover`, the `active`/`shown` watchers) into a shared mixin (or plain object of methods spread into both) without changing `Combo`'s behaviour. `ExprInput` renders `<span class="combo expr"><input v-bind="$attrs" …>` plus the same `<ul class="combo-list">` markup with `notes` for values, `role="combobox"`, `aria-expanded`, `aria-autocomplete="list"`. `inheritAttrs: false` and `v-bind="$attrs"` on the inner input keep every existing binding (`:value`, `@input`, `@change`, `class`, `placeholder`, `aria-label`, `title`, `disabled`) working unchanged, so each call site is a tag swap plus `:names`.

*Alternative:* extend `Combo` with an "expression mode" prop. Rejected: Combo's filtering, commit and revert semantics are whole-field and are relied on by probe/target/name pickers; a mode flag would thread through every method.
*Alternative:* `<datalist>`. Rejected: it matches the whole value, not a token at the caret.

**3. Evaluation after each `input` event, never on focus.** `ExprInput` listens to the inner input's `input` (after the parent's handler — order does not matter since it only reads `selectionStart` and the value) and recomputes `exprContext`; the list shows when the context exists and `matchNames` is non-empty. `active` resets to -1 (nothing highlighted, as in `Combo`, so Enter after `{2*` never inserts a name by surprise). `click`, `keyup` of ←/→/Home/End without an edit, and `blur` close it.

**4. Keys.** Handled on `keydown` only while the list shows: ↓/↑ move with wrap (`preventDefault`); Enter/Tab with `active >= 0` pick (`preventDefault`, so Tab does not move focus and Enter does not reach parent handlers); Escape closes, `preventDefault` + `stopPropagation` so no surrounding Escape handler (panel, grid) acts. With nothing highlighted, Enter/Tab close the list and fall through. Tab-to-accept differs from `Combo` (where Tab just leaves); it is the usual expression-completion key and only applies when the user has highlighted an item.

**5. Picking as a user edit.** Apply `insertName` with `input.setRangeText(...)`/`setSelectionRange`, then dispatch a bubbling `input` event on the inner input so the parent's `@input` handler stores the text exactly as typed text would. For the sweep editor's `@change` inputs, the browser may not fire `change` on blur for a programmatic value; `ExprInput` therefore remembers the text at focus and, on blur, dispatches `change` itself if the text differs and no native `change` was seen since focus. (Using `document.execCommand("insertText")` would avoid both, but it is deprecated.)

**6. Names come from `provide`/`inject`.** The App provides a function `exprNames(exclude)` built on `paramsInScope(currentStudy, paramDefs, exclude)` using the existing `netlist` ref (which already follows the study's sheet). `ExprInput` injects it; an `exclude` prop is set only on a `.param` entry's value input. This avoids threading a prop through `ParameterGrid` and `SweepEditor`. A `names` prop overrides the injection (for tests or reuse).

**7. Netlist `.param`s are offered.** The netlist's top-level `.param`s are in effect in every study (the study's entries only override or add), and a study that has no `P` entries can still use `{R_base}` from the schematic. Leaving them out would hide the most common names in configs not created by the UI. The study's value is shown when both define a name because it is the one that takes effect.

**8. Simulator options are excluded.** They are config-wide while params differ per study; offering one study's names there would be misleading. Follow-up if wanted (netlist names only).

**9. Layout.** The wrapper `span.combo.expr` takes the input's place in grids (`.sfields`, `.pvalue`, `.stim-grid label`, `.analysis .src`, `.svcell`, `.slist`, `.srange` is not wrapped). CSS: `.combo.expr { display: block; min-width: 0 }` where the input was a grid/flex item, with the existing input rules re-targeted (`.sfields input` already matches the nested input; check `> *` and `:focus` selectors). The suggestion list is the same `.combo-list` with `.note` for the value (elided if long).

## Risks / Trade-offs

- [Sweep value inputs also change in `sweep-param-labels` (PR #86)] → only swap `<input>` for `<ExprInput>` there, after rebasing onto it; no sweep logic changes.
- [Wrapping inputs changes CSS child selectors (`.sfields > *`, `.pcell input`, focus/warn rules)] → task to audit selectors; browser check of each section's layout and warn/focus styles.
- [Synthetic `change` on blur could double-fire if the browser does fire it] → only dispatch when no native `change` was seen since focus; Node can't test this, so the browser check covers a sweep values pick.
- [`setListText` splits on commas, so `{max(n,m)}` in a sweep list breaks] → pre-existing and out of scope; suggestions still work for single names, which is the common case.
- [Long value notes crowd the list] → notes reuse `.note` (float right, muted); the list's max width and elided-item tip already handle long rows.

## Open Questions

- Caret after pick: inside the braces (chosen, so `{n` → pick → `{n|}` lets `*2` follow). If the user prefers the caret after `}`, only `insertName`'s returned caret changes.
- Tab accepting a highlighted suggestion (chosen) versus Tab always moving focus as in `Combo`.
