## ADDED Requirements

### Requirement: AC analysis editing
For a study of type `ac`, the config panel SHALL show an **Analysis** section with a choice of `variation` (**Decade** `dec`, **Octave** `oct`, **Linear** `lin`) and inputs for `points`, `fstart` and `fstop`. `fstart` and `fstop` SHALL accept any text, including SPICE values such as `1Meg`. `points` SHALL accept any text and SHALL be saved as a JSON integer when the text is a whole number, and as the text entered otherwise, so that validation rejects it with its message. The `points` input SHALL be labelled "points/dec" for `dec`, "points/oct" for `oct` and "points" for `lin`. A value the user did not edit SHALL be saved exactly as loaded. Clearing `points`, `fstart` or `fstop` SHALL leave the key absent, so the save is rejected by validation with its message. Fields of `analysis` that the UI does not edit SHALL be preserved on save. This section SHALL NOT be shown for other study types.

#### Scenario: Edit the sweep
- **WHEN** the user sets an `ac` study's variation to Octave, `points` to `12`, `fstart` to `100` and `fstop` to `10Meg` and saves
- **THEN** the study's `analysis` in the file is `{"variation": "oct", "points": 12, "fstart": "100", "fstop": "10Meg"}`, and `kicadspice run` accepts the config

#### Scenario: Points label follows the variation
- **WHEN** an `ac` study's variation is changed from Decade to Linear
- **THEN** the `points` input's label changes from "points/dec" to "points"

#### Scenario: Invalid points rejected on save
- **WHEN** the user enters `2.5` for `points` and saves
- **THEN** the save is rejected with the `analysis.points` message and the file is unchanged

#### Scenario: Untouched numbers stay numbers
- **WHEN** a loaded `ac` study has `"fstart": 10` and the user edits only `fstop`
- **THEN** the saved `analysis` still has `fstart` as the number `10`

#### Scenario: No AC analysis for other types
- **WHEN** an `op` or `tran` study is selected
- **THEN** no variation, `points`, `fstart` or `fstop` input is shown

### Requirement: AC values on parts and sources
**Parts.** A parameter entry whose `ref` designates a voltage or current source SHALL show an AC phase input, labelled "phase", next to its AC input. The phase input SHALL be enabled only while the AC input has a value. With a phase, the entry's `ac` SHALL be saved as `{"mag": <AC text>, "phase": <phase text>}`; with no phase, as the AC text alone, as before. A loaded `ac` object SHALL show its `mag` in the AC input and its `phase` in the phase input. Clearing the AC input SHALL remove the `ac` key, phase included. A loaded `ac` that is a string SHALL be saved unchanged while the user does not edit it.

**Harness sources.** Each source row SHALL show an AC input and a phase input after its DC input. They SHALL follow the same rules as a part's AC and phase inputs, saving the key `AC` (an existing key spelling preserved). An AC value the user did not edit SHALL be saved exactly as loaded, so a JSON number stays a number. An `AC` loaded in a form the UI cannot show (for example an object with other keys) SHALL be shown as a read-only badge, highlighted as a warning, and preserved on save.

The UI SHALL NOT validate AC or phase values. The inputs SHALL be shown for studies of every type that the UI edits.

#### Scenario: AC with phase on a part
- **WHEN** the user enters AC `1` and phase `90` on a parameter entry for `V1` and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "V1", "ac": {"mag": "1", "phase": "90"}}`

#### Scenario: Clearing the phase
- **WHEN** a part entry has `"ac": {"mag": "1", "phase": "90"}` and the user clears the phase and saves
- **THEN** the saved entry has `"ac": "1"`

#### Scenario: AC on a harness source
- **WHEN** the user enters AC `1` on source `in` of an `ac` study and leaves the phase empty, and saves
- **THEN** the saved source has `"AC": "1"` and no phase

#### Scenario: Numeric AC untouched
- **WHEN** a loaded source has `"AC": 1` and the user edits only its name
- **THEN** the saved source still has `"AC": 1` as a number

#### Scenario: Phase disabled without a magnitude
- **WHEN** a source's AC input is empty
- **THEN** its phase input is disabled

### Requirement: AC run resource
When the UI runs an `ac` study, the server SHALL keep the run's data and give it a new run id, as for a `tran` run (see "Tran run resource"). The run request SHALL return `{"id", "name", "status": "ok", "type": "ac", "run_id", "f0", "f1", "points", "variation", "probes"}`, where `f0` and `f1` are the first and last simulated frequencies in hertz, `points` is the number of frequencies, `variation` is the study's sweep variation, and `probes` is `{"voltage": {...}, "current": {...}}` mapping each probe to `{"min", "max"}`, the smallest and largest magnitude |A| of its response in volts or amperes. With the run, the server SHALL keep each probe's real and imaginary parts and its magnitude and phase at every frequency. The phase SHALL be unwrapped over the whole sweep, in degrees: the first frequency's phase SHALL lie in (−180°, 180°], and each later phase SHALL differ from the one before it by no more than 180°. A failed `ac` run SHALL return `{"id", "name", "status": "error", "error"}` and keep no data. Only the latest run of each study SHALL be kept, as for `tran` runs. A UI run SHALL write no CSV files.

#### Scenario: AC run returns a summary
- **WHEN** the UI runs the `rc_lowpass` `ac` study with probe `/out` and a sweep from 10 Hz to 1 MHz
- **THEN** the response has status `ok`, `type` `ac`, a `run_id`, `f0` 10, `f1` 1000000, a positive `points`, `variation` `dec`, and `min` and `max` for `/out` under `probes.voltage`

#### Scenario: Phase unwrapped past −180°
- **WHEN** an `ac` run's probe is the output of three cascaded RC low-pass stages, whose phase falls through −180° towards −270°
- **THEN** the phase returned for it keeps falling past −180°, with no jump of 360°

#### Scenario: Re-run discards the previous run
- **WHEN** an `ac` study has run with id `A` and runs again, getting id `B`
- **THEN** requests for `B` succeed and requests for `A` are answered "not found"

### Requirement: Windowed AC data
For an AC run, `POST /api/runs/<run_id>/waveforms` SHALL take a JSON body `{"traces", "f0", "f1", "width", "scale"}`:
- `traces` is as for a `tran` run (see "Windowed waveform data for several probes").
- `f0` and `f1` are the frequency window in hertz, each defaulting to the run's first or last frequency.
- `width` is the plot width in pixels, an integer from 1 to 10000, required.
- `scale` is `log` or `lin`, default `log`.

It SHALL return `{"run_id", "f0", "f1", "scale", "decimated", "points", "frequency", "traces"}`, where `points` is the number of the run's frequencies inside the window, `frequency` is an array in increasing order, and `traces` lists, for each requested trace in order, `{"probe", "kind", "magnitude", "phase"}`. `magnitude` is |A| in volts or amperes, and `phase` the unwrapped phase in degrees, at each of those frequencies. Every returned frequency SHALL be one at which the run recorded a sample, and values SHALL be at full precision. When the window holds at most `2 × width` samples, the response SHALL contain every sample inside it, with `decimated` false. Otherwise the server SHALL divide the window into `width` columns of equal width on the requested scale (equal ratios of frequency for `log`), and include, for each column that holds samples and for each trace, the samples where its magnitude and where its phase are smallest and largest, with `decimated` true. In both cases the response SHALL also include the last sample below `f0` and the first above `f1`, when they exist.

The request SHALL be rejected with an error when it gives `t0` or `t1`, when `scale` is neither `log` nor `lin`, when `scale` is `log` and `f0` is not greater than zero, or when `f0` is not less than `f1`, and for the same list and width errors as a `tran` run. A `tran` run's request that gives `f0`, `f1` or `scale` SHALL be rejected with an error. `GET /api/runs/<run_id>/waveform` for an AC run SHALL be rejected with an error that names `POST /api/runs/<run_id>/waveforms`.

#### Scenario: Short window at full resolution
- **WHEN** an AC run has 101 frequencies and a request asks for `/out` with `width` 500 over the whole sweep
- **THEN** the response has `decimated` false, all 101 frequencies, and `/out`'s magnitude and phase at each

#### Scenario: Log columns keep a narrow resonance
- **WHEN** an AC run of a high-Q resonator has 100000 points per decade from 1 Hz to 1 MHz, and a request asks for its output with `width` 300 and `scale` `log`
- **THEN** the response has `decimated` true and includes the frequency of the magnitude's peak with its value

#### Scenario: Time window refused
- **WHEN** a request to an AC run gives `t0` and `t1`
- **THEN** the server rejects it with an error and returns no data

#### Scenario: Log window from zero refused
- **WHEN** a request to an AC run has `scale` `log` and `f0` 0
- **THEN** the server rejects it with an error and returns no data

### Requirement: AC cursor values
For an AC run, `POST /api/runs/<run_id>/measure` SHALL take a JSON body `{"probe", "kind", "frequencies", "scale"}`, where `frequencies` is a list of frequencies in hertz (it may be empty) and `scale` is `log` or `lin` (default `log`). It SHALL return `{"run_id", "probe", "kind", "values"}`, where `values` lists, for each requested frequency in order, `{"f", "magnitude", "phase"}`: the probe's magnitude |A| and unwrapped phase in degrees at `f`, interpolated linearly in log10(f) for `log` and in f for `lin` between the run's two samples around `f`, or null for both when `f` is outside the run's range. A request with a non-null `gate`, `times` or an `options` key SHALL be rejected with an error that names it. Unknown runs and probes SHALL be answered as for a `tran` run. A request SHALL write no file.

#### Scenario: Value between two samples
- **WHEN** an AC run has samples at 1 kHz and 10 kHz only, with magnitudes 1 and 0.1, and a request asks for 3.1623 kHz with `scale` `log`
- **THEN** the returned magnitude is about 0.55, halfway in log10(f) between the two samples

#### Scenario: Outside the sweep
- **WHEN** a request asks for 5 MHz on a run that ends at 1 MHz
- **THEN** that entry's magnitude and phase are null

#### Scenario: Gate refused
- **WHEN** a request to an AC run has a `gate`
- **THEN** the server rejects it with an error that names `gate`

### Requirement: AC waveform tiles
An AC tile (a waveform tile of an `ac` study) SHALL behave as described in "Waveform tile", "Chart traces", "Dragging a trace", "X-groups", "Plot navigation", "Hover crosshair", "X cursors", "Y cursors", "Cursor lines", "Tile side bar and layout" and "Waveform export", with frequency in hertz in place of time, except as stated here. Where this requirement and one of those differ, this requirement governs AC tiles.

**Axes.** The tile SHALL plot each visible trace's magnitude against a value axis on the left and its phase against a value axis on the right, in the units chosen in "AC tile settings", over a frequency axis that is logarithmic or linear. A logarithmic frequency axis SHALL show tick labels at decades (for example `10Hz`, `100Hz`, `1kHz`) and grid lines at each decade and at 2 to 9 times it. A magnitude of zero SHALL draw a gap in dB and dBm.

**Traces.** All traces of an AC tile SHALL be of one kind, voltage or current: the kind of its first trace. Each trace SHALL draw its magnitude as a solid line and its phase as a dashed line, both in the trace's colour. Besides its show/hide toggle, each chip SHALL have a magnitude toggle, labelled `|V|` for a voltage or `|I|` for a current, and a phase toggle, labelled `∠`, that show or hide that part of the trace. A toggle whose part is hidden SHALL be dimmed and SHALL NOT be struck through, since a struck-through chip name means the probe is not in the latest run. These two toggles are labelled controls, not icons, so "Material Symbols icons for icon-only controls" does not apply to them; the `∠` SHALL be drawn to the height of the chip's `close` icon. A part that is hidden SHALL be left out of fitting and of the readout. While every visible trace hides its magnitude, the magnitude axis SHALL be hidden, and likewise for phase. Running an `ac` study SHALL add tiles as for a `tran` study, each starting with its magnitude and its phase shown.

**Navigation.** On a logarithmic axis, wheel zoom SHALL keep the frequency under the pointer at the same position and change the shown frequency ratio. Dragging SHALL pan by a constant frequency ratio. Box zoom and fit SHALL work as for time. Fit SHALL show the run's whole sweep.

**Crosshair.** The position field SHALL show the frequency under the pointer and the selected trace's magnitude and phase there (for example `1kHz, -3.01dBV, -45°`). The horizontal line SHALL follow the selected trace's magnitude, or its phase while its magnitude is hidden.

**Y cursors.** Y1 and Y2 SHALL be measured on the magnitude axis while the selected trace shows its magnitude, and on the phase axis otherwise. They SHALL move to the other axis when that changes, as they do when the selected trace changes unit.

**X cursors and readout.** When first shown, X1 and X2 SHALL be placed at one third and two thirds of the visible frequency range as the axis draws it (on a logarithmic axis, by ratio). While X1 and X2 are shown, the readout's first line SHALL show X1 and X2, the ratio X2/X1, and on a logarithmic axis its size in decades or on a linear axis ΔX. Its second line, labelled with the selected trace, SHALL show that trace's magnitude and phase at X1 and at X2, in the tile's units, refined on release from the server (see "AC cursor values"), followed by Y1, Y2 and ΔY while the Y cursors are shown. While only the Y cursors are shown, the readout SHALL be that trace's line with Y1, Y2 and ΔY alone. An AC tile SHALL NOT show gate measurements.

**Units.** Values SHALL be written by the rule of "Unit display": frequencies with SI prefixes and `Hz`, magnitudes as `V`/`A` with SI prefixes in |A|, and as `dBV`, `dBA` or `dBm` without an SI prefix, and phase as `°` or `rad`.

#### Scenario: Bode plot of a low-pass
- **WHEN** the `rc_lowpass` `ac` study runs and its tab had no tile
- **THEN** a tile for `/out` plots its magnitude against a dBV axis on the left and its phase against a degree axis on the right, over a logarithmic frequency axis from 10 Hz to 1 MHz with decade ticks

#### Scenario: Crosshair at the corner
- **WHEN** the pointer rests at 1 kHz on that tile
- **THEN** the position field shows `1kHz`, a magnitude of about `-3.01dBV` and a phase of about `-45°`

#### Scenario: Hide the phase of a trace
- **WHEN** the user turns off the phase toggle on the `/out` chip of a tile whose only trace is `/out`
- **THEN** `/out`'s phase line and the phase axis are hidden, and its magnitude is still drawn

#### Scenario: One kind per AC tile
- **WHEN** an AC tile has voltage trace `/out` and its study also probes current `R1`
- **THEN** the tile's Add trace menu does not list `I(R1)`

#### Scenario: Zoom around a frequency
- **WHEN** the pointer is at 1 kHz on a logarithmic axis showing 10 Hz to 1 MHz and the user turns the wheel to zoom in
- **THEN** the axis shows a smaller frequency ratio with 1 kHz at the same horizontal position

#### Scenario: Cursor readout
- **WHEN** X1 is released at 100 Hz and X2 at 10 kHz on the low-pass tile with magnitude in dB
- **THEN** the readout's first line shows `100Hz`, `10kHz`, a ratio of 100 and 2 decades, and the second line shows `/out`'s magnitude and phase at each, near `0dBV` and `-6°` at X1 and `-20dBV` and `-84°` at X2

#### Scenario: Y cursors on the trace's line
- **WHEN** X and Y cursors are both shown on the low-pass tile with `/out` selected
- **THEN** the first line shows only X1, X2, X2/X1 and the decades, and `/out`'s line shows its values at X1 and X2 followed by Y1, Y2 and ΔY

#### Scenario: No gate measurements
- **WHEN** X1 and X2 are shown on an AC tile
- **THEN** the readout shows no min, max, peak-to-peak, mean or RMS

### Requirement: AC tile settings
Each AC tile SHALL have its own settings, opened from its side bar's tile settings button. The settings SHALL hold:
- **Magnitude**: `|A|` (volts or amperes), **dB** (20·log10 of |A| per volt or ampere, shown as dBV for a voltage tile and dBA for a current tile) or **dBm** (10·log10 of the power into the reference impedance per milliwatt: |V|²/R for a voltage, |I|²·R for a current). Default dB.
- **Reference impedance** for dBm, in ohms. Shown only while dBm is chosen. It accepts a positive number with an optional SI prefix (for example `50`, `600`, `1k`). Default 50 Ω. A value that is not a positive number SHALL be highlighted as a warning and SHALL NOT be applied.
- **Phase**: degrees or radians. Default degrees.
- **Frequency axis**: logarithmic or linear. Default logarithmic for a study whose `variation` is `dec` or `oct`, linear for `lin`. Logarithmic SHALL be unavailable while the run's sweep starts at 0 Hz.
- **Grid**: see "Plot grid".

Changing a setting SHALL redraw the tile in the new units at once, without running the study again. The tile's axis labels, crosshair, Y cursor values and readout SHALL use the new units. A change of magnitude unit or impedance SHALL refit the magnitude axis, and a change of phase unit SHALL refit the phase axis. A change of frequency axis SHALL keep the shown frequency range where it is valid on the new axis, and fit otherwise. The settings SHALL be the tile's own and SHALL NOT change other tiles, including tiles in its x-group. They SHALL be saved with the layout (see "Workspace layout persistence"). While dBm is chosen, the magnitude axis label SHALL name the impedance (for example `dBm (50Ω)`).

#### Scenario: Switch to dBm
- **WHEN** an AC voltage tile whose trace is 1 V at some frequency is switched to dBm at 50 Ω
- **THEN** its magnitude there is shown as about `13dBm`, and the magnitude axis label reads `dBm (50Ω)`

#### Scenario: dBm at 600 Ω
- **WHEN** the impedance of that tile is changed to `600`
- **THEN** the same point is shown as about `2.2dBm` and the axis label reads `dBm (600Ω)`

#### Scenario: Current in dB
- **WHEN** an AC tile's traces are currents and its magnitude is dB
- **THEN** its magnitude axis and readouts are in `dBA`

#### Scenario: Phase in radians
- **WHEN** the user switches a tile's phase to radians
- **THEN** a phase of −45° is shown as about `-0.785rad`

#### Scenario: No refetch for a unit change
- **WHEN** the user switches a tile's magnitude from dB to |A|
- **THEN** the tile redraws without a new waveform request to the server

#### Scenario: Linear sweep defaults to a linear axis
- **WHEN** an `ac` study with `variation` `lin` runs and adds a tile
- **THEN** the tile's frequency axis is linear

#### Scenario: Settings are per tile
- **WHEN** two AC tiles share an x-group and the user switches one to radians
- **THEN** the other tile still shows degrees

#### Scenario: Invalid impedance
- **WHEN** the user enters `-50` as the impedance
- **THEN** the input is highlighted as a warning and the tile keeps its previous impedance

### Requirement: Plot grid
Every waveform tile, `tran` and AC alike, SHALL have a grid setting, shown by default, that the user can turn on or off in the tile's settings. With the grid off, the tile SHALL draw no grid lines and SHALL still draw its axes, ticks and tick labels. The setting SHALL be the tile's own, SHALL NOT affect PNG export differently from the screen (a PNG SHALL show the grid as the tile does), and SHALL be saved with the layout. For a `tran` tile, the settings SHALL hold only the grid.

#### Scenario: Turn the grid off
- **WHEN** the user turns the grid off on a `tran` tile
- **THEN** the tile draws no grid lines, keeps its tick labels, and other tiles keep their grids

#### Scenario: PNG follows the grid
- **WHEN** a tile with its grid off is exported as PNG
- **THEN** the image has no grid lines

### Requirement: AC export
An AC tile that is plotting a run SHALL offer the export menu of "Waveform export", with **CSV (visible range)** and **CSV (X1–X2)** taken over frequency. Files SHALL be named by the same rule, with `<type>` `ac`. **PNG** SHALL save the tile as shown, in its units and frequency scale, with its readout as shown (see "Waveform export"). **CSV** SHALL save the visible traces' raw complex response over the chosen frequency range, whatever the tile's units and whether a trace's magnitude or phase is hidden, with the header row `frequency,<probe>_re,<probe>_im,...`, two columns per visible trace in trace order, and one row per sample in frequency order, at full precision.

For an AC run, `GET /api/runs/<run_id>/csv` SHALL take `probe` and `kind` as for a `tran` run, and `f0` and `f1` (each defaulting to the run's first or last frequency) in place of `t0` and `t1`. It SHALL return the run's samples with `f0 <= frequency <= f1`, in that form, marked as a download named by the same rule. `t0` or `t1` SHALL be rejected for an AC run, and `f0` or `f1` for a `tran` run. Exporting SHALL write no file on the server or under the root.

#### Scenario: Export the whole sweep
- **WHEN** the user chooses CSV (whole run) on an AC tile for `/out` of the `ac` study named `Bode`, whose magnitude is shown in dB
- **THEN** the browser saves `bode_ac__out.csv` with the header `frequency,/out_re,/out_im` and every frequency of the run, with real and imaginary parts, not dB

#### Scenario: Export between the cursors
- **WHEN** X1 is at 10 kHz and X2 at 100 Hz on an AC tile and the user chooses CSV (X1–X2)
- **THEN** the saved file has every sample from 100 Hz to 10 kHz

#### Scenario: Server CSV of several probes
- **WHEN** a client requests `GET /api/runs/<run_id>/csv?probe=/in&probe=/out&f0=100&f1=1000` for an AC run
- **THEN** the response has the header `frequency,/in_re,/in_im,/out_re,/out_im` and one row per sample from 100 Hz to 1 kHz

#### Scenario: Time range refused for an AC run
- **WHEN** a CSV request for an AC run gives `t0`
- **THEN** the server rejects it with an error and returns no data

## MODIFIED Requirements

### Requirement: Editing and running op and tran studies
The UI SHALL let the user add, edit and delete studies of type `op`, `tran` or `ac`, setting each study's `name`, `description`, `probes` and `parameters` (each entry a `ref` with an optional `value`, an optional set of named `params`, and, for source refs only, an optional `dc` and `ac`, labelled "DC" and "AC", the AC with an optional phase (see "AC values on parts and sources")). When adding a study the user SHALL choose its type, `op`, `tran` or `ac`; a new `tran` study SHALL start with `"analysis": {"tstep": "1u", "tstop": "1m"}` and no probes, and a new `ac` study SHALL start with `"analysis": {"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}` and no probes. The type of an existing study SHALL be shown and SHALL NOT be editable.

A study's `id` SHALL NOT be shown or editable anywhere in the UI. A study added in the UI SHALL get an `id` of 8 characters, each drawn at random from `0`–`9` and `a`–`z` using the browser's cryptographic random source, and drawn again until it differs from every other study `id` in the loaded config. A loaded study's `id` SHALL be kept unchanged, whatever its form. The UI SHALL NOT require study names to be unique and SHALL NOT warn about repeated names.

The editor SHALL show the study's `description` above the probes, as text, not as an input:
- With a non-empty description, the text SHALL be shown in the same colour and contrast as other field values, followed by the hint "(click to edit)" in lower-contrast text.
- With no description (absent or empty), only the hint "Add a description..." SHALL be shown, in lower-contrast text.
- Clicking the text or hint SHALL replace it with a multi-line text area holding the description, focused. Enter SHALL insert a line break. Leaving the text area SHALL commit its content as the description (an unsaved edit when it changed). Escape SHALL discard the text area's changes. Either way the text is shown again.
- Line breaks in the description SHALL be shown as line breaks.
- A description committed as empty, or containing only whitespace, SHALL remove the `description` key from the study, and a committed description SHALL otherwise be saved as written.

The probes editor SHALL show two sub-headings, **Voltage** and **Current**, each with its own list of probes and its own picker. Voltage probes SHALL be chosen from the netlist's nets when available. Current probes SHALL be chosen from the netlist's current probe entries and the study's harness sources (as `V<name>`) when available. Both pickers SHALL also accept any text. A probe added under a sub-heading SHALL be saved in that kind's list of `probes`. Parameter `ref` entry SHALL offer the netlist's component designators when available, and any text SHALL also be accepted. The UI SHALL present `dc` and `ac` inputs for a parameter entry only while its `ref` designates a voltage or current source (begins with `V` or `I`, case-insensitive), and SHALL NOT present them otherwise. The UI SHALL NOT present the `value` input for a parameter entry whose `ref` designates a voltage or current source, except that a non-empty `value` already stored on such an entry SHALL still be shown, highlighted as a warning, so it can be seen and removed; an entry already carrying `dc` or `ac` (key matched in any case) on a ref that is not a source SHALL still show those inputs, visibly highlighted as a warning, so no stored value is hidden and the user can spot and remove it; saving SHALL NOT drop them. Existing key spellings SHALL be preserved on save, and keys the UI adds SHALL be written lowercase. Clearing a `dc` or `ac` input SHALL remove that key. The UI SHALL NOT validate `dc` or `ac` values.

Each study list entry SHALL show the study's name and a badge with its type, for every study, and SHALL NOT show its `id`. Studies of type `op`, `tran` and `ac` SHALL be runnable from the UI: each one's list entry SHALL show a run control and SHALL be selectable for **Run selected** and included in **Run all**. Studies of any other type SHALL be displayed read-only, shown with their type, and SHALL NOT be runnable from the UI. Labels, tooltips and confirmation messages that name a study SHALL use its name, not its `id`. The UI SHALL indicate unsaved edits and SHALL show the validation message when a save is rejected. The study configuration panel SHALL NOT contain Run or Delete controls for the selected study; running and deleting a study SHALL be done from that study's entry in the study list. Each study list entry SHALL have a delete button beside its run control (for a study that cannot be run, beside its type badge). Activating it SHALL ask the user to confirm deletion of that study, and the study SHALL be removed (as an unsaved edit) only if the user confirms.

#### Scenario: Add an op study
- **WHEN** the user adds a study of type `op`, gives it a name and probe `/Vout`, then saves
- **THEN** the config on disk contains that study with `type` `op` and an `id` of 8 characters from `0`–`9` and `a`–`z`, and `kicadspice run` accepts the config

#### Scenario: Generated id avoids existing ids
- **WHEN** the user adds several studies to a config whose studies already have ids `op`, `tran` and `k7q2m9xd`
- **THEN** every study in the saved config has a different `id`, and `op`, `tran` and `k7q2m9xd` are unchanged

#### Scenario: No id in the editor or list
- **WHEN** a study with `id` `dc1`, name `Bias` and type `op` is selected
- **THEN** its list entry shows `Bias` and an `op` badge, the editor has no ID field, and `dc1` is not shown in the list, the editor or the study's tiles

#### Scenario: Existing ids kept
- **WHEN** a config with study ids `dc1` and `tran` is loaded, a study is renamed and the config is saved
- **THEN** the saved studies still have ids `dc1` and `tran`

#### Scenario: Duplicate names allowed
- **WHEN** the user gives two studies the name `Check` and saves
- **THEN** the save succeeds without a warning, and both entries are listed as `Check` with their type badges

#### Scenario: Add a description
- **WHEN** the selected study has no description and the user clicks "Add a description...", types two lines and clicks elsewhere
- **THEN** the editor shows the two lines followed by "(click to edit)", the UI shows unsaved edits, and saving writes them as the study's `description`

#### Scenario: Description hints are low contrast
- **WHEN** one study has a description and another has none
- **THEN** the description text is drawn like other field values, while "(click to edit)" and "Add a description..." are drawn in lower-contrast text

#### Scenario: Enter adds a line
- **WHEN** the user presses Enter while editing a description
- **THEN** a line break is inserted and the text area stays open

#### Scenario: Escape discards the edit
- **WHEN** the user edits a study's description and presses Escape
- **THEN** the text area closes, the earlier description is shown, and no unsaved edit is added

#### Scenario: Clearing the description removes it
- **WHEN** the user clears a study's description, clicks elsewhere and saves
- **THEN** the saved study has no `description` key

#### Scenario: Add a current probe
- **WHEN** the user adds `R1` under the **Current** sub-heading of study `op`, whose probes are `{"voltage": ["/Vout"]}`, and saves
- **THEN** the config on disk has `"probes": {"voltage": ["/Vout"], "current": ["R1"]}` for `op`, and `kicadspice run` accepts the config

#### Scenario: Add a tran study
- **WHEN** the user adds a study of type `tran`, adds probe `/Vout`, and saves
- **THEN** the config on disk contains that study with `type` `tran`, probe `/Vout` and `analysis` `{"tstep": "1u", "tstop": "1m"}`, and `kicadspice run` accepts the config

#### Scenario: Edit parameters
- **WHEN** the user adds a parameter with ref `R1` and value `47k` to a study and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "R1", "value": "47k"}`

#### Scenario: Set DC and AC on a source
- **WHEN** the user adds a parameter with ref `V1`, enters DC `5` and AC `1`, and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "V1", "dc": "5", "ac": "1"}`

#### Scenario: DC and AC offered only for V and I refs
- **WHEN** a parameter entry's ref is `R1`
- **THEN** no DC or AC input is shown, and changing the ref to `I2` makes them appear

#### Scenario: No value input for V and I refs
- **WHEN** a parameter entry's ref is `V1` or `I2` and it has no stored `value`
- **THEN** no value input is shown (and a newly added row gains one only when its ref is changed to a non-source ref), while for `R1` it is shown

#### Scenario: Stored value on a source is highlighted
- **WHEN** a loaded config has `{"ref": "V1", "value": "5"}`
- **THEN** the value input is shown with `5`, highlighted as a warning, and is removed from the saved config when cleared

#### Scenario: Stored dc/ac on a non-source ref are highlighted
- **WHEN** a loaded config has `{"ref": "R1", "dc": "5"}`, or the user changes the ref of a source entry with DC `5` to `R1`
- **THEN** the DC input remains shown with `5`, highlighted as a warning, until cleared; the config is saved with that value if left alone, and the key is removed when the input is cleared

#### Scenario: Any key case loads
- **WHEN** a loaded config has `{"ref": "V1", "Dc": "5"}`
- **THEN** the DC input shows `5`, and editing it keeps the `Dc` key

#### Scenario: Tran study is editable and runnable
- **WHEN** the config contains a `tran` study and the user selects it
- **THEN** its name, description, probes, parameters, sources and analysis can be edited, its list entry shows a `tran` badge, a run control and an enabled checkbox, and **Run all** runs it

#### Scenario: Other study types are read-only
- **WHEN** a loaded config contains a study of a type other than `op`, `tran` or `ac`
- **THEN** the study is listed with its name and type and cannot be edited or run in the UI

#### Scenario: Panel has no study actions
- **WHEN** a study is selected for editing
- **THEN** the configuration panel shows no "Study" group and no Run or Delete button

#### Scenario: Delete confirmed from the list
- **WHEN** the user clicks the delete button on the list entry of study `Bias` and confirms
- **THEN** the confirmation named `Bias`, not the study's id, and the study is removed from the list and the UI shows unsaved edits

#### Scenario: Delete declined
- **WHEN** the user clicks the delete button on a study's list entry and cancels the confirmation
- **THEN** the study remains in the list and nothing changes

#### Scenario: Delete does not select or run
- **WHEN** the user clicks the delete button or the run arrow on a list entry other than the selected one
- **THEN** the click performs only that action and does not change the selected study

#### Scenario: Add an ac study
- **WHEN** the user adds a study of type `ac`, adds probe `/out`, and saves
- **THEN** the config on disk contains that study with `type` `ac`, probe `/out` and `analysis` `{"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}`, and `kicadspice run` accepts the config

#### Scenario: Ac study is editable and runnable
- **WHEN** the config contains an `ac` study and the user selects it
- **THEN** its name, description, probes, parameters, sources and analysis can be edited, its list entry shows an `ac` badge, a run control and an enabled checkbox, and **Run all** runs it

### Requirement: Run studies
The UI SHALL let the user run one selected study, all selected studies, or all runnable (`op`, `tran` and `ac`) studies. Before running, the UI SHALL save any unsaved edits so that each run uses the saved config. Studies SHALL run one request per study, in order, and the UI SHALL show each study's status (idle, running, ok, error) as it changes. Each run SHALL use the same execution as `kicadspice run --study <id>`, except that a `tran` or `ac` run SHALL write no CSV files and SHALL return a run summary instead (see "Tran run resource" and "AC run resource"), and SHALL be isolated from the others: a failing study SHALL NOT stop later studies from running. The server SHALL reject a request to run a study whose type is not `op`, `tran` or `ac`.

#### Scenario: Run all
- **WHEN** the user runs all studies on a config with an `op` study that fails and a `tran` study that succeeds
- **THEN** both are attempted, the failed study shows `error` with its message, and the `tran` study shows `ok` and its waveforms

#### Scenario: Run saves first
- **WHEN** the user has unsaved edits and chooses Run
- **THEN** the edits are saved before the run and the run reflects them

#### Scenario: Unsupported type rejected
- **WHEN** a request asks the server to run a study whose type is not `op`, `tran` or `ac`
- **THEN** the server rejects it with an error that names the unsupported type

### Requirement: Results display
After a study runs, the UI SHALL show its result in the workspace (see "Values tile"), not in the config panel: for a successful `op` study, a table with a **Voltage** sub-heading, followed by one row per probed net and its recorded value in volts, and then a **Current** sub-heading, followed by one row per probed current, labelled `I(<entry>)`, and its value in amperes. A sub-heading is omitted when the study has no probes of that kind; for a successful `tran` study, each probe's waveform (see "Waveform tile"); for a successful `ac` study, each probe's frequency response (see "AC waveform tiles"); for a failed study, the error message instead. Results SHALL remain visible while the user selects other studies, and are not persisted across page reloads.

#### Scenario: Probed values shown
- **WHEN** study `op` with probe `/Vout` succeeds with a value of 2.5 V
- **THEN** the values tile for `op` shows a row for `/Vout` with 2.5

#### Scenario: Error shown
- **WHEN** a probe is absent from the simulation results
- **THEN** the study shows an error status, and its values tile shows the error message in place of the table

#### Scenario: Waveforms shown
- **WHEN** study `tr` with probes `/in` and `/out` succeeds
- **THEN** the workspace shows a waveform tile plotting each of `/in` and `/out` against time

#### Scenario: Frequency response shown
- **WHEN** `ac` study `bode` with probe `/out` succeeds
- **THEN** the workspace shows a waveform tile plotting `/out`'s magnitude and phase against frequency

### Requirement: Test harness sources editing
For a study of type `op`, `tran` or `ac`, the UI SHALL let the user add, edit and remove entries of the study's `sources`. Each entry has a non-empty `name`, a positive net, a negative net (new entries default to `GND`), a `DC` value, an optional `AC` magnitude and phase (see "AC values on parts and sources") and an optional `stimulus`.

**Nets.** Nets SHALL be offered from the netlist's net names when available, and any text SHALL also be accepted.

**DC.** The `DC` input SHALL accept any text and SHALL NOT be restricted to numbers (SPICE values such as `450m` are valid). A `DC` value the user did not edit SHALL be saved exactly as loaded (a JSON number stays a number). An edited value SHALL be saved as the text entered, and an empty value SHALL remove the `DC` key. New `DC` keys SHALL be written as `DC`; an existing key spelling SHALL be preserved.

**Stimulus function.** Each source row SHALL offer a function choice of None or one of the stimulus types the harness supports. Choosing None SHALL remove the `stimulus` key.

**Collapsed row.** While collapsed, the row SHALL take no more than two lines. Besides name, nets, DC and AC, it SHALL show the chosen function as a one-line summary in SPICE form, with long argument lists abbreviated, and a sparkline preview.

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
- **WHEN** the user removes the only source of an `op`, `tran` or `ac` study and saves
- **THEN** the study in the file has no `sources` key

#### Scenario: Edit sources of a tran study
- **WHEN** the user adds a source with DC `5` to a `tran` study that already has a `SIN` source, and saves
- **THEN** the study's `sources` in the file contains both, with the `SIN` stimulus unchanged

#### Scenario: Other study types read-only
- **WHEN** a study of a type other than `op`, `tran` or `ac` with sources is selected
- **THEN** its sources are shown with their stimulus summaries, without edit, add, remove or copy controls

### Requirement: Copy sources between studies
The UI SHALL offer a "Copy sources from…" action on an `op`, `tran` or `ac` study, listing the other studies that have at least one source. Choosing one SHALL merge copies of its sources into the current study as an unsaved edit: sources whose names are not already in the current study SHALL be appended, copied by value (including any `AC` and `stimulus`), with no link to the source study afterwards. When one or more copied names clash with names already in the current study (compared exactly), the UI SHALL ask the user once for that copy to choose **Skip** (keep the existing source, do not copy the clashing one), **Overwrite** (replace the existing source in place with the copy) or **Keep both** (append the copy under the name with the suffix `_copy1`, or the lowest `_copyN` not already in use in the current study). Cancelling the choice SHALL leave the study unchanged. The action SHALL NOT be offered when no other study has sources.

#### Scenario: Copy into an empty study
- **WHEN** study `a` has three sources, study `b` has none, and the user copies from `a` into `b`
- **THEN** `b` lists the same three sources and the UI shows unsaved edits; editing them does not change `a`

#### Scenario: Copy rails from an op study into a tran study
- **WHEN** an `op` study has rail sources and the user copies them into a `tran` study
- **THEN** the `tran` study lists copies of those sources after its own, as an unsaved edit

#### Scenario: Merge without clashes
- **WHEN** the current study has source `x` and the user copies from a study with sources `p12` and `p5`
- **THEN** the current study has `x`, `p12` and `p5` and no choice is asked

#### Scenario: Clash skipped
- **WHEN** both studies have a source `p12` with different DC values and the user chooses Skip
- **THEN** the current study keeps its own `p12` and receives the other copied sources

#### Scenario: Clash overwritten
- **WHEN** both studies have a source `p12` with different DC values and the user chooses Overwrite
- **THEN** the current study's `p12` takes the copied nets and DC, at its original position

#### Scenario: Clash kept both
- **WHEN** both studies have a source `p12` and the user chooses Keep both
- **THEN** the current study has its own `p12` and a copied `p12_copy1`; copying again and choosing Keep both adds `p12_copy2`

#### Scenario: Cancel
- **WHEN** the user cancels the clash choice
- **THEN** the current study is unchanged

#### Scenario: Copy a tran stimulus source into an ac study
- **WHEN** a `tran` study has a source with `"AC": 1` and a `SIN` stimulus and the user copies it into an `ac` study
- **THEN** the `ac` study lists a copy with the same `AC` and `stimulus`, as an unsaved edit

### Requirement: Workspace tiles
Each study tab (see "Study tabs") SHALL hold zero or more tiles of its study, arranged in areas (see "Split areas"). Within an area, tiles SHALL be stacked vertically, each spanning the area's width, with a divider between neighbouring tiles that the user can drag to change their heights. The user SHALL be able to move a tile up or down within its area, to move it elsewhere by dragging (see "Dragging a tile"), and to close it. Each tile SHALL refer to a study by its id and SHALL show that study's name and type, and not its id: a values tile in a title above its table, a waveform tile in its plot label (see "Tile side bar and layout"). Selecting a study in the list SHALL activate its tab, in whichever pane holds it, and SHALL NOT add, remove, reorder or change any tile. Each pane's strip SHALL offer **+ Add tile…** for that pane's active tab, listing only tiles of that tab's study that it does not show: for an `op` study its values tile, for a `tran` or `ac` study each probe that no waveform tile shows as a trace (see "Waveform tile"), named by the probe. While nothing is left to add, the action SHALL be disabled. A tile added this way SHALL be placed at the end of the tab's bottom-right area. A tab with no tiles SHALL say that running the study adds its results here, and, for a study the UI can run, SHALL offer a button that runs it.

#### Scenario: Selection does not change tiles
- **WHEN** the tabs of studies `a` and `b` hold tiles and the user selects study `c`
- **THEN** the config panel shows `c`, `c`'s tab is active, and the tiles in `a`'s and `b`'s tabs are unchanged

#### Scenario: Tile header shows name and type
- **WHEN** the tab of the `op` study with id `dc1` and name `Bias` holds its values tile
- **THEN** the tile's title shows `Bias` and `op`, and not `dc1`

#### Scenario: Waveform tile label shows name and type
- **WHEN** the tab of the `tran` study with id `k7q2m9xd` and name `Step` holds a waveform tile for probe `/out`
- **THEN** the tile's plot label shows `Step`, `tran` and `/out`, and not `k7q2m9xd`, and the tile has no header row

#### Scenario: Close a tile
- **WHEN** the user closes the tile for study `a`
- **THEN** the tile is removed from `a`'s tab, the tab stays, and study `a` and its last result are unchanged

#### Scenario: Reorder tiles
- **WHEN** an area shows tiles for `a` then `b` and the user moves `b` up
- **THEN** the tile for `b` is shown above the tile for `a`, in the same area

#### Scenario: Resize tiles
- **WHEN** the user drags the divider between two tiles in an area
- **THEN** one tile grows and the other shrinks by the same amount

#### Scenario: Add a tile manually
- **WHEN** `op` study `a` has run, its values tile was closed, `a`'s tab is active, and the user adds a tile
- **THEN** the add-tile choices offer `a`'s values tile, and choosing it shows the tile at the end of the tab's bottom-right area with its last result

#### Scenario: Add tile lists only the active study
- **WHEN** `tran` studies `a` and `b` have run, `a`'s tab is active and no tile shows `a`'s probe `/out`
- **THEN** **+ Add tile…** offers `/out` and no probe of `b`

#### Scenario: Empty tab
- **WHEN** the user activates the tab of an `op` study that has not run
- **THEN** the tab says that running the study adds its results here and offers a button that runs it

#### Scenario: Add tile per pane
- **WHEN** the left pane's active tab is `tran` study `a` and the right pane's is `tran` study `b`
- **THEN** the left strip's **+ Add tile…** offers only `a`'s probes and adds to `a`'s tab, and the right strip's offers only `b`'s

### Requirement: Workspace layout persistence
The UI SHALL save the workspace layout (how the workspace is split into panes and the sizes of those splits, which pane is active, each pane's tabs in their order and its active tab, and for each tab how it is split into areas and the sizes of those splits, which tiles each area holds, the traces of each waveform tile (each trace's probe, its kind (voltage or current) and whether it is hidden, and for an AC tile whether its magnitude and its phase are shown), its selected trace, its x-group, whether it shows its grid, and for an AC tile its settings (see "AC tile settings"), their order and heights) in browser storage, keyed by the project root and the project path, whenever it changes. Opening a project SHALL restore that project's saved layout; opening another project SHALL show that project's own layout. Result values and waveform data SHALL NOT be saved, and neither SHALL time ranges, zoom, cursor positions or whether cursors are shown: a restored tile SHALL show that its study has not run yet, with its cursors off. A layout saved before waveform tiles existed SHALL still load, and so SHALL a layout saved before current probes existed. In such a layout, every waveform tile SHALL be a voltage tile. A layout saved before tiles had a grid setting or AC settings SHALL load with the grid shown and, for an AC tile, the default settings. A layout saved before waveform tiles held several traces SHALL load with each waveform tile's probe as its only trace, shown and selected. A layout saved before split areas existed SHALL load as a single area holding its tiles in their saved order and heights. A layout saved before study tabs existed SHALL load with one tab per study in the loaded config, in the config's order: each study's tab SHALL hold that study's tiles in the arrangement they had, with the other studies' tiles taken out and the areas left empty removed, and a study with no tiles SHALL get an empty tab. In such a layout, an x-group that held tiles of several studies SHALL become one group per study. A layout saved before panes existed SHALL load as a single pane holding its tabs in their saved order, with its active tab. A study that the saved layout does not mention SHALL get an empty tab at the end of the active pane's strip, and saved tabs of studies not in the loaded config SHALL be dropped, along with any pane left with no tabs. The layout SHALL NOT be written to the project config or to any file under the project root. When browser storage is unavailable or the saved layout cannot be read, the UI SHALL start with an empty tab for each study and SHALL still work.

#### Scenario: Layout restored after reload
- **WHEN** study `s`'s tab has tiles `a` then `b`, the tabs are in the order `t`, `s`, `s` is active, and the user reloads the page and reopens the project
- **THEN** the tabs are in the order `t`, `s`, `s` is active, and its tab shows `a` then `b` with their previous heights, each saying its study has not run yet

#### Scenario: Layout per project
- **WHEN** project `x`'s tab for study `op` holds a tile and the user opens project `y`
- **THEN** the workspace shows `y`'s tabs and saved layout, and reopening `x` shows its tile again

#### Scenario: Config not touched
- **WHEN** the user rearranges tiles or reorders tabs
- **THEN** the project config is not marked as having unsaved changes and no file under the root is written

#### Scenario: Waveform tiles restored
- **WHEN** `tr`'s tab has waveform tiles for probes `/in` and `/out` in one x-group, and the user reloads the page and reopens the project
- **THEN** both tiles are shown in the same order and heights, still in one x-group, each saying its study has not run yet

#### Scenario: Cursors not restored
- **WHEN** an x-group has X1 and X2 shown and a tile has Y1 and Y2 shown, and the user reloads the page and reopens the project
- **THEN** the tiles are restored with no cursors shown

#### Scenario: Split layout restored
- **WHEN** a tab has two areas side by side, the left holding tiles `a` then `b` and the right holding `c`, the user has widened the left area, and the user reloads the page and reopens the project
- **THEN** that tab shows the same two areas at the same widths, holding the same tiles in the same order and heights

#### Scenario: Single-column layout migrated
- **WHEN** the browser holds a layout for the project saved before split areas existed, with tiles `a` then `b` of study `s`
- **THEN** opening the project shows `s`'s tab with one area holding `a` then `b`, with their saved heights

#### Scenario: Shared layout split into tabs
- **WHEN** the browser holds a layout saved before study tabs existed, with two areas side by side: the left holding waveform tiles of `tr` then the values tile of `op`, the right holding another waveform tile of `tr`
- **THEN** opening the project shows `tr`'s tab with the two areas side by side holding its waveform tiles, `op`'s tab with one area holding its values tile, and an empty tab for each other study

#### Scenario: Study added outside the UI
- **WHEN** the saved layout has tabs for `a` and `b` and the config, edited outside the UI, now has studies `a`, `b` and `c`
- **THEN** opening the project shows tabs `a`, `b` and then an empty tab for `c`

#### Scenario: Traces restored
- **WHEN** a waveform tile in `tr`'s tab has traces `/in`, `/out` and `I(L1)`, with `/out` hidden and `I(L1)` selected, and the user reloads the page and reopens the project
- **THEN** the tile has the same three traces in the same order, `/out` still hidden and `I(L1)` still selected

#### Scenario: Single-probe tiles migrated
- **WHEN** the browser holds a layout for the project saved before waveform tiles held several traces, with a waveform tile for `tr` probe `/out`
- **THEN** opening the project shows that tile with `/out` as its only trace, shown and selected

#### Scenario: Panes restored
- **WHEN** the workspace has two panes side by side, the left holding `a` and `b` with `b` active and the right holding `c`, the user has widened the left pane, the right pane is active, and the user reloads the page and reopens the project
- **THEN** the same two panes are shown at the same widths with the same tabs in the same order, `b` and `c` active in their panes, and the right pane active

#### Scenario: Single-pane layout migrated
- **WHEN** the browser holds a layout saved before panes existed, with tabs `t` then `s` and `s` active
- **THEN** opening the project shows one pane with tabs `t` then `s`, `s` active, each tab with its saved tiles

#### Scenario: Removed study empties a pane
- **WHEN** the saved layout's right pane holds only `c`'s tab and the config, edited outside the UI, no longer has study `c`
- **THEN** opening the project shows only the other panes, and no empty pane

#### Scenario: AC tile settings restored
- **WHEN** an AC tile shows magnitude in dBm at 600 Ω, phase in radians, a linear frequency axis and no grid, and its trace `/out` shows only its magnitude, and the user reloads the page and reopens the project
- **THEN** the tile has the same settings, and `/out` still shows only its magnitude

#### Scenario: Layout without tile settings
- **WHEN** the browser holds a layout saved before tiles had grid or AC settings, with a waveform tile of `ac` study `bode`
- **THEN** opening the project shows that tile with its grid shown and the default AC settings

### Requirement: Transient analysis editing
For a study of type `tran`, the config panel SHALL show an **Analysis** section with inputs for `tstep`, `tstop` and `tstart` and a checkbox for `uic`. The `tstep`, `tstop` and `tstart` inputs SHALL accept any text and SHALL NOT be restricted to numbers (SPICE values such as `1u` are valid). A value the user did not edit SHALL be saved exactly as loaded (a JSON number stays a number); an edited value SHALL be saved as the text entered. Clearing `tstart` SHALL remove that key; clearing `tstep` or `tstop` SHALL leave the key absent, so the save is rejected by validation with its message. Checking `uic` SHALL save `"uic": true`; unchecking it SHALL save `"uic": false` when the key was present and SHALL NOT add the key otherwise. Fields of `analysis` that the UI does not edit SHALL be preserved on save. These transient fields SHALL NOT be shown for other study types (an `ac` study has its own Analysis section, see "AC analysis editing").

#### Scenario: Edit timing with SPICE values
- **WHEN** the user sets a `tran` study's `tstep` to `10u` and `tstop` to `5m` and saves
- **THEN** the study's `analysis` in the file contains `"tstep": "10u"` and `"tstop": "5m"`, and `kicadspice run` accepts the config

#### Scenario: Untouched numbers stay numbers
- **WHEN** a loaded `tran` study has `"analysis": {"tstep": 1e-6, "tstop": 0.02}` and the user edits only `tstop` to `10m`
- **THEN** the saved `analysis` has `tstep` as the number `1e-06` and `tstop` as `"10m"`

#### Scenario: Clearing tstart removes it
- **WHEN** a `tran` study has `"tstart": "1m"` and the user clears the input and saves
- **THEN** the saved `analysis` has no `tstart` key

#### Scenario: Clearing tstop is rejected on save
- **WHEN** the user clears a `tran` study's `tstop` input and saves
- **THEN** the save is rejected with the missing-`analysis.tstop` message and the file is unchanged

#### Scenario: UIC checkbox
- **WHEN** a `tran` study has no `uic` key and the user checks UIC and saves
- **THEN** the saved `analysis` contains `"uic": true`, and unchecking it and saving gives `"uic": false`

#### Scenario: Unknown analysis fields preserved
- **WHEN** a loaded `tran` study's `analysis` has an extra field the UI does not edit and the user changes `tstep`
- **THEN** the saved `analysis` still contains the extra field unchanged

#### Scenario: No analysis for op studies
- **WHEN** an `op` study is selected
- **THEN** no Analysis section is shown

#### Scenario: No transient fields for ac studies
- **WHEN** an `ac` study is selected
- **THEN** no `tstep`, `tstop`, `tstart` or UIC input is shown

### Requirement: Waveform tile
A waveform tile SHALL show one or more traces of one `tran` or `ac` study (see "Chart traces"), each a probe of that study: a voltage or a current. A tile of an `ac` study is an AC tile and plots against frequency instead of time, as set out in "AC waveform tiles"; where that requirement differs from this one, it governs AC tiles. Its plot label SHALL show the study's name and type and a chip for each trace naming its probe: the net name for a voltage, `I(<entry>)` for a current. It SHALL NOT show the study's id. Its body SHALL plot each visible trace against time, with a time axis in seconds and SI-prefixed tick labels. Voltage traces SHALL be plotted against a value axis in volts and current traces against a value axis in amperes. The axis for the first trace's unit SHALL be on the left; while the tile also has a trace of the other unit, that unit's axis SHALL be on the right. The plot's horizontal grid lines SHALL follow the left axis's ticks, or the right axis's while every trace on the left axis is hidden. Readouts and measurements of a trace SHALL use its unit. The tile SHALL show the study's run status; while the study runs, that it is running; after a failed run, the error message in place of the plot; for a study that has not run since the page loaded, that it has not run yet; and when the latest run recorded none of its traces' probes, that its probes are not in the latest run. While the tile shows any of these in place of the plot, it SHALL hide its plot label, chips and readout, so that the status can be read in full. A trace whose probe the latest run did not record SHALL draw no line, and its chip SHALL say that it is not in the latest run, while the tile's other traces are plotted. The plot SHALL show the data for its visible time range at its current width in pixels, and SHALL request new data when the range, its size or its traces change. When a `tran` or `ac` study runs and its tab has no waveform tile, the UI SHALL add one waveform tile per probe, each with that probe as its only trace, at the end of the tab's bottom-right area (see "Split areas"), all in one new x-group: first the voltage probes, then the current probes, each kind in the study's order. When the tab already has a waveform tile, running the study SHALL update its tiles in place, keeping their areas, positions, heights and traces, and SHALL NOT add tiles. The tab's add-tile action (see "Workspace tiles") SHALL offer each probe of the study that no waveform tile in its tab shows as a trace, named by the probe; a tile added this way SHALL start with that probe as its only trace, in a new x-group of its own. The plot's colours SHALL follow the UI's light or dark theme, including when the theme changes while the page is open.

#### Scenario: Run adds one tile per probe
- **WHEN** the user runs `tran` study `tr` with probes `/in` and `/out` and `tr`'s tab has no tile
- **THEN** waveform tiles for `/in` then `/out` are added at the end of `tr`'s tab's bottom-right area, in one x-group, each with its probe as its only trace, and each plots its probe once the run succeeds

#### Scenario: Header without the id
- **WHEN** a waveform tile shows probe `/out` of the `tran` study with id `k7q2m9xd` and name `Step`
- **THEN** its plot label shows `Step`, `tran` and a chip for `/out`, and not `k7q2m9xd`

#### Scenario: Current tile
- **WHEN** the user runs `tran` study `tr` with voltage probe `/out` and current probe `L1`, and `tr`'s tab has no tile
- **THEN** a tile for `/out` and then a tile whose chip reads `I(L1)` are added, the second plotting `L1`'s current with an ampere axis

#### Scenario: Second value axis
- **WHEN** a waveform tile has traces `/out` and then `I(L1)`
- **THEN** `/out` is plotted against a volt axis on the left and `I(L1)` against an ampere axis on the right

#### Scenario: Re-run updates in place
- **WHEN** `tr`'s tab has waveform tiles and the user changes `tstop` and runs `tr` again
- **THEN** the same tiles, in the same areas, positions and heights and with the same traces, plot the new run, and no tile is added

#### Scenario: Probe no longer recorded
- **WHEN** `tr`'s tab has a waveform tile whose only trace is probe `/mid`, the user removes `/mid` from `tr`'s probes and runs `tr`
- **THEN** that tile says `/mid` is not in the latest run, and the other tiles plot the new run

#### Scenario: One trace no longer recorded
- **WHEN** a waveform tile has traces `/mid` and `/out`, the user removes `/mid` from `tr`'s probes and runs `tr`
- **THEN** the tile plots `/out`, draws no line for `/mid`, and the `/mid` chip says it is not in the latest run

#### Scenario: Error shown in waveform tiles
- **WHEN** a `tran` study with waveform tiles, plotted by an earlier run, fails to run
- **THEN** each of its tiles shows the error status and message in place of the plot, and none of its plot label, chips or readout covers the message

#### Scenario: Add a waveform tile manually
- **WHEN** `tr` has run, no tile shows its probe `/out`, and the user adds a tile for `tr` `/out`
- **THEN** a waveform tile with `/out` as its only trace is shown, plotting the latest run, in an x-group of its own

#### Scenario: Theme followed
- **WHEN** the operating system switches between light and dark mode while waveform tiles are shown
- **THEN** the plots and their traces redraw in the new theme's colours

### Requirement: Editable field typography
A text input placed inside a captioned field label (a source's `DC` and `AC` magnitude and phase, a part's `DC`/`AC` and AC phase, the transient
`tstep`/`tstop`/`tstart` fields, and the AC analysis `points`/`fstart`/`fstop` fields) SHALL render its value in the same font family, font size and text color as
the standard editable inputs (for example net name pickers and parameter value fields), in both light and dark
themes. Such an input SHALL NOT take on the caption's muted color or smaller size; the caption text itself MAY
remain muted and smaller. An input inside a field shown in a warning state SHALL keep the warning colors. The
expanded stimulus editor (its parameter grid and PWL point rows) is not a captioned field label in this sense
and MAY keep its compact sizing.

#### Scenario: Source DC value matches other editable fields
- **WHEN** a harness source row shows its DC field with a value such as `12`
- **THEN** the DC value is drawn in the same font family, size and color as that row's net name inputs
- **AND** the `DC` caption remains in the muted caption style

#### Scenario: Part DC/AC and analysis fields match
- **WHEN** a study shows a V or I part with DC/AC fields, or a tran study shows its `tstep`, `tstop` and `tstart` fields
- **THEN** each of those input values is drawn in the same font family, size and color as a parameter value input

#### Scenario: Warning state is kept
- **WHEN** a part that is not a V or I element has a DC or AC value, so its field is shown in the warning state
- **THEN** the field keeps the warning background and text color

#### Scenario: Dark theme
- **WHEN** the UI uses the dark theme
- **THEN** the input values above use the dark theme's normal text color, not its muted color

#### Scenario: AC fields match
- **WHEN** a source row shows its AC magnitude and phase, or an `ac` study shows its `points`, `fstart` and `fstop` fields
- **THEN** each of those input values is drawn in the same font family, size and color as a parameter value input

### Requirement: Material Symbols icons for icon-only controls
Every icon-only control in the web UI SHALL show a Material Symbols (Outlined) icon and no Unicode glyph or text, as listed below. Each icon SHALL take the color of its control's text and be sized to the control's text line. Each icon-only button SHALL have a tooltip and an accessible name that say what it does, and the icon itself SHALL be hidden from assistive technology. Icons SHALL be served with the UI and SHALL NOT need network access.

| Control | Icon |
|---|---|
| Studies or Config panel: collapse button in the panel header | `left_panel_close` |
| Studies or Config panel: collapsed rail (expand) | `left_panel_open` |
| Simulator settings entry | `settings`, plus `bottom_panel_open` while the editor is closed and `bottom_panel_close` while it is open |
| Source row: stimulus editor toggle | `expand_content` while the editor is collapsed, `collapse_content` while it is expanded |
| Every control that deletes or removes an item: study delete, simulator option, component or model parameter entry, PWL point, source | `delete` |
| Voltage or current probe chip: remove | `close` |
| Parameter row (one named param inside a component or model entry): remove | `remove` |
| Study list entry: run | `play_circle` |
| Workspace tile: close; notice: dismiss | `close` |
| Workspace tile: move up / move down | `arrow_upward` / `arrow_downward` |
| Waveform tile side bar: Fit | `fit_screen` |
| Waveform tile side bar: X cursors toggle / Y cursors toggle | `width` / `height` |
| Waveform tile side bar: export menu | `download` |
| Tile side bar: overflow menu of folded controls | `more_horiz` |
| Tile side bar: drag grip | `drag_indicator` |
| Waveform tile side bar: Add trace | `vital_signs` |
| Waveform tile side bar: tile settings | `tune` |
| Trace chip: show or hide the trace | `visibility` while shown, `visibility_off` while hidden |
| Trace chip: remove the trace | `close` |
| Plot label: position field, in the selected trace's colour | `trip_origin` |
| Workspace pane strip: split menu | `splitscreen_right` |
| Study run status: running / ok / error (idle shows nothing) | `progress_activity` (spinning) / `check_circle` / `error` |
| Parameter entry: reset | `restore_page` |

Text-labelled buttons (for example **Save**, **Run selected**, **+ Add parameter**) SHALL keep their text. The X-group badge in a waveform tile's side bar is text-labelled and SHALL show its group's label as text. The rail SHALL keep showing its panel's name next to the icon, and the Simulator settings entry SHALL keep its label and summary.

While a study is running, its `progress_activity` status icon, in the study list and in any tile's side bar, SHALL rotate continuously. It SHALL stop when the run ends. When the user's system asks for reduced motion, the icon SHALL be shown without rotating.

The panel collapse control in the Studies and Config panel headers SHALL show only its icon, without a button border or background. Its icon SHALL be muted and SHALL change color on hover. The collapsed rail SHALL likewise show its icon and label with no button border or background around the icon. Both SHALL stay clickable and reachable by keyboard, and SHALL show the visible focus outline when focused.

#### Scenario: Panel collapse and expand icons
- **WHEN** the user collapses the studies panel
- **THEN** the header button they clicked showed `left_panel_close` with the tooltip "Hide studies", and the rail now shows `left_panel_open` with the label "Studies" and the tooltip "Show studies"

#### Scenario: Settings entry reflects open state
- **WHEN** the Simulator settings editor is closed and the user selects the entry
- **THEN** the entry shows the `settings` icon before and after, and its state icon changes from `bottom_panel_open` to `bottom_panel_close`

#### Scenario: Stimulus toggle icon
- **WHEN** a source row with a stimulus is collapsed and the user expands its editor
- **THEN** the toggle changes from `expand_content` to `collapse_content`, and its accessible name changes from "Edit stimulus of <name>" to "Collapse <name>"

#### Scenario: Removal uses the trash can
- **WHEN** a study with an option, a component entry, a source and a PWL stimulus is shown
- **THEN** the study's delete button in the list and the remove controls of the option, the entry, the source and each PWL point show the `delete` icon with no `×` or "Remove" text, and each has an accessible name

#### Scenario: Probe chips use close
- **WHEN** a study has voltage probe `out` and current probe `R1`
- **THEN** each chip's remove button shows `close`, not `delete`, and keeps its accessible name ("Remove out", "Remove current probe R1")

#### Scenario: Parameter rows use minus
- **WHEN** a component entry for `XRV1` has param `POS`
- **THEN** the `POS` row's remove button shows `remove` with the accessible name "Remove param POS", and the entry's own remove button shows `delete`

#### Scenario: Close is not delete
- **WHEN** a workspace tile is shown
- **THEN** its close button shows `close` and not `delete`, and its move buttons show `arrow_upward` and `arrow_downward`

#### Scenario: Waveform side bar icons
- **WHEN** a waveform tile is plotting a run
- **THEN** its side bar shows Fit as `fit_screen`, the X and Y cursor toggles as `width` and `height`, and the export menu button as `download`, each with a tooltip and an accessible name and no text

#### Scenario: Drag grip icon
- **WHEN** any tile is shown
- **THEN** the top of its side bar shows `drag_indicator`, with a tooltip and an accessible name that say it moves the tile

#### Scenario: Trace chip icons
- **WHEN** a waveform tile has traces `/in`, shown, and `/out`, hidden
- **THEN** the `/in` chip's toggle shows `visibility`, the `/out` chip's toggle shows `visibility_off`, each chip's remove button shows `close`, and the side bar's Add trace button shows `vital_signs`, each with a tooltip and an accessible name

#### Scenario: Run status icons
- **WHEN** a study is running, then finishes successfully
- **THEN** its list entry status shows a rotating `progress_activity` while running and a still `check_circle` afterwards, and a failed run shows `error`

#### Scenario: Reduced motion
- **WHEN** the system asks for reduced motion and a study is running
- **THEN** its status shows `progress_activity` without rotating

#### Scenario: Borderless panel toggles
- **WHEN** the studies panel is expanded
- **THEN** its header shows the `left_panel_close` icon with no button border or background, clicking it or pressing Enter or Space on it collapses the panel, and keyboard focus on it shows the focus outline

#### Scenario: Works offline
- **WHEN** the UI is loaded with no internet access
- **THEN** every icon listed above still renders

#### Scenario: Split menu icon
- **WHEN** the user looks at the end of a pane's tab strip
- **THEN** the split menu shows the `splitscreen_right` icon, with a tooltip and an accessible name saying it splits the pane

#### Scenario: Tile settings icon
- **WHEN** a waveform tile is shown
- **THEN** its side bar's tile settings button shows `tune`, with a tooltip and an accessible name saying it opens the tile's settings

### Requirement: Tile side bar and layout
No tile SHALL have a header row. Every tile SHALL have a narrow side bar along its left edge, holding a drag grip at the top (see "Dragging a tile"), then the study's run status, then the tile's controls. A waveform tile's side bar SHALL hold, top to bottom: the tile's x-group badge; Fit; the X-cursor and Y-cursor toggles; the export menu button; Add trace (see "Chart traces"); tile settings (see "Plot grid" and "AC tile settings"); and move up, move down and close. A values tile's side bar SHALL hold move up, move down and close, and the tile SHALL show the study's name and type as a title above its table. The x-group badge SHALL show the group's label and, when activated, SHALL open a menu to move the tile into another existing x-group or into a new one. Every side bar control SHALL be reachable by keyboard.

When a tile is too short for all of its side bar controls, the controls that do not fit SHALL be hidden from the bottom of the bar upward, and an overflow button SHALL take the last place in the bar. The overflow button SHALL open a menu that lists every hidden control in the bar's order, each doing what its button does: a toggle shows whether it is on, a control that is unavailable is shown disabled, and the x-group, export and Add trace choices are listed directly; tile settings opens the same settings as its button. As the tile grows, hidden controls SHALL return to the bar, and the overflow button SHALL disappear once every control fits. The grip and the status SHALL always stay in the bar.

A waveform tile's plot SHALL fill the tile apart from the side bar and, while it has entries, the readout along the tile's bottom edge. Each plot SHALL keep its own time axis tick labels.

Each of a plot's value axes SHALL be wide enough to show its longest tick label in full, and SHALL grow or shrink as its labels change (for example when the value axis is zoomed into a small range). All waveform tiles in the same area SHALL draw their left value axes at the same width, the widest that any of them needs, and likewise their right value axes, so that their plotting areas line up on both sides; while any tile in the area has a right axis, a tile without one SHALL leave that width empty on its right. Tiles in other areas SHALL NOT change those widths.

The plot label SHALL be drawn in two parts, each on a translucent background so the trace stays visible beneath it. The plot SHALL keep a band above its plotting area for the first part, which SHALL be aligned with the plotting area's left edge and SHALL show the study's name and type, then the position field: a `trip_origin` ring in the selected trace's colour, then the hover time and the selected trace's value (see "Hover crosshair"), each in a fixed width so the label does not shift as the pointer moves. The second part SHALL start at the plotting area's top-right corner and SHALL show a chip for each of the tile's traces (see "Chart traces") as a legend: one chip per row, in trace order from the top, each right-aligned to the plotting area's right edge, whether or not the chips would fit side by side. The first part SHALL stay on one line, and when the plot is narrow it SHALL be drawn over the legend rather than wrap; the position field SHALL NOT wrap, and only the study's name SHALL be shortened when the first part is wider than the tile. The legend SHALL NOT capture pointer input outside its chips: pressing, dragging or turning the wheel over it there SHALL act on the plot beneath. The band above the plotting area SHALL NOT pan or zoom the plot.

The readout (see "X cursors", "Y cursors" and "Gate measurements") SHALL run along the tile's bottom edge, below the time axis, in a smaller type than the body text, and SHALL scroll sideways when its entries do not fit the tile's width. It SHALL show the selected trace only, in at most two lines: a first line with the X cursor times, ΔX, 1/ΔX and the Y cursors, and, while the X cursors are shown and the selected trace is drawn, a second line starting with the trace's probe in its colour and holding its values at X1 and X2 and its gate measurements. Each label and each value SHALL have its own column, shared by both lines, with labels and values right-aligned, so that the two lines line up. Each time and each value SHALL take a fixed width, wide enough for any value it can show, so that entries do not shift sideways as the values change, including while a cursor is dragged. It SHALL be shown only while it has entries. A notice such as an export error SHALL be shown on its own line just above the readout position, and dismissing it SHALL return the space to the plot.

#### Scenario: No header row
- **WHEN** a waveform tile for `/out` of the `tran` study named `Step` is shown
- **THEN** the tile has no header row, its side bar is on its left edge, and `Step`, `tran` and `/out` appear in the label over the plot

#### Scenario: Side bar controls
- **WHEN** a waveform tile is plotting a run
- **THEN** its side bar shows the grip, its status, its x-group badge, Fit, the X and Y cursor toggles, the export menu button, Add trace, tile settings, and move up, move down and close

#### Scenario: Group badge moves the tile
- **WHEN** a tile is in x-group `X2` and the user opens its badge and chooses `X1`
- **THEN** the tile joins `X1` and its badge shows `X1`

#### Scenario: Label does not block the plot
- **WHEN** the user starts a drag on the legend, outside its chips
- **THEN** the plot pans as if the drag had started on the plot

#### Scenario: Readout only with entries
- **WHEN** a tile shows no X or Y cursors
- **THEN** it shows no readout line and the plot fills that space

#### Scenario: Long value labels fit
- **WHEN** a tile's value axis shows a small range, with tick labels such as `9.42864mV`
- **THEN** every tick label is shown in full inside the tile, and every other waveform tile in the same area has its plotting area start at the same horizontal position

#### Scenario: Axis shrinks back
- **WHEN** that tile's value axis is fitted again, so its labels are short
- **THEN** the value axes of all waveform tiles in that area narrow to the widest width any of them still needs

#### Scenario: Areas align separately
- **WHEN** two areas are side by side, each holding waveform tiles, and one tile in the left area shows tick labels such as `9.42864mV`
- **THEN** the left area's tiles widen their value axes to match, and the right area's value axes keep their own width

#### Scenario: Readout does not shift
- **WHEN** X cursors are shown and the user drags X1 so that its time changes from `9.5ns` to `666.7ns`
- **THEN** every readout entry after X1 stays at the same horizontal position

#### Scenario: Readout scrolls when narrow
- **WHEN** X and Y cursors are shown on a tile too narrow for all readout entries
- **THEN** the readout stays one line and can be scrolled sideways to reach every entry

#### Scenario: Values tile side bar
- **WHEN** a values tile for the `op` study named `DC analysis` is shown
- **THEN** it has no header row, its side bar holds the grip, its status, move up, move down and close, and `DC analysis` and `op` are shown as a title above its table

#### Scenario: Controls fold into the overflow menu
- **WHEN** a waveform tile is made so short that only its status, x-group badge and Fit fit in its side bar
- **THEN** the bar shows the grip, the status, the x-group badge, Fit and the overflow button, and the overflow menu lists X cursors, Y cursors, each export choice, each Add trace choice, Tile settings, Move up, Move down and Close

#### Scenario: Overflow toggle shows its state
- **WHEN** the X cursors toggle is folded into the overflow menu and the X cursors are shown
- **THEN** the menu shows X cursors as on, and choosing it hides the X cursors

#### Scenario: Controls return as the tile grows
- **WHEN** a tile with folded controls is made tall enough for all of them
- **THEN** every control is back in the side bar and the overflow button is gone

#### Scenario: Readout lines up
- **WHEN** X and Y cursors are shown in a tile whose selected trace is `/out`
- **THEN** its readout shows two lines, the cursor times, ΔX, 1/ΔX and the Y cursors, then `/out` with its values at X1 and X2 and its gate measurements, with each label and value right-aligned in a column shared by both lines

#### Scenario: Right axes line up
- **WHEN** an area holds a tile with traces `/out` and `I(L1)` and a tile with only `/in`
- **THEN** both tiles' plotting areas start and end at the same horizontal positions, the second leaving the right axis's width empty

### Requirement: Chart traces
A waveform tile SHALL hold one or more traces in order, all probes of its study, each probe and kind at most once. Each trace SHALL be drawn in its own colour, taken in trace order from a palette for the UI's theme whose colours are distinct from one another and from the plot's background, grid and cursors.

The tile's plot label SHALL show a chip for each trace, in trace order, stacked one per row and right-aligned over the top-right corner of the plot, holding the trace's probe in its colour, a show/hide toggle and a remove button. Exactly one trace SHALL be **selected**, shown by its chip's selected style; a tile starts with its first trace selected. Clicking a chip outside its buttons SHALL select that trace. The selected trace SHALL set which value axis the Y cursors, Shift+wheel zoom and the crosshair's horizontal line use (see "Y cursors", "Plot navigation" and "Hover crosshair").

The show/hide toggle SHALL hide or show its trace. A hidden trace SHALL draw no line, SHALL be left out of fitting, the readout and export, and its chip SHALL be shown dimmed. A value axis whose traces are all hidden SHALL be hidden. A hidden trace SHALL stay selectable, and hiding the selected trace SHALL keep it selected.

The remove button SHALL remove its trace from the tile. When the selected trace is removed, the next trace SHALL be selected, or the previous one when it was last. Removing a tile's last trace SHALL close the tile.

The side bar's Add trace button SHALL open a menu of the study's probes that the tile does not show, voltage probes first and then current probes, each kind in the study's order, named as their chips would be. In an AC tile the menu SHALL list only probes of the kind its traces already have (see "AC waveform tiles"). Choosing one SHALL add it as a shown trace at the end of the tile's traces, without changing the selection. While the tile shows every probe the menu could list, or the study is not in the config, Add trace SHALL be disabled.

#### Scenario: Traces in their own colours
- **WHEN** a tile has traces `/in` and `/out`
- **THEN** `/in` and `/out` are drawn in different colours, and each chip shows its probe in its trace's colour

#### Scenario: First trace selected
- **WHEN** a tile is added for `/in` and the user adds trace `/out`
- **THEN** `/in` stays selected and `/out` is added after it

#### Scenario: Select a trace
- **WHEN** a tile has traces `/in` and `/out` with `/in` selected and the user clicks the `/out` chip
- **THEN** `/out` is selected and `/in` is not

#### Scenario: Hide a trace
- **WHEN** the user hides `/out` in a tile with traces `/in` and `/out`
- **THEN** `/out` draws no line, its chip is dimmed and shows `visibility_off`, the value axis fits `/in` alone, and the readout has no entries for `/out`

#### Scenario: Axis hidden with its traces
- **WHEN** a tile has traces `/out` and `I(L1)` and the user hides `I(L1)`
- **THEN** the ampere axis is hidden and `/out` is plotted against the volt axis alone

#### Scenario: Remove the selected trace
- **WHEN** a tile has traces `/in`, `/out` and `I(L1)` with `/out` selected and the user removes `/out`
- **THEN** the tile has `/in` and `I(L1)`, and `I(L1)` is selected

#### Scenario: Remove the last trace
- **WHEN** a tile has only the trace `/in` and the user removes it
- **THEN** the tile is closed

#### Scenario: Add a trace from the menu
- **WHEN** study `tr` probes `/in`, `/out` and current `L1`, a tile shows `/in`, and the user opens Add trace
- **THEN** the menu lists `/out` and `I(L1)`, and choosing `I(L1)` adds it at the end of the tile's traces, plotted against an ampere axis on the right

#### Scenario: Nothing left to add
- **WHEN** a tile shows every probe of its study
- **THEN** its Add trace button is disabled

### Requirement: Dragging a trace
The user SHALL be able to copy a trace into another waveform tile by dragging its chip, starting anywhere on the chip outside its buttons. A press on a chip that is released without moving SHALL select the trace and SHALL NOT start a drag.

While a trace is dragged, every other waveform tile of the same study that does not already show the trace's probe and kind, and, for an AC tile, whose traces are of the trace's kind, SHALL be highlighted as a place it can be dropped, and the tile under the pointer, if it is one of them, SHALL be highlighted more strongly. Tiles of other studies, values tiles, and tiles that already show the trace SHALL NOT be highlighted and SHALL NOT accept the drop. Dropping on a highlighted tile SHALL add the trace, shown, at the end of that tile's traces, without changing that tile's selection. The tile the drag started from SHALL keep the trace unchanged. Pressing Escape, or releasing anywhere else, SHALL cancel the drag and change nothing. Traces SHALL NOT be dropped onto workspace edges, area edges or gaps between tiles.

#### Scenario: Copy a trace into another chart
- **WHEN** tiles for `tr` traces `/in` and `/out` are shown and the user drags the `/in` chip onto the `/out` tile
- **THEN** the `/out` tile has traces `/out` and `/in`, with `/out` still selected, and the `/in` tile still shows `/in`

#### Scenario: Only matching charts accept the trace
- **WHEN** the user drags the `/in` chip of `tr` while the workspace also has a tile of another study, a values tile, and a `tr` tile that already shows `/in`
- **THEN** none of those three tiles is highlighted, and releasing over any of them changes nothing

#### Scenario: Click selects without dragging
- **WHEN** the user presses the `/out` chip and releases it without moving
- **THEN** `/out` is selected and no trace is copied

#### Scenario: Cancel a trace drag
- **WHEN** the user is dragging a chip and presses Escape
- **THEN** no tile is highlighted and every tile keeps its traces

#### Scenario: AC tile of the other kind refuses the drop
- **WHEN** the user drags the `I(R1)` chip of `ac` study `bode` while another tile of `bode` shows only voltage traces
- **THEN** that tile is not highlighted, and releasing over it changes nothing

### Requirement: Study tabs
The workspace SHALL have one tab for every study in the loaded config, each in the tab strip of one pane (see "Workspace panes"), and each pane SHALL show its active tab's tiles below its strip. Each pane that holds tabs SHALL have exactly one active tab. A tab SHALL show its study's name and type, and not its id, and its study's run status: a `progress_activity` icon, spinning, while it runs, `check_circle` after a successful run and `error` after a failed one, and no icon before the study has run since the page loaded. Tabs SHALL NOT be closable. A study added in the UI SHALL get a tab at the end of the active pane's strip. A study whose type the UI cannot run SHALL have a tab that says the study cannot be run from the UI. When a pane's tabs do not fit its strip's width, the strip SHALL scroll sideways, and activating a tab SHALL scroll it into view in its strip.

Selecting a study in the study list SHALL activate its tab in whichever pane holds it, and activating a tab SHALL select its study in the list, showing it in the config panel. Activating a tab SHALL NOT discard unsaved edits.

Running a single study SHALL activate its tab when the run starts. Running several studies (Run selected or Run all) SHALL activate the tab of the first study run when the batch starts, and SHALL NOT activate other tabs while the batch runs; the user MAY activate tabs during the batch.

Switching tabs, in any pane, SHALL keep each tab's tiles, x-groups, time ranges, value-axis zoom, shown cursors and their positions, and selected traces, so that returning to a tab shows it as it was left. A tab that is not active in its pane SHALL NOT draw or fetch its plots until it is shown.

#### Scenario: One tab per study
- **WHEN** the user opens a project whose config has studies `Bias` (`op`), `Step` (`tran`), `Bode` (`ac`) and `Hiss` (`noise`)
- **THEN** the tab strip shows `Bias · op`, `Step · tran`, `Bode · ac` and `Hiss · noise`, only the `Hiss` tab says it cannot be run from the UI, and no tab can be closed

#### Scenario: Status on the tab
- **WHEN** study `Step` is running while `Bias`'s tab is active
- **THEN** `Step`'s tab shows a spinning `progress_activity` icon, and `check_circle` once the run succeeds

#### Scenario: List selects the tab
- **WHEN** `Bias`'s tab is active and the user selects `Step` in the study list
- **THEN** `Step`'s tab becomes active and the config panel shows `Step`

#### Scenario: Tab selects the study
- **WHEN** `Bias` is selected in the list and the user activates `Step`'s tab
- **THEN** `Step` is selected in the list and the config panel shows it

#### Scenario: Run brings the tab forward
- **WHEN** `Bias`'s tab is active and the user runs `Step` from the study list
- **THEN** `Step`'s tab becomes active as the run starts, and its tiles show the run

#### Scenario: Batch activates the first tab only
- **WHEN** the user runs all studies, `Bias` first and then `Step`
- **THEN** `Bias`'s tab becomes active when the batch starts, and the active tab does not change when `Step` starts running

#### Scenario: New study adds a tab
- **WHEN** the user adds a `tran` study named `Load`
- **THEN** a tab `Load · tran` is added at the end of the active pane's strip, empty

#### Scenario: State kept across tabs
- **WHEN** `Step`'s tab has a group zoomed to 0.2 ms–0.3 ms with X cursors shown and a value axis zoomed, and the user activates `Bias`'s tab and then `Step`'s again
- **THEN** `Step`'s tab shows 0.2 ms–0.3 ms with the X cursors where they were and the value axis still zoomed

### Requirement: Waveform export
Each waveform tile that is plotting a run SHALL offer an export menu, opened from its side bar, with **PNG**, **CSV (visible range)**, **CSV (whole run)** and, while its group shows X1 and X2, **CSV (X1–X2)**. A tile with no run to plot SHALL NOT offer export.

Exported files SHALL be named `<kebab-name>_<type>_<sanitized-probe>.<ext>`, where a tile with several visible traces joins their sanitized probes, in trace order, with `_`, using the study's current name and type and the same `<kebab-name>` and `<sanitized-probe>` rules (including the fallback to the id for a name with no letters or digits) as the CLI's CSV files, but never with an id suffix.

**PNG** SHALL save an image of the tile's plot as currently shown (time range, value ranges, each visible trace in its colour, the shown cursors, and the study name, study type and the visible traces' probes as a title, without the study id), with a key naming each visible trace in its colour when there are several, always drawn in the light theme's colours whatever theme the UI uses, and without the hover crosshair. Cursors in the PNG SHALL be drawn in their dimmed style with their labels, none highlighted. While the tile shows a readout (see "X cursors" and "Y cursors"), the PNG SHALL show it below the plot with the same lines, labels and values, its labels in the cursors' colours.

**CSV** SHALL save a file of the visible traces' full-resolution samples over the chosen time range, produced by the server, with the header row `time,<probe>,...`, one column per visible trace in trace order, where `<probe>` is the net name for a voltage and `I(<entry>)` for a current, and one row per sample in time order, values at full precision. Hidden traces SHALL NOT be exported.

The server SHALL provide `GET /api/runs/<run_id>/csv` with query parameters `probe` (required, and repeated once per column for several probes), `kind` (`voltage` or `current`, default `voltage`; given once to apply to every probe, or once per probe in the same order), `t0` and `t1` (each defaulting to the run's first or last time). It SHALL return the run's samples with `t0 <= time <= t1` as `text/csv`, marked as a download with a file name built by the same rule from the study's name and type as they were when it ran. A window that holds no samples SHALL return only the header row. An unknown or discarded run id, or a probe the run did not record as that `kind`, SHALL be answered "not found". `t0` not less than `t1`, or a number of `kind` values that is neither one nor the number of probes, SHALL be rejected with an error. With several probes, the file name SHALL join their sanitized probes with `_`. Exporting SHALL write no file on the server or under the root.

#### Scenario: Export the visible range
- **WHEN** the group of a tile for probe `/out` of the `tran` study named `Step response` shows 0.2–0.3 ms and the user chooses CSV (visible range)
- **THEN** the browser saves `step-response_tran__out.csv` with header `time,/out` and every sample of the run from 0.2 ms to 0.3 ms, even where the plot was decimated

#### Scenario: Export a current
- **WHEN** the user chooses CSV (whole run) on the tile for current probe `Q1:c` of the `tran` study named `Step response`
- **THEN** the browser saves `step-response_tran_I_Q1_c_.csv` with header `time,I(Q1:c)`

#### Scenario: Server download name
- **WHEN** a client requests `GET /api/runs/<run_id>/csv?probe=/out` for a run of the `tran` study named `Step response`
- **THEN** the response is marked as a download named `step-response_tran__out.csv`

#### Scenario: Export the whole run
- **WHEN** the user chooses CSV (whole run) on a zoomed tile
- **THEN** the saved file has every sample of the run from its first time to its last

#### Scenario: Export the gate
- **WHEN** the group shows X1 at 0.6 ms and X2 at 0.4 ms and the user chooses CSV (X1–X2)
- **THEN** the saved file has every sample from 0.4 ms to 0.6 ms

#### Scenario: Gate export needs X cursors
- **WHEN** the tile's group does not show X1 and X2
- **THEN** the export menu does not offer CSV (X1–X2)

#### Scenario: PNG in light colours
- **WHEN** the UI is in dark mode and the user chooses PNG on a tile for probe `/out` of the `tran` study named `Step response` showing X cursors
- **THEN** the browser saves `step-response_tran__out.png` showing the plot as zoomed, with its X cursors and a title naming `Step response`, `tran` and `/out` but not the study id, on a light background

#### Scenario: Nothing written by export
- **WHEN** the user exports a PNG and each kind of CSV
- **THEN** no file is created or changed on the server or under the root

#### Scenario: Invalid CSV window
- **WHEN** a CSV request has `t0` equal to `t1`, or names a probe the run did not record
- **THEN** the server rejects it, or answers "not found", and returns no data

#### Scenario: Export several traces
- **WHEN** a tile for the `tran` study named `Step response` has visible traces `/in` and `I(L1)` and hidden trace `/out`, and the user chooses CSV (whole run)
- **THEN** the browser saves `step-response_tran__in_I_L1_.csv` with header `time,/in,I(L1)` and every sample of the run

#### Scenario: Server CSV of several probes
- **WHEN** a client requests `GET /api/runs/<run_id>/csv?probe=/in&probe=L1&kind=voltage&kind=current`
- **THEN** the response has the header `time,/in,I(L1)` and one row per sample with both values

#### Scenario: PNG of several traces
- **WHEN** the user chooses PNG on a tile with visible traces `/in` and `/out`
- **THEN** the image draws both traces in their colours with a key naming `/in` and `/out`

#### Scenario: PNG with the cursor readout
- **WHEN** a tile shows X1 and X2 and the user chooses PNG
- **THEN** the image shows the readout's lines below the plot, with the same values as the tile
