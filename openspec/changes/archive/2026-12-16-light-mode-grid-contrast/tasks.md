## 1. Grid colour

- [x] 1.1 In `src/kicadspice/web/static/app.css`, change the light `:root` `--plot-grid` from `#e6e9ee` to `#cdd3dc`, leaving the dark-theme block untouched; verify with `grep -n "plot-grid" src/kicadspice/web/static/app.css` (light `#cdd3dc`, dark `#232933`)
- [x] 1.2 In `src/kicadspice/web/static/plot.js`, change `LIGHT_TOKENS.grid` from `#e6e9ee` to `#cdd3dc`; verify `grep -rn "e6e9ee" src/` returns nothing

## 2. Tests

- [x] 2.1 Add a test in `tests/test_web.py` that parses the light `:root` block of `app.css` and the `LIGHT_TOKENS` literal in `plot.js` and asserts every `LIGHT_TOKENS` entry (bg, grid, axis, text, trace, cursor, ycursor, crosshair, traces[0..7]) equals its `--plot-*` token; verify it passes now and fails if either grid value is changed alone
- [x] 2.2 In the same test (or a sibling), assert the light grid has at least 1.4:1 WCAG contrast against `--plot-bg` and less contrast than `--plot-axis`; verify it fails with the old `#e6e9ee` and passes with `#cdd3dc`
- [x] 2.3 Run the full suite (`pytest`) and verify no regressions

## 3. Manual check

- [x] 3.1 In a browser in light mode, open a project with a `tran` tile and an AC tile (log frequency axis over several decades) and verify the grid is clearly visible but lighter than the axes and every trace; toggle the grid off and on in tile settings
- [x] 3.2 Export a PNG from a tile (with cursors shown, so the readout separator is drawn), once in light mode and once in dark mode, and verify both images show the new grid colour and the separator
- [x] 3.3 Switch the OS to dark mode and verify the dark plot grid looks unchanged
