## Context

The proposal covers the motivation, and the three delta specs hold the requirements. The user chose three things when this change was proposed: the preview runs through ngspice on the server, rows show a collapsed summary and expand one source at a time, and the preview window comes from the function's own timing.

What exists today:
- **`harness.py`**
  - `STIMULI` maps `SIN` and `PULSE` to `(required, optional)` names.
  - `_validate_stimulus` allows only numbers.
  - `render_source` fills every positional gap with `0`.
  - `is_bare_value(text)` asks netlistmod whether `V1 a 0 DC <text>` parses as one DC-only source. `DC` and the tran analysis values already use it.
- **netlistmod**
  - It parses every ngspice source function (`SourceSpec(name, args, params)`), including `PWL … r= td=`.
  - It exposes values only as text (`NumericValue.text`). It has no numeric conversion.
- **ngspice 47** was checked by hand while this change was planned (scratch netlists, `-b`):
  - Each function runs with only its required parameters.
  - Some zero-filled gaps are not the default. With PULSE `pw` = 0 the output is a TSTEP-wide pulse, not TSTOP. AM `vma` = 0 removes the modulation, and TRRANDOM `param1` = 0 gives a constant.
  - Other gaps are safe to fill with 0: PULSE `td`, `tr` and `tf`, SIN `f`, and EXP `td1` and `tau1`. EXP `td2` = 0 is not its default (found by the comparison test).
  - `.param p=5u` followed by `.tran {w/500} {w}` with `w={p_td + 2*p_per}` evaluates as expected.
- **UI**
  - `editors.js` `useStudyEditors` owns the source editing (`dcValue` and `setDc`, nets, copy and merge).
  - The `app.js` template draws each source as two `.row`s. A stimulus appears only as a badge.
  - The Config panel is usually 300–420 px wide.

## Goals / Non-Goals

**Goals:**
- One function table on the server drives validation, rendering, gap filling, preview windows and the UI's editor fields. The browser fetches it and does not keep its own copy.
- No SPICE number is converted to a float in kicadspice. Values stay text end to end, and ngspice evaluates them, which includes the preview window. netlistmod remains the only validator.
- A source row stays at two lines while collapsed, however many parameters its function has.

**Non-Goals:**
- `EXTERNAL`, RF ports (`portnum`, `z0`), PWL `file=`, `PWL REPEAT`/`FOREVER`, and the `DISTOF` inputs.
- `I` sources, AC magnitude or phase on harness sources, and the xs-compatibility PULSE phase.
- Checking ranges or units (for example `mdi ≤ fc/fm` or ascending PWL times). ngspice reports these when the study runs.
- Interactive plots for the preview (zoom, cursors). The preview is a static picture.
- Overlaying the stimulus on run results.

## Decisions

### D-S1: One function table in `harness.py`, served to the UI
`STIMULI` becomes a table of `StimulusFunction` entries. Each entry has `name`, `params` (ordered `Param(name, label, required, default_label, fill)`), `window`, and for PWL `points=True`.

`default_label` is the text the UI shows as a placeholder (`"0"`, `"TSTEP"`, `"TSTOP"`, `"1/TSTOP"`, `"90"`, `"td1+TSTEP"`). `fill` is the literal used for a gap, or `None` when there is none (D-S3). `assumed` is the value the preview writes out for an analysis-dependent default (D-S5).

A new `GET /api/stimulus/functions` returns the table as JSON (name, params with label, required, default and whether a gap fill exists, and `points`). The UI builds its function picker, grids, placeholders and gap warnings from this response.

- *Alternative:* a copy of the table in `editors.js`. It is faster to load, but the two copies could drift, and the server is the authority on what validates. The table is small and is fetched once per page load.

### D-S2: Values validated one by one with `is_bare_value`
Each parameter value and each PWL coordinate is either a number (not a bool) or a string for which `is_bare_value` is true. Validation runs per value, so the message can name the source, the parameter (or `points[i][j]`) and the value.

Because a value cannot add tokens to the line, `1)` and `5 AC 1` are rejected. `1u`, `2.5MEG` and `{x}` are kept, and the simulator decides what they mean.

Unknown parameter names are still rejected, so typos show up. `points` must be a list of at least one two-element list.

### D-S3: Gap fills come from the table, verified against ngspice
`render_source` emits the required parameters, then the optional ones up to the last one given. A missing one in between is replaced by its `fill`. When `fill` is `None`, validation has already failed with ``"… sets 'per' but not 'pw', which has no default value it can be filled with"``.

Starting fills:

| Function | Fill values | No fill |
|---|---|---|
| PULSE | `td` = `tr` = `tf` = 0 | `pw`, `per` |
| SIN | `f` = `td` = `theta` = 0 | |
| EXP | `td1` = `tau1` = 0 | `td2` |
| SFFM | `mdi` = 90; `td` = `phasem` = 0 | `fc`, `fm` |
| AM | `vma` = 1; `td` = `phasem` = 0 | `fm`, `fc` |
| TRNOISE | `namp` = `rtsam` = 0 | `nalpha`, `rtscapt` |
| TRRANDOM | `td` = 0; `param1` = 1 | |

The last parameter of a function never needs a fill.

A parametrised test runs ngspice twice for each deterministic fill, once with the parameter omitted and once with the fill written in, and asserts that the waveforms are equal. These are pytest integration tests marked like the existing simulation tests.
- A fill whose two waveforms differ moves to the "no fill" column.
- A "no fill" entry may move to a fill when the test shows that 0 reproduces the default.
- The random functions (TRNOISE, TRRANDOM) use only the manual's constant defaults, so they are not compared.

This replaces the old rule that every gap is 0. It is a bug fix for PULSE `pw` and `per`, and it is noted in docs/usage.md.

### D-S4: PWL is stored as `points` plus named `params`
```json
{"type": "PWL", "points": [[0, 0], ["1u", 5], ["4u", 0]], "params": {"r": 0, "td": "10u"}}
```
This renders as `PWL(0 0 1u 5 4u 0) r=0 td=10u`. Storing the points as a list of pairs keeps them ordered and editable as rows. Putting them inside `params` would mix a list into a map of scalars.

### D-S5: The preview is one source run through ngspice, with assumed defaults and a `.param` window
`POST /api/stimulus/preview` takes `{"stimulus", "DC"?, "width"?}`, where `width` is 1–2000 and defaults to 200.
- The stimulus is validated through `validate_sources` with a synthetic one-entry list, so the messages match a save.
- For the preview only, each omitted parameter whose default depends on the analysis is written out as its default under TSTOP = 1 ms and TSTEP = 1 µs. Earlier gaps are filled as in D-S3. The function table holds these values in an `assumed` field per parameter:

  | Function | Assumed values |
  |---|---|
  | PULSE | `tr` = `tf` = `1u`; `pw` = `per` = `1m` |
  | SIN | `f` = `1k` |
  | EXP | `tau1` = `tau2` = `1u`; `td2` = `{p_td1+1u}` (`td1` defaults to 0) |
  | SFFM | `fc` = `500k`; `fm` = `5k` |
  | AM | `fm` = `5k`; `fc` = `500k` |

  Because every analysis-dependent value is explicit, the preview's own `.tran` settings cannot change the waveform's shape. The saved config and the study harness never receive these values.
- A temporary directory under the `RunStore` scratch holds this netlist:
  ```
  .title kicadspice stimulus preview
  .param p_<name>=<value> …        (the given or assumed values the window and step use)
  .param kw={<window expression>}
  .param ks={<step expression>}
  Vpreview n 0 DC <dc> <function with assumed values>
  Rpreview n 0 1
  .tran {ks} {kw} 0 {ks}
  .end
  ```
  `ks` is passed as both the print step and TMAX, so ngspice really steps that finely. That matters for a fast AM or SFFM carrier.
- The netlist runs with `run_ngspice(…, timeout=10)` and is read with `rawfile`. `waveform.window` decimates the result to `width`, and the directory is removed before the response is sent.
- The response is `{"t0", "t1", "points", "decimated", "time", "values", "random"}`.
- A `SourceError` and an ngspice failure both return 422 `{"error"}`. The ngspice error carries the simulator output tail that `run_ngspice` already adds.

Window and step expressions, written with the `p_` parameters after the assumed values are applied:

| Function | `kw` (window) | `ks` (step) |
|---|---|---|
| PULSE | `per` given: `td + per`. Otherwise `1.1*(td + tr + pw + tf)` | `kw/1000` |
| SIN | `td + 1/f` | `kw/1000` |
| EXP | `td2 + 5*tau2` | `kw/1000` |
| SFFM | `td + 1/fm` | `max(min(kw/1000, 1/(20*fc)), kw/20000)` |
| AM | `td + 1/fm` | `max(min(kw/1000, 1/(20*fc)), kw/20000)` |
| TRNOISE | `max(200*nt, 10*(rtscapt + rtsemt))`, with missing RTS terms as 0 | `kw/1000` |
| TRRANDOM | `td + 50*ts` | `kw/1000` |
| PWL | `td + tlast`, plus `(tlast - r)` when `r` is given. `1m` when the result is 0 | `kw/1000` |

A missing `td`, `td1` or `rts…` term counts as 0 in an expression (`p_td=0`). `tlast` is the last point's time text.

Because ngspice evaluates the expressions, kicadspice never converts `5u` to a number. The `.param` names carry a `p_` prefix so they cannot clash with the user's `{…}` names. A window expression that ngspice rejects, such as `f` = 0, comes back as the preview error.

- *Alternative:* parse SPICE numbers in Python to compute the window. Rejected because it duplicates value parsing outside netlistmod and ngspice.
- *Alternative:* fall back to a fixed 1 ms window, with a note, whenever a timing parameter is defaulted. Replaced by the assumed defaults at the user's request, so a SIN without `f` shows exactly one 1 kHz period.

### D-S6: UI layout uses a two-line collapsed row and one expanded editor
A collapsed row has two lines:
1. `[name] [function ▾] [summary………] [▸] [×]` (Remove became an × button to fit a 280 px panel)
2. `[+ net] [− net] DC [__] [sparkline 64×20]` (drawn from 96 px of preview data)

The summary is the rendered SPICE function text from the table order. It is cut to about 28 characters with `…` and has the full text as its tooltip.

The expanded editor appears below the two lines. Opening it closes any other open editor, using `expandedSource` in the App.

The editor contains:
- a two-column CSS grid of `label` and input, with `*` on required fields and placeholders from `default_label`;
- for PWL, a compact `t | v | ×` table with `+ point`, followed by `r` and `td`;
- a preview SVG at 100% × 72 px, with its t-span and min and max as small labels, and a "random sample" tag;
- for PWL, an "Import…" button (D-S9);
- for op studies, the line "Operating point uses the value at t = 0".

In a 320 px panel, an 8-parameter function takes 4 grid rows.

### D-S7: Editor state in `editors.js`
Stimulus values follow the existing rule for `setDc`: untouched values keep their JSON type, an edit stores the text, and an empty field removes the key.

`setFunction(source, type)` remembers the outgoing stimulus in a `WeakMap<source, {type: stimulus}>`. Switching back restores the remembered stimulus, and nothing about it is saved. `None` deletes `source.stimulus`.

`gapWarnings(source)` lists the missing parameters that have no fill and are before a parameter that is set, using the table's flag.

Copying sources between studies needs no changes, because it already deep-copies `stimulus`.

### D-S8: Previews are debounced, abortable and cached
`usePreviews()` keys each request by `JSON.stringify({stimulus, DC})`.
- It waits 400 ms after the last edit.
- It aborts an outstanding request for the same source when a newer one starts.
- It caches results in a Map with up to 64 entries, so expanding a row, switching studies and re-rendering do not refetch.
- The sparkline asks for `width` 96 and the expanded preview for 320. These are two cache entries, and the expanded one is fetched only while the row is open.
- A failed preview is cached too, until the stimulus changes.

`StimulusSparkline` is a small SVG polyline component that normalises to the min and max. Its failed state is a dashed `--danger` outline and the tooltip shows the error. No uPlot instance is created per row.

### D-S9: PWL points are imported in the browser, not referenced with `file=`
The PWL editor's "Import…" button opens a hidden `<input type="file">`. The file is read with `File.text()`, and a pure `parsePwlText(text)` helper in `editors.js` turns it into points. The helper returns either `{points}` or `{error, line}`:
- It splits lines on `\r?\n` and skips blank lines and comment lines (`*`, `#`, `;`).
- It splits each line on `/[\s,;]+/` after trimming.
- If either field of the first data line fails `Number.isFinite(Number(field))`, that line is skipped as a header.
- Every other line must have exactly two fields. The fields are kept as text.
- More than 10,000 points, or none, is an error.

On success, the points replace the stimulus's `points`. A `confirm()` comes first when there is more than one point already.

Nothing is sent to the server and the config keeps no file reference, so the harness stays file-free and portable.

- *Alternative:* a `file` key relative to the project, rendered as an absolute path in the harness. Deferred, because it needs path checks against `--root` and a file picker on the server side. It can be added later for files that are regenerated.

The parser has no test runner on the JS side, so its cases are checked by hand. A small `tests/assets` example file (`pwl_example.txt`) is added for that check and for the docs.

## Risks / Trade-offs

- **Each preview costs one ngspice run (about 50–150 ms).** The debounce and cache limit the number of runs. With many stimulated sources, the first page view starts one request per source, and FastAPI's threadpool runs them in sequence. → This is acceptable for a local tool, and it can be revisited if it becomes slow.
- **A slow preview.** A tiny `nt`, or a `.param` window that is huge relative to its step, could make a preview slow. → Runs time out after 10 s, the 1000-step `.tran` bounds most cases, and the timeout message is shown as the preview error.
- **Fill values can depend on the ngspice version.** → The ngspice comparison test pins them for ngspice 47 in CI. A failing test points at the table entry.
- **The preview can differ from the run.** When a parameter is left at an analysis-dependent default, the preview assumes TSTOP = 1 ms and TSTEP = 1 µs, so it can differ from the study's run. For example, a SIN without `f` is a 1 kHz sine in the preview but runs at 1/TSTOP. → The user accepted this with no note in the UI. The placeholders (`1/TSTOP`, `TSTEP`) show which inputs are defaulted.
- **Imported PWL files can be large.** → The 10,000-point limit keeps the config readable and the editor responsive. Each point is a row in the editor; long lists scroll inside a box of limited height.
- **The extra endpoints add load-time requests.** `GET /api/stimulus/functions` is fetched once and the preview endpoint is used often. Neither touches the root.

## Migration Plan

- Existing configs with numeric `SIN`/`PULSE` stimuli validate and render identically, except where a PULSE relied on a zero-filled `pw` or `per`. Those configs now fail validation with a message that says which parameter to set.
- Nothing needs to be rolled back beyond reverting the change.

## Open Questions

None. The user settled the following during review:
- the preview engine, layout and window;
- the assumed TSTOP = 1 ms and TSTEP = 1 µs, with no note about the analysis;
- PWL import instead of `file=`;
- excluding RF ports.

## Implementation Notes

- **The netlistmod start-up cost.** The first netlistmod parse in a process builds its grammar (about 11 s). Threads that start parsing before that build finishes each build their own, competing for the CPU. A fresh server that got the page-load netlist request, a save and the previews at once took about 45 s.
  - `harness.netlistmod_ready()` now does the build once under a lock.
  - The server starts that build in a background thread at startup.
  - The routes that parse (save, netlist, run, preview) wait for it through a FastAPI dependency.
- **Preview errors show the first ngspice error.** The run-path tail of the log would show only knock-on errors, such as `p_f` undefined instead of the user's `{nope}`. Validation messages lose the meaningless "Study 'preview' source 'preview'" prefix.
- **The ngspice comparison test moved EXP `td2` to "no fill"** (0 is not `td1 + TSTEP`). It also showed that a fill only matters with a later parameter set. Each fill is therefore compared against the explicit default in that context. Comparing it against the omitted parameter misleads: PULSE `tf` = 0 with `pw` omitted changes ngspice's `pw` default.
