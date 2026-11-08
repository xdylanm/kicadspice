## Context

`_apply_parameter` in `src/kicadspice/cli.py` applies `value`, then each `params` item, via netlistmod; `_validate` (same file) structurally checks entries and requires `value` or `params`. netlistmod already provides `Netlist.set_dc(ref, value)` and `Netlist.set_ac(ref, magnitude, phase=None)` for V/I lines. The web UI (`web/static/app.js`) edits parameter rows as `{ref, value?, params?}`; the server saves configs through the same validator. See proposal.md for motivation.

## Goals / Non-Goals

**Goals:**
- `dc`/`ac` work identically from the CLI and the web UI, with netlistmod as the sole arbiter of what is valid.
- UI shows the fields only for `V`/`I` refs.

**Non-Goals:**
- AC phase (`set_ac`'s optional `phase`), or stimulus editing. Users needing these can use `sources` or `params` as today.
- Element-type checks in kicadspice, in the validator or the UI save path.
- Running AC analyses (only `op` studies exist); `ac` is stored in the netlist for now.

## Decisions

- **Key spelling**: `dc`/`ac` keys are matched case-insensitively wherever they are read (validation, application, UI). The UI labels them "DC"/"AC", preserves an existing key's spelling on edit, and writes lowercase for keys it adds. If one entry holds several case variants of the same key, the last one in the object wins (a natural result of iterating the entry; no extra check). Alternative — lowercase only — would silently ignore the user's own example.
- **Application order**: `value`, `dc`, `ac`, then `params`. Errors wrap netlistmod's `SpiceNetlistError` exactly as for `value`/`params` (`Cannot set dc '5' on 'R1': …`).
- **Validation**: structural only. `dc`/`ac`, when present, must be non-empty strings (same as `value`); the "needs something" rule includes them. No type checking of the ref. Alternative — skipping even the string check — would let non-strings reach netlistmod with an opaque error.
- **UI visibility**: a row shows DC/AC when `/^[vi]/i.test(ref)` or the entry already has a `dc`/`ac` key (any case). When the ref is not V/I but the keys are present, the inputs get a warning style (existing CSS colour tokens or a new `.warn` class in `app.css`, plus a `title` tooltip explaining that only V/I sources support DC/AC) so the stale values are noticeable and removable; the spec requires preserving content, so they are never dropped silently. Handlers mirror `setValue` (empty text deletes the key).
- **Value input hidden for V/I**: `showValue` is false for V/I refs unless a non-empty `value` is stored, in which case it is shown with the same warning style. New rows start as `{ref}` without an empty `value`, so a row switched to `V1` never carries an invisible empty value that would fail validation.
- **Netlist picker**: no change; refs still come from the netlist's designators.

## Risks / Trade-offs

- [Several case variants of one key] → last wins; documented, not validated.
- [Name-based `V`/`I` test misclassifies refs such as subcircuit `X…` or unusual designators] → acceptable: the UI is a convenience and netlistmod reports the real error.
- [`ac` has no effect on `op` results] → documented in usage; harmless.
