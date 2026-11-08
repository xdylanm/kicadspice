## Why

A study's `parameters` can override a component's `value` or named `params`, but independent voltage and current sources carry separate DC and AC small-signal values that neither field expresses. Users need to set a source's DC level and AC magnitude per study, using netlistmod's existing `set_dc` / `set_ac` support.

## What Changes

- A `parameters` entry may carry optional `dc` and `ac` keys (strings), e.g. `{"ref": "V1", "dc": "5", "ac": "1"}`. They are applied to the study's private netlist copy via netlistmod. The keys are matched case-insensitively, so `{"ref": "V1", "DC": "5", "AC": "1"}` works equally well.
- Config validation accepts an entry whose only setting is `dc` and/or `ac`; the "needs `value`, `params`, or both" rule becomes "needs at least one of `value`, `params`, `dc`, `ac`". `dc`/`ac` must be non-empty strings (structural only).
- No element-type checking: if the `ref` is not a V or I source, or netlistmod otherwise refuses the edit, the study fails with netlistmod's message (existing error reporting, naming the `ref` and the setting).
- Web UI: parameter rows whose `ref` begins with `V` or `I` show DC and AC inputs, labelled in upper case; other refs do not. An entry with `dc`/`ac` on a non-`V`/`I` ref still shows them, highlighted as a warning so the user can spot and remove them. Existing key spellings are preserved on round-trip; new keys are written lowercase.
- Docs updated (`docs/usage.md`, UI section).

## Capabilities

### New Capabilities

None.

### Modified Capabilities
- `cli-node-voltage`: `parameters` entries gain optional `dc` and `ac`; validation and override-application requirements change accordingly.
- `web-ui`: study editor offers DC/AC fields for `V`/`I` refs only.

## Impact

- `src/kicadspice/cli.py`: `_apply_parameter` and parameters validation.
- `src/kicadspice/web/static/app.js` (and `app.css` if needed): conditional DC/AC inputs.
- `docs/usage.md`, tests (`tests/`), possibly a `tests/assets` project with a V source.
- Depends on netlistmod's `Netlist.set_dc` and `Netlist.set_ac` (present in the installed version). No new dependencies.
