Run every simulation test with ngspice 47 (`NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice`). With the system's ngspice 42 those tests skip.

## 1. Test assets

- [x] 1.1 Add `tests/assets/rc_lowpass/` (design D9):
  - a KiCad schematic and its exported `rc_lowpass.cir`, with 1 kΩ / 159 nF between `/in` and `/out` and no source;
  - `rc_lowpass.json` with an `ac` study `Bode` probing `/out`, driven by a harness source `in` on `["/in", "GND"]` with `"AC": 1` and a sweep of `dec 20 10 1Meg`;
  - a three-stage variant (study or second asset) whose phase passes −180°.

  Verify that `kicadspice run tests/assets/rc_lowpass/rc_lowpass.json` runs once the CLI work below is in. Until then, check that ngspice runs the netlist with a hand-added `.ac` line.
- [x] 1.2 Leave a placeholder in `tests/assets/README` (or the asset's JSON `description`) for the further filter assets the user will add. Verify that the note exists.
- [x] 1.3 Add `tests/assets/sallen_key/sallen_key.json` for the user's unity-gain Sallen-Key low-pass (TL072 from openjellybean; `jellybean.lib` beside the netlist and git-ignored). It has an `ac` study `Bode` (`in` with `AC 1` plus ±12 V rail sources, `dec 50 1 10Meg`) and an `op` study `Bias`. Add a `sallen_project` fixture (the `clk_pulse` pattern). Add tests that check:
  - the response from 10 Hz to 10 kHz against the ideal second-order response (within 0.1 dB and 1.5°);
  - the corner gain and −90° phase, and the −40 dB/decade skirt;
  - the stored phase unwrapping past −270° through the stopband;
  - the bias point near 0 V.

  Verify that they pass under ngspice 47.

## 2. Raw files and CLI

- [x] 2.1 Make `read_raw` read complex raw files (D1): `re,im` pairs per value and a real frequency axis, with real files unchanged. Add tests to `tests/test_rawfile.py` using a small complex raw fixture under `tests/assets/raw/`, covering a malformed pair and a truncated file. Verify that the new and existing rawfile tests pass.
- [x] 2.2 Accept `"ac"` in `SUPPORTED_STUDY_TYPES`, validate `analysis` per "AC analysis value validation" (each value accepted by netlistmod as one bare value first, then converted to a number by a small scale-suffix converter for the comparisons, design D10), and build the `.ac` directive. Add `test_cli.py` cases for every scenario in that requirement and in "Config-level validation failures" (AC missing fields). Verify that they pass.
- [x] 2.3 Add `simulate_ac` / `run_ac` beside the transient ones, and an AC branch in `run_study` that writes `frequency,<probe>_re,<probe>_im` CSVs. Extend `plan_csv_names` to cover `ac` studies with the shared clash rule. Verify the scenarios of "AC analysis frequency-response CSV output" and the AC text and JSON output scenarios with tests against `rc_lowpass`.
- [x] 2.4 Accept part `ac` as `{mag, phase}` in validation, and pass the phase to `netlist.set_ac`. Verify the scenarios "AC with a phase is accepted", "Malformed ac object" and "Set a source's AC phase" with tests.
- [x] 2.5 Add a test that an `ac` study ignores `~/.spiceinit` (scenario "AC run isolated"), and an `ac` case in `test_relative_include.py`. Verify that both pass.

## 3. Harness sources

- [x] 3.1 Validate harness `AC` (bare value or `{mag, phase}`) in `validate_sources`, and render `AC <mag> [<phase>]` after the DC part and before the stimulus. Add `test_harness.py` cases for the scenarios "AC magnitude only", "AC magnitude and phase", "AC with a stimulus", "Invalid AC rejected" and "Malformed AC". Verify that they pass.
- [x] 3.2 Add the scenarios "AC study driven by a harness source" (corner-frequency magnitude and phase) and "AC accepted in a tran study" as simulation tests. Verify that they pass under ngspice 47.

## 4. Server

- [x] 4.1 Generalise `window_many` with an x transform (D3), keeping tran behaviour. Add `test_waveform.py` cases: log columns keep a narrow peak, and the identity transform matches the existing results. Verify that the new and existing waveform tests pass.
- [x] 4.2 Add AC runs to `RunStore` (D2): store frequency, re, im, |A| and unwrapped phase, and return the AC summary from `run_project_study`. Allow `ac` in `RUNNABLE_TYPES`. Unit-test the unwrap, including the three-stage case past −180° and the first-point range. Verify the "AC run resource" scenarios in `test_web.py`.
- [x] 4.3 Shape `POST /waveforms`, `POST /measure` and `GET /csv` by run type, and reject `GET /waveform` for AC runs (D4). Add `test_web.py` cases for every scenario in "Windowed AC data", "AC cursor values" and the server scenarios of "AC export", including the cross-type parameter rejections. Verify that they pass.
- [x] 4.4 Document the AC run summary and the AC forms of `/waveforms`, `/measure` and `/csv` in `docs/api.md`. Verify by reading it against the requirements.

## 5. Editor (app.js, editors.js)

- [x] 5.1 Add `ac` to `EDITABLE_TYPES`/`RUNNABLE_TYPES` and to the new-study type choice, with the default analysis. Add the AC Analysis section (variation, points with its label, fstart, fstop) following "AC analysis editing". Verify in the browser the scenarios of that requirement and "Add an ac study", and that a saved config runs with `kicadspice run`.
- [x] 5.2 Add the AC phase input to V/I part entries, and AC/phase inputs to harness source rows (collapsed-row summary included), following "AC values on parts and sources". Keep loaded values exact, and show the unsupported-form badge. Verify each scenario of that requirement in the browser by saving and reading the JSON on disk.
- [x] 5.3 Allow copying sources into `ac` studies, and apply the field typography to the new inputs. Verify the scenario "Copy a tran stimulus source into an ac study" and the "AC fields match" typography scenario in both themes.

## 6. Plot (plot.js)

- [x] 6.1 Add the log frequency axis (`distr: 3`, decade ticks with `Hz` labels, minor grid at 2–9) and log-aware wheel zoom, pan and box zoom (D7). Verify in the browser the scenario "Zoom around a frequency", and that a linear axis behaves as tran's does.
- [x] 6.2 Add magnitude (left) and phase (right) scales with per-point unit conversion (|A|, dB, dBm with R, deg/rad), dashed phase lines and gaps for zero magnitude. Verify in the browser the scenarios "Bode plot of a low-pass", "Switch to dBm", "dBm at 600 Ω", "Current in dB" and "Phase in radians" against `rc_lowpass`.
- [x] 6.3 Add the grid toggle to every tile, carried through to the PNG. Verify the "Plot grid" scenarios on a tran tile and an AC tile.

## 7. Workspace (workspace.js)

- [x] 7.1 Extend the tile model with `grid`, `ac` settings and per-trace `showMag`/`showPhase` (D5), with defaults on load and the x-scale default from the study's variation. Verify the "Workspace layout persistence" AC scenarios by reloading the page.
- [x] 7.2 Add the `tune` tile settings button and popover (folding into the overflow menu), and add `tune` to `icons.js`, `vendor/VERSION.txt` and `SPEC_ICONS`. Make unit and scale changes redraw without a refetch. Verify the "AC tile settings" scenarios, including "No refetch for a unit change" (check the network panel) and "Invalid impedance".
- [x] 7.3 Add the chips' magnitude and phase toggles, enforce one kind per AC tile in Add trace and trace drops, and add AC tiles on run. Verify the scenarios "Hide the phase of a trace", "One kind per AC tile" and "AC tile of the other kind refuses the drop".
- [x] 7.4 Add the AC crosshair, Y-cursor axis choice, X-cursor placement by ratio, the AC readout (ratio and decades or ΔX; magnitude and phase at X1/X2, refined via `/measure`), and no gate statistics (D8). Verify the scenarios "Crosshair at the corner", "Cursor readout" and "No gate measurements".
- [x] 7.5 Add AC export (PNG as shown; CSV of re/im over the whole run, the visible range and X1–X2). Verify the "AC export" UI scenarios by opening the downloaded files.

## 8. Docs and final checks

- [x] 8.3 From the UI review: label `points` as "points/dec" and "points/oct"; name studies by `name` in config diagnostics; hide the plot label, chips and readout behind a tile's status message; label the chip toggles `V`/`I` and `∠`, dimmed while hidden; put the AC Y cursor values on the trace's line; draw the readout in PNG exports. Verify the scenarios "Diagnostics name the study", "Error shown in waveform tiles", "Y cursors on the trace's line" and "PNG with the cursor readout" in the browser.

- [x] 8.1 Document `ac` studies, AC on sources and parts, the CSV format, the UI's AC tiles and settings, and the note that phase unwrapping needs enough points per decade, in `docs/usage.md`. Verify the examples by running them.
- [x] 8.2 Run the full suite with ngspice 47, as CI does (`pytest -rs`, with no ngspice-related skips), and walk the issue #42 checklist in the browser on `rc_lowpass`: AC sources, the `.ac` sweep, magnitude left and phase right, |A|/dB/dBm, deg/rad, log/lin, grid. Verify that everything passes and every item works.
