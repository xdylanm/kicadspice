## 1. Preview netlist

- [x] 1.1 In `src/kicadspice/preview.py`, rename the preview's internal params (`p_<name>`, `p_tlast`, `p_w`, `kw`, `ks`) to the reserved prefix `kicadspice_preview_`. Update the window and step expressions from `STIMULUS_FUNCTIONS` (`function.window`/`function.step` in `harness.py`) so they refer to the new names.
- [x] 1.2 Add a helper that, given the rendered source text (function text and DC) and a `params` mapping, returns the entries reached transitively by identifier. Match case-insensitively and keep the first spelling.
- [x] 1.3 `preview_netlist(stimulus, dc, params=None)` writes the reached entries as `.param name=value` lines before the internal params. `preview_stimulus(..., params=None)` passes them through.
- [x] 1.4 Reject (`PreviewError`) a `params` name that starts with the reserved prefix, and a value holding a newline.
- [x] 1.5 On an ngspice failure, map the first `Undefined parameter [name]` that is not internal to "Parameter '<name>' is not defined in this study or its netlist.", using the user's spelling. Otherwise keep `_first_error`.

## 2. Endpoint

- [x] 2.1 `PreviewBody` in `src/kicadspice/web/server.py` gains `params: dict[str, str] | None = None`. The endpoint passes it to `preview_stimulus`.

## 3. Browser

- [x] 3.1 In `src/kicadspice/web/static/stimulus.js`, `usePreview` injects `exprNames` (default `() => []`) and adds `params` (`{name: value}`, blank values skipped) to the request body and cache key. Check that the provider in `app.js` reaches both `StimulusSparkline` and `StimulusPreview`, including read-only study views. Add a provider there if one is missing.

## 4. Tests

- [x] 4.1 `tests/test_preview.py`: a stimulus using a param; a chain (`offset={base*2}`, `base=0.25`) centred on 0.5; DC using a param; an unused param that can't be evaluated is ignored; case-insensitive match; a user param named `p_vo` or `kw` doesn't clash; the reserved prefix and a newline are rejected; and the undefined-name message.
- [x] 4.2 `tests/test_web.py`: the endpoint with `params` succeeds, a non-object `params` gets a 422, and the existing `{nope}` assertion expects the new message.
- [x] 4.3 A Node test (following `tests/test_web_expr.py` / `_node`) showing that the preview request body carries the in-scope params and that a param change changes the cache key.
- [x] 4.4 (suite run; browser check done on a scratch project: `{n*0.25}` previews -0.5 V to 1.5 V, an edit redraws, `{nope}` shows the plain message) Run the full suite (the split command from the earlier sessions). Check by hand in the browser: a study with `.param offset` and `SIN({offset} 1 1k)` previews, and editing `offset` redraws the preview.

## 5. Docs

- [x] 5.1 `CHANGELOG.md`: a Fixed entry for #135.
