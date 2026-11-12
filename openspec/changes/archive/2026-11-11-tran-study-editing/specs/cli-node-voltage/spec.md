## ADDED Requirements

### Requirement: Transient analysis value validation
For a `"tran"` study, each of `analysis.tstep`, `analysis.tstop` and, when present, `analysis.tstart` SHALL be either a JSON number (not a boolean) or a string that the netlist editing layer reads as one bare SPICE value (for example `1u` or `20e-3`); a string that is empty, contains whitespace between parts, contains a line break, or reads as anything other than a single value SHALL be rejected. When present, `analysis.uic` SHALL be `true` or `false`. A violation SHALL make the command fail before running any study, exit with a nonzero status, and write a diagnostic to standard error naming the study and the field with its value. Numeric values SHALL be accepted and rendered into the `.tran` statement exactly as before.

#### Scenario: SPICE value strings accepted
- **WHEN** a `"tran"` study declares `"tstep": "1u"` and `"tstop": "20m"`
- **THEN** the configuration is accepted and the transient analysis uses those values

#### Scenario: Numbers unchanged
- **WHEN** a `"tran"` study declares `"tstep": 1e-6` and `"tstop": 0.02`
- **THEN** the configuration is accepted and the `.tran` statement is the same as before this requirement

#### Scenario: Split value rejected
- **WHEN** a `"tran"` study declares `"tstep": "1 u"`
- **THEN** the command fails before running any study and names the study and `analysis.tstep` on standard error

#### Scenario: Injected line rejected
- **WHEN** a `"tran"` study declares a `tstop` string containing a line break followed by another netlist line
- **THEN** the command fails before running any study and names the study and `analysis.tstop` on standard error

#### Scenario: Non-boolean uic rejected
- **WHEN** a `"tran"` study declares `"uic": "yes"`
- **THEN** the command fails before running any study and names the study and `analysis.uic` on standard error
