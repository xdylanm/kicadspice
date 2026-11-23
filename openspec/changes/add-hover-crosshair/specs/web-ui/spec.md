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
