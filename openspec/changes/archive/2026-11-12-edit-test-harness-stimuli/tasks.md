## 1. Function table, validation and rendering

- [x] 1.1 Replace `STIMULI` in `harness.py` with the `StimulusFunction`/`Param` table for PULSE, SIN, EXP, PWL, SFFM, AM, TRNOISE and TRRANDOM. Give each parameter its label, required flag, `default_label`, `fill` and `assumed` value, and give each function its window and step expressions (D-S1, D-S3, D-S5). Verify with a unit test that each function's parameter order and required set match the delta spec table
- [x] 1.2 Rework `_validate_stimulus` (D-S2, D-S4). Verify with `tests/test_harness.py` cases that check the message names the source and parameter:
  - number-or-`is_bare_value` values;
  - unknown and missing parameters;
  - `points` shape for PWL;
  - unsupported types, including `EXTERNAL`, with the supported list in the message;
  - the gap-without-fill rule.

  Update the old test that rejected `f="8"`, which is now valid, and make the missing-`f` case use `va`
- [x] 1.3 Rework `render_source` for table-driven gap fills, string values and `PWL(…) r= td=` (D-S3, D-S4). Verify with unit tests for each spec scenario: SPICE strings in PULSE, `SIN(0 1)`, `PULSE(0 5 0 0 0 1m)` and the PWL line. The existing `SIN(-4.5 4 8)` and numeric-DC tests should still pass
- [x] 1.4 Add simulation tests against ngspice 47, skipped like the existing ones when ngspice is missing (D-S3). Verify that pytest passes on both:
  - a parametrised test that runs each deterministic fill twice, omitted and written out, and asserts equal waveforms. Move any entry that fails to "no fill";
  - a tran study with one source of every function using only its required parameters, which runs without error.

## 2. Preview and function endpoints

- [x] 2.1 Add the preview builder (D-S5):
  - write the assumed defaults explicitly (TSTOP = 1 ms, TSTEP = 1 µs) into the preview netlist only;
  - add `p_`-prefixed `.param` lines and the `kw` window and `ks` step expressions from the table;
  - use `.tran {ks} {kw} 0 {ks}`;
  - work in a scratch subdirectory that is removed after use.

  Run the netlist with `run_ngspice(timeout=10)`, read it with `rawfile`, and decimate with `waveform.window`. Verify with tests that:
  - `PULSE(0 5 1u 10n 10n 2u 5u)` spans 0–6 µs with one pulse up to 5;
  - a PWL ending at `4u` spans 0–4 µs;
  - `SIN(0 1)` spans 1 ms and crosses zero upward only at its start and end (one 1 kHz period);
  - `AM(0 1)` spans 200 µs with a step of at most 0.1 µs;
  - every function's preview has a window of at least one step;
  - TRNOISE and TRRANDOM return `random` true;
  - the harness for a study with `SIN(0 1)` still renders `SIN(0 1)`.
- [x] 2.2 Add `POST /api/stimulus/preview` (pydantic body, `width` 1–2000, 422 `{"error"}` for a `SourceError` or an ngspice failure) and `GET /api/stimulus/functions`. Verify with `tests/test_web.py` cases for a valid preview, a `"1 AC 1"` parameter, an ngspice-rejected stimulus whose error carries the simulator reason, a `width` out of range, the functions JSON shape, and no file written under the root

## 3. Editor state

- [x] 3.1 Fetch `/api/stimulus/functions` once in the App and pass it to `useStudyEditors`. Add the following (D-S7):
  - `stimulusValue` and `setStimulusParam`, following the setDc rule;
  - `setFunction` with the per-source WeakMap memory, where None removes the stimulus;
  - the PWL point add, remove and edit helpers;
  - `gapWarnings`;
  - `stimulusSummary`, the abbreviated SPICE text.

  Verify by hand in the browser pane, with saves checked in the JSON file, that:
  - an untouched numeric stimulus saves unchanged;
  - an edited value saves as text;
  - an emptied field removes its key;
  - a function switch restores earlier values;
  - None removes `stimulus`.
- [x] 3.2 Add `usePreviews()`, with a 400 ms debounce, AbortController per source and a 64-entry cache keyed by `{stimulus, DC}` and width (D-S8). Verify by hand with the network log:
  - typing a value sends one request after typing stops;
  - re-expanding a row does not refetch;
  - a newer edit aborts an outstanding request.

## 4. Layout and preview components

- [x] 4.1 Restyle the source rows in the `app.js` template and `app.css` (D-S6):
  - the two-line collapsed row with the function picker, the ellipsised summary with a full-text tooltip, the expand toggle and the sparkline;
  - one expanded editor at a time, holding the two-column parameter grid with `*` and default placeholders, the PWL point table, gap warnings and the op-study note;
  - a read-only badge for an unknown stimulus type;
  - read-only summaries for other study types.

  Verify the "Set a pulse stimulus", "Edit PWL points", "Gap highlighted", "One editor expanded", "Remove a stimulus" and "Other study types read-only" scenarios by hand. Also check that a collapsed row stays two lines at a 320 px Config panel width
- [x] 4.2 Add the `StimulusSparkline` SVG component (64×20 on screen from 96 px of data, failed state with error tooltip) and the expanded preview SVG (100% × 72 px, t-span, min and max labels and "random sample" tag), with light and dark tokens (D-S6, D-S8). Verify by hand that:
  - the "Sparkline follows edits" and "Preview reports an error" scenarios hold;
  - a failing preview does not block Save or Run;
  - both themes render.

- [x] 4.3 Add PWL import (D-S9): an "Import…" button with a hidden file input, the pure `parsePwlText` helper (separators, comments, header skip, two-field rule, 10,000-point limit, text kept as written), a confirmation before replacing more than one point, and an error message naming the line. Add `tests/assets/pwl_example.txt`. Verify the "Import PWL points from a file" and "Malformed import refused" scenarios by hand, and that the network log shows no request for the import

## 5. Docs and final checks

- [x] 5.1 Update `docs/usage.md` with:
  - a stimulus table listing every function and its parameters (required and optional);
  - the SPICE-string values, the PWL format and file import, and the gap rule, including the PULSE `pw`/`per` change;
  - the UI editing, and the preview's window and its assumed TSTOP = 1 ms and TSTEP = 1 µs.

  Update `docs/api.md` with the two new endpoints and a `curl` example. Verify that the examples in the docs run as shown against `kicadspice serve`
- [x] 5.2 Run the full suite with ngspice 47 on PATH and `openspec validate edit-test-harness-stimuli --strict`. Verify that both pass, and that the existing `clk_pulse` tran study still runs from the UI with its SIN source now editable
