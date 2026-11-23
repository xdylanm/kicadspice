## 1. Crosshair drawing

- [ ] 1.1 In `src/kicadspice/web/static/plot.js`, add `hoverValue: null` to `NO_OVERLAY` and the overlay comment, and in `drawOverlay` draw a horizontal dashed line (crosshair colour, same dash) at `hoverValue` when hover and value are set, finite, and within the plotting area; verify by reading the diff that the vertical line code is unchanged and PNG export still uses `NO_OVERLAY`
- [ ] 1.2 In `src/kicadspice/web/static/workspace.js`, set `hoverValue` in the tile's `overlay` from `plotted(t)` (null when no run or no hover); verify in the browser that hovering a tile in a two-tile x-group draws a horizontal line through each tile's own trace

## 2. Label

- [ ] 2.1 Change `hoverText` in `workspace.js` to `<time>, <value>` (no `≈` prefix, even on decimated data; `—` when unavailable); verify in the browser the tag reads e.g. `400µs, 1.25V`, and `—` with no horizontal line when hovering past the end of a shorter run or with the value scrolled out of the visible Y range

## 3. Docs and regression

- [ ] 3.1 Update the "Cursors and measurements" paragraph in `docs/usage.md` to describe the crosshair and the `time, value` label; verify the paragraph reads correctly
- [ ] 3.2 Run the full pytest suite (`NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice pytest -q --no-header --tb=short -rfE --disable-warnings`) and verify it passes
