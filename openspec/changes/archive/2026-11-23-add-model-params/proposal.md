## Why

KiCad exports built-in devices such as the potentiometer as a top-level `.model` card (`.model __RV1 potentiometer( r=100k position=0.5 )`) used by an XSPICE `A` element (`ARV1 … __RV1`). A code-model element takes no parameters on its own line, so a study cannot set a pot's wiper `position` today: a `parameters` entry on `ARV1` is rejected by the netlist editing layer. Studies need to be able to target a model and set its parameters.

Source: https://github.com/xdylanm/kicadspice/issues/31

## What Changes

- A study `parameters` entry may name a `model` instead of a `ref`: `{"model": "__RV1", "params": {"position": "0.2"}}`. Each entry names exactly one of `ref` or `model`. A `model` entry takes only `params`. Each param is set on that model's `.model` card in the study's private netlist copy, or added to the card if the card doesn't have it. Any parameter name is allowed.
- Config validation (structural only) rejects an entry that has both `ref` and `model` or neither, and a `model` entry that has `value`, `dc` or `ac`, or lacks a well-formed `params`.
- An unknown model, or a setting the netlist editing layer refuses, fails only that study. The error names the model and parameter.
- The web server's netlist information gains `models`: each top-level model name mapped to the parameter names on its card.
- The web UI gets a **+ Add model parameter** button. A model entry's target picker offers the netlist's model names. Its parameter-name picker offers the chosen model's known parameters. Both pickers accept any text. Component entries are unchanged.
- New test asset `tests/assets/attenuverters/`: a KiCad project with three potentiometer-based attenuverter stages, using `TL074_OJ` from `jellybean.lib`.

Not breaking: existing `ref` entries and configs behave exactly as before.

Out of scope:
- Models defined in included libraries (e.g. `jellybean.lib`) or inside subcircuits. Only top-level `.model` cards in the exported netlist are editable.
- Parameter-name suggestions for component refs.
- Validating model parameter names or values.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `cli-node-voltage`: `parameters` entries can target a model (a new requirement for model parameter overrides). The rules for component overrides, config validation and per-study failure isolation are extended to cover `model` entries.
- `web-ui`: netlist introspection lists models and their parameter names. The study editor can add and edit model parameter entries.

## Impact

- `src/kicadspice/cli.py`: config validation and `_apply_parameter`. Model edits go through netlistmod's model-parameter editing, so kicadspice does no netlist parsing.
- `src/kicadspice/web/projects.py`: `netlist_info` adds `models`.
- `src/kicadspice/web/static/editors.js`, `app.js`: the model entry editor.
- Tests: `tests/test_cli.py`, `tests/test_web.py`, and the new asset `tests/assets/attenuverters/` with a study config.
- Docs: `docs/usage.md` (config example), `docs/api.md` (netlist `models` field).
- No new dependencies. netlistmod 0.9 already provides model listing and model-parameter editing.
