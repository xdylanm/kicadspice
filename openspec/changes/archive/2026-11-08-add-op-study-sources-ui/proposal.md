## Why

A schematic should describe the circuit that is fabricated, not the bench around it. Supply rails and other test stimulus belong in a study's test harness, so users mark simulation-only sources "excluded from simulation" in KiCad. The backend already runs `sources` on `op` studies through a generated harness netlist, but the web UI cannot create or edit them, so an `op` study on such a schematic cannot be set up from the browser.

## What Changes

- Web UI: the `op` study editor gains a **Test harness sources** group. Each row has a name, a positive net, a negative net (default `GND`) and a DC value, and can be added or removed. Nets use the netlist's net names as suggestions and accept any text.
- Web UI: a **Copy sources from…** action lists the other studies that have sources and **merges** the chosen study's sources into the current one. If names clash, the user chooses once for that copy: skip, overwrite, or keep both (the copy gets a `_copy1`, then `_copy2`, … suffix).
- Web UI warnings (highlight and tooltip, never blocking): a source net absent from the netlist (`GND` and `0` exempt, case-insensitive); a source name whose `V<name>` clashes with a netlist designator. Neither warning is shown when the netlist is unavailable.
- Web UI: a source carrying a `stimulus` shows a read-only badge (`SIN`/`PULSE`); the stimulus is preserved on save and carried along by copy. The UI does not edit stimulus.
- The UI writes the `DC` key as spelled in the schema and preserves an existing spelling; it does not rewrite numeric `DC` values unless the user edits them.
- Harness `DC` accepts a JSON number **or** a non-empty string holding a SPICE value (e.g. `"450m"`). Strings are validated through netlistmod; numbers behave as before.

No `sources` schema change otherwise, and no changes to studies of other types (still read-only).

## Capabilities

### New Capabilities

None.

### Modified Capabilities
- `web-ui`: "Study editing" gains sources editing, copy-with-merge, the warnings and the stimulus badge.
- `study-test-harness`: "Harness source declaration" allows a SPICE-value string for `DC`; sources are confirmed to apply to `op` studies.

## Impact

- `src/kicadspice/harness.py`: `DC` validation (netlistmod-based check for strings) and rendering.
- `src/kicadspice/web/static/app.js`, `app.css`: sources group, copy dialog, warnings.
- `src/kicadspice/web/projects.py`: only if net/designator data for the pickers needs reshaping (netlist introspection already exists).
- `docs/usage.md`, tests under `tests/` (harness validation, server round-trip, UI behavior).
- Depends on netlistmod's parser for string validation (already a dependency). No new dependencies.
