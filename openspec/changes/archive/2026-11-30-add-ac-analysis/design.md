## Context

See proposal.md for why.

**CLI.**
- **Running a study.** `_prepare` in `cli.py` takes any analysis directive string and either adds it to the edited netlist copy or hands it to `render_harness`. So the run path for `.ac` is the same as for `.op` and `.tran`.
- **Raw files.** `read_raw` raises on any raw file flagged `complex`.
- **Part AC overrides.** `_apply_parameter` calls `netlist.set_ac(ref, value)` with a magnitude only, although netlistmod's `set_ac(designator, magnitude, phase=None)` also takes a phase.
- **Harness sources.** They render as `V<name> <+> <-> DC <dc> [<stimulus>]`, with no AC part.

**Server.**
- **Run store.** `RunStore`/`Run` in `web/runs.py` hold one `times` array and one `array('d')` per probe.
- **Decimation.** `window_many` in `waveform.py` decimates by cutting `[t0, t1]` into `width` equal columns in linear time.
- **Endpoints.** `/waveforms`, `/measure` and `/csv` all assume a `tran` run.

**Browser.** `plot.js` builds one uPlot with an `x` scale (`time: false`) and one value scale per unit, the first unit on the left. `workspace.js` owns the tile model, x-groups, cursors, readout, export and layout persistence. `RUNNABLE_TYPES`/`EDITABLE_TYPES` list `op` and `tran`.

## Goals / Non-Goals

**Goals:**
- One run path. `ac` studies go through the same `_prepare` / `run_ngspice` / failure isolation as `op` and `tran`.
- AC tiles reuse the waveform tile (x-groups, chips, side bar, drag and drop, cursors, export, layout) and swap only what differs: the x axis, the value axes, the units and the settings.
- Unit and scale changes on a tile never refetch from the server.

**Non-Goals:**
- Plotting AC data against anything other than frequency (Nyquist or Nichols plots).
- Mixing an AC run and a tran run in one tile. x-groups already hold one study only.

## Decisions

### D1. Complex raw files in the existing reader

`read_raw` parses a `complex` raw file's `re,im` value pairs. It returns one complex series per variable, with the frequency axis taken as the real part of the `frequency` vector. Real files still return floats, so `op` and `tran` callers are unchanged.

*Alternative:* a separate `read_raw_complex`. Rejected because the header parsing is the same, and two readers would drift apart.

### D2. Store re/im, derive magnitude and unwrapped phase once per run

**What a UI AC run stores.** `frequency`, plus per probe `re` and `im` as `array('d')`. On storing, it also computes `mag = |A|` and `phase = unwrap(atan2(im, re))` in degrees.

**How the phase is unwrapped.**
- The unwrap starts at the first point's wrapped value, in (−180°, 180°].
- Each later point adds the multiple of 360° that keeps its step from the previous point within ±180°.
- This has to run over the whole sweep, so it can't be done per window or in the browser.

**What the other parts use.**
- The CSV endpoint uses `re`/`im` only, so exports are never unwrapped.
- Everything that plots or reads values uses `mag`/`phase`.

**Why it's precomputed.** It costs twice the memory of `re`/`im` alone, but windowing never recomputes the trigonometry.

*Alternative:* keep only `mag`/`phase`. Rejected because the CSV must be raw `re`/`im` (rebuilding them from magnitude and phase loses precision).

### D3. Decimation along a log axis

`window_many` gains an x-transform: identity for linear, `log10` for log.
- **Column split.** Columns are cut evenly in transformed x, so a decade gets the same pixel width wherever it is.
- **Pairing.** Min/max indices are taken for `mag` and `phase` separately, and their union is returned (as for several traces).
- **Units.** Every magnitude unit (|A|, dB, dBm) is an increasing function of `|A|`, and radians are a scaling of degrees. So min/max decimation done on `|A|` and degrees picks the same extreme samples in any unit, and the client converts per point.
- **tran.** It calls `window_many` with the identity transform, so tran behaviour and its tests are unchanged.

### D4. Same endpoints, shaped by run type

AC runs use the existing paths, keyed by the run's type, so there are no new routes:

| Endpoint | AC request | AC response |
|---|---|---|
| `POST /api/runs/<id>/waveforms` | `{traces, f0, f1, width, scale: "log"\|"lin"}` | `{run_id, f0, f1, scale, decimated, points, frequency, traces: [{probe, kind, magnitude, phase}]}` |
| `POST /api/runs/<id>/measure` | `{probe, kind, frequencies, scale}`; a non-null `gate` is rejected | `{run_id, probe, kind, values: [{f, magnitude, phase}]}` |
| `GET /api/runs/<id>/csv` | `probe`, `kind`, `f0`, `f1` | `frequency,<p>_re,<p>_im,…` |
| `GET /api/runs/<id>/waveform` | not served for AC runs (error naming `/waveforms`) | — |

Requests carrying `t0`/`t1` to an AC run, or `f0`/`f1` to a tran run, are rejected. Mixing them up is an error, not something to silently reinterpret.

**Cursor values.** Interpolation is linear in log10(f) on a log scale, and linear in f otherwise, matching how the line between samples is drawn. That way a released cursor's refined value lies on the plotted curve.

*Alternative:* new `/ac/...` routes. Rejected because the run id already identifies the type, and the browser code keeps one fetch path.

### D5. Tile model and settings

```
waveform tile = { kind: "waveform", id, study, group, traces, selected,
                  grid: true,                       // all waveform tiles
                  ac?: { mag: "db"|"abs"|"dbm", r: 50, phase: "deg"|"rad",
                         xscale: "log"|"lin" } }
trace (ac)    = { probe, kind, hidden, showMag: true, showPhase: true }
```

- **Where the settings live.** They are saved with the layout, not the config. Missing fields load as their defaults, so older layouts still load.
- **x scale default.** A new AC tile starts with `xscale: "log"` when the study's `variation` is `dec` or `oct`, and `"lin"` for `lin`.
- **Settings control.** It is a side-bar button (`tune`) that opens a popover. It folds into the overflow menu like the other controls.

### D6. One value kind per AC tile

An AC tile's traces are all voltages or all currents. Add trace, and dropping a dragged trace, offer only the tile's kind.

This keeps one magnitude axis with one unit (dBV or dBA, V or A, dBm) on the left and phase on the right. Two units would otherwise need two magnitude axes alongside the phase axis.

*Alternative:* allow mixed kinds and label the magnitude axis plain "dB". Rejected because dBm would then mix V²/R with I²R on one axis.

### D7. Axes in plot.js

- **Frequency axis.** The `x` scale uses `distr: 3` (log10) when `xscale` is `log`. Ticks are drawn at decades with SI-prefixed `Hz` labels, with minor grid lines at 2–9 × each decade.
- **Value scales.** `mag` on the left and `phase` on the right, each with its own range and zoom flag, as `V`/`A` have today.
- **Conversion.**
  - **Magnitude:** `abs` = |A|; `db` = 20·log10|A|; `dbm` = 10·log10(|A|²·k / 1 mW), with k = 1/R for a voltage and R for a current.
  - **Phase:** radians = degrees·π/180.
  - **Zero magnitude:** a value of 0 converts to `null` in dB and dBm, so uPlot draws a gap.
- **Navigation on a log axis.** Wheel zoom, pan and box zoom work in log10(f): zooming keeps the frequency under the pointer fixed, and panning moves by a constant factor. A linear axis behaves as tran's does.
- **Grid toggle.** It sets `grid.show` on every axis and rebuilds nothing.

### D8. Readout, crosshair and Y cursors on an AC tile

- **First readout line.** X1 and X2 frequencies, the ratio X2/X1, and its size in decades on a log axis or ΔX on a linear one.
- **Second readout line.** The selected trace's magnitude and phase at X1 and at X2, in the tile's units, then Y1, Y2 and ΔY. The Y cursors sit on that trace's magnitude or phase axis, so their values belong on its line, unlike a tran tile, where they head the first line. There are no gate statistics.
- **Chip toggles.** `V` (or `I`) and `∠`, dimmed while hidden. They are not struck through, because a struck-through chip name already means the probe is not in the latest run.
- **Crosshair.** The position field shows frequency, magnitude and phase of the selected trace. The horizontal line follows the magnitude, or the phase while the magnitude is hidden.
- **Y cursors.** They sit on the selected trace's magnitude axis, or on its phase axis while its magnitude is hidden. They move to the other axis when that changes, as they do today when the selected trace's unit changes.

### D9. Test asset

The test asset is `tests/assets/rc_lowpass/`: a KiCad project and netlist of a 1 kΩ / 159 nF RC low-pass (fc ≈ 1 kHz), with its own `rc_lowpass.json` config holding an `ac` study driven by a harness source `AC 1`. The analytic response (−3.01 dB and −45° at fc, a slope of −20 dB per decade) gives exact checks. A second asset, `tests/assets/sallen_key/`, is a unity-gain Sallen-Key low-pass with a TL072 from openjellybean (f0 ≈ 495 Hz, Q ≈ 0.73), with ±12 V rails supplied as harness sources. Its tests check:
- the response against the ideal second-order formula up to 10 kHz;
- the phase unwrapping through the stopband, where leakage through C2 and the op-amp carries it to about −357° by 10 MHz.

Its library is resolved per test as for `clk_pulse`.

### D10. Numbers from SPICE values for the sweep checks

netlistmod 0.9.0 exposes values only as text (`NumericValue.text`), with no conversion to a number. ngspice rejects `fstart <= 0` on a log sweep, but with `fstop < fstart` it only warns and runs a default sweep. So the CLI has to compare the frequencies itself.

A small function in `cli.py` converts a value that netlistmod has already accepted as one bare value (`is_bare_value`) into a float:
- the leading number;
- an optional scale suffix, case-insensitive: `t g meg k m u n p f`, with `meg` checked before `m`, plus `mil`;
- any trailing unit letters, ignored as ngspice ignores them.

The converter does no netlist parsing, and netlistmod remains the validator of the text, so the "netlistmod is the only netlist boundary" rule holds.

*Alternatives:* add a value-to-number API to netlistmod first (a cross-repo dependency for this change), or drop the ordering checks (a silent wrong sweep). The user chose the local converter.

### D11. Only branch currents in AC studies

ngspice 47's AC plot holds no small-signal value for device vectors. `@r1[i]` and `@c1[i]` read 0, and `@q1[ic]` holds the DC operating point, written as a lone real. This holds with `.save @r1[i]` and with `.options savecurrents` alike. Branch currents (`i(v1)`, inductors, E and H sources) are correct. So `simulate_ac` checks the resolved current vectors before running and fails the study for any device vector (`CurrentVector.needs_save`), naming the probes and suggesting a 0 V series source. The raw reader still accepts lone reals in a complex file, so other device vectors in a plot don't break reading.

*Alternative:* derive a resistor's current from its node voltages and value. Rejected for now: it needs the element's value from netlistmod, and it covers only some devices.

## Risks / Trade-offs

- **[Coarse sweeps unwrap wrongly]** When the phase really moves more than 180° between two points, the unwrap picks the wrong branch. → Document that more points per decade fixes it. The raw `re`/`im` in the CSV are unaffected.
- **[Magnitude of 0 in dB]** A null on a log magnitude scale. → Converted to `null` (a gap), and readouts show `—`.
- **[Spec reading rule]** Many existing web-ui requirements talk about "time". → The delta adds AC-specific requirements that say which parts carry over with frequency in place of time and which don't. It modifies only the requirements that list study types or would otherwise contradict AC behaviour.
- **[Two value models in one tile component]** The tile's code branches on study type. → Keep the branch at the axis builder, the unit conversion and the readout formatter. Chips, drag and drop, x-groups and layout don't branch.

## Migration Plan

- **Layouts.** Saved layouts stay at their current version. Tiles without `grid`/`ac` load with the defaults (grid on).
- **Configs.** Existing configs are unchanged. A part `ac` given as a string means what it always did.
