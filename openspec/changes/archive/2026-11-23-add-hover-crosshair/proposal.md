## Why

Hovering a waveform plot draws only a vertical dashed line, so the eye has to trace from the line to the trace and across to the Y axis to read the value, and the hover tag (`400µs  1.25V`) has no separator between time and value. A full crosshair with an "x, y" label makes the hovered point obvious. While at it, every value the web UI shows is written with its unit attached (`1.5ms`, `2.5V`), as the plot tick labels already are, so the readouts match the axes. Requested in [#33](https://github.com/xdylanm/kicadspice/issues/33).

## What Changes

- Keep the vertical dashed line at the hovered time in every tile of the x-group.
- Add a matching horizontal dashed line (same colour and dash) in each of those tiles at that tile's own probe value at the hovered time, so the two lines cross on the waveform.
- No horizontal line when the value is unavailable (time outside the run) or outside the tile's visible value range; the vertical line behaves as today.
- Hover tag text becomes `<time>, <value>` (e.g. `400µs, 1.25V`), with no `≈` prefix (even on decimated data) and `—` for an unavailable value. The X-cursor readout's `≈` while dragging is unchanged.
- Every web-UI value with a unit is shown compact, with no space before the (SI-prefixed) unit: hover label, X-cursor readout (X1, X2, ΔX, 1/ΔX and the gate min/max/p-p/mean/rms), Y-cursor readout (Y1, Y2, ΔY), the values tile and the stimulus preview (time span and min/max). Tick labels are already compact.
- The X-cursor readout shows X1 and X2 in the same comma form as the hover label, e.g. `X1 12.5ms, 1.2V`, keeping its `≈` while a cursor is dragged.
- Unit-bearing prose and examples in `docs/` that describe displayed values use the compact form. CLI text output (`/Vout: 2.5 V`) is out of scope and unchanged, as is its doc example.
- Unchanged: the crosshair disappears when the pointer leaves the plot and is left out of PNG export.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `web-ui`: the "Hover crosshair" requirement gains the horizontal line and the "x, y" label format; the "X cursors" requirement gains the comma form for X1 and X2; a new "Unit display" requirement makes compact units the rule for every displayed value.

## Impact

- `src/kicadspice/web/static/plot.js` (overlay drawing, `siFormat`), `src/kicadspice/web/static/workspace.js` (overlay contents, hover tag, cursor readouts) and, through `siFormat`, `src/kicadspice/web/static/stimulus.js`. Front end only; no server, CLI, API or netlist changes.
- `docs/usage.md` ("Cursors and measurements" paragraph and unit-bearing prose) and `docs/api.md`.
