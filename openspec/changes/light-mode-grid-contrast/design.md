## Context

The plot colours are CSS custom properties in `app.css` (`--plot-*`, one block per theme), read by `themeTokens()` in `plot.js`. PNG export always uses the light theme, but the inactive theme's custom properties cannot be read, so `plot.js` repeats the light values in `LIGHT_TOKENS`, with comments on both sides asking to keep them in sync. Nothing enforces that today. The grid is drawn by uPlot with `GRID = { width: 1 }` and `stroke: theme.grid`; ticks use the axis colour (`TICKS`, `stroke: theme.axis`). There are no minor grid lines. `family.js` and `workspace.js` take trace colours from the tokens but hardcode no grid colour; the only other use of `LIGHT_TOKENS.grid` is the 1-px separator above the readout in a PNG export.

## Goals / Non-Goals

**Goals:**
- A light-theme grid that is plainly visible yet stays behind axes and traces.
- One enforced source of truth between the CSS token and the PNG copy.

**Non-Goals:**
- The dark theme (its grid, `#232933` on `#11141a`, is about 1.26:1 and may deserve the same treatment, but it is not part of issue #55).
- Grid line width, dashing, minor grid lines, tick length or colour.

## Decisions

**Grid colour `#cdd3dc`.** WCAG contrast against the white plot background:

| Colour | Role | Contrast vs `#ffffff` |
|---|---|---|
| `#e6e9ee` | current grid | 1.22:1 |
| `#d8dce2` | UI `--border` | 1.38:1 |
| `#cdd3dc` | **new grid** | 1.51:1 |
| `#9aa3b2` | axes / ticks | 2.54:1 |

`#cdd3dc` is the same cool grey hue as the existing palette, roughly 25% more contrast than before, and sits clearly between the background and the axes, so the axis frame and ticks still read as the stronger lines and every trace colour (the faintest, `#ca8a04`, is about 2.9:1) stands well above it. It is also a step darker than the UI's `--border`, so the grid does not look like panel chrome. Alternatives: `#d8dce2` (reusing `--border`) was rejected as only a small gain (1.38:1); `#c0c7d2` or darker (1.7:1 and above) starts to compete with the axis frame and makes dense log-axis grids (decades plus 2-9) busy.

The spec states the bound (at least 1.4:1, lighter than axes and traces) rather than the hex value, so the exact shade can be tuned without a spec change.

**Ticks and minor grid: unchanged.** Ticks already use the darker axis colour, and there are no minor grid lines; the AC log axis's 2-9 lines share the single grid colour, which at 1.5:1 remains light enough not to crowd the plot.

**PNG readout separator follows the grid.** It uses `LIGHT_TOKENS.grid`; it becomes slightly darker, which is acceptable and keeps it consistent with the grid. No separate token is added.

**Sync test.** A pytest test parses the light `:root` block of `app.css` and the `LIGHT_TOKENS` literal in `plot.js` and asserts that `bg`, `grid`, `axis`, `text`, `trace`, `cursor`, `ycursor`, `crosshair` and the eight `traces` match their `--plot-*` tokens. It also asserts the grid's contrast bound from the spec (at least 1.4:1 against `--plot-bg`, and less contrast than `--plot-axis`), computed with the WCAG relative-luminance formula, so a future tweak cannot silently regress the fix.

## Risks / Trade-offs

- [Grid feels heavier on dense AC log plots] → 1.5:1 is deliberately modest; check an AC tile over several decades in the manual browser check.
- [Regex-parsing CSS/JS in a test is brittle to reformatting] → Match only the light `:root` block and the `LIGHT_TOKENS = { ... };` literal, with failure messages that name what was not found.
