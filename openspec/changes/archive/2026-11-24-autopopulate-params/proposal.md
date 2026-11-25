## Why

Source: [#19 Autopopulate params](https://github.com/xdylanm/kicadspice/issues/19)

When a study parameter entry points at a device that carries named params (for example
`XRV1 neta netb netc POT_OJ R=100k POS=0.5`) or at a `.model` card, the user has to retype every
parameter name and its current value by hand. The netlist already holds both; the editor should fill
them in.

## What Changes

- The netlist introspection response gains the parameter **values as written** in the netlist: for
  each component, the named params on its element line; for each top-level model, the params on its
  card (name → text, in card order). The existing `models` field (names only) is unchanged.
- In the study editor, committing a `ref` on a component entry, or a model name on a model entry,
  fills the entry's `params` with that device's or model's params and values from the netlist.
  - Values are copied as written (`100k` stays `100k`, not `1e5`); brace expressions keep their braces.
  - Params the entry already has (name matched case-insensitively) are never overwritten; only
    missing ones are added. Choosing a different ref/model later adds its missing params and removes
    nothing, so values are not lost when switching back.
- Each component/model entry gets a reset button (Material Symbols `restore_page` icon, tooltip "Restore params to netlist values") that replaces
  the entry's params with exactly that part's netlist params and values, clearing leftovers from a
  previous part or added by hand. Ctrl+Z (Cmd+Z) undoes resets, most recent first, while focus is not in
  a text input.
  - Autopopulation is an unsaved edit, does nothing while the netlist is unavailable or the ref/model
    is unknown, and never happens when a config is loaded.

Out of scope (assumptions, can be follow-ups):
- `value`, `dc` and `ac` are not autopopulated.
- Subcircuit default params written only on the `.subckt` definition line are not offered; only the
  params written on the instance line are.
- No change to the CLI or to how parameters are applied.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities
- `web-ui`: netlist introspection also returns component and model parameter values as written; the
  study editor autopopulates component and model entries' `params` from them and offers an undoable reset to those values.

## Impact

- `src/kicadspice/web/projects.py` (`netlist_info`), read via netlistmod only.
- `src/kicadspice/web/static/editors.js` and `index.html` (ref/model commit handling).
- `tests/test_web.py` (uses the existing `clk_pulse` `XRV1 … POT_OJ R=100k POS=0.2` and
  `attenuverters` `__RV1..3` assets).
- `docs/api.md` (response shape), `docs/usage.md` (editor behaviour).
