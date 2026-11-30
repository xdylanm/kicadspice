## Why

kicadspice can find an operating point and run a transient, but it can't show a circuit's frequency response, which is the usual way to check a filter, an amplifier's bandwidth or a feedback loop. ngspice's `.ac` analysis already provides that data. What's missing is a way to set up the study, run it from the CLI or the UI, and plot it as a Bode plot (issue #42).

## What Changes

- **AC study type.** A study can have `"type": "ac"` with `"analysis": {"variation", "points", "fstart", "fstop"}`, which runs `.ac <variation> <points> <fstart> <fstop>`. `variation` is `dec`, `oct` or `lin`. The CLI checks `points` is a positive integer, `fstart`/`fstop` are single SPICE values, `fstart > 0` for log sweeps and `fstop > fstart`.
- **AC on sources.**
  - Harness sources gain an `AC` key: either a bare magnitude or `{"mag", "phase"}`, with phase in degrees.
  - Part `ac` overrides also accept `{"mag", "phase"}`, using netlistmod's phase argument.
  - Both are allowed in `op` and `tran` studies too, where ngspice ignores them, so sources copy freely between study types.
- **Complex results.** The raw-file reader reads complex (AC) raw files: a frequency axis plus a real and an imaginary part per vector.
- **CLI output.** An `ac` study writes one CSV per probe with the header `frequency,<probe>_re,<probe>_im` and the same file-naming rules as `tran`. The text and JSON output list those paths.
- **Server.** A UI AC run is kept in memory like a `tran` run.
  - At that point the server works out magnitude and unwrapped phase.
  - The several-probe waveform endpoint returns magnitude and phase, decimated over columns cut in log10(f) for a log axis.
  - The measure endpoint returns values at cursor frequencies.
  - The CSV endpoint writes raw `re`/`im` over a frequency range.
- **AC plots in the UI.** A waveform tile becomes a Bode plot when its study is `ac`:
  - **Axes:** frequency in Hz on a log or linear axis, magnitude on the left, unwrapped phase on the right.
  - **Per-tile settings, saved with the layout:**
    - magnitude in `|A|`, dB (shown as dBV or dBA by trace kind) or dBm, with a reference impedance that defaults to 50 Ω;
    - phase in degrees or radians;
    - log or linear frequency axis;
    - grid on or off.
  - **Grid toggle on every tile.** It also applies to `tran` tiles.
  - **Chips:** each chip can show magnitude, phase or both, with `V`/`I` and `∠` toggles.
  - **Readout:** the Y cursor values go on the selected trace's line.
  - **Carried over:** zooming, panning, x-groups, the crosshair, X and Y cursors and export work as for `tran`, along the frequency axis.
  - **Not carried over:** gate measurements.
- **All waveform tiles.**
  - The PNG export includes the cursor readout while it is shown, for `tran` tiles too.
  - A tile's error or status message hides its plot label, chips and readout, so the message is never covered.
- **Diagnostics name studies by name.** CLI config diagnostics name a study by its `name` rather than its `id`.
- **AC editing in the UI.**
  - `ac` studies can be added, edited and run.
  - An `ac` study has an Analysis section; a new study starts at `dec, 20, 10, 1Meg`.
  - Harness source rows gain AC magnitude and phase inputs, and V/I part rows gain an AC phase input.

### Out of scope

- AC measurements such as −3 dB points, peak gain or phase margin.
- Transfer-function ratios between probes (with an `AC 1` source the probe is already the transfer function).
- Gate statistics on AC tiles.
- Noise, distortion and pole-zero analyses.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `cli-node-voltage`: `ac` is a supported study type, with its `analysis` validation, the `.ac` run, CSV output and text/JSON reporting. Part `ac` overrides accept a phase. Failure isolation and relative-library resolution cover AC runs.
- `study-test-harness`: harness sources accept an `AC` magnitude and phase, and the source validation covers it.
- `simulator-settings`: AC runs, like op and tran runs, read init settings only from the config.
- `web-ui`:
  - The UI edits and runs `ac` studies and harness/part AC values.
  - The server keeps AC runs and serves their windowed magnitude/phase, cursor values and re/im CSV.
  - Waveform tiles plot AC runs as Bode plots with per-tile unit, scale and grid settings saved in the layout.

## Impact

- **Python:**
  - `src/kicadspice/cli.py`: study type, analysis validation, the `.ac` directive, CSV writer, part `ac` phase;
  - `src/kicadspice/rawfile.py`: complex data;
  - `src/kicadspice/harness.py`: source `AC` validation and rendering;
  - `src/kicadspice/waveform.py`: decimation on a log x scale;
  - `src/kicadspice/web/runs.py`: AC runs;
  - `src/kicadspice/web/projects.py`, `src/kicadspice/web/server.py`: running AC studies and the endpoints.
- **Browser:**
  - `src/kicadspice/web/static/app.js`, `editors.js`: the `ac` study type, the Analysis section, AC inputs on sources and parts;
  - `plot.js`: log frequency axis, magnitude/phase axes, unit conversion, grid toggle;
  - `workspace.js`: AC tiles, tile settings, chips, cursors, export and layout persistence;
  - `app.css`, `icons.js`: the tile settings control's icon.
- **Tests:**
  - `tests/test_rawfile.py`, `test_cli.py`, `test_harness.py`, `test_waveform.py`, `test_web.py`;
  - an RC low-pass asset and a config for the Sallen-Key low-pass asset under `tests/assets/`;
  - simulation tests need ngspice 47.
- **Docs:** `docs/usage.md` (AC studies, AC sources, CSV format, a note on points per decade for phase unwrapping) and `docs/api.md` (AC run summary and endpoint shapes).
