## Context

The hover time is held per x-group (`views[group].hover`) and passed to each tile's plot via the `overlay` computed in `workspace.js` as `{ hover: t, x, y }`. `drawOverlay` in `plot.js` draws the vertical dashed line from `overlay.hover`. Each tile already computes its value at `t` with `plotted(t)` (interpolated on the plotted, possibly decimated data) for the hover tag (`hoverText`). PNG export renders with no hover.

## Goals / Non-Goals

**Goals:** draw the horizontal half of the crosshair and change the label format, with minimal change to the overlay plumbing.

Also make every displayed unit compact (see the "Unit display" requirement) and put X1/X2 in the hover label's comma form.

**Non-Goals:** CLI text output (handled separately later); values typed in configs or SPICE syntax (e.g. `"5 AC 1"`); snapping the crosshair to sample points; moving the label next to the crosshair point (it stays in its current `.hover-tag` position); changing cursor (X1/X2, Y1/Y2) drawing.

## Decisions

- **Pass the value in the overlay, computed by the tile.** Extend the overlay shape to `{ hover: t | null, hoverValue: v | null, x, y }`. `workspace.js` sets `hoverValue` from the same `plotted(t)` used for the label, so line and label always agree. *Alternative:* interpolate inside `plot.js` from `data` — duplicates the interpolation and could drift from the label.
- **Same style as the vertical line.** Reuse `theme.crosshair` and the `[3, 3]·dpr` dash; draw at `Math.round(yPos(v)) + 0.5` and skip when `v` is null/non-finite or `!inY(p)`, mirroring the Y cursor check. `NO_OVERLAY` gains `hoverValue: null` so the PNG path still draws no crosshair.
- **Label format.** `hoverText` returns `` `${siFormat(t, "s")}, ${valueText}` `` where `valueText` is `—` or `siFormat(value, unit)`. The `≈` prefix the tag shows today on decimated data is dropped; the X-cursor readout keeps its own `≈`.
- **Compact units in one place.** `siFormat` itself drops the space (`${n}${prefix}${unit}`, zero → `0${unit}`), and the `sep` parameter added during review is removed, so every caller — readouts, gate stats, values tile, stimulus preview — becomes compact together, matching `siTicks`. *Alternative:* pass a compact flag at each call site — easy to miss one and leaves two styles alive.
- **X1/X2 comma form.** The readout's X1/X2 text changes from `` `${time}  ${value}` `` to `` `${time}, ${value}` ``; `value()` keeps its `≈` and `—`.

## Risks / Trade-offs

- [Horizontal line on decimated data sits on the interpolated min/max envelope, not the true value] → same approximation as the label, which no longer flags it with `≈`; zooming in gives full-resolution data.
- [No automated JS tests] → verify manually in the running UI; pytest guards against regressions on the server side.
