## Context

Today the sources editor is inline in `app.js`. Each source is a `div.param.source` holding two flex `.row`s plus a `.stim-editor`. The stimulus editor relies on many app-level helpers, including `expandedSource`, `positionalParams`, `gapWarnings`, the PWL point helpers and `StimulusPreview`. The `.param` box styles in `app.css` exist only for this markup now that parameters use `ParameterGrid`. `addSource()` pushes `{ name: "", type: "V", nets: ["", "GND"] }`.

The panel is 380 px wide by default and 280 px at its minimum. The probe tables and the parameter grid have already set the visual language: 12 px text, a header or badge column, thin separators and a blank add row.

## Goals / Non-Goals

**Goals:**
- Fields line up in columns across sources at every width from 280 px.
- No change to the source data model, to the stimulus editor's internals or to the copy/clash flow.
- Delete the `.param` CSS.

**Non-Goals:**
- Editing stimulus text directly (#17, deferred).
- Reordering sources, or row insertion between sources.
- Moving the stimulus editor into its own component.

## Decisions

**1. Keep the markup in `app.js` and restructure it, rather than extract a `SourceTable` component.**
The stimulus editor reaches into about 15 app-level helpers. `ProbeTable` and `ParameterGrid` became components because their edit logic was new and pure. Here only the layout changes. Extracting a component would mean passing all those helpers through an `editors` prop for no behavioural gain. The one new piece of logic, the add-row commit, goes into `editors.js` as `addSource(name)`, which returns the new index so the template can focus the new source's positive net.
*Alternative:* a `SourceTable` component with the editor in a slot. It's cleaner in isolation but much more churn. It could be revisited if #17 grows the editor.

**2. CSS grid columns shared through one custom property, not `<table>` or `subgrid`.**
`.stable` sets `--src-cols: minmax(0,1fr) minmax(0,1.2fr) minmax(0,1fr) 46px 38px 34px 22px`. The header and every field line are `display: grid` with `grid-template-columns: var(--src-cols)`. All rows have the same width, so the `fr` tracks resolve the same way and the columns line up.

The stimulus line and the editor are ordinary blocks. The stimulus line is a flex row indented by the remove-column width (about 4 px), so the picker starts under the name. This avoids `<table>` markup fighting the full-width editor (which would need a `colspan` row) and avoids relying on `subgrid`.

At 280 px the fixed columns take 140 px, which leaves about 120 px for name and nets. The values are about 32/40/34 px each, which is enough for `GND`. Long nets ellipsize in the Combo as they do today, and the full name shows in the Combo tooltip.
*Alternative:* `<table>` with `table-layout: fixed`. It gives the same alignment but makes the full-width editor and the focus-revealed line awkward.

**3. The focus-revealed "DC only" line is tracked by source index, like ParameterGrid's focused entry id.**
Sources have no id, and Vue proxies break identity comparison. A `focusedSource` index is set on `focusin` on the source wrapper. It is cleared on `focusout` when `relatedTarget` is outside the wrapper. `removeSource` and copy operations reset it. The index changes when sources are removed, but it is only a transient UI hint, and it is reset on every structural edit.
*Alternative:* `toRaw(source)` identity. It works, but the index matches what `expandedSource` would need anyway, and keeps it simple.

**4. Reuse the probe tables' add-row behaviour without the Combo.**
The "+ source" cell is a plain input, because there are no name suggestions for a new source. It commits on Enter or blur and clears on Escape. After the commit, `nextTick` focuses `[data-source="<i>"] .net-pos input`.

**5. The DC/AC/∠ inputs lose their captions; the header carries them.**
The `aria-label`s change from "source DC" to "DC of <name>" (and similarly for AC and phase), so each cell still says what it is. Tooltips are kept. The typography requirement moves these inputs from "captioned field" to "table cell", at 12 px like the probe tables.

**6. Keep the remove icon as `delete`, not the probe tables' `close`.**
The icon table maps removing a whole item (study, entry, source) to `delete`, and `close` is for chips and rows of a single name. A source is a whole item.

## Risks / Trade-offs

- [The 280 px width is tight for seven columns] → Fixed tracks are sized for short values (`12`, `-12`, `450m`, `1`, `90`). Longer text scrolls within its input, and the tooltips show the field. This is checked at 280 px in the browser before the change is called done.
- [Hiding the stimulus line for DC-only sources makes "add a stimulus" less discoverable] → It appears as soon as any cell in the source has focus, as "+ param" does in the grid. The spec scenario covers it.
- [Tests match the old markup (`class="param source"`, "+ Add source")] → Update them in the same change. Static tests assert the new structure.
- [Deleting `.param` CSS could break a forgotten user] → `grep` for `param` class usage in `app.js`/`editors.js` before removing it. Only the sources markup uses it today.
