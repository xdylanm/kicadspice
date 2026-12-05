## 1. Building blocks

- [x] 1.1 Add `content_copy` to `icons.js` from Material Symbols Outlined 24px, and list it in `vendor/VERSION.txt`. Verify that the existing icon test (or a new static check) finds it.
- [x] 1.2 Add the pure helpers `analysisSummary`, `probesSummary`, `parametersSummary` and `sourcesSummary` to `editors.js`. Verify with Node tests for every summary format in the spec, including `?` for missing analysis values and the bracketed counts `(4V, 2I)`, `(4)` and `(0)`.
- [x] 1.3 Add the `ConfigSection` component: a title-bar `<h3>` with the toggle (`expand_circle_down`/`expand_circle_up`, accessible name "Collapse/Expand <title>", `aria-expanded`, `aria-controls`), the title, an ellipsized summary with a `title`, and an `actions` slot, plus a body slot hidden while collapsed. Verify with a static test of the template's structure.

## 2. Collapsed state

- [x] 2.1 In `app.js`, load the `collapsedSections` set from `kicadspice:sections`, ignoring unknown ids, and save it on change. Verify with a static test, and in the browser that a collapsed section stays collapsed across study switches, project switches and a reload.

## 3. Copy menu

- [x] 3.1 Rework `CopyFrom` into an icon button with a `role="menu"` popover. Keep the props and the `pick` event. Add keyboard support (arrows, Home/End, Enter/Space, Escape to refocus, Tab to close) and close on outside clicks. Render nothing without candidates. Verify with a static test, and in the browser with mouse and keyboard.

## 4. Panel layout

- [x] 4.1 Reorganize the config panel into `ConfigSection`s in the order Analysis (tran/ac), Probes, Parameters, Test harness sources, with each section's summary. Move each `CopyFrom` into its section's `actions` slot, with a handler that expands the section before copying. Keep the bodies and add buttons unchanged. Verify with a static test of the order and slots, and in the browser that copying into a collapsed section expands it and shows the clash choice.
- [x] 4.2 Lay out the Analysis inputs as captioned stacks in one wrapping row (`tstep`, `tstop`, `tstart`, UIC; or sweep, points, `fstart`, `fstop`), with compact widths. Verify that the existing analysis tests still pass, and in the browser at default and minimum panel widths.
- [x] 4.3 Style the title bars (toggle, muted summary with ellipsis, right-aligned actions) and the menu in `app.css`, in light and dark themes. Verify in the browser at 280px that the title and copy icon stay visible.

## 5. Docs and checks

- [x] 5.1 Update the web UI walkthrough in `docs/usage.md`: section order, collapsing, summaries, and the copy icon. Verify that the text matches the spec.
- [x] 5.2 Run the full test suite with `NGSPICE_EXE` set to ngspice 47, and confirm that it passes.
