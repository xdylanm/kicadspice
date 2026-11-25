## Context

`GET /api/projects/netlist` (`projects.netlist_info`) already loads the netlist with netlistmod and
returns `models` as model name → parameter **names**. netlistmod exposes, for every element,
`element.params` (named instance params such as `R=100k` on an `X` line) and, for every model
statement, `statement.params`; each param's `value` carries the source text (`NumericValue.text` is
`100k`; a `Formula`'s `.text` is the expression **without** its braces, e.g. `2*rr`).

In the UI, component and model entries use the `Combo` picker (`app.js`), which already emits
`commit` on pick, on Enter, and on blur when `commitOnBlur` is set. Entry params are edited through
`addParam` / `renameParam` / `removeParam` in `editors.js`.

## Goals / Non-Goals

**Goals:** return param values as written; fill a component/model entry's `params` on commit
without ever overwriting what the user has; an explicit, undoable reset to the netlist values.

**Non-Goals:** subckt definition defaults, `value`/`dc`/`ac`, CLI changes, any netlist parsing
outside netlistmod.

## Decisions

1. **Response shape: add a `params` field, keep `models` as is.**
   `{"params": {"components": {"XRV1": {"R": "100k", "POS": "0.2"}}, "models": {"__RV1": {"r": "100k", "position": "0.5"}}}}`.
   Keys are spelled as written; components without named params are omitted. Changing `models`
   to name → values would break its current consumers (name pickers, tests, docs) for no gain.
   Objects (not pair lists) mirror the config's own `params` shape; SPICE param names never start
   with a digit, so JS object key order is the card order. When the response is unavailable, no
   `params` key (as with `models`).
2. **Setting text from netlistmod, never re-formatted.** Use the value's `text`; for a `Formula`
   wrap it as `{text}` so the setting re-applies unchanged through the existing parameter path.
   If netlistmod exposes the raw source slice (via `value.span` and the loaded source) more
   directly, that is acceptable as long as the result is identical. Duplicate names: first
   spelling, first setting (same rule as `_unique_names`). For models with several statements
   (binned), iterate statements in order with the same first-wins rule.
3. **Merge in one pure helper in `editors.js`**, e.g. `autopopulate(parameter, values)`: for each
   `[name, text]` in `values`, add it if no existing key matches case-insensitively; never delete.
   An entry key `""` (a blank row just added) does not block anything. Lookup of the
   designator/model in the netlist params is case-insensitive (`sameName`).
4. **Trigger on the `Combo` `commit` event only** (`@commit` on the ref and model pickers, with
   `commit-on-blur`), never on `update:modelValue` or on load. This gives typed + blur/Enter and
   pick, and keeps loading side-effect free. The handler compares the committed text with the
   value the input held when it gained focus (case-insensitive, trimmed) and does nothing when they
   match, so tabbing through an entry never changes it; the focus-time value is captured by the
   template (e.g. a `@focusin` on the picker, or a `Combo` event carrying the original value). Duplicate commits are harmless because the merge is
   idempotent. If the merge adds nothing, nothing is marked dirty.
5. **Reset is a second pure helper** (`resetParams(parameter, values)`): returns a fresh `params` that is
   exactly the netlist name → setting map for the part (netlist spelling and order); everything else
   is dropped, and undo is the safety net. "Would change nothing" is computed by comparing the
   result with the current params (same keys, order and settings), which drives the disabled state.
6. **Undo is a small reset-only stack, not a general undo system.** Each reset pushes
   `{parameter, before}` where `parameter` is the entry object itself and `before` a shallow copy
   of its `params` (or `undefined` if it had none). Ctrl+Z / Cmd+Z is handled by one `keydown`
   listener on `document`, ignored when `event.target` is an `input`, `textarea` or
   contenteditable; it pops entries until it finds one whose object is still in some study's
   `parameters` (identity check), restores `before`, and calls `preventDefault`. The stack is
   cleared wherever the config/project is (re)loaded. A general undo for every edit was rejected as
   far larger than the issue; it can be built on this later.

## Risks / Trade-offs

- [Stale values after changing ref] Switching from `XRV1` to `XRV2` keeps `XRV1`'s values → the
  spec says add-only; the values are visible rows the user can remove. Simpler and never destroys input.
- [Saving autopopulated values is a no-op override] It writes nominal values into the study → this is
  what the issue asks for; it makes the sweepable params visible.
- [Undo after save] Undoing a reset after saving makes the config dirty again → expected; it is just
  another unsaved edit.
- [Entry identity] Vue's reactive proxies must be compared consistently (`toRaw` on both sides) or
  the "entry still exists" check fails → note for the implementer.
- [Brace round-trip] If netlistmod refuses `{expr}` as a setting → covered by a test applying the
  autopopulated setting through the CLI parameter path; adjust the wrapping if it fails.
