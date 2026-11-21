## Context

The studies panel (`aside.left`, default 300 px wide, minimum 160 px) is a flex column: panel head, actions row, then `ul.studies` (`flex: 1; overflow: auto`). The settings entry is currently the first `li` in that list. Selecting it sets `settingsOpen`. That swaps the config panel's content from the study editors to the settings editor and un-highlights the selected study. Selecting a study, or changing `selectedId`, resets `settingsOpen`, and so does loading a config. The settings editor was laid out for the config panel's 280 px minimum. The web UI has no browser-level tests; pytest covers the server only.

## Goals / Non-Goals

**Goals:**
- A settings footer at the bottom of the studies panel that expands upward into an inline editor.
- The selected study stays visible in the config panel while the settings are open.

**Non-Goals:**
- Any change to the editor's fields, its value and save rules, the summary text, or the config format.
- Remembering the open state across page reloads.

## Decisions

- **Structure.** After `ul.studies`, add a `flex: none` section as the last child of `aside.left`. It holds a header row (gear, "Simulator settings", summary, a chevron) and, when open, the editor body placed between the list and the header. The header stays at the panel's bottom edge, and the body grows upward from it. Because the list keeps `flex: 1; min-height: <floor>; overflow: auto`, it gives up height to the body and scrolls on its own. Alternative considered: keeping a sticky last `li`. Rejected because with a short list it sits under the last study instead of at the panel bottom, and the editor would then scroll inside the list.
- **Open and close.** Clicking the header toggles `settingsOpen`. The header carries `aria-expanded` and a chevron (pointing up when closed, down when open). Selecting a study no longer touches `settingsOpen`: the `selectedId` watcher stops resetting it, and the study row's click handler stops clearing it. Loading or switching configs still closes it. The header is highlighted while open, the selected study keeps its highlight, and the checked studies are unchanged. There is no Escape shortcut or click-outside-to-close; one clear toggle is enough.
- **Config panel.** The `v-if="settingsOpen"` branch is removed from the config panel, which always shows the selected study's editors, or its empty state. The settings editor markup moves as-is into the footer body, with the same bindings (`compat()`, `setCompatibility`, `options()`, etc.), so no logic changes. Its first-level `h3` heading is dropped, because the header already names it.
- **Size limits.** The editor body has `max-height: 60%` of the panel's column, set with a flex basis or `max-height` on the body, and `overflow-y: auto`. The study list keeps a `min-height` of about two rows (64 px), so at least part of the list is always visible and scrollable. When both limits cannot be met (a very short window), the editor body yields first: it scrolls, and neither the list nor the header is pushed out of the panel.
- **Width.** The editor must work at 160 px. Inside the footer, `.field` rows stack (label above a full-width select), and each option row wraps: name and value inputs take `min-width: 0; flex: 1 1 60px` and wrap below each other when needed, with the remove button kept at the end of the row. Notes wrap normally. Scope these rules to the footer so the config panel's own layout is untouched.
- **Collapsed panel.** Collapsing the studies panel to its rail hides the footer and editor with it. `settingsOpen` is kept, so expanding the panel restores the editor open or closed as it was. Unsaved edits are unaffected, since the state lives in `config`, not in the DOM.
- **Persistence.** `settingsOpen` stays in memory only and starts closed on page load and on config load, as today.

## Risks / Trade-offs

- [No automated UI test can check layout] → Verify manually in the browser against each new scenario: open/close, scrolling list, height cap, 160 px width, collapse/expand. Keep the full pytest suite green.
- [Editing settings in a 160 px panel is cramped] → The fields stack and wrap so nothing scrolls sideways, and the user can widen the panel by dragging. The default width is 300 px.
- [Moving the markup could break the editor's focus handling for option rows, which are keyed by position] → Move the template unchanged, and re-check that renaming an option keeps focus.
