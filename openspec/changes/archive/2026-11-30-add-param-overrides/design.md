## Context

A study's `parameters` entries are validated in `cli.py`'s config validation and applied by `_apply_parameter` to a private netlist copy in `_prepare`. The harness netlist is built from that copy, so a new entry kind is picked up by op, tran and ac studies, with or without sources, with no other changes. An entry is a model entry when it has `model`; any other entry is treated as a component (`ref`) entry. The web UI makes the same split with `isModelEntry` in `editors.js`.

netlistmod 0.9 already handles top-level `.param`:
- `Netlist.params` is a `ParamTable`, keyed by case-folded name, whose values are tuples of `ParamAssignment`.
- `Netlist.params.set(name, value)` replaces the value of the assignment that takes effect (the last one), or adds `.param name=value` after the last top-level `.param`. It returns a new `Netlist`.
- A value without braces must be a single SPICE value; `n*2` is refused, `{n*2}` is accepted.

`netlist_info` in `web/projects.py` already turns netlistmod values into text with `_setting_text`, which puts back the braces of a `Formula`.

## Goals / Non-Goals

**Goals:**
- Route `.param` entries through the code paths that already exist (validation → `_apply_parameter` → `_prepare`), so harness and failure isolation need no changes of their own.
- Reuse the UI patterns that already exist (Combo picker, autopopulate on commit, reset button with undo history) instead of adding new ones.

**Non-Goals:**
- Evaluating or checking `.param` expressions in kicadspice.
- Reordering `.param` lines. netlistmod's placement (after the last top-level `.param`) is accepted as it is.

## Decisions

1. **The entry kind is chosen by its key: `param` vs `model` vs `ref`.** In validation, `"param" in parameter` routes to a new `_validate_param_entry`, matching `_validate_model_entry`. It rejects:
   - a `ref` or `model` alongside `param`;
   - a `param` or `value` that is not a non-empty string;
   - any `params`, `dc` or `ac` key, checking `dc` and `ac` case-insensitively through the existing `_source_settings`.

   The existing `ref`/`model` exclusivity message is broadened to "must name exactly one of 'ref', 'model' or 'param'". *Alternative:* a `{"kind": "param", ...}` discriminator. Rejected: the existing entries are told apart by their keys, and the issue's example reads naturally without one.

2. **Apply with `netlist.params.set(name, value)`**, using its default placement (`AFTER_LAST_PARAM`). This puts a new line after the last top-level `.param`, or right after the title when there is none, which is what the spec requires. Pass no `placement` argument. It runs in a new `_apply_param_entry`, dispatched first in `_apply_parameter`. A `SpiceNetlistError` is re-raised in the existing style: `Cannot set .param {name!r}={value!r}: {error}`. This is the only edit call, so no netlist text is parsed outside netlistmod. *Alternative:* `DirectiveEditor.add`/`replace` with a hand-built `.param` line. Rejected: it duplicates the upsert logic and would need us to find the existing line ourselves.

3. **Simulator failures are not attributed to a param.** An undefined name in a `.param` expression shows up as an ngspice failure. It is reported through the existing simulator-failure path with ngspice's output. kicadspice does not try to work out which entry caused it.

4. **`netlist_info` adds a `param_defs` key** (the existing `params` key already holds component and model settings): `{name: value_text}`.
   - It is built from `netlist.params.items()`.
   - Each name is spelled as its first assignment and takes the last assignment's value, through `_setting_text`.
   - It follows insertion order, which netlistmod gives in netlist order.

   *Alternative:* nesting it under `params` as `params.globals`. Rejected: `params` is documented as settings on element lines and model cards, and a sibling key keeps `docs/api.md` simple.

5. **UI: a third entry template in `app.js` and helpers in `editors.js`.**
   - `isParamEntry = p => "param" in p`. `refOptions` must count only component entries (neither `model` nor `param`), so it stops mixing `.param` names into ref suggestions.
   - `paramDefOptions(index)` suggests `netlist.param_defs` names minus those of the study's other `.param` entries.
   - Committing a name calls `fillParamValue(p, text, was)`. It does nothing when the name is unchanged, the netlist is unavailable, the name is undefined, or `p.value` is non-empty.
   - `canReset`, `resetIsNoop` and `resetEntry` get a `.param` branch that compares and sets `value` instead of `params`. The undo history records `{parameter, before}`, where `before` holds the previous value, and `undoReset` restores `value` for `.param` entries. This keeps one Ctrl+Z history for all resets.
   - **+ Add .param** pushes `{param: "", value: ""}`.

6. **Test fixture `tests/assets/param_divider`.** It is a copy of `basic_R_divider` with a schematic text directive `.param n=2 m=2 R_base=10k` (or three lines) and resistor values `{n*R_base}` and `{m*R_base}`. The `.cir` is checked in, written as KiCad would export it, so tests don't need kicad-cli. The asset's schematic and `.cir` must agree: the `.cir` holds the `.param` lines, `R1 VCC /Vout {n*R_base}` and `R2 /Vout 0 {m*R_base}` across `V1 VCC 0 DC 5`.

7. **New studies start with the netlist's `.param` values; existing studies are never changed.**
   - **UI:** `addStudy(type)` in `app.js` builds the new study's `parameters` from `netlist.value.param_defs` when the netlist is available (`[{param, value}, ...]` in order). Otherwise the study starts without `parameters`, as it does today.
   - **Server:** `create_config` reads the same definitions through a small shared helper in `projects.py`, the one `netlist_info` uses to build `param_defs`. When there is at least one definition, it adds `parameters` to the starter study. A missing or unreadable netlist is ignored there, so creating the config never fails because of it.
   - Nothing runs on load or when netlist info arrives, so a removed entry stays removed and opening a project never marks it as changed.
   - *Alternatives considered:* adding missing entries on every project open (marks configs as changed on open, and removed entries come back), and a manual "copy from netlist" button. The user chose seeding at study creation only. A schematic doesn't need `.param` lines; seeding just helps schematics that already have them.

8. **Sallen-Key AC fixture `tests/assets/sallen_key_param`.** It is a copy of `sallen_key`: same topology and nets, TL072 from `jellybean.lib` through `tests/support.py`, skipped like the `sallen_key` tests when the library is unavailable. It is written with [Levido's](https://circuitcellar.com/resources/quickbits/sallen-n-key-filter/) ratios:
   - `.param R=10k C=10n m=1 n={sqrt(2)}`;
   - input resistor `{m*R}`, second resistor `{R/m}`;
   - feedback capacitor (resistor junction to `/OUT`) `{n*C}`, ground capacitor (non-inverting input to `GND`) `{C/n}`.

   So f0 = 1/(2πRC) ≈ 1591.5 Hz for any m and n, and Q = n/(m + 1/m). For a unity-gain low-pass, |H(f0)| = Q and the phase at f0 is −90°.
   - Each test reads the response at f0, using a narrow `lin` sweep around f0 or interpolating a `dec` sweep.
   - It checks the phase is −90° ± a few degrees and the magnitude is ≈ 0.707 (as set), ≈ 1.0 (`n=2`) and ≈ 0.8 (`m=2, n=2`) within a few percent. The TL072's finite gain-bandwidth gives a small error at 1.6 kHz.
   - The fixture also covers a `param_defs` brace value (`"n": "{sqrt(2)}"`).
   - The existing `sallen_key` asset stays unchanged, because its tests depend on its fixed values.

## Risks / Trade-offs

- **Ordering.** ngspice evaluates `.param` lines in order. An override like `{"param": "n", "value": "{m*2}"}`, where `m` is defined after `n`, may fail in ngspice. → This is accepted. The failure is isolated and reported with ngspice's output, and `docs/usage.md` notes that new variables are added after the existing `.param` lines.
- **Expressions must be in braces** (`{n*2}`). netlistmod refuses a bare expression. → The docs example uses braces, and the error passes netlistmod's reason through.
- **Starter values go stale.** If the schematic's `.param` values later change, a study created earlier keeps the old values in its entries. → This is accepted. Each entry shows a reset button while its value differs from the netlist's.
- **Static UI tests.** The browser behaviour (filling in the value, reset, undo) is covered by source-level checks in `tests/test_web.py`, matching the existing style, plus a manual check. → The existing reset-button source test, which counts `class="reset-params"` occurrences, must be updated from 2 to 3.
