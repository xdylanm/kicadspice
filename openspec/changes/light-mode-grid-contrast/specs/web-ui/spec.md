## MODIFIED Requirements

### Requirement: Plot grid
Every waveform tile, `tran` and AC alike, SHALL have a grid setting, shown by default, that the user can turn on or off in the tile's settings. With the grid off, the tile SHALL draw no grid lines and SHALL still draw its axes, ticks and tick labels. The setting SHALL be the tile's own, SHALL NOT affect PNG export differently from the screen (a PNG SHALL show the grid as the tile does), and SHALL be saved with the layout. For a `tran` tile, the settings SHALL hold only the grid. In the light theme, and in a PNG export (which is always drawn in the light theme's colours), grid lines SHALL be clearly visible against the plot background, with a contrast ratio of at least 1.4:1 against it, and SHALL remain lighter than the plot's axes and traces so that they stay visually subordinate to them.

#### Scenario: Turn the grid off
- **WHEN** the user turns the grid off on a `tran` tile
- **THEN** the tile draws no grid lines, keeps its tick labels, and other tiles keep their grids

#### Scenario: PNG follows the grid
- **WHEN** a tile with its grid off is exported as PNG
- **THEN** the image has no grid lines

#### Scenario: Grid visible in light mode
- **WHEN** the UI uses the light theme and a waveform tile shows its grid
- **THEN** the grid lines are drawn in a colour with at least 1.4:1 contrast against the white plot background, lighter than the axes and the traces

#### Scenario: PNG grid matches the light theme
- **WHEN** a tile with its grid shown is exported as PNG, in either theme
- **THEN** the image's grid lines are drawn in the same colour as the light theme's on-screen grid
