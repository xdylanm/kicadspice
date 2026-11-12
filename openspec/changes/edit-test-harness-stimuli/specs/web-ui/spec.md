## MODIFIED Requirements

### Requirement: Test harness sources editing
For a study of type `op` or `tran`, the UI SHALL let the user add, edit and remove entries of the study's `sources`. Each entry has a non-empty `name`, a positive net, a negative net (new entries default to `GND`), a `DC` value and an optional `stimulus`.

**Nets.** Nets SHALL be offered from the netlist's net names when available, and any text SHALL also be accepted.

**DC.** The `DC` input SHALL accept any text and SHALL NOT be restricted to numbers (SPICE values such as `450m` are valid). A `DC` value the user did not edit SHALL be saved exactly as loaded (a JSON number stays a number). An edited value SHALL be saved as the text entered, and an empty value SHALL remove the `DC` key. New `DC` keys SHALL be written as `DC`; an existing key spelling SHALL be preserved.

**Stimulus function.** Each source row SHALL offer a function choice of None or one of the stimulus types the harness supports. Choosing None SHALL remove the `stimulus` key.

**Collapsed row.** While collapsed, the row SHALL take no more than two lines. Besides name, nets and DC, it SHALL show the chosen function as a one-line summary in SPICE form, with long argument lists abbreviated, and a sparkline preview.

**Expanded editor.**
- Expanding a row SHALL show that source's stimulus parameters as a labelled grid, in SPICE order, with the required ones marked. Each empty optional input SHALL show the parameter's default as its placeholder, such as `0`, `TSTEP` or `TSTOP`.
- At most one source SHALL be expanded at a time.
- A `PWL` stimulus SHALL be edited as a list of time/value point rows that can be added and removed, plus its `r` and `td` options.
- The PWL editor SHALL offer an import of the points from a local text file. The file is read in the browser and the server SHALL NOT receive it. The import follows these rules:
  - Each line holds a time and a value, separated by whitespace, a comma or a semicolon.
  - Blank lines are skipped, as are lines starting with `*`, `#` or `;`.
  - A first line whose fields are not both plain numbers is skipped as a header.
  - The imported fields SHALL be stored as text, exactly as written in the file.
  - A file with any other line that does not have exactly two fields, a file with no points, or a file with more than 10,000 points SHALL be refused with a message naming the problem (and the line, where there is one), leaving the points unchanged.
  - A successful import SHALL replace the existing points. When the stimulus already has more than one point, the UI SHALL ask the user to confirm first.
  - The config SHALL NOT keep any reference to the file.
- An empty optional parameter that must be set because a later one is set SHALL be highlighted as a warning, naming the later parameter.

**Stimulus values.** Stimulus inputs SHALL accept any text and SHALL NOT validate values. A parameter the user did not edit SHALL be saved exactly as loaded. An edited one SHALL be saved as the text entered, and an emptied one SHALL remove its key.

**Changing the function.** Changing the function of a source SHALL start the new function with no parameters (and, for `PWL`, one point `[0, 0]`). Switching back to a function used earlier in the same editing session SHALL restore the values entered for it.

**Unknown stimulus.** A loaded `stimulus` whose type the UI does not support SHALL be shown as a read-only badge and preserved on save.

**Op studies.** For an `op` study, the expanded editor SHALL note that the operating point uses the stimulus's value at time zero.

**Preservation.** Removing every source SHALL remove the study's `sources` key. Fields of a source that the UI does not edit SHALL be preserved on save. Studies of other types SHALL continue to display their sources read-only, if they have any, including each stimulus's one-line summary.

#### Scenario: Add rails to an op study
- **WHEN** the user adds three sources named `p12`, `n12` and `p5` to an `op` study, with positive nets `/VBUS_+12`, `/VBUS_-12` and `+5V`, negative net `GND` and `DC` `12`, `-12` and `5`, and saves
- **THEN** the study's `sources` in the file contains three `V` entries with those names, `nets` and `DC` values, and `kicadspice run` accepts the config

#### Scenario: SPICE value accepted
- **WHEN** the user enters `450m` as a source's DC and saves
- **THEN** the file contains `"DC": "450m"` and the save is not rejected by the UI

#### Scenario: Numeric DC untouched
- **WHEN** a loaded config has a source with `"DC": 12` and the user edits only its name
- **THEN** the saved source still has `"DC": 12` as a number

#### Scenario: Set a pulse stimulus
- **WHEN** the user chooses `PULSE` for a source of a `tran` study and enters `v1` `0`, `v2` `3.3`, `td` `1u`, `pw` `2u` and `per` `5u`, leaving `tr` and `tf` empty, and saves
- **THEN** the file contains a `PULSE` stimulus with exactly those five parameters as strings, and the collapsed row shows `PULSE(0 3.3 1u …)` with a sparkline

#### Scenario: Loaded stimulus untouched
- **WHEN** a source with a `SIN` stimulus with numeric `vo` -4.5, `va` 4 and `f` 8 is loaded, and the user changes only its DC and saves
- **THEN** the saved source retains the original `stimulus` unchanged, with numeric values

#### Scenario: Stimulus preserved and read-only
- **WHEN** a loaded source has a `stimulus` whose type the UI does not support, and the user changes its DC and saves
- **THEN** the row shows a badge naming that type with no stimulus inputs, and the saved source keeps the original `stimulus` unchanged

#### Scenario: Remove a stimulus
- **WHEN** the user sets the function of a source with a `SIN` stimulus to None and saves
- **THEN** the saved source has no `stimulus` key and keeps its `DC`

#### Scenario: Edit PWL points
- **WHEN** the user chooses `PWL`, adds points so that the list is `0 0`, `1u 5`, `3u 5`, `4u 0`, removes the `3u 5` row, and saves
- **THEN** the file's stimulus has `points` `[["0", "0"], ["1u", "5"], ["4u", "0"]]`, except that the initial `[0, 0]` point stays numeric if it was not edited

#### Scenario: Import PWL points from a file
- **WHEN** the user imports a file containing the header `time,v` followed by the lines `0,0`, `1e-6,5` and `4e-6,0` into a PWL stimulus that has only its initial point, and saves
- **THEN** the file's stimulus has `points` `[["0", "0"], ["1e-6", "5"], ["4e-6", "0"]]` and no reference to the imported file

#### Scenario: Malformed import refused
- **WHEN** the user imports a file whose third line is `2e-6 5 7`
- **THEN** the UI reports that line 3 does not have two fields, and the points are unchanged

#### Scenario: Function switch restores earlier values
- **WHEN** the user enters `PULSE` parameters, switches the source to `SIN`, then back to `PULSE`
- **THEN** the `PULSE` parameters entered earlier are shown again, and the saved stimulus contains only the `PULSE` parameters

#### Scenario: Gap highlighted
- **WHEN** a `PULSE` stimulus has `per` set and `pw` empty
- **THEN** the `pw` input is highlighted as a warning that names `per`

#### Scenario: One editor expanded
- **WHEN** a study has two sources with stimuli and the user expands the second while the first is expanded
- **THEN** the first collapses to its summary row

#### Scenario: Removing the last source
- **WHEN** the user removes the only source of an `op` or `tran` study and saves
- **THEN** the study in the file has no `sources` key

#### Scenario: Edit sources of a tran study
- **WHEN** the user adds a source with DC `5` to a `tran` study that already has a `SIN` source, and saves
- **THEN** the study's `sources` in the file contains both, with the `SIN` stimulus unchanged

#### Scenario: Other study types read-only
- **WHEN** a study of a type other than `op` or `tran` with sources is selected
- **THEN** its sources are shown with their stimulus summaries, without edit, add, remove or copy controls

## ADDED Requirements

### Requirement: Stimulus preview
The server SHALL provide a preview endpoint that takes a stimulus (in the same form as a source's `stimulus`) and an optional `DC`. It SHALL validate them with the same rules as a harness source. When they are valid, it SHALL run that source alone through ngspice and return its waveform, decimated to a requested pixel width in the same way as a run's waveform.

The response SHALL include the time window it covers. A validation failure or a simulator error SHALL be returned as an error response carrying the message, including the simulator's reason where there is one. The endpoint SHALL NOT write any file under the root, and SHALL keep nothing after it responds.

**Assumed analysis.** A parameter whose ngspice default depends on the analysis SHALL be previewed as if TSTOP were 1 ms and TSTEP were 1 µs. The default computed that way SHALL be written explicitly into the preview netlist only. It SHALL NOT be written into the config or into a study's harness.

**Window.** The preview window SHALL start at time zero and SHALL be chosen from the stimulus's parameters (given or assumed), not from the study's analysis:

| Function | Window | Assumed when omitted |
|---|---|---|
| `PULSE` | `td + per` (one period). If `per` is omitted: `td + tr + pw + tf`, plus 10% | `tr` = `tf` = 1 µs; `pw` = `per` = 1 ms |
| `SIN` | `td + 1/f` (one period) | `f` = 1 kHz |
| `EXP` | `td2 + 5·tau2` | `tau1` = `tau2` = 1 µs; `td2` = `td1` + 1 µs |
| `SFFM` | `td + 1/fm` (one modulation period) | `fc` = 500 kHz; `fm` = 5 kHz |
| `AM` | `td + 1/fm` (one modulation period) | `fm` = 5 kHz; `fc` = 500 kHz |
| `TRNOISE` | the larger of `200·nt` and `10·(rtscapt + rtsemt)` | none |
| `TRRANDOM` | `td + 50·ts` | none |
| `PWL` | `td + tlast`, where `tlast` is the last point's time; with `r` given, `td + tlast + (tlast − r)`, so one repeat shows. 1 ms when that is 0 | none |

**Time step.** The preview's time step SHALL be one thousandth of the window. For `SFFM` and `AM` it SHALL also be no larger than 1/(20·`fc`), with at most 20,000 steps.

**In the UI.**
- Each collapsed source row with a stimulus SHALL show a sparkline of its preview.
- The expanded editor SHALL show a larger preview, labelled with its time span and its minimum and maximum values.
- The preview SHALL refresh after the user stops editing the stimulus or DC for a short time. A newer edit SHALL abandon an outstanding request.
- When the preview fails, the expanded editor SHALL show the error message, and the collapsed row SHALL mark the sparkline as failed. The error SHALL NOT block saving or running.
- A `TRNOISE` or `TRRANDOM` preview SHALL be labelled as one random sample.

#### Scenario: Pulse preview window
- **WHEN** the preview is requested for `PULSE(0 5 1u 10n 10n 2u 5u)`
- **THEN** the returned waveform covers 0 to 6 µs and shows one pulse between 0 and 5

#### Scenario: PWL preview window
- **WHEN** the preview is requested for a `PWL` with points ending at `4u` and no `r` or `td`
- **THEN** the returned window covers 0 to 4 µs

#### Scenario: Sine with assumed frequency
- **WHEN** the preview is requested for `SIN(0 1)`, whose frequency defaults to 1/TSTOP
- **THEN** the waveform covers 0 to 1 ms and shows exactly one period of a 1 kHz sine, and the saved config still has no `f`

#### Scenario: Modulated carrier is sampled finely
- **WHEN** the preview is requested for `AM(0 1)`
- **THEN** the waveform covers 0 to 200 µs with a time step no larger than 0.1 µs

#### Scenario: Preview reports an error
- **WHEN** the preview is requested for a stimulus that ngspice rejects, or one whose parameter is `"1 AC 1"`
- **THEN** the endpoint returns an error carrying the message, and the expanded editor shows it while the source can still be saved

#### Scenario: Sparkline follows edits
- **WHEN** the user changes a `SIN` source's `va` from `1` to `2` in the expanded editor
- **THEN** shortly after typing stops, the sparkline and the larger preview redraw with twice the amplitude

#### Scenario: Nothing written
- **WHEN** previews are requested
- **THEN** no file appears under the root
