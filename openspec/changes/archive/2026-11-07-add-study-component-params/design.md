## Context

`_prepare_netlist` in `src/kicadspice/cli.py` loads the netlist via netlistmod and calls `netlist.set_value(ref, value)` per `parameters` entry. `run_study` already converts `SpiceNetlistError`, `RawReadError`, `RuntimeError` and `LookupError` into a per-study error outcome. netlistmod (sibling repo) exposes `set_param(designator, name, value)` for R/C/L/D/Q/M/J/Z (and F/G `m=`), and `set_instance_param(designator, name, value)` for subcircuit (`X`) lines; each raises `EditError` (a `SpiceNetlistError`) with an explanatory message when unsupported. In `clk_pulse.cir`, `XRV1 ... POT_OJ R=100k POS=0.7` is an X line.

## Goals / Non-Goals

**Goals:**
- Let a `parameters` entry set named parameters, alone or with `value`.
- Surface netlistmod and solver failures to the user with enough context to explain why.

**Non-Goals:**
- Any kicadspice-side knowledge of which element types accept value/params, or valid parameter names/values.
- Editing model (`.model`) or `.param` statements; only per-component settings.
- Non-string setting types or expressions beyond passing the string through.

## Decisions

1. **Route by designator prefix, validate nothing.** For each `params` item, call `set_instance_param` when the `ref` begins with `X` (case-insensitive), otherwise `set_param`. This is pure dispatch to the netlistmod call that matches the line kind, not a rule about what is allowed; netlistmod still rejects unsupported combinations. Alternative: try `set_param` and fall back on `EditError` — rejected as it relies on error-message semantics and could mask the real error. Alternative: ask netlistmod for the element kind — not needed for this one-bit decision, and would duplicate netlist inspection only if netlistmod offered no cheap way; revisit if a netlistmod query exists.
2. **Order: `value` then `params`, entries in listed order.** Deterministic and matches existing in-order application.
3. **Config validation stays structural.** Entry is an object; `ref` non-empty string; at least one of `value` / `params`; `value` (if present) non-empty string; `params` (if present) a non-empty object whose keys are non-empty strings and values non-empty strings. Everything semantic is left to netlistmod/ngspice.
4. **Error context.** Wrap `SpiceNetlistError` raised during an edit so the study error reads like `parameters entry 'XRV1' param 'POS': <netlistmod message>` (and `... value: ...` for `value`), preserving the original message. Solver failures (`RuntimeError` from ngspice) already propagate as the study error; the ngspice output text is included unchanged, and the study-level message names the study. Do not translate or interpret either message.

## Risks / Trade-offs

- [Designator-prefix routing misroutes an unusual X-prefixed element] → netlistmod then returns an explanatory `EditError`, reported to the user; acceptable per "no rules-based checking".
- [Solver errors may be terse] → pass the raw ngspice message through unchanged; improving it is out of scope.
- [Previously rejected entries lacking `value` now pass validation] → intended; documented in usage.
