## Why

Hovering a waveform plot draws only a vertical dashed line, so the eye has to trace from the line to the trace and across to the Y axis to read the value, and the hover tag (`400µs  1.25V`) has no separator between time and value. A full crosshair with an "x, y" label makes the hovered point obvious. Requested in [#33](https://github.com/xdylanm/kicadspice/issues/33).

## What Changes

- Keep the vertical dashed line at the hovered time in every tile of the x-group.
- Add a matching horizontal dashed line (same colour and dash) in each of those tiles at that tile's own probe value at the hovered time, so the two lines cross on the waveform.
- No horizontal line when the value is unavailable (time outside the run) or outside the tile's visible value range; the vertical line behaves as today.
- Hover tag text becomes `<time>, <value>` (e.g. `400µs, 1.25V`), with no `≈` prefix (even on decimated data) and `—` for an unavailable value. The X-cursor readout's `≈` while dragging is unchanged.
- Unchanged: the crosshair disappears when the pointer leaves the plot and is left out of PNG export.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `web-ui`: the "Hover crosshair" requirement gains the horizontal line and the "x, y" label format.

## Impact

- `src/kicadspice/web/static/plot.js` (overlay drawing) and `src/kicadspice/web/static/workspace.js` (overlay contents and hover tag text). Front end only; no server, API or netlist changes.
- `docs/usage.md` "Cursors and measurements" paragraph.
