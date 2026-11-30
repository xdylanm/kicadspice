## Why

A study can override component values, instance parameters and model parameters, but not SPICE's top-level `.param` variables. A circuit written in terms of variables, such as `R1 n1 n2 {n*R_base}`, can't be driven from a study, and a study can't add a variable for its own overrides to use (issue [#49](https://github.com/xdylanm/kicadspice/issues/49)).

## What Changes

- **`.param` entries in a study.** A study's `parameters` list accepts a third kind of entry, `{"param": "<name>", "value": "<value>"}`:
  ```json
  "parameters": [
    {"param": "R_base", "value": "10k"},
    {"param": "n", "value": "2"},
    {"ref": "R1", "value": "{n*R_base}"}
  ]
  ```
  - Entries apply in list order to the study's private netlist copy, alongside component and model entries. Harness netlists get them too.
  - If the netlist already defines a top-level `.param` with that name (case-insensitive), its value is replaced and no duplicate line is added.
  - Otherwise a new `.param` line is added: after the last top-level `.param`, or, when there is none, right after the title line at the top of the netlist.
  - netlistmod makes the edit. kicadspice does not parse the netlist itself.
- **Structural validation only.**
  - `param` and `value` must be non-empty strings.
  - A `.param` entry cannot also have `ref`, `model`, `params`, `dc` or `ac`.
  - netlistmod decides whether a value is valid. A value it refuses fails only that study, with an error that names the param and includes netlistmod's reason unchanged.
  - A value that makes the simulation fail (for example an undefined name) fails only that study, with ngspice's output.
- **Netlist introspection.** `GET /api/projects/netlist` also returns the netlist's top-level `.param` definitions, as a map of name to value text.
- **New studies start with the netlist's `.param` values.** A study added in the UI, and the starter study in a newly created config, gets one `.param` entry per top-level netlist `.param`, set to its netlist value. Existing studies are never changed, and loading a config adds nothing. A schematic doesn't need `.param` lines; this only helps schematics that already have them.
- **Web UI.**
  - The Parameters section gets a **+ Add .param** button.
  - A `.param` entry has a name picker that suggests the netlist's `.param` names, minus those used by the study's other `.param` entries, plus a value input and a Remove control.
  - Committing a name the netlist defines fills an empty value with the netlist's value.
  - A reset button puts the netlist's value back. The existing Ctrl+Z reset undo covers it.
  - The entry is saved in the study config like any other parameters entry.

### Out of scope

- `.param` lists shared by every study in a config.
- `.param` inside subcircuits, or in included libraries.
- LTspice `.step param`, and parameter sweeps.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `cli-node-voltage`:
  - a new "Per-study `.param` overrides" requirement;
  - config validation accepts and checks `.param` entries;
  - failure isolation covers `.param` entries.
- `web-ui`:
  - netlist introspection returns top-level `.param` definitions;
  - a new requirement for editing `.param` entries (add, suggestions, filling in the value, reset, starting new studies with the netlist's values);
  - a newly created config's starter study includes the netlist's `.param` entries.

## Impact

- **Python:**
  - `src/kicadspice/cli.py`: validating and applying `.param` entries;
  - `src/kicadspice/web/projects.py`: adds `param_defs` to `netlist_info`, and `create_config` starts its study with the netlist's `.param` entries.
- **Browser:** `src/kicadspice/web/static/editors.js` and `app.js`: the `.param` entry kind, its suggestions, filling in the value, reset, and starting new studies in `addStudy` with the netlist's values.
- **Tests:**
  - `tests/test_cli.py` (validation, applying entries, failure isolation, an ngspice simulation) and `tests/test_web.py` (netlist info, config round trip);
  - a new `tests/assets/param_divider` KiCad project whose netlist uses `.param` expressions (op tests);
  - a new `tests/assets/sallen_key_param` KiCad project: the Sallen-Key low-pass written with `R`, `C`, `m`, `n` [after Levido](https://circuitcellar.com/resources/quickbits/sallen-n-key-filter/), for AC tests where f0 stays fixed and Q follows m and n.
- **Docs:** `docs/usage.md` (Parameter Overrides) and `docs/api.md` (the `param_defs` field).
- **Dependencies:** none new. netlistmod 0.9's `Netlist.params.set` handles both replacing and adding a top-level parameter.
