## 1. Crosshair drawing

- [x] 1.1 In `src/kicadspice/web/static/plot.js`, add `hoverValue: null` to `NO_OVERLAY` and the overlay comment, and in `drawOverlay` draw a horizontal dashed line (crosshair colour, same dash) at `hoverValue` when hover and value are set, finite, and within the plotting area; verify by reading the diff that the vertical line code is unchanged and PNG export still uses `NO_OVERLAY`
- [x] 1.2 In `src/kicadspice/web/static/workspace.js`, set `hoverValue` in the tile's `overlay` from `plotted(t)` (null when no run or no hover); verify in the browser that hovering a tile in a two-tile x-group draws a horizontal line through each tile's own trace

## 2. Label

- [x] 2.1 Change `hoverText` in `workspace.js` to `<time>, <value>` (no `≈` prefix, even on decimated data; `—` when unavailable); verify in the browser the tag reads e.g. `400µs, 1.25V`, and `—` with no horizontal line when hovering past the end of a shorter run or with the value scrolled out of the visible Y range

## 3. Docs and regression

- [x] 3.1 Update the "Cursors and measurements" paragraph in `docs/usage.md` to describe the crosshair and the `time, value` label; verify the paragraph reads correctly
- [x] 3.2 Run the full pytest suite (`NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice pytest -q --no-header --tb=short -rfE --disable-warnings`) and verify it passes

## 4. Compact units

- [x] 4.1 In `src/kicadspice/web/static/plot.js`, make `siFormat` return the number directly followed by prefix and unit (zero → `0<unit>`), remove the `sep` parameter and update its comment and the `hoverText` calls in `workspace.js`; verify with a throwaway node check (outside the repo) that `siFormat(0.0015, "s")` → `1.5ms`, `siFormat(0, "V")` → `0V`, `siFormat(2.5e-4, "A")` → `250µA`
- [x] 4.2 In `workspace.js` `readout()`, show X1 and X2 as `<time>, <value>`; verify by reading the diff that `≈` while dragging and `—` are kept
- [x] 4.3 Grep `src/kicadspice/web/` (JS and HTML) for any other value-with-unit display built with a space (e.g. `` ` ${unit}` ``, `" V"`); verify none remain outside SPICE/config syntax
- [x] 4.4 Update unit-bearing prose in `docs/usage.md` (around lines 103-104 and 451-452) and `docs/api.md` (around line 110) to the compact form (e.g. `10kΩ`, `250µA`, `1ms`, `1µs`, `1kHz`), leaving the CLI output example (usage.md ~64-66) unchanged; verify with a grep of `docs/` and `README.md` for `[0-9] (m|µ|n|k)?(V|A|s|Hz|Ω)`
- [x] 4.5 Run the full pytest suite (`NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice pytest -q --no-header --tb=short -rfE --disable-warnings`) and verify it passes
- [x] 4.6 In the browser, verify the X-cursor readout reads like `X1 12.5ms, 1.2V`, ΔX/1/ΔX/gate stats and Y1/Y2/ΔY have no space, the values tile shows `2.5V`, and the stimulus preview span reads like `0s – 1ms`
