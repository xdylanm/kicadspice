## 0. Branch

- [x] 0.1 Rebase `feat/param-autocomplete` onto `main` after `sweep-param-labels` (PR #86) merges, commit this proposal, and verify `openspec validate param-autocomplete --strict` passes.

## 1. Pure helpers (`static/expr.js`)

- [x] 1.1 Add `exprContext(text, caret)` (design decision 1). Verify with Node tests in a new `tests/test_web_expr.py` (using `_node(tmp_path, body, module="expr.js")` from `tests/test_web_family.py`):
  - `"{"` caret 1 → prefix `""`; `"{n"` caret 2 → prefix `"n"`;
  - `"{2*"` → `null`; `"{2*m"` → prefix `"m"`; `"{2"` → `null`; `"{ "` → `null`;
  - `"{n}"` caret 3 → `null`; `"5"` → `null`; `"{a} + {b"` caret at end → prefix `"b"`;
  - caret mid-name in `"{nx*2}"` after `n` → `start` 1, `end` 3, prefix `"n"`.
- [x] 1.2 Add `matchNames(names, prefix)`. Verify with Node tests: case-insensitive prefix (`r` matches `R_base`), order kept, empty prefix returns all.
- [x] 1.3 Add `insertName(text, ctx, name)`. Verify with Node tests for the spec scenarios: `"{"` + `n` → `"{n}"` caret 2; `"{2*m"` + `m` → `"{2*m}"`; `"{*2}"` with caret after `{` + `m` → `"{m*2}"` (no extra `}`); `"{nx*2}"` mid-name + `m` → `"{m*2}"`; `"{a"` before `" {b}"` → `"{a} {b}"` (a later `{` means this brace is unclosed).
- [x] 1.4 Add `paramsInScope(study, paramDefs, exclude)`. Verify with Node tests: study entries first in order then netlist-only names; case-insensitive de-dup with first spelling; study value wins (last entry of a repeated name); blank names skipped; `exclude` drops the name; missing `parameters` or `paramDefs` handled.

## 2. Component (`static/editors.js`, `static/app.css`)

- [x] 2.1 Factor `Combo`'s list behaviour (`activeItem`, `scrollToItem`, `fitBox`, `showTip`, `hideTip`, `hover`, the `active`/`shown` watchers) into a shared piece used by `Combo`, with no behaviour change. Verify the existing web tests pass and, in the browser check, that a probe and a target picker still open, scroll, flip upwards and show the elided-item tip.
- [x] 2.2 Add `ExprInput` (design decisions 2–6): `inheritAttrs: false`, inner `<input v-bind="$attrs">`, the list with value notes, evaluation after `input`, closing on caret moves/click/blur, keys (↓/↑ wrap, Enter/Tab pick only with a highlight, Escape closes and stops propagation), pick via `setRangeText` + a bubbling `input` event, the blur `change` fallback, `names`/`exclude` props and the injected `exprNames`. ARIA: `role="combobox"`, `aria-expanded`, `aria-autocomplete="list"`. Verify in the browser check (5.1).
- [x] 2.3 Provide `exprNames(exclude)` from the App, built on `paramsInScope` with the current study and the netlist's `param_defs`. Verify in the browser check that names follow the selected study and its sheet.
- [x] 2.4 CSS for `.combo.expr` in each container (`.sfields`, `.pvalue`, `.stim-grid label`, `.pwl-row`, `.analysis .src`, `.slist`, `.svcell`), auditing `> *`, `input`, `:focus` and `.warn` selectors that targeted the bare input. Verify in the browser check that each section's layout, focus ring and warn highlight look unchanged.

## 3. Wiring

- [x] 3.1 `app.js`: use `ExprInput` for the source DC, AC mag and AC phase, stimulus params (positional and PWL named), PWL point time and value, `tran` `tstep`/`tstop`/`tstart` and `ac` `fstart`/`fstop`; register the component. Leave names, nets, `points` and simulator options as they are. Verify the existing web tests pass.
- [x] 3.2 `editors.js` `ParameterGrid`: use `ExprInput` for the value input and the AC mag/phase inputs, with `exclude` set to the entry's name on a `.param` entry's line. Verify the existing web tests pass.
- [x] 3.3 `editors.js` `SweepEditor` (as it is after the rebase): use `ExprInput` for the values list input and the zipped value cells only; leave `start`/`stop`/`step`/`num` and column names as plain inputs. Verify the existing sweep web tests pass.

## 4. Docs

- [x] 4.1 `docs/usage.md`, Web UI section: a short paragraph with the issue's example (params `n`, `m`; type `{` in a DC field; pick `n` → `{n}`), the fields that offer suggestions, the keys, and that netlist `.param`s are included. Verify the text matches the spec.

## 5. Check

- [x] 5.1 Browser check (orchestrator) on a project with netlist `.param`s (e.g. `param_divider` or `sallen_key_param`), a study with `P` entries `n` = `1` and `m` = `2`:
  - `{` in a source DC → `n`, `m` with notes; ↓ Enter → `{n}`, caret before `}`, unsaved edit shown;
  - `{2*` closes the list, `m` reopens it; Tab picks;
  - caret mid-expression replace without a second `}`;
  - Escape closes without changing text and does not trigger any other Escape action;
  - netlist-only names offered after study names; a `.param` value input leaves out its own name;
  - stimulus param, PWL point, `tstop`, `fstart`, a grid value, a model param, a sweep values list and a zipped cell (the sweep pick is saved after blur);
  - no list in a source name, net, ref, sweep `start` or simulator option;
  - list placement near the panel's bottom/right edges, and Combo pickers unchanged (2.1);
  - light and dark themes.
- [x] 5.2 Run the full test suite (`NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice pytest`) and `openspec validate param-autocomplete --strict`; both pass.
