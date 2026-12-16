## ADDED Requirements

### Requirement: Op sweep plot tiles
A sweep plot tile SHALL plot probe values of an `op` study's latest sweep against one of its swept axes. It SHALL behave as a waveform tile, as described in "Waveform tile", "Chart traces", "Dragging a trace", "X-groups", "Plot navigation", "Hover crosshair", "X cursors", "Y cursors", "Cursor lines", "Plot grid", "Tile side bar and layout" and "Waveform export", with the x axis (see "Op sweep plot roles") in place of time, except as stated here and in "Op sweep plot roles", "Op sweep plot x scale", "Op sweep plot cursors and readout" and "Op sweep plot export". Where they differ, those requirements govern sweep plot tiles.

**Adding.** A sweep plot tile SHALL be added only from the tab's **+ Add tile…** (see "Workspace tiles"), starting with the chosen probe as its only trace, in a new x-group of its own, at the end of the tab's bottom-right area. Running an `op` study SHALL NOT add sweep plot tiles, and SHALL update the tab's sweep plot tiles in place.

**Traces.** A sweep plot tile's traces SHALL be probes of its study, voltages in volts and currents in amperes, on value axes as in "Waveform tile". Add trace SHALL offer the study's probes that the tile does not show.

**Data.** The tile SHALL take each curve's values from the probe values of the sweep's finished points, with no further request to the server. While the sweep runs, the tile SHALL add each point's value as the point finishes.

**Drawing.** Each curve SHALL be drawn as straight lines joining its points in x order, with a marker at each point that finished `ok`.
- A point that failed or has not finished SHALL have no marker, and the line SHALL break there: it SHALL NOT join the points on either side of it.
- On an ordinal x scale, x order is the axis's value order (see "Op sweep plot x scale").

**Status.** In place of the plot, the tile SHALL show:
- while the study has not run since the page loaded, that it has not run yet;
- while its latest run is a sweep with no finished point, the sweep's progress;
- when its latest run was a single `op` run, that sweep plots need a sweep run;
- when its latest run failed before any point ran, the error;
- when no point at the tile's slice values finished `ok`, that there is nothing to plot at those values.

**Fitting.** Fit SHALL show the axis's full x span (on an ordinal scale, every value) and the value range of the drawn curves.

#### Scenario: Add a sweep plot
- **WHEN** a finished `op` sweep of `R1` over `1k`, `2k`, `3k` probes `/out`, and the user chooses `/out` under **+ Add tile…**
- **THEN** a sweep plot tile for `/out` is added, plotting `/out` in volts against `R1`, with a marker at each of the three points joined by lines

#### Scenario: Run does not add sweep plots
- **WHEN** an `op` sweep study's tab has only its values tile and the user runs the study
- **THEN** the values tile shows the new points table and no sweep plot tile is added

#### Scenario: Failed point breaks the line
- **WHEN** the point with `R1` = `2k` failed
- **THEN** the tile draws markers at `1k` and `3k`, with no marker and no line between them

#### Scenario: Points appear while running
- **WHEN** a sweep plot tile is shown while its sweep runs and the point for `R1` = `3k` finishes
- **THEN** the tile adds the marker for `3k` and the line to it without the user doing anything

#### Scenario: Single run
- **WHEN** a sweep plot tile's study is run with its sweep disabled
- **THEN** the tile says that sweep plots need a sweep run, in place of the plot

### Requirement: Op sweep plot roles
A sweep plot tile whose study's latest result is a sweep with at least one finished point SHALL show a role bar above its plot. It SHALL behave as in "Sweep role bar", with these differences.

**x role.** The bar SHALL begin with an `x` menu offering every axis, followed by the x scale menu (see "Op sweep plot x scale"). Exactly one axis SHALL be x.
- The `family` menu SHALL offer `none` and every axis except x. Every axis that is neither x nor the family SHALL be a slice.
- A sweep with one enabled axis SHALL show only the `x` menu and the scale menu.

**Changing roles.** Choosing an axis that already has another role SHALL swap the two roles.
- An axis that leaves x for a slice becomes a slice at its first value.
- An axis that leaves x for the family takes the family's place, and the old family axis becomes x.
- An axis that leaves a slice or the family for x makes the old x axis take its role, at its first value when that role is a slice.

**Defaults.** Until the user changes them, x SHALL be the sweep's first enabled axis, the family its second enabled axis, or `none` when it has one, and each slice SHALL be at its first value. These defaults also apply when the tile's saved roles name an axis or a value the sweep does not have.

**Family `none`.** The tile SHALL draw each visible trace as one curve against x, at the slice values, with its trace chips. Its head label SHALL name the slice values, e.g. `C1=10n`, and nothing when there are no slices.

**Family axis.** The tile SHALL draw one curve for each family value in its subset, each the selected trace's probe and kind against x, at the slice values, as in "Family view" (subset, thinning, missing points and the probe menu), "Family colours and legend" and "Family highlight and readout". A family value with no `ok` point at the slice values SHALL draw no curve, and its legend entry SHALL be marked failed, or pending while its points have not finished.

**x-groups.** Tiles in one x-group SHALL share their slice values as in "Sweep role bar". They SHALL share the x range and the X cursors only with the tiles of the group that have the same x axis and x scale; a tile that changes its x axis or scale SHALL take the x range and X cursors of the group's tiles that have the new ones, or start fitted with its cursors off when there are none.

#### Scenario: Default roles
- **WHEN** a finished `op` sweep of `R1` over `1k`, `2k`, `3k`, `C1` over `1n`, `10n` and `V1` over `1`, `5` has a sweep plot tile with no saved roles
- **THEN** its bar shows `x: R1`, `family: C1` and `slice: V1` at `1`, and the tile draws two curves against `R1`, one per `C1` value, at `V1` = `1`

#### Scenario: One axis
- **WHEN** an `op` sweep has only the axis `R1`
- **THEN** the bar shows only `x: R1` and its scale menu, and the tile draws each trace as one curve against `R1`

#### Scenario: Swap x and family
- **WHEN** the user chooses `C1` in that tile's `x` menu
- **THEN** x is `C1`, the family is `R1`, and the tile draws three curves against `C1`

#### Scenario: Several traces with family none
- **WHEN** the tile has traces `/out` and `/in` and the user chooses family `none`
- **THEN** the tile draws a `/out` curve and an `/in` curve against x, with their chips, and the old family axis becomes a slice

#### Scenario: Group shares x range by axis
- **WHEN** two sweep plot tiles are in one x-group, one with x `R1` and one with x `C1`, and the user zooms the first
- **THEN** the second tile's x range is unchanged

### Requirement: Op sweep plot x scale
A sweep plot tile's x scale SHALL be linear, logarithmic or ordinal, chosen from the role bar's scale menu.
- **Linear:** each value is placed at its number, read as a SPICE number. Tick labels SHALL be SI-prefixed numbers without a unit (for example `500`, `1k`, `1.5k`).
- **Logarithmic:** offered only when every value of the x axis is a positive number. Ticks and labels SHALL follow the log frequency axis rules of "AC waveform tiles", without a unit.
- **Ordinal:** the axis's values SHALL be placed evenly, one step apart, in axis order (the order of the axis's values as in "Sweep role bar"). Each value SHALL have a tick and, while the labels fit, a tick label showing the value (shortened as in "Sweep role bar"); when they do not fit, labels SHALL be shown at every nth tick, with the smallest n that fits.

**Availability.** Linear and logarithmic SHALL be offered only for an axis with one target whose values all read as SPICE numbers. A zipped or text axis SHALL offer ordinal only.

**Default.** The scale SHALL be linear for an axis that offers it and ordinal otherwise. When the x axis changes, the scale SHALL become the new axis's default. A saved scale that the x axis does not offer SHALL fall back to the default.

**Navigation.** Zooming, panning and fitting SHALL work on every scale as in "Plot navigation". On a logarithmic scale they SHALL work as on an AC tile's logarithmic axis. On an ordinal scale the axis is continuous between values, so the user can zoom between them.

#### Scenario: Log scale offered
- **WHEN** the x axis `R1` has values `100`, `1k`, `10k`
- **THEN** the scale menu offers linear, logarithmic and ordinal, and choosing logarithmic places the three points one decade apart

#### Scenario: Zipped axis is ordinal
- **WHEN** the x axis zips `R1` and `C1` over `(1k, 1n)`, `(2k, 2n)` and `(4k, 4n)`
- **THEN** the scale menu offers only ordinal, and the three points are evenly spaced with tick labels `1k, 1n`, `2k, 2n` and `4k, 4n`

#### Scenario: Log not offered
- **WHEN** the x axis `vin` has values `-1`, `0`, `1`
- **THEN** the scale menu offers linear and ordinal only

### Requirement: Op sweep plot cursors and readout
A sweep plot tile SHALL have the hover crosshair, X cursors and Y cursors of a waveform tile, measured in the browser from the curves' point values, with these differences.

**Values between points.** A curve's value at an x SHALL be its value at the point there, when one finished `ok` at that x. Otherwise it SHALL be interpolated linearly between the nearest `ok` points on either side, in the plotted x (on a logarithmic scale, in log x), when they are joined by a line (see "Op sweep plot tiles"). Outside the curve's span, or across a break in its line, the value SHALL be unavailable and shown as `—`.

**Readout.**
- Its first line SHALL show X1, X2, ΔX and the Y cursors, with no 1/ΔX. On an ordinal scale it SHALL show X1 and X2 as axis values and SHALL NOT show ΔX.
- Its second line SHALL show the selected curve (with a family axis) or the selected trace (with family `none`), with its values at X1 and X2, and no gate statistics.
- A value interpolated between points SHALL be prefixed with `≈`; a value at a point SHALL NOT.

**Ordinal snapping.** On an ordinal scale, the X cursors SHALL snap to the nearest value while they are dragged and when they are placed, so their values are always points.

**Crosshair.** The position field SHALL show the x under the pointer (on an ordinal scale, the nearest value) and the selected curve's or trace's value there, without the `≈` mark.

#### Scenario: Value at a point
- **WHEN** X1 is at `R1` = `2k` and the selected curve's point at `2k` gives `1.25V`
- **THEN** the readout shows `1.25V` at X1, without `≈`

#### Scenario: Interpolated value
- **WHEN** X1 is at `R1` = `1.5k`, halfway between points giving `1V` at `1k` and `2V` at `2k` on a linear scale
- **THEN** the readout shows `≈1.5V` at X1

#### Scenario: Across a failed point
- **WHEN** the point at `2k` failed and X1 is at `1.5k`
- **THEN** the readout shows `—` at X1

#### Scenario: Ordinal cursors snap
- **WHEN** the x axis is ordinal and the user drags X1 to between its 2nd and 3rd values
- **THEN** X1 sits on the nearer value, and the readout shows X1 as that value and no ΔX

### Requirement: Op sweep plot export
A sweep plot tile that is plotting a sweep SHALL offer an export menu, as in "Waveform export".
- **File names:** `<kebab-name>_op_<sanitized-probe>_vs_<sanitized-column>.<ext>`, using the x axis's first column, followed by `_by_<sanitized-column>` for the family axis's first column while the family is an axis. With family `none` and several visible traces, their sanitized probes SHALL be joined with `_`.
- **PNG:** SHALL save the tile as shown, as in "Waveform export", with the markers. Its title SHALL name the study, its type, the probes or probe, the x axis, the family axis when there is one, and the slice values. It SHALL include the legend as shown (trace chips, family chips or colour bar) and the readout as shown, in light theme colours.
- **CSV:** the menu SHALL offer **CSV (visible range)**, **CSV (whole sweep)** and, while X1 and X2 are shown, **CSV (X1–X2)**.

**CSV content.** The file SHALL be built in the browser, writing nothing on the server or under the root.
- Its header SHALL hold one column per target of the x axis, named by its column name, then one column per drawn curve: with family `none`, each visible trace in trace order, named by its probe (`<net>` or `I(<entry>)`); with a family axis, each shown family value in family order, named `<probe> <family>=<value>`, with the family axis's name and the full value.
- It SHALL have one row per x value in the chosen range that has at least one point at the slice values, in x order (axis order on an ordinal scale). Each x column SHALL hold the point's value text for its target, as in the points table.
- Each curve's cell SHALL hold its value at that point, at full precision in volts or amperes without a unit, or be empty when that point failed or has not finished.
- Values SHALL NOT be interpolated.

#### Scenario: CSV with a family
- **WHEN** a sweep plot tile of study `Bias` for `/out` has x `R1` over `1k`, `2k` and family `C1` over `1n`, `10n`, and the user chooses **CSV (whole sweep)**
- **THEN** the browser saves `bias_op__out_vs_R1_by_C1.csv` with header `R1,/out C1=1n,/out C1=10n` and two rows, for `1k` and `2k`

#### Scenario: CSV with several traces
- **WHEN** the tile has family `none` and visible traces `/out` and `I(R1)`
- **THEN** the CSV's header is `R1,/out,I(R1)` and the file is named `bias_op__out_I_R1__vs_R1.csv`

#### Scenario: Failed point left empty
- **WHEN** the point with `R1` = `2k` and `C1` = `10n` failed
- **THEN** the `2k` row's `/out C1=10n` cell is empty

## MODIFIED Requirements

### Requirement: Workspace tiles
Each study tab (see "Study tabs") SHALL hold zero or more tiles of its study, arranged in areas (see "Split areas"). Within an area, tiles SHALL be stacked vertically, each spanning the area's width, with a divider between neighbouring tiles that the user can drag to change their heights. The user SHALL be able to move a tile up or down within its area, to move it elsewhere by dragging (see "Dragging a tile"), and to close it. Each tile SHALL refer to a study by its id and SHALL show that study's name and type, and not its id: a values tile in a title above its table, a waveform tile in its plot label (see "Tile side bar and layout"). Selecting a study in the list SHALL activate its tab, in whichever pane holds it, and SHALL NOT add, remove, reorder or change any tile. Each pane's strip SHALL offer **+ Add tile…** for that pane's active tab, listing only tiles of that tab's study that it does not show: for an `op` study its values tile and, while the study has an enabled sweep axis or its latest result is a sweep, each probe that no sweep plot tile in the tab shows as a trace, named by the probe (see "Op sweep plot tiles"); for a `tran` or `ac` study each probe that no waveform tile shows as a trace (see "Waveform tile"), named by the probe. While nothing is left to add, the action SHALL be disabled. A tile added this way SHALL be placed at the end of the tab's bottom-right area. A tab with no tiles SHALL say that running the study adds its results here, and, for a study the UI can run, SHALL offer a button that runs it.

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

#### Scenario: Add tile offers op sweep plots
- **WHEN** `op` study `a` probing `/out` and `I(R1)` has an enabled sweep axis, its tab is active and no sweep plot tile shows either probe
- **THEN** **+ Add tile…** offers `/out` and `I(R1)` as sweep plots, besides the values tile if the tab has none

#### Scenario: No sweep plots for an unswept op study
- **WHEN** `op` study `a` has no enabled sweep axis and its latest result is a single run
- **THEN** **+ Add tile…** offers only its values tile, when the tab has none

### Requirement: Workspace layout persistence
The UI SHALL save the workspace layout (how the workspace is split into panes and the sizes of those splits, which pane is active, each pane's tabs in their order and its active tab, and for each tab how it is split into areas and the sizes of those splits, which tiles each area holds, the traces of each waveform tile and sweep plot tile (each trace's probe, its kind (voltage or current) and whether it is hidden, and for an AC tile whether its magnitude and its phase are shown), its selected trace, its x-group, whether it shows its grid, for an AC tile its settings (see "AC tile settings"), and for a tile of a swept study its sweep view (its family axis, its slice values, its subset and its curve colour scheme, and for a sweep plot tile its x axis and x scale; see "Sweep role bar", "Family view", "Family colours and legend", "Op sweep plot roles" and "Op sweep plot x scale"), their order and heights) in browser storage, keyed by the project root and the project path, whenever it changes. Opening a project SHALL restore that project's saved layout; opening another project SHALL show that project's own layout. Result values and waveform data SHALL NOT be saved, and neither SHALL time ranges, zoom, cursor positions or whether cursors are shown: a restored tile SHALL show that its study has not run yet, with its cursors off. A layout saved before waveform tiles existed SHALL still load, and so SHALL a layout saved before current probes existed. In such a layout, every waveform tile SHALL be a voltage tile. A layout saved before tiles had a grid setting or AC settings SHALL load with the grid shown and, for an AC tile, the default settings. A layout saved before tiles had a sweep view, or whose sweep view names axes the sweep does not have, SHALL load with the default roles (see "Sweep role bar"), and a sweep plot tile whose saved x axis or x scale the sweep does not have SHALL load with the default x axis or x scale (see "Op sweep plot roles" and "Op sweep plot x scale"). A layout saved before waveform tiles held several traces SHALL load with each waveform tile's probe as its only trace, shown and selected. A layout saved before split areas existed SHALL load as a single area holding its tiles in their saved order and heights. A layout saved before study tabs existed SHALL load with one tab per study in the loaded config, in the config's order: each study's tab SHALL hold that study's tiles in the arrangement they had, with the other studies' tiles taken out and the areas left empty removed, and a study with no tiles SHALL get an empty tab. In such a layout, an x-group that held tiles of several studies SHALL become one group per study. A layout saved before panes existed SHALL load as a single pane holding its tabs in their saved order, with its active tab. A study that the saved layout does not mention SHALL get an empty tab at the end of the active pane's strip, and saved tabs of studies not in the loaded config SHALL be dropped, along with any pane left with no tabs. The layout SHALL NOT be written to the project config or to any file under the project root. When browser storage is unavailable or the saved layout cannot be read, the UI SHALL start with an empty tab for each study and SHALL still work.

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

#### Scenario: Sweep plot tile restored
- **WHEN** a sweep plot tile of an `op` sweep over `R1` and `C1` has x `C1` on a log scale and family `R1`, and the user reloads the page and reopens the project
- **THEN** the tile is restored with its traces, and once the study's results are restored it shows x `C1` on a log scale and family `R1`
