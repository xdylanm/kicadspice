## Why

The UI can set a harness source's nets and DC value, but its stimulus is shown only as a read-only badge. The config accepts only `SIN` and `PULSE`, and only with plain numbers, so a tran study's input signal still has to be written by hand in the JSON. This change makes the stimulus editable in the UI, supports every ngspice independent-source function that a batch run can use, and shows a small preview of each waveform. Users can then set up and check a test signal without leaving the browser.

## What Changes

- **All ngspice source functions.** A harness source's `stimulus` can be any function in section 4.1 of the ngspice manual except `EXTERNAL`:
  - `PULSE` (gains `np`), `SIN`, `EXP`, `PWL`, `SFFM`, `AM`, `TRNOISE` and `TRRANDOM`.
  - Parameters keep ngspice's names and positional order.
  - `PWL` takes a list of `[time, value]` points and its named `r` and `td` options.
  - The RF-port options are out of scope: they are not a source function, and they only matter for S-parameter analysis.
  - PWL `file=` is not supported in the config. Instead, the PWL editor can import a two-column time/value file (ngspice's PWL file format, or CSV) into `points`. The file is read once in the browser, so the config stays self-contained and the harness never reads files.
- **Permissive values.** Each stimulus parameter can be a JSON number or a SPICE value string such as `"1u"` or `"2.5MEG"`.
  - A string is accepted when netlistmod reads it as one bare value, the same rule as `DC`. Anything that would add more to the source line is still rejected.
  - Range and ordering are not checked. A bad combination is reported by ngspice when the study runs, through the existing error message.
- **Required parameters follow ngspice.** Only the parameters ngspice requires are required. For example, `SIN` no longer requires `f`, because ngspice defaults it to 1/TSTOP.
- **Positional gaps are explicit.** Setting an optional parameter while leaving an earlier one empty fills the gap only with a value that ngspice treats as that parameter's default. If no such value exists, the config is rejected with a message naming the missing parameter.
  - Example: a `PULSE` with `per` set and `pw` empty is rejected, because `pw` = 0 is not ngspice's TSTOP default.
  - **BREAKING (bug fix):** before this change every gap was filled with 0. For `pw`, that silently changed the waveform.
- **Stimulus editing in the UI.** Each source row in the Config panel shows a function picker (None, PULSE, SIN, …) and a one-line summary such as `PULSE(0 5 1u …)` with a sparkline of the waveform.
  - Expanding a row opens one source at a time into a labelled parameter grid. Required fields are marked, and the placeholder of each optional field shows its default (`0`, `TSTEP`, `90`, …).
  - A `PWL` row edits a list of points that can be added and removed, or imported from a file.
  - Values are saved as typed, following the rule for `DC`: an untouched value keeps its JSON type, and an emptied field removes the key.
- **Stimulus preview.** The sparkline and a larger preview in the expanded editor come from a new server endpoint.
  - The endpoint runs the source alone through ngspice and returns a decimated waveform. A validation or ngspice error is returned as text and shown in the editor.
  - The preview window comes from the function's own timing, not from the study's analysis. It shows one period, one modulation period, the settled rise and fall, the PWL sequence, or a fixed number of noise steps.
  - A default that depends on the analysis is written out for the preview as if TSTOP = 1 ms and TSTEP = 1 µs. For example, a SIN without `f` is previewed at 1 kHz, which is one period in 1 ms. This happens in the preview netlist only, never in the saved config or the harness.
  - `TRNOISE` and `TRRANDOM` previews show one random sample.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `study-test-harness`: the "Harness source declaration" requirement covers every supported function with its parameters, number or SPICE-string values, PWL points, ngspice's required parameters and the gap rule.
- `cli-node-voltage`: the "Study sources config validation" requirement covers invalid parameter values, unfilled gaps and malformed PWL points. Its missing-parameter scenario changes, because `SIN` without `f` is now valid.
- `web-ui`:
  - Changed: the "Test harness sources editing" requirement makes the stimulus editable instead of a read-only badge.
  - New: a stimulus preview requirement, covering the preview endpoint, the sparkline and the expanded preview.

## Impact

- **Server:**
  - `src/kicadspice/harness.py` gets the function table, the value validation, the gap filling and the PWL rendering.
  - A new preview helper builds a one-source netlist with a `.param`-computed window and runs it with the existing ngspice runner in the server's scratch directory.
  - `src/kicadspice/web/server.py` gains `POST /api/stimulus/preview` and `GET /api/stimulus/functions`. The second returns the function table, so the UI builds its editor from the same definitions the server validates with.
- **Static UI:**
  - `editors.js` gains stimulus editing state, the shared function table, and debounced, abortable preview fetches.
  - The `app.js` template gains the collapsed and expanded source rows.
  - A small SVG sparkline component is added, and `app.css` gains styles for it.
- **Compatibility:** configs with numeric `SIN` and `PULSE` stimuli still work unchanged, except for the gap bug fix above.
- **Dependencies:** none added.
- **Docs:** `docs/usage.md` (stimulus table and UI editing) and `docs/api.md` (the preview endpoint).
- **Tests:**
  - pytest covers validation, rendering and gap filling for each function. A parametrised test checks each gap fill against ngspice 47.
  - pytest also covers the preview endpoint.
  - The editor layout and the previews are checked by hand in the browser.
