## Why

In the web UI the DC value of a harness voltage source is drawn in a smaller, grey font, so it reads as a
read-only caption rather than an editable field ([#22](https://github.com/xdylanm/kicadspice/issues/22)). It
should look like the other editable fields (net names, parameter values).

Source: https://github.com/xdylanm/kicadspice/issues/22

## What Changes

- Inputs nested in a captioned field label (the `DC`/`AC`/`tstep`-style labels) render with the same font
  family, size and color as other editable inputs, in light and dark themes.
- This covers every place that uses the pattern, since they share the bug:
  - harness source DC field
  - part DC/AC fields in the study Parameters editor
  - transient Analysis fields `tstep`, `tstop`, `tstart`
- The caption text itself stays muted and small. Warning-state fields (DC/AC on a non-V/I element) keep
  their warning colors. The UIC checkbox is unchanged.
- CSS-only; no change to data, API or editing behavior.

**Assumptions:** the issue names only the source DC field. The part DC/AC and Analysis inputs are included
because they have the same root cause and the same look. No other restyling is in scope; in particular the
expanded stimulus editor (parameter grid and PWL point inputs) keeps its compact 12px sizing.

## Capabilities

### New Capabilities

### Modified Capabilities
- `web-ui`: adds a requirement that inputs inside captioned field labels use the standard editable-field
  typography, not the muted caption style.

## Impact

- `src/kicadspice/web/static/app.css` (style rules only)
- `tests/test_web.py` (a regression check on the stylesheet)
- No API, netlist or docs changes expected (`docs/usage.md` does not describe field styling).
