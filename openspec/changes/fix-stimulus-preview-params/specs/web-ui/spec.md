## MODIFIED Requirements

### Requirement: Stimulus preview
The server SHALL provide a preview endpoint that takes a stimulus (in the same form as a source's `stimulus`), an optional `DC` and an optional `params` object mapping a `.param` name to its value text. It SHALL validate them with the same rules as a harness source. When they are valid, it SHALL run that source alone through ngspice and return its waveform, decimated to a requested pixel width in the same way as a run's waveform.

The response SHALL include the time window it covers. A validation failure or a simulator error SHALL be returned as an error response carrying the message, including the simulator's reason where there is one. The endpoint SHALL NOT write any file under the root, and SHALL keep nothing after it responds.

**Parameters.** The preview netlist SHALL define, as `.param` lines, each `params` entry that the stimulus or `DC` uses, directly or through another used entry's value. Names SHALL match without regard to case, as in ngspice, and a number's suffix (such as the `k` of `1k`) SHALL NOT count as a use. Entries that nothing used refers to SHALL NOT affect the preview, whatever their names or values, so an entry that ngspice cannot evaluate on its own, or whose name is not a plain parameter name, SHALL NOT break a preview that does not use it. The preview's own working parameters SHALL NOT clash with any `params` name; a stimulus, `DC` or used value that names one of them SHALL be rejected with a message naming it. When the stimulus or `DC` uses a parameter that `params` does not define, the error SHALL name that parameter and say that it is not defined in the study or its netlist, instead of showing ngspice's raw expression errors. A function call that the preview cannot evaluate SHALL be named as a function instead. `params` that is not an object of names to text values, or a used value spanning more than one line, SHALL be rejected as a bad request.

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
- The UI SHALL send as `params` the `.param` values in scope for the source's study: the study's `.param` entries, then the netlist's `.param` definitions the study does not set (the same names and values the expression autocomplete offers).
- The preview SHALL refresh after the user stops editing the stimulus, the DC or a `.param` value in scope for a short time. A newer edit SHALL abandon an outstanding request.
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

#### Scenario: Stimulus uses a study parameter
- **WHEN** a study has the `.param` entry `offset` = `0.5` and a source's stimulus is `SIN({offset} 1 1k)`
- **THEN** the sparkline and the larger preview show a 1 kHz sine between -0.5 and 1.5, with no error

#### Scenario: Stimulus uses a netlist parameter through another
- **WHEN** the preview is requested for `SIN({offset} 1 1k)` with `params` `{"offset": "{base*2}", "base": "0.25"}`
- **THEN** the waveform is centred on 0.5

#### Scenario: Unused parameter does not break the preview
- **WHEN** the preview is requested for `SIN({offset} 1 1k)` with `params` `{"offset": "0", "gain": "{myfunc(3)}"}`, where `myfunc` is defined nowhere
- **THEN** the preview succeeds

#### Scenario: Parameter defined nowhere
- **WHEN** the preview is requested for `SIN({offset} 1 1k)` with no `params` entry named `offset`
- **THEN** the endpoint returns an error that names `offset` as not defined in the study or its netlist, and the expanded editor shows it

#### Scenario: Preview follows a parameter edit
- **WHEN** the user changes the study's `.param` entry `offset` from `0` to `1` while a source's stimulus is `SIN({offset} 1 1k)`
- **THEN** shortly after typing stops, the sparkline and the larger preview redraw centred on 1

#### Scenario: Unused entries are ignored
- **WHEN** the preview is requested for `SIN({offset} 1 1k)` with `params` `{"offset": "0", "k": "{myfunc(1)}", "a.b": "1"}`
- **THEN** the preview succeeds

#### Scenario: Function call
- **WHEN** the preview is requested for `SIN({myfunc(3)} 1 1k)`
- **THEN** the endpoint returns an error saying `myfunc` is a function the preview can't evaluate
