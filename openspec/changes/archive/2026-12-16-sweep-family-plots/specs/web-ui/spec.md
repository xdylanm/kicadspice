## ADDED Requirements

### Requirement: Sweep curves resource
The server SHALL provide `POST /api/sweeps/<sweep_id>/curves`, which returns one probe's curves for several points of a `tran` or `ac` sweep, resampled onto one x array that every curve shares, for a plot of a given pixel width.

**Request.** The body SHALL hold:
- `probe` and `kind` (`voltage` or `current`, default `voltage`);
- `points`: from 1 to 200 point numbers of the sweep;
- `width`: the plot width in pixels, from 1 to 10000;
- for a `tran` sweep, `t0` and `t1`; each defaults to the earliest first time or latest last time of the requested points that have data;
- for an `ac` sweep, `f0`, `f1` and `scale` (`log` or `lin`, default `log`), taken as for "Windowed AC data".

**Response.**
- `sweep_id` and the window used (`t0` and `t1`, or `f0`, `f1` and `scale`);
- `decimated`: whether any curve was reduced;
- `x`: the shared array, in non-decreasing order, with at most `2 × width + 2` entries;
- `curves`: one entry per requested point, in request order, each with its `point` and either its values or a `status`:
  - for a `tran` point, `values`, the same length as `x`;
  - for an `ac` point, `magnitude` and unwrapped `phase` in degrees, each the same length as `x`;
  - for a point that failed, `status` `error` with its `error` message, and no values;
  - for a point that has not finished, `status` `pending`, and no values.

**Resampling.** The window SHALL be divided into `width` equal columns, equal in log10(f) on a log frequency scale.
- In a column where a curve has samples, the curve's values there SHALL include its smallest and largest sample in that column, so that peaks survive.
- In a column where a curve has no sample, its value SHALL be interpolated linearly between its neighbouring samples (in log10(f) on a log scale).
- Where `x` lies outside a curve's own first and last sample, the curve's value SHALL be `null`.

**Errors.**
- A request on a sweep that is still running SHALL be answered with the points that have finished.
- An unknown or discarded `sweep_id`, or a probe the sweep's points did not record as that `kind`, SHALL be answered "not found".
- Each of these SHALL be rejected with an error:
  - an `op` sweep;
  - an empty `points` list, or more than 200 points;
  - a point number the sweep does not have;
  - a window whose start is not less than its end;
  - window fields of the other analysis type (`f0`, `f1` or `scale` for `tran`; `t0` or `t1` for `ac`).

#### Scenario: Curves of a tran sweep
- **WHEN** a client asks for `/out` at points 0, 1 and 2 of a finished `tran` sweep, with `width` 400
- **THEN** the response has one `x` array of at most 802 entries and three curves, each with `values` as long as `x`

#### Scenario: Peak survives
- **WHEN** a point's `/out` has a one-sample spike to 5 V among 100 000 samples, and its curve is requested over the whole run with `width` 200
- **THEN** that curve's values include 5 V

#### Scenario: Zoomed in
- **WHEN** a curve is requested over a window holding 10 of its samples, with `width` 400
- **THEN** the curve has a value in every column, interpolated between those samples, and is `null` only outside its own run

#### Scenario: Failed and pending points
- **WHEN** a request names point 1, which failed, and point 5, which has not finished
- **THEN** point 1's entry has `status` `error` with its message, point 5's has `status` `pending`, and neither has values

#### Scenario: Too many points
- **WHEN** a request names 201 points
- **THEN** the server rejects it with an error and returns no curves

#### Scenario: AC curves on a log scale
- **WHEN** a client asks for `/out` at two points of an `ac` sweep with `scale` `log`
- **THEN** each curve has `magnitude` and `phase` as long as `x`, with columns equal in log10(f)

### Requirement: Sweep family CSV resource
The server SHALL provide `GET /api/sweeps/<sweep_id>/curves/csv` with query parameters:
- `probe` and `kind`;
- `point`, repeated once per point, at least once and at most 200 times;
- `column`, repeated: the target columns that name each curve;
- `f0` and `f1`, each defaulting to the first or last frequency.

**Response.** For an `ac` sweep whose requested points all finished `ok` with the same frequencies, it SHALL return the raw complex response of each point as `text/csv`, marked as a download.
- **Header row:** `frequency`, then for each point, in request order, `<probe> <names>_re` and `<probe> <names>_im`. `<probe>` is named as in "Waveform export", and `<names>` is `<column>=<value>` for each requested column, joined with a space, e.g. `/out R1=2k_re`.
- **Rows:** one per frequency with `f0 <= frequency <= f1`, at full precision.
- **File name:** `<kebab-name>_ac_<sanitized-probe>_by_<sanitized-column>.csv`. It uses the first requested column and the study's name as it was when the sweep ran.

**Errors.** Each of these SHALL be rejected with an error saying the family should be taken from the sweep's Parquet file:
- a `tran` sweep;
- requested points whose frequencies differ.

Each of these SHALL be rejected with an error:
- a requested point that failed or has not finished;
- a `column` the sweep does not have;
- no `point`, or more than 200 points.

An unknown sweep or probe SHALL be answered "not found". Exporting SHALL write no file on the server or under the root.

#### Scenario: AC family as a table
- **WHEN** a client requests `/out` at points 0 and 1 of an `ac` sweep of `R1` over `1k` and `2k`, with `column=R1`
- **THEN** the response has the header `frequency,/out R1=1k_re,/out R1=1k_im,/out R1=2k_re,/out R1=2k_im` and one row per frequency

#### Scenario: tran family refused
- **WHEN** a client requests the family CSV of a `tran` sweep
- **THEN** the server rejects it with an error pointing to the Parquet file

### Requirement: Sweep role bar
A waveform tile of a `tran` or `ac` study whose latest result is a sweep with at least one finished point SHALL show a role bar above its plot.

**Axes.** The bar SHALL offer the sweep's enabled axes as it ran.
- Each axis SHALL be named by its target's column name. A zipped axis is one axis, named by its columns joined with `, `.
- An axis's values SHALL be those that appear in the sweep's finished points, in point order.
- A zipped axis's values are tuples, shown joined with `, `. Values SHALL be shown as in the points table.

**Short values.** In the role bar, the head label, the legend and the readout, a value that is a plain decimal number with more than 3 decimal places SHALL be shown rounded to 3 decimal places, or to 3 significant digits when its magnitude is below 0.1 (`0.56234132519` as `0.562`, `0.000123456` as `0.000123`). Other values, such as `10`, `2k` or `1e-9`, SHALL be shown as they are. The full value SHALL be in the element's tooltip. Exports (CSV headers, the PNG, file names) SHALL use full values.

**Menus.** The bar's menus (probe, family, subset and slice axis) SHALL be drop-down lists styled like the UI's other drop-down lists.

**Probe.** While the family is an axis, the bar SHALL begin with the probe the family plots: the tile's selected trace, named and coloured as its chip. When the tile has more than one trace, it SHALL be a menu of the tile's traces, and choosing one SHALL make it the selected trace. In an AC tile it SHALL be followed by the trace's magnitude and phase toggles (see "AC waveform tiles").

**Roles.** Every axis SHALL have one role:
- **Family:** at most one axis. The bar's `family` menu SHALL offer `none` and each axis.
- **Slice:** every axis that is not the family. Each slice SHALL be shown, in sweep order, as a menu naming its axis followed by a stepper: a previous button, its current value, and a next button.
  - The steppers SHALL NOT wrap: the previous button is disabled at the first value, and the next button at the last.
  - Their accessible names SHALL be "Previous <axis> value" and "Next <axis> value".
  - The current value SHALL be shown in a field of fixed width, so the stepper does not move as the value changes.

**Changing roles.** Choosing an axis that already has another role SHALL swap the two roles.
- An axis that leaves the family becomes a slice at the selected curve's value (see "Family highlight and readout").
- An axis that leaves a slice for the family makes its slice value the selected curve.
- Choosing `none` turns the family axis into a slice in the same way.

**Defaults.** Until the user changes them, a tile's family SHALL be the sweep's first enabled axis, and each slice SHALL be at its first value. These defaults also apply when the tile's saved roles name an axis the sweep does not have, or a slice value it does not have.

**Family `none`.** When the family is `none`, the tile SHALL plot the single point at its slice values as a single run of the study, including its traces, readout and exports.
- Its head label SHALL name the point, e.g. `point 4: R1=2k, C1=10n`.
- When that point failed, the tile SHALL show the point's error. When it has not finished, the tile SHALL say so.

**Head label.** With a family axis, the tile's head label SHALL name the slice values, e.g. `C1=10n`.

**x-groups.** Changing a slice value SHALL set the same value on every other tile in the tile's x-group that has the same axis as a slice. A tile that joins an x-group SHALL take that group's slice values for the axes they share. Family and subset SHALL NOT be shared.

**Other behaviour.**
- Changing roles or slice values SHALL keep the tile's x range, cursors and selected trace.
- A tile of a study whose latest result is not a sweep SHALL show no role bar.

#### Scenario: Default roles
- **WHEN** a `tran` sweep of `R1` over `1k`, `2k`, `3k` and `C1` over `1n`, `10n` has finished, and the study's tile has no saved roles
- **THEN** the tile's bar shows `family: R1` and `slice: C1` at `1n`, and the tile plots three curves, one per `R1` value, at `C1` = `1n`

#### Scenario: Step a slice
- **WHEN** the user activates "Next C1 value" on that tile
- **THEN** the slice shows `10n`, the curves are those of the points with `C1` = `10n`, and the next button is disabled

#### Scenario: Swap family and slice
- **WHEN** the selected curve is `R1` = `2k` and the user chooses `C1` in the family menu
- **THEN** the family is `C1`, `R1` becomes a slice at `2k`, and the tile plots two curves, one per `C1` value, at `R1` = `2k`

#### Scenario: Family none plots one point
- **WHEN** the user chooses `none` in the family menu while the selected curve is `R1` = `3k` and `C1` is at `10n`
- **THEN** the tile plots the single point with `R1` = `3k` and `C1` = `10n`, with its traces, and its head label names that point

#### Scenario: Slices shared by the x-group
- **WHEN** two tiles of the study, for `/in` and `/out`, are in one x-group with `C1` as a slice, and the user steps `C1` to `10n` on `/in`
- **THEN** the `/out` tile's `C1` slice also shows `10n`

#### Scenario: Zipped axis
- **WHEN** a sweep zips `R1` and `C1` over `(1k, 1n)` and `(2k, 2n)` and also sweeps `V1`, and the tile's family is `V1`
- **THEN** the bar has one slice named `R1, C1` whose stepper walks `1k, 1n` then `2k, 2n`

### Requirement: Family view
While a tile's family is an axis, the tile SHALL plot one curve for each family value in its subset, at its slice values. Each curve SHALL be the tile's selected trace's probe and kind at the point whose values match. The data SHALL come from the sweep curves resource, for the tile's x range and plot width.

**Traces.** The tile's other traces SHALL be kept but not drawn. Its trace chips SHALL be replaced by the family legend (see "Family colours and legend"), and Add trace SHALL be disabled. Choosing family `none` SHALL show the tile's traces again.

**AC.** In an AC tile, each curve SHALL show magnitude and phase in the tile's units. The selected trace's magnitude and phase toggles SHALL apply to every curve.

**Missing points.**
- A family value whose point failed SHALL draw no line, and its legend entry SHALL be marked as failed, with the error in its tooltip.
- A family value whose point has not finished SHALL draw no line until it finishes. Its legend entry SHALL be marked as pending.
- While the sweep runs, the tile SHALL add curves as their points finish.
- When no point at the slice values has finished `ok`, the plot SHALL say so.

**Subset.** The bar SHALL offer a subset menu after the family menu, with these choices:
- **All:** every family value.
- **Every nth:** every nth value, for a whole number n of at least 2, always including the first and last values.
- **Range:** the values from a chosen first value to a chosen last value.
- **Pick:** a chosen list of values.

**Thinning.**
- When All would show more than 20 curves, the tile SHALL show every nth value instead, with the smallest n that gives at most 20 curves.
- When any other subset would show more than 200 curves, it SHALL be thinned the same way to at most 200.
- When thinned, the bar SHALL show "showing <n> of <N>".

**Fitting.** Fitting the tile SHALL show the full x span of its drawn curves.

#### Scenario: Family plotted
- **WHEN** a finished `tran` sweep of `R1` over `1k`, `2k`, `3k` has a tile for `/out` with family `R1`
- **THEN** the tile draws three `/out` curves, and its legend names `1k`, `2k` and `3k`

#### Scenario: Add trace off
- **WHEN** a tile with traces `/in` and `/out`, `/out` selected, shows a family
- **THEN** only `/out` curves are drawn, and Add trace is disabled

#### Scenario: Failed point leaves a gap
- **WHEN** the point with `R1` = `2k` failed
- **THEN** the tile draws the `1k` and `3k` curves, and the `2k` legend entry is marked as failed

#### Scenario: Curves appear while running
- **WHEN** a sweep is running and the point for `R1` = `3k` finishes
- **THEN** the tile adds the `3k` curve without the user doing anything

#### Scenario: Large family thinned
- **WHEN** the family axis has 101 values and the subset is All
- **THEN** the tile draws every 6th value plus the last, 18 curves including the first and last values, and the bar shows "showing 18 of 101"

#### Scenario: Every nth keeps the ends
- **WHEN** the family axis has 10 values and the subset is every 4th
- **THEN** the tile draws the 1st, 5th, 9th and 10th values

### Requirement: Family colours and legend
Each curve of a family SHALL be drawn in a colour chosen by its rank among the tile's shown family values. The colour scheme is one of two:

- **Gradient:** colour i of n SHALL be taken at i/(n−1) along the viridis colour map, clipped for each theme so that both ends contrast with the plot's background. A single curve takes the middle of the clipped range.
- **Categorical:** colour i SHALL be the trace palette's colour i mod 8. The line SHALL be solid for i < 8, dashed for 8 ≤ i < 16, and dotted for 16 ≤ i < 24, repeating after that.

**Default scheme.** It SHALL be gradient for a single-target axis whose values all read as SPICE numbers, and categorical otherwise. The tile's settings SHALL let the user choose either scheme for that tile.

**Legend.** It SHALL take the place of the trace chips, over the top-right corner of the plot.
- **Chips:** for categorical colours, and for gradient colours with at most 8 curves, the legend SHALL show a chip per shown family value, in family order. Each chip holds a line in the curve's colour and dash, and the value.
- **Colour bar:** for gradient colours with more than 8 curves, the legend SHALL show a colour bar. It is labelled with the family axis's name and its first and last shown values, with a mark for each shown curve.

#### Scenario: Gradient by rank
- **WHEN** a family of `R1` over `1k`, `2k`, `5k`, `100k` uses gradient colours
- **THEN** the curves take colours at 0, 1/3, 2/3 and 1 of the clipped map, in that order, whatever the gaps between the values

#### Scenario: Text axis uses categorical colours
- **WHEN** the family axis's values are `{2*R}` and `{3*R}`
- **THEN** the curves use categorical colours by default

#### Scenario: Dashes past eight
- **WHEN** a categorical family shows 10 curves
- **THEN** curves 9 and 10 repeat the first two colours, drawn dashed

#### Scenario: Colour bar for many curves
- **WHEN** a gradient family shows 12 curves
- **THEN** the legend is a colour bar labelled with the axis name and the first and last values, not 12 chips

### Requirement: Family highlight and readout
A family tile SHALL have exactly one **selected curve**: the first shown curve whose point finished `ok`, until the user selects another.
- **Selecting:** clicking a legend chip, or clicking a curve on the plot without dragging, SHALL select it. While the legend is a colour bar, clicking a mark selects its curve.
- **Highlight:** the selected curve, and only it, SHALL be highlighted: drawn thicker, with the other curves slightly dimmed. Moving the pointer over a curve, a chip or a mark SHALL NOT highlight it, nor SHALL dragging a cursor.

**Readout.** It SHALL show the selected curve only, named by its family value:
- the hover crosshair's value;
- the values at X1 and X2;
- for a `tran` tile, the gate statistics.

The X1/X2 values and gate statistics SHALL be measured exactly on the selected curve's point, as for a single run (see "X cursors").

**Selected trace.** The selected curve SHALL set the value axis that Y cursors, Shift+wheel zoom and the crosshair's horizontal line use, as the selected trace does.

**When the selection changes.** When the selected curve stops being shown (the subset or slices change), the first shown `ok` curve SHALL be selected.

#### Scenario: Readout follows the selected curve
- **WHEN** a family of `R1` over `1k`, `2k`, `3k` shows X1 and X2 and the user clicks the `2k` chip
- **THEN** the readout names `R1=2k` and shows that point's exact values at X1 and X2 and its gate statistics

#### Scenario: Hover does not highlight
- **WHEN** `2k` is selected and the pointer moves over the plot next to the `3k` curve, or drags an X cursor across it
- **THEN** the `2k` curve stays the one drawn thicker, and the `3k` curve is drawn like the other unselected curves

#### Scenario: Probe menu
- **WHEN** a family tile has traces `/in` and `/out`, with `/out` selected, and the user chooses `/in` in the bar's probe menu
- **THEN** the tile plots the family of `/in` curves, and `/in` is the tile's selected trace

#### Scenario: Magnitude only
- **WHEN** the user turns off the phase toggle next to the probe in an AC family tile's bar
- **THEN** every curve's phase line is hidden and every magnitude line is still drawn

#### Scenario: Long slice value
- **WHEN** a slice is at `0.56234132519`
- **THEN** its stepper shows `0.562`, its tooltip shows `0.56234132519`, and the head label names `n=0.562`

### Requirement: Family export
A tile showing a family SHALL offer the export menu of "Waveform export".
- **File names:** `<kebab-name>_<type>_<sanitized-probe>_by_<sanitized-column>.<ext>`, using the family axis's first column.
- **PNG:** SHALL save the tile as shown, as in "Waveform export". Its title SHALL name the study, its type, the probe, the family axis and the slice values. It SHALL include the legend as shown (chips or colour bar) and the readout as shown, in light theme colours.
- **CSV, `ac` sweep:** when every shown curve finished `ok` on the same frequencies, the menu SHALL offer **CSV (visible range)**, **CSV (whole sweep)** and, while X1 and X2 are shown, **CSV (X1–X2)**. Each saves the shown curves through the sweep family CSV resource, named by the family axis's columns.
- **Parquet instead of CSV:** for a `tran` sweep, or an `ac` family whose curves differ in frequency, the menu SHALL offer **Parquet (whole sweep)** in place of the CSV choices. It downloads the sweep's Parquet file (see "Sweep data downloads") and is disabled while the sweep runs.
- **Family `none`:** a tile with family `none` SHALL export as for a single run.

#### Scenario: PNG with legend
- **WHEN** the user exports a PNG of a 3-curve `tran` family of `R1` for `/out` of the study `Step` at `C1` = `10n`
- **THEN** the browser saves `step_tran__out_by_R1.png` showing the three curves, a chip per `R1` value, and a title naming `/out`, `R1` and `C1=10n`

#### Scenario: AC family CSV
- **WHEN** the user chooses CSV (whole sweep) on an `ac` family of `R1` for `/out`
- **THEN** the browser saves a CSV with `frequency` and a real and an imaginary column per shown `R1` value

#### Scenario: tran family offers Parquet
- **WHEN** the user opens the export menu of a finished `tran` family
- **THEN** it offers PNG and Parquet (whole sweep) and no CSV choice

## MODIFIED Requirements

### Requirement: AC waveform tiles
An AC tile (a waveform tile of an `ac` study) SHALL behave as described in "Waveform tile", "Chart traces", "Dragging a trace", "X-groups", "Plot navigation", "Hover crosshair", "X cursors", "Y cursors", "Cursor lines", "Tile side bar and layout" and "Waveform export", with frequency in hertz in place of time, except as stated here. Where this requirement and one of those differ, this requirement governs AC tiles.

**Axes.** The tile SHALL plot each visible trace's magnitude against a value axis on the left and its phase against a value axis on the right, in the units chosen in "AC tile settings", over a frequency axis that is logarithmic or linear. A logarithmic frequency axis SHALL place its ticks and grid lines at round values, whatever range it shows: at each decade and at 2 to 9 times it, or, when that gives fewer than 4 within the range, at a finer step of the same kind (for example every 0.5, 0.2 or 0.1 times the decade). Tick labels SHALL be at decades (for example `10Hz`, `100Hz`, `1kHz`) while the range spans more than about a decade, at 1, 2 and 5 times the decade while it spans less, and at every tick (every other one past 6) at a finer step, so that a zoomed axis always shows labels. A magnitude of zero SHALL draw a gap in dB and dBm.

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

#### Scenario: Zoomed frequency axis keeps its labels
- **WHEN** the user zooms a logarithmic frequency axis to show 37.2 Hz to 4.1 kHz, and then 120 Hz to 140 Hz
- **THEN** the first shows grid lines at 40 Hz, 50 Hz, ... 4 kHz with labels `100Hz` and `1kHz`, and the second shows labelled ticks at `120Hz`, `125Hz`, `130Hz`, `135Hz` and `140Hz`


### Requirement: Sweep points table
A swept study's values tile SHALL show a points table with one row per finished point, in point order:
- **Columns:** `point`, one column per swept target headed by its column name, and a status column showing `ok` or the point's error.
- **`op` study:** the table SHALL also have one column per probe, labelled as in "Results display" (`<net>` in volts, `I(<entry>)` in amperes), filled for each `ok` point.
- **`tran` or `ac` study:** the table SHALL have no probe columns. Its rows SHALL NOT be selectable: clicking a row or pressing a key on it SHALL NOT change what any waveform tile plots (see "Sweep role bar").

A failed point's row SHALL be highlighted as an error, with the error message in its status cell. A run that ended in `error` before any point ran SHALL show its error in place of the table. When an `op`, `tran` or `ac` sweep study runs and its tab has no values tile, the UI SHALL add one, as it does for an `op` study (see "Values tile").

#### Scenario: op sweep table
- **WHEN** an `op` study probing `/out` sweeps `vin` over `1`, `2` and `3` and every point succeeds
- **THEN** its values tile shows rows for points 0, 1 and 2 with `vin` `1`, `2`, `3` and each point's `/out` voltage

#### Scenario: Failed point shown
- **WHEN** point 1 of that sweep fails with "ngspice exited with status 1"
- **THEN** its row is highlighted as an error with that message, and points 0 and 2 show their values

#### Scenario: tran sweep gets a values tile
- **WHEN** a `tran` sweep study runs and its tab has only waveform tiles
- **THEN** a values tile with the points table is added to the tab

#### Scenario: Rows do not pick a point
- **WHEN** a `tran` sweep has finished and the user clicks the row of point 2
- **THEN** no waveform tile of the study changes what it plots, and no row is shown as selected

### Requirement: Workspace layout persistence
The UI SHALL save the workspace layout (how the workspace is split into panes and the sizes of those splits, which pane is active, each pane's tabs in their order and its active tab, and for each tab how it is split into areas and the sizes of those splits, which tiles each area holds, the traces of each waveform tile (each trace's probe, its kind (voltage or current) and whether it is hidden, and for an AC tile whether its magnitude and its phase are shown), its selected trace, its x-group, whether it shows its grid, for an AC tile its settings (see "AC tile settings"), and for a tile of a swept study its sweep view (its family axis, its slice values, its subset and its curve colour scheme; see "Sweep role bar", "Family view" and "Family colours and legend"), their order and heights) in browser storage, keyed by the project root and the project path, whenever it changes. Opening a project SHALL restore that project's saved layout; opening another project SHALL show that project's own layout. Result values and waveform data SHALL NOT be saved, and neither SHALL time ranges, zoom, cursor positions or whether cursors are shown: a restored tile SHALL show that its study has not run yet, with its cursors off. A layout saved before waveform tiles existed SHALL still load, and so SHALL a layout saved before current probes existed. In such a layout, every waveform tile SHALL be a voltage tile. A layout saved before tiles had a grid setting or AC settings SHALL load with the grid shown and, for an AC tile, the default settings. A layout saved before tiles had a sweep view, or whose sweep view names axes the sweep does not have, SHALL load with the default roles (see "Sweep role bar"). A layout saved before waveform tiles held several traces SHALL load with each waveform tile's probe as its only trace, shown and selected. A layout saved before split areas existed SHALL load as a single area holding its tiles in their saved order and heights. A layout saved before study tabs existed SHALL load with one tab per study in the loaded config, in the config's order: each study's tab SHALL hold that study's tiles in the arrangement they had, with the other studies' tiles taken out and the areas left empty removed, and a study with no tiles SHALL get an empty tab. In such a layout, an x-group that held tiles of several studies SHALL become one group per study. A layout saved before panes existed SHALL load as a single pane holding its tabs in their saved order, with its active tab. A study that the saved layout does not mention SHALL get an empty tab at the end of the active pane's strip, and saved tabs of studies not in the loaded config SHALL be dropped, along with any pane left with no tabs. The layout SHALL NOT be written to the project config or to any file under the project root. When browser storage is unavailable or the saved layout cannot be read, the UI SHALL start with an empty tab for each study and SHALL still work.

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

#### Scenario: Sweep view restored
- **WHEN** a waveform tile of a `tran` sweep study over `R1` and `C1` has family `C1`, slice `R1` at `2k`, subset every 2nd and gradient colours, and the user reloads the page and reopens the project
- **THEN** once the study's results are restored, the tile shows family `C1`, slice `R1` at `2k`, the every-2nd subset and gradient colours

## REMOVED Requirements

### Requirement: Plotting a sweep point
**Reason**: Replaced by the role bar. A tile chooses what it plots from its own family and slice steppers, and the points table no longer selects a point.
**Migration**: To plot a single point, choose family `none` on the tile and step its slices to the point's values (see "Sweep role bar"). The head label still names the point.
