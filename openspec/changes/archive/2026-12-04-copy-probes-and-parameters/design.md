## Context

Copy sources lives in `useStudyEditors` (`editors.js`):
- `copySources` lists the candidates.
- `startCopy(event)` reads the chosen study from a native `<select>`.
- `finishCopy(mode)` applies the user's choice.
- `mergeSources` does the merge.

The App owns `copyPrompt`, which holds `{ incoming, clashes }`. The template renders the prompt banner below the sources only, with buttons hard-wired to `finishCopy`. Selecting another study clears `copyPrompt` through a `watch(selectedId)` in `app.js`.

Probes are `{ voltage: [...], current: [...] }`; older configs may use a bare list. They are read through `probesOf` and edited through `editableProbes`. Parameter entries come in three kinds, told apart by `isParamEntry` (has `param`), `isModelEntry` (has `model`) and otherwise `ref`. The UI already compares SPICE names case-insensitively (`sameName`).

There is no JS test runner. Web tests are Python static checks, plus, since #15, a Node-run test of a pure helper that is skipped when Node is missing.

## Goals / Non-Goals

**Goals:**
- One picker and one prompt implementation for all three sections, so #43 can move them as units.
- Keep the merge rules in pure functions that a Node test can exercise.

**Non-Goals:**
- Copying from another project or config.
- Picking a subset of a study's probes or parameters. The whole set is merged; the user removes what they don't want.
- Any change to how copy sources merges, including Keep both.

## Decisions

**A `CopyFrom` component wrapping the existing native `<select>`.** Props: `label` (e.g. `Copy probes from…`) and `candidates` (`[{ id, name, count }]`). It emits `pick(id)` and resets itself to the placeholder. It renders nothing when `candidates` is empty. Keeping a native select preserves the keyboard and screen-reader behavior copy sources has today. A `Combo`-style list was considered and rejected: it would add typing and filtering that a short list of studies doesn't need.

**The prompt becomes a description plus a callback.** `copyPrompt` holds `{ section, clashes, modes, apply }`:
- `section` is `"sources"` or `"parameters"`.
- `clashes` are display labels.
- `modes` is the subset of `skip`, `overwrite` and `both` to offer.
- `apply(mode)` performs the merge.

A `CopyPrompt` component renders it. Each section shows it only when `copyPrompt.section` matches. Starting any copy first sets `copyPrompt` to `null`, so an open prompt is dropped without changes, and the existing `selectedId` watch keeps covering study switches. The alternative was a separate prompt ref per section. It was rejected because the spec allows only one open prompt, and separate refs would need extra code to enforce that.

**Pure merge helpers, exported from `editors.js`:**
- `mergeProbes(study, from)`: per kind, appends the missing probes through `editableProbes`, comparing case-insensitively. It returns nothing to prompt about.
- `parameterKey(entry)`: returns `"ref:r1"`, `"model:__rv1"` or `"param:r_base"`, or `null` when the name is empty. The kind is decided the same way as by `isParamEntry` and `isModelEntry`.
- `parameterClashes(list, incoming)` and `mergeParameters(list, incoming, mode)` mirror the existing source helpers. Overwrite replaces the entry object at its index; skip drops the incoming entry.
- `copySources`, `startCopy` and `mergeSources` are rebuilt on these pieces. `mergeSources` keeps its current behavior.

Clash labels for parameters show the name as written in the current study, with `model ` or `.param ` prefixed for those kinds, e.g. `R1, model __RV1`.

**Candidates and counts are computed per section** from the config's other studies: probe count = voltage + current, and parameter count = entries with a non-null `parameterKey`. Read-only study types can be copied from, as with sources, because their probes and parameters have the same shape.

## Risks / Trade-offs

- [Reset history] `resetEntry` and `canReset` track netlist values per entry object. Copied entries are new objects and start with no reset history, and an overwritten entry loses its history. → This is acceptable: reset still works against the netlist values, and only the "undo reset" memory is lost.
- [Duplicates in the source study] A source study may have two entries for the same target. → Incoming entries are merged one at a time against the study as it stands. With Overwrite the later one wins in place, matching how the CLI applies entries in order.
- [Layout churn] #43 will rearrange these sections. → The picker and prompt are self-contained components, so #43 only moves them.
