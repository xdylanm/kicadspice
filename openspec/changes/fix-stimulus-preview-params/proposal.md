## Why

A stimulus parameter can be written as an expression over `.param` values, such as `SIN({offset} 1 1k)`. The study runs fine, but the stimulus preview fails with ngspice's "Undefined parameter [offset]" (#135). The preview netlist only holds the stimulus's own parameters. It leaves out the `.param` values the study can see: the study's `.param` entries and the netlist's `.param` lines.

## What Changes

- The preview endpoint SHALL accept an optional `params` object, mapping a `.param` name to its value text.
- The preview netlist SHALL define the `params` that the stimulus uses, directly or through other `params`. It SHALL leave out the rest, so an unrelated parameter that ngspice can't evaluate on its own can't break the preview.
- The preview's own internal `.param` names SHALL be ones a user parameter can't collide with.
- When the stimulus uses a parameter that is defined nowhere, the error SHALL name it in plain words, not show ngspice's raw `Formula() error` lines.
- The UI's sparkline and larger preview SHALL send the parameters in scope for the source's study, the same set the expression autocomplete offers. A change to one of those values SHALL refresh the preview.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: the "Stimulus preview" requirement gains the `params` input, the rule for which ones are written, the plain undefined-parameter message, and the UI sending the study's parameters.

## Impact

- `src/kicadspice/preview.py`: `preview_netlist` and `preview_stimulus` take the params. It selects the ones used, renames internal params, and maps the undefined-parameter error.
- `src/kicadspice/web/server.py`: `PreviewBody` gains `params`.
- `src/kicadspice/web/static/stimulus.js`: `usePreview` sends the in-scope parameters and keys its cache on them.
- Tests: `tests/test_preview.py`, `tests/test_web.py` (the existing `{nope}` assertion changes to the new message) and a Node test for the request body.
- The endpoint stays backward compatible: `params` is optional. Nothing changes in the config, the harness, `kicadspice run` or the MCP server.
