## 1. Config validation

- [x] 1.1 Add the compatibility table, either `COMPAT_DIALECTS` with labels and the derived accepted set, or a small `simulator.py`, together with `validate_simulator`. Call it from `validate_config` (D3). Verify with unit tests in a new `tests/test_simulator_settings.py` that cover each spec scenario's message:
  - a missing or empty `simulator` is accepted;
  - an unknown key gives a message naming `simulator.compat` and the accepted keys;
  - `psa`, `a` and `ltpsa` are accepted;
  - `pspice`, `PSA` and `spa` are rejected with the accepted list;
  - option names are checked;
  - option settings are checked: `true`, numbers and SPICE strings are accepted; `false`, `null`, `""`, a list, `"1e-4 abstol=1"` and a bool-like number are rejected;
  - an empty `options` is accepted.
- [x] 1.2 Add `simulator_init(simulator)` and the `.options` line builder (D1, D2). Verify with unit tests that:
  - `psa` renders `set ngbehavior=psa`;
  - no mode renders `""`;
  - `{"reltol": "1e-4", "method": "gear", "klu": true, "itl1": 500}` renders `.options reltol=1e-4 method=gear klu itl1=500`.

## 2. Applying settings to runs

- [x] 2.1 Give `run_ngspice` its `init` argument and the always-written `.spiceinit` (D1). Verify with `tests/test_ngspice.py`:
  - a run with `HOME` pointed at a temporary directory whose `.spiceinit` sets `set ngbehavior=lt` logs "No compatibility mode selected";
  - with `init="set ngbehavior=hs\n"` it logs only `hs`;
  - the stimulus preview runs isolated.
- [x] 2.2 Add `.options` to the simulated copy in `_prepare_netlist` through netlistmod (D2), and check whether the added line or an existing netlist `.options` takes precedence in ngspice. Record the outcome in design.md "Implementation Notes". Verify with tests that:
  - the saved copy contains the `.options` line in both the plain and harness paths;
  - the project netlist file is byte-for-byte unchanged;
  - a `needs_sim` harness run with `temp=100` changes a diode drop compared with the run without it.
- [x] 2.3 Thread `simulator` through `run_study`, `run_operating_point`, `run_transient`, `simulate_transient`, `report_run` and the server's `run_project_study`/`_run_tran` (D4). Verify with a `needs_sim` CLI test:
  - a config with `"compatibility": "psa"` runs an op and a tran study, and each run's log reports `ps a`;
  - a project-directory `.spiceinit` is ignored;
  - no `.spiceinit` is left in the project directory.
- [x] 2.4 Add a `needs_sim` parametrised test that runs every accepted compatibility value and asserts ngspice reports exactly its flags. Verify that it passes with ngspice 47.

## 3. Web UI

- [x] 3.1 Add `GET /api/simulator` serving the dialect list (D4), and check that saves reject invalid settings. Verify with `tests/test_web.py` cases for the JSON shape, a rejected save naming `simulator.options` with the file unchanged, and a saved round-trip.
- [x] 3.2 Add `useSimulatorEditor` in `editors.js` (D5):
  - the compatibility picker and checkbox mapping;
  - option rows using the setDc untouched-value rule, with a blank value saved as `true`;
  - removal of the empty `compatibility`, `options` and `simulator` keys;
  - a "custom: <value>" choice for a stored value outside the list.

  Verify by hand in the browser pane, checking the saved JSON on disk, for the "Set PSpice compatibility", "Add a solver option", "Clearing settings removes the key" and "Untouched settings round-trip" scenarios.
- [x] 3.3 Add the pinned "Simulator settings" study-list entry with its summary, and the settings editor in the config panel, with styles in `app.css` and the note that settings apply to every study and `.spiceinit` files are not read. Verify by hand:
  - the "Settings entry is not a study" and "Invalid option rejected on save" scenarios;
  - the editor fits a 280 px config panel with no horizontal scroll;
  - light and dark themes;
  - Run after a settings edit saves first and uses the new mode (checked with a project that needs `psa`).

## 4. Docs and final checks

- [x] 4.1 Update `docs/usage.md` with:
  - the `simulator` object and an example;
  - the compatibility table;
  - options, and the precedence finding from 2.2;
  - the isolation from `~/.spiceinit` (marked as a breaking change);
  - how to move a project `.spiceinit` into the config;
  - the UI editor.

  Update `docs/api.md` with `GET /api/simulator` and a `curl` example. Verify the examples by running them against `kicadspice serve` and `kicadspice run`.
- [x] 4.2 Run the full suite with ngspice 47 on PATH and `openspec validate ngspice-solver-settings --strict`. Verify that both pass, and that `tmp/binaryclockdiv` runs from the UI after moving its `.spiceinit` setting into `simulator.compatibility`, without changing files in `tmp/` other than adding the key with the user's agreement.
