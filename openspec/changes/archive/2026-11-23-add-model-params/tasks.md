## 1. Config validation

- [x] 1.1 In `src/kicadspice/cli.py` `validate_config`, accept a model entry (non-empty string `model` plus a well-formed `params`). Reject an entry that has both `ref` and `model`, a `model` entry with `value` or `dc`/`ac` in any case, and a `model` entry with no `params` or an empty one. Leave the component-entry checks and messages unchanged. Verify with new parametrized tests in `tests/test_cli.py`: each malformed case fails before any study runs, with the "malformed 'parameters' entry" diagnostic. `{"model": "__NOPE", "params": {"anything": "1"}}` passes validation. Existing parameter tests still pass.

## 2. Applying model entries

- [x] 2.1 In `_apply_parameter`, apply a model entry's `params` in order with `Netlist.set_model_param`. Wrap `SpiceNetlistError` as `Cannot set parameter {name!r}={setting!r} on model {model!r}: {error}`. Verify with unit tests on the prepared netlist text of `tests/assets/attenuverters/attenuverters.cir` (no simulator needed):
  - `position` becomes `0.2` on `__RV1` only;
  - `__rv1` matches `__RV1`;
  - an unlisted name is appended;
  - a model entry and a component entry are applied in order;
  - `__RV9` and `position="abc def"` raise errors naming the model, the parameter (where applicable) and netlistmod's reason.
- [x] 2.2 Add `tests/assets/attenuverters/attenuverters.json`. It declares harness sources (+12V, -12V rails; DC inputs on `/XA`, `/XB`, `/XC`) and two `op` studies probing `/YA`: one nominal, one with `{"model": "__RV1", "params": {"position": "0.2"}}`. Add a `needs_sim` test that runs this config on a `localized_project` copy. Verify that both studies succeed, that their `/YA` values differ, and that the asset `.cir` on disk is unchanged.
- [x] 2.3 Add a `needs_sim` isolation test: one study whose model entry names `__RV9` and one valid study. Verify that the first reports an error naming `__RV9`, the second reports results, and the exit status is nonzero.

## 3. Netlist introspection

- [x] 3.1 In `src/kicadspice/web/projects.py` `netlist_info`, add `models`: `{name as written: [param names in card order, de-duplicated case-insensitively]}`, built from `Netlist.models`. Verify with `tests/test_web.py` tests: for an `attenuverters` root, `__RV1`, `__RV2` and `__RV3` each list `["r", "position"]`; `basic_R_divider` gives `{}`; the unavailable response is unchanged.
- [x] 3.2 Add a `tests/test_web.py` test that saves and reloads a config through the API with a study containing `{"model": "__RV1", "params": {"position": "0.2"}}`. Verify that the save succeeds and the entry round-trips unchanged.

## 4. Web UI

- [x] 4.1 In `src/kicadspice/web/static/editors.js`, add:
  - `models` (computed from `netlist.models`, `{}` when unavailable);
  - `isModelEntry`;
  - `addModelParameter` (pushes `{model: ""}`);
  - `modelOptions(index)`: model names minus those used by other model entries, case-insensitive;
  - `paramNameOptions(parameter, name)`: the entry's model's params, looked up case-insensitively, minus the entry's other param names.

  Make `refOptions` ignore model entries. Export the new functions. Verify the option functions with a throwaway node check outside the repo, e.g.:
  - with entries `[{model:"__RV2"}, {model:"__RV1", params:{position:"0.2", "":""}}]`, `modelOptions(1)` → `["__RV1","__RV3"]`;
  - `paramNameOptions` for the second entry's `""` row → `["r"]`.
- [x] 4.2 In `src/kicadspice/web/static/app.js`, render a model entry with:
  - a `Combo` for `model` (placeholder e.g. `model (e.g. __RV1)`);
  - Remove and **+ param** buttons;
  - kv rows whose name is a `Combo` (`commit-on-blur` → `renameParam`) offering `paramNameOptions`;
  - no value/DC/AC inputs.

  Add a **+ Add model parameter** button next to **+ Add parameter**. Leave component-entry markup unchanged. Verify in the browser (`kicadspice serve` on a root containing `attenuverters`):
  - the Add model parameter scenario saves `{"model": "__RV1", "params": {"position": "0.2"}}`;
  - suggestions exclude used models and names;
  - a typed `tc1` is saved;
  - a loaded model entry survives an unrelated edit and save;
  - component entries behave as before.

## 5. Docs and regression

- [x] 5.1 In `docs/usage.md` "Parameter Overrides", add a short model-entry example (pot wiper `position` on `__RV1`). Note that a model entry takes only `params`, that unlisted names are added, that only top-level models in the exported netlist can be targeted, and that editing a model shared by several elements affects all of them. In the "Web UI" section, mention **+ Add model parameter**. In `docs/api.md`, add `models` to the `GET /api/projects/netlist` row with a one-line description. Verify the docs read correctly and match the implemented shapes.
- [x] 5.2 Run the full suite (`NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice pytest -q --no-header --tb=short -rfE --disable-warnings`). Verify that it passes and that the new simulation tests run rather than skip.
