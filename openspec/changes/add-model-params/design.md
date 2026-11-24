## Context

See proposal.md for motivation.

Current state:
- `cli.validate_config` checks each `parameters` entry structurally (`ref` required).
- `cli._apply_parameter` applies `value`, then `dc`/`ac`, then `params`. Params go through `set_instance_param` on an `X` line and `set_param` on any other line.
- `web/projects.netlist_info` returns `nets`, `components` and `currents`.
- In the UI, `editors.js` (`useStudyEditors`) holds the parameter-editing logic and `app.js` holds the markup. The `Combo` component provides the type-or-pick suggestion lists.

netlistmod 0.9 already provides what this change needs. Each was checked against the issue's netlist:
- `Netlist.models` maps each *folded* top-level model name to a tuple of `ModelStatement`s. Each statement has `.name` (as written) and `.params`, a tuple of `ParamAssignment`s with `.name`.
- `Netlist.set_model_param(model, name, value)` sets a parameter or appends `name=value` inside the card's parentheses. The model name match is case-insensitive.
- `set_model_param` raises `EditError` (a `SpiceNetlistError`) for `no model \`__RV9\` in top level` and for a value that doesn't re-parse.
- `set_param` on a code-model `A` line raises an `EditError` telling the caller to use `set_model_param`.

## Goals / Non-Goals

**Goals:**
- Model entries are a second kind of `parameters` entry. They share the ordering, the per-study private copy, the error wrapping and the failure isolation of component entries.
- The UI gives model and parameter-name suggestions from netlistmod's view of the netlist, with free text always allowed.

**Non-Goals:**
- Resolving a code-model element (`ARV1`) to its model automatically. The user targets the model by name.
- Editing models in `.include`d libraries or inside `.subckt` scopes (netlistmod's `scope=` argument isn't used).
- Shared-model side effects: if two elements use one model, editing that model affects both. This is SPICE semantics and is documented, not prevented.

## Decisions

1. **A separate `model` key, not overloading `ref`.** An entry is a model entry when it has a `model` key. `ref` and `model` are mutually exclusive. This keeps validation structural, so a validation error can name exactly what's wrong without loading the netlist. It also avoids ambiguity between element and model names. *Alternative:* look up `ref` as an element first, then as a model. Rejected because it's implicit, and validation can't tell what the entry means. (Agreed with the user.)

2. **Validation.** `validate_config` branches on the presence of `model`:
   - A model entry needs a non-empty string `model` and a well-formed `params`, using the same checks as today.
   - It must not have `ref`, `value`, or `dc`/`ac` in any case.
   - The existing component checks are otherwise unchanged. A missing `ref` on an entry without `model` reports the same message as today.

   Error messages reuse the existing "malformed 'parameters' entry at index N" prefix.

3. **Execution.** `_apply_parameter` dispatches model entries to a small helper. The helper calls `netlist.set_model_param(model, name, setting)` for each param in order. It wraps `SpiceNetlistError` as `Cannot set parameter {name!r}={setting!r} on model {model!r}: {error}`, which mirrors the component wording and leaves netlistmod's reason unaltered. A model entry's `params` has at least one item, so an unknown model always surfaces as netlistmod's "no model" error. No extra existence check is needed in kicadspice.

4. **Introspection shape.** `netlist_info` adds `"models": {<name as written>: [<param names as written>, ...]}`, built from `netlist.models.values()`. For each folded name:
   - The key is the first statement's `.name`.
   - The value lists the parameter names in card order, across all statements for that name, de-duplicated case-insensitively with the first spelling kept.

   Using a dict keyed by display name keeps the UI lookup simple. This is attribute access on netlistmod objects, not parsing. *Alternative:* a list of `{name, params}` objects. Not needed, since the UI never relies on order.

5. **UI.**
   - **Data shape.** A model entry is `{model: "", params?: {...}}`. The **+ Add model parameter** button pushes `{model: ""}`. `isModelEntry(p)` is `"model" in p`.
   - **Template.** In the Parameters loop, a model entry renders:
     - a `Combo` for `model` (`modelOptions(i)`: the netlist's model names minus those used by *other* model entries, compared case-insensitively);
     - a Remove button and a **+ param** button;
     - kv rows whose name input is a `Combo` with `paramNameOptions(p, name)`: the selected model's params (looked up case-insensitively) minus names already on the entry other than this row's own, with `commit-on-blur` calling `renameParam`.

     Component entries keep today's markup exactly.
   - **Excluding refs.** `refOptions` must ignore model entries, since they have no `ref`.
   - **Netlist unavailable.** `models` is empty (`{}`) when the netlist is unavailable, so the pickers offer nothing and free text still works.

   The existing `addParam`, `renameParam` and `removeParam` work unchanged on model entries.

6. **Test asset.** `tests/assets/attenuverters/` holds the user's KiCad project. Its `.cir` uses `.include "jellybean.lib"`, and simulation tests copy it with `tests/support.localized_project` (as for `clk_pulse`).
   - The netlist has no sources, so `attenuverters.json` and the tests declare harness sources: +12V and -12V rails, plus a DC input on `/XA` (and on `/XB` and `/XC` so no input floats).
   - The simulation test probes `/YA` in an `op` study at nominal and at `position=0.2` on `__RV1`, and asserts that the two results differ. It doesn't assert circuit-specific values, so the test doesn't depend on the attenuverter's gain law.
   - It is marked `needs_sim` (it uses `TL074_OJ`, which needs ngspice 47).

## Risks / Trade-offs

- [A model shared by several elements changes all of them] → Document in `docs/usage.md`. KiCad emits one `__<ref>` model per pot, so this rarely matters for the issue's case.
- [Netlist re-export renames or renumbers a pot (`__RV1` → `__RV4`)] → Same documented limitation as component annotations. The error names the missing model.
- [UI can't be unit-tested (no JS test runner in the repo)] → Keep the UI logic in small pure functions in `editors.js`, check them with a throwaway node script outside the repo, and verify the flows in the browser, as in earlier UI changes. The config round-trip is covered by a server test.
