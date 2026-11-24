## ADDED Requirements

### Requirement: Unit display
Every value the web UI shows with a unit SHALL be written as the number followed directly by its SI prefix and unit, with no space between them (for example `1.5ms`, `250µA`, `2.5V`, `100Hz`, `0V`). This SHALL apply to the plot tick labels, the hover label, the X- and Y-cursor readouts, the gate measurements, the values tile and the stimulus preview.

#### Scenario: Values tile
- **WHEN** study `op` probes voltage `/Vout` and current `R1` and succeeds with 2.5 V and 250 µA
- **THEN** its values tile shows `2.5V` for `/Vout` and `250µA` for `I(R1)`

#### Scenario: Cursor deltas
- **WHEN** X1 is at 10 ms and X2 at 20 ms
- **THEN** the readout shows ΔX as `10ms` and 1/ΔX as `100Hz`

#### Scenario: Stimulus preview span
- **WHEN** the stimulus preview covers 0 to 1 ms
- **THEN** its time span reads `0s – 1ms`

## MODIFIED Requirements

### Requirement: Hover crosshair
While the pointer is over the plot of a waveform tile that is plotting a run, every tile in that tile's x-group SHALL show a crosshair: a vertical dashed line at the time under the pointer and a horizontal dashed line, in the same style, at its own probe's value at that time, interpolated from the data it is plotting, so that the two lines cross on its waveform. Each of those tiles SHALL also show a label with that time and value formatted as `<time>, <value>` with their units (for example `400µs, 1.25V`); the value SHALL NOT carry an approximation mark (such as `≈`), even where the plotted data is decimated, and SHALL be shown as `—` when unavailable. A tile SHALL NOT draw the horizontal line when its value at that time is unavailable or lies outside its visible value range; the vertical line is drawn regardless. The lines and label SHALL disappear when the pointer leaves the plot. A tile with no run to plot SHALL show none of them.

#### Scenario: Crosshair synced across the group
- **WHEN** tiles for `/in` and `/out` are in one x-group, a tile for `/clk` is in another, and the pointer rests over `/in` at 0.4 ms
- **THEN** `/in` and `/out` each show a vertical line at 0.4 ms and a horizontal line at their own value at 0.4 ms, and `/clk` shows neither line

#### Scenario: Label shows time and value
- **WHEN** the pointer rests over a tile at 400 µs whose probe's plotted value there is 1.25 V, whether or not the plotted data is decimated
- **THEN** the tile's hover label reads `400µs, 1.25V`

#### Scenario: Value unavailable
- **WHEN** the hovered time is outside the time range of a tile's run
- **THEN** that tile shows the vertical line, no horizontal line, and a label whose value is `—`

#### Scenario: Value outside the visible range
- **WHEN** a tile's value at the hovered time lies above or below its visible value range
- **THEN** that tile shows the vertical line and the label with the value, but no horizontal line

#### Scenario: Crosshair leaves with the pointer
- **WHEN** the pointer leaves the plot
- **THEN** no tile in the group shows the crosshair lines or the label

### Requirement: X cursors
Each x-group SHALL have two time cursors, X1 and X2, which the user SHALL be able to show and hide from the header of any waveform tile in the group. Showing them SHALL show them in every tile of the group. When shown for the first time in a group, X1 and X2 SHALL be placed at one third and two thirds of the group's visible time range. Hiding and showing them again SHALL keep their previous times. Each X cursor SHALL be drawn as a vertical line with a handle, labelled with its name, in every tile of the group, and dragging its handle in any tile SHALL move it in all of them. A cursor SHALL keep its time when the group is zoomed or panned, and is not drawn while its time is outside the visible range. While X1 and X2 are shown, each tile in the group SHALL show a readout with the times of X1 and X2, ΔX (X2 − X1), 1/ΔX in hertz (shown as unavailable when ΔX is zero), and its probe's value at X1 and at X2. X1 and X2 SHALL each be shown as `<time>, <value>` (for example `X1 12.5ms, 1.2V`), the value prefixed with `≈` while it is interpolated from the plotted data and shown as `—` when unavailable. While a cursor is being dragged, those values SHALL be interpolated from the data the tile is plotting. Once the cursor is released, they SHALL be replaced with the values from the server's full-resolution data (see "Gate measurements"). A cursor time outside the run's time range SHALL show its value as unavailable. A tile that moves into another x-group SHALL show that group's X cursors, if they are shown, and no longer those of its old group. Running a study SHALL NOT move its group's X cursors.

#### Scenario: Show X cursors for a group
- **WHEN** tiles for `/in` and `/out` share an x-group showing 0–1 ms and the user shows X cursors from the `/in` tile
- **THEN** both tiles show X1 at about 0.333 ms and X2 at about 0.667 ms, and each shows its readout

#### Scenario: Drag X1 in one tile
- **WHEN** the user drags X1's handle in the `/out` tile from 0.333 ms to 0.2 ms
- **THEN** X1 is at 0.2 ms in both `/in` and `/out`, and both readouts show the new X1 time, ΔX and 1/ΔX

#### Scenario: Values refined on release
- **WHEN** the user releases X2 at a time where the plotted data is decimated
- **THEN** the readout's value at X2 is replaced with the value linearly interpolated between the run's two full-resolution samples around that time

#### Scenario: Cursor kept through zoom and re-run
- **WHEN** X1 is at 0.2 ms, the user zooms the group to 0.5–0.6 ms, and then runs the study again
- **THEN** X1 is not drawn but stays at 0.2 ms, and it is drawn again at 0.2 ms once the group shows that time

#### Scenario: Hide X cursors
- **WHEN** the user hides the X cursors from any tile in the group
- **THEN** no tile in the group shows X1, X2 or their readout

#### Scenario: X1 entry format
- **WHEN** X1 is released at 12.5 ms where the probe's full-resolution value is 1.2 V
- **THEN** the readout's X1 entry reads `12.5ms, 1.2V`
