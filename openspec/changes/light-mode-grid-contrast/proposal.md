## Why

Source: https://github.com/xdylanm/kicadspice/issues/55

In the light theme the plot grid (`#e6e9ee` on a white plot background, about 1.2:1 contrast) is too faint to read values against, on screen and in PNG exports, which are always drawn in light colours.

## What Changes

- Darken the light theme's plot grid colour to `#cdd3dc` (about 1.5:1 against white), still clearly lighter than the axes (`#9aa3b2`, about 2.5:1) and the traces.
- Keep the PNG export's light-theme colours (which repeat the CSS tokens because an inactive theme's custom properties cannot be read) in step with the new value.
- Add a test that the light-theme plot colour tokens in the stylesheet and the PNG export's copy agree, so they cannot drift again.
- No change to the dark theme, grid line width, ticks, or the grid on/off setting.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: "Plot grid" gains a requirement that grid lines are clearly visible against the light plot background while staying subordinate to axes and traces, on screen and in PNG export.

## Impact

- `src/kicadspice/web/static/app.css`: the light `--plot-grid` token.
- `src/kicadspice/web/static/plot.js`: `LIGHT_TOKENS.grid` (PNG export colours; also the separator line above an exported readout).
- `tests/test_web.py`: new token-consistency test.
- No API, config, or dependency changes.
