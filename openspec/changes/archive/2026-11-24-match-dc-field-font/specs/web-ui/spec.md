## ADDED Requirements

### Requirement: Editable field typography
A text input placed inside a captioned field label (a source's `DC`, a part's `DC`/`AC`, and the transient
`tstep`/`tstop`/`tstart` fields) SHALL render its value in the same font family, font size and text color as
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
