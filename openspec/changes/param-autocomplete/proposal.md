## Why

A study's `.param` variables are used by writing them in brace expressions (`{n}`, `{2*R_base}`) in value fields, but the user has to remember and type each name exactly. Offering the names in scope as soon as `{` is typed in a field that accepts an expression makes them easy to find and avoids typos that only show up as a simulator error.

Source: https://github.com/xdylanm/kicadspice/issues/70

## What Changes

- In every config-panel field whose value may be a SPICE brace expression, typing `{` opens a suggestion list of the `.param` names in scope for the study, each with its value as a muted note. Typing an identifier inside an unclosed `{…}` filters the list by prefix (case-insensitive).
- Picking a name replaces the partial name at the caret with it and adds a closing `}` when the expression has none after the caret. The caret stays right after the name, so the expression can be continued (`{n*2}`).
- Keyboard handling follows the existing suggestion combo: ↓/↑ highlight, Enter or Tab picks the highlighted name, Escape closes the list without changing the text. Typing a character that cannot continue a name closes the list.
- Names offered: the study's `.param` entries (kind `P` in the parameter grid) and the top-level `.param` definitions of the study's netlist, without duplicates. A `.param` entry's own value field leaves out its own name.
- Fields in scope: harness source DC, AC magnitude and phase, stimulus parameters and PWL points; parameter grid value inputs (part `value`/`dc`/`ac`, part and model params, `.param` values); `tran` `tstep`/`tstop`/`tstart` and `ac` `fstart`/`fstop`; sweep `values` (the list field and the zipped value cells). Fields that take names, numbers only or settings outside the study (net, ref, param names, sweep `start`/`stop`/`step`/`num`, `points`, simulator options) get no suggestions.
- No server or config format changes. Built-in ngspice functions are not offered (follow-up).

## Capabilities

### New Capabilities

### Modified Capabilities
- `web-ui`: adds the requirement "Parameter autocomplete in expression fields".

## Impact

- `src/kicadspice/web/static/`: a new pure module `expr.js` (caret context, filtering, insertion), a new `ExprInput` component in `editors.js` sharing the suggestion-list behaviour with `Combo`, and its use in the value inputs of `app.js` (sources, stimulus, analysis) and `editors.js` (parameter grid, sweep editor). `app.css` for the wrapper's layout.
- The param names in scope come from data the client already has (`study.parameters` and the netlist endpoint's `param_defs`); no API change.
- Tests: Node tests of `expr.js`; existing web tests unchanged.
- `docs/usage.md`: a short note on the suggestions.
- Sweep editor value inputs are also touched by `sweep-param-labels` (PR #86); this change only swaps their `<input>` for `ExprInput` and is applied after rebasing onto it.
