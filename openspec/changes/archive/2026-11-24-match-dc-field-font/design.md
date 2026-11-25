## Context

`app.css` styles captioned field labels as `.param .src` and `.analysis .src` with `color: var(--muted);
font-size: 12px`. The global rule `button, input, select { font: inherit; color: inherit; }` makes a nested
`<input>` inherit both, so the value looks like caption text. Other editable inputs (Combo net pickers,
`input.value`) inherit the 14px body font and `var(--text)` color. `.param .src.warn` sets the warning
colors on the label, and its input currently inherits them.

## Goals / Non-Goals

**Goals:** restore normal input typography inside `.src` labels; keep caption and warning styling.

**Non-Goals:** changing widths, layout, the caption style, markup in `app.js`, the UIC checkbox, or the compact
stimulus editor inputs (`.stim-grid`, `.pwl-row`), which already use `var(--text)` at 12px.

## Decisions

- **Override at the input, not the label.** Add one rule targeting text inputs inside `.src` labels
  (`.src input:not([type="checkbox"])`) that resets `font-size` to the body size and `color` to
  `var(--text)`. Changing the label would also change the caption, which should stay muted.
  Alternative considered: wrapping the caption text in a `<span>` and moving the muted style there. That
  touches markup in three templates for the same result.
- **Match the body size explicitly.** The 14px size is set on `body`, not on the root element, so `1rem`
  would give 16px. Use the body's size (14px) so the input matches the Combo and `input.value` inputs.
  If the body size moves to a custom property later, this rule should use that property too.
- **Warning state wins.** Keep `.src.warn input` on the warning text color by giving it a rule at least as
  specific as the new reset and placed after it.

## Risks / Trade-offs

- [Wider text in narrow rows: the source row's DC input is 48px wide] → values are short (e.g. `450m`).
  Check the narrow config panel by hand and leave widths alone unless the text clips badly.
- [A CSS text test is brittle] → it only checks that the reset rule exists, which guards against the
  rule being dropped. Visual checks stay manual.
