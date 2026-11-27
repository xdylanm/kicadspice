## Context

The UI is plain Vue 3 (vendored ESM, no build step) served from `src/kicadspice/web/static/`. Icon-only buttons are spread over `app.js` (panels, study list, settings, probes, params, sources, PWL points) and `workspace.js` (tile header, notices, `STATUS_ICON`, which both the study list and the tile headers use). The one existing Material icon, `restore_page`, is inlined twice in `app.js` as a raw `<svg>`, is credited in `vendor/VERSION.txt`, and is sized by `.param .reset-params svg { width: 1lh; height: 1lh }`. The settings and stimulus chevrons are a `«` glyph that CSS rotates (`app.css` `.settings-head .chevron`, `.param.source button.expand .chevron`). Tests read static assets as text from the package (`tests/test_web.py`). For motivation see proposal.md. For the required control → icon mapping see the delta spec.

## Goals / Non-Goals

**Goals:**
- One place that defines each icon. Templates refer to icons by Material Symbols name.
- Every icon is the same size and color as the text of its control, in both light and dark themes.

**Non-Goals:**
- No icon font, CDN or new vendored package.
- No restyling of text buttons, layout or colors apart from what the icons need.
- No change to any behavior except the icons and the accessible names added to buttons that had none.

## Decisions

1. **Inline SVG from a single module `static/icons.js`.** It exports `ICONS`, a map from Material Symbols name to the SVG `d` path (taken from `symbols/web/<name>/materialsymbolsoutlined/<name>_24px.svg`, viewBox `0 -960 960 960`, weight 400, fill 0), and a small `Icon` component: `<Icon name="delete"/>`, which renders `<svg class="icon" viewBox="0 -960 960 960" aria-hidden="true" focusable="false" fill="currentColor"><path :d="ICONS[name]"/></svg>`. The component is registered in `app.js`'s `components` and in `Workspace`'s components.
   - *Alternative: the Material Symbols web font.* It is either a CDN fetch, which breaks offline use, or a vendored font of hundreds of KB for about 16 glyphs. It also renders the ligature text before the font loads. Rejected.
   - *Alternative: SVG files plus `<img>` or `<use href>`.* `<img>` cannot use `currentColor`, and external `<use>` adds a request per icon. Rejected.
2. **Sizing in CSS: `.icon { display: block; width: 1lh; height: 1lh; }`.** This generalises the existing `.reset-params svg` rule, which then goes away, so icon buttons stay as tall as neighbouring text buttons. Where a control is styled with `padding: 0 6px` (the collapse, expand and remove buttons), keep that padding so rows don't grow.
3. **Distinct open/closed icons replace the CSS rotation.** For example, the template uses `<Icon :name="settingsOpen ? 'bottom_panel_close' : 'bottom_panel_open'"/>`, and the `.chevron` transform rules are deleted.
4. **Status icons.** `STATUS_ICON` changes from glyph strings to icon names (`idle: null, running: "progress_activity", ok: "check_circle", error: "error"`). Both places that use it render `<Icon v-if="STATUS_ICON[s]" :name="STATUS_ICON[s]"/>` inside the existing `span.status`, so the color classes on `.status.ok` and `.status.error` still apply through `currentColor`. While running, the icon spins: `.status.running .icon { animation: spin 1s linear infinite; }` with an `@keyframes spin` rotating 0→360°, wrapped in `@media (prefers-reduced-motion: no-preference)` so that reduced-motion users get a still icon. The rotation origin is the SVG centre (`transform-origin: center`), and `progress_activity` is symmetric enough to spin about its centre.
5. **Accessible names.** Existing `title` and `aria-label` values are kept exactly. Buttons that become icon-only and had none get both: param-entry remove → "Remove parameter entry", param row remove → "Remove param <name>", and tile close/move keep theirs. The rail keeps its visible `rail-label` text.
6. **Probe chips and param rows.** Removing a probe chip closes a tag rather than deleting an object, so it uses `close`. Removing one param row inside an entry uses `remove` (minus), which pairs with the entry's **+ param**. Deleting a whole parameter entry, a source, a point, an option or a study keeps `delete`.
7. **Borderless panel toggles.** The header `.panel-head .collapse` button gets `border: 0; background: transparent; color: var(--muted)` and `color: var(--text)` on hover. Its focus outline comes from the existing `button:focus-visible` rule and is kept. The rail already draws as a strip, not a boxed button, so only its icon wrapper is checked to have no box. It stays a `<button>`, which keeps keyboard and screen-reader behavior.
   - *Alternative: a clickable `<span>`.* This would lose built-in keyboard activation and focus. Rejected.
8. **Attribution.** `vendor/VERSION.txt` replaces the single `restore_page` line with one Material Symbols entry (Apache-2.0) that lists every icon name in `ICONS` and the source URL pattern.

## Risks / Trade-offs

- [A wrong path copied for an icon] → Paths are copied verbatim from the upstream 24px Outlined SVGs. A test checks that each name used in the templates exists in `ICONS`.
- [`1lh` is not supported on very old browsers] → It is already used for `restore_page`. The fallback is the SVG's intrinsic size, which is still usable.
- [Small icon-only targets are harder to hit than text] → Existing button padding is kept. Every icon button has a tooltip.
