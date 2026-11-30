## Purpose

Let a study apply test stimulus to a circuit module that the schematic does not contain, by running the simulation through a generated harness netlist that wraps the module netlist, without altering the module's topology or copying external model libraries.

## Requirements

### Requirement: Harness source declaration
A study MAY declare a `sources` list. Each entry SHALL be an object with:

- a non-empty `name`;
- a `type` of `"V"`;
- a `nets` list of exactly two node names (positive, negative);
- an optional `DC` (default 0);
- an optional `AC`.

`DC` SHALL be either a number or a non-empty string holding a SPICE value such as `"450m"`. A string `DC` SHALL be validated by the netlist parser as a single value. A string that is not a valid SPICE value, or that would add anything other than a value to the source line, SHALL be rejected with a message naming the source. Source names SHALL be unique within a study.

`AC` SHALL be either a magnitude, given as a value by the same rule as `DC`, or an object `{"mag", "phase"}`, where `mag` is required and `phase` (in degrees) is optional, each a value by the same rule as `DC`. An object with any other key, without `mag`, or with an invalid value SHALL be rejected with a message naming the source and the offending field. A source with `AC` SHALL be rendered with `AC <mag>` after its DC part, followed by ` <phase>` when a phase is given, and before any stimulus. A source without `AC` SHALL be rendered with no AC part. `AC` SHALL be accepted in a study of any supported type, and only an `ac` analysis uses it.

An entry MAY declare a `stimulus` object with a `type` naming one of the ngspice independent-source functions below, and a `params` object of named parameters. Parameter names SHALL be lowercase and SHALL be rendered in the order listed. Parameters marked * are required:

| Type | Parameters |
|---|---|
| `PULSE` | `v1`*, `v2`*, `td`, `tr`, `tf`, `pw`, `per`, `np` |
| `SIN` | `vo`*, `va`*, `f`, `td`, `theta`, `phase` |
| `EXP` | `v1`*, `v2`*, `td1`, `tau1`, `td2`, `tau2` |
| `SFFM` | `vo`*, `va`*, `fc`, `mdi`, `fm`, `td`, `phasem`, `phasec` |
| `AM` | `vo`*, `vmo`*, `vma`, `fm`, `fc`, `td`, `phasem`, `phasec` |
| `TRNOISE` | `na`*, `nt`*, `nalpha`, `namp`, `rtsam`, `rtscapt`, `rtsemt` |
| `TRRANDOM` | `type`*, `ts`*, `td`, `param1`, `param2` |
| `PWL` | `r`, `td` (named options) |

A `PWL` stimulus SHALL also declare a `points` list of at least one `[time, value]` pair, rendered in order as the function's arguments, and SHALL render a given `r` and `td` as `r=<value>` and `td=<value>` after the list.

`EXTERNAL`, the RF-port options and PWL `file=` SHALL NOT be accepted.

Every parameter value and every point coordinate SHALL be either a JSON number (not a boolean) or a string accepted by the same single-value rule as a string `DC`.

The command SHALL NOT check value ranges or the ordering of PWL times. An invalid combination SHALL be reported by the simulator when the study runs.

When an optional positional parameter is given while an earlier optional one is not, the earlier one SHALL be filled with a value that the simulator treats as that parameter's default. A parameter that has no such value SHALL instead make the config invalid, with a message naming that parameter and the later one that requires it.

#### Scenario: Sinusoidal source declared
- **WHEN** a study declares a source with `nets` `["/IN","GND"]`, `DC` 0 and a `SIN` stimulus with `vo` -4.5, `va` 4, `f` 8
- **THEN** the harness netlist for that study contains a voltage source between `/IN` and `GND` with DC 0 and `SIN(-4.5 4 8)`

#### Scenario: Source without stimulus
- **WHEN** a source declares only `name`, `type`, `nets` and `DC`
- **THEN** the harness contains a DC-only voltage source with that value

#### Scenario: SPICE value string accepted
- **WHEN** a source declares `"DC": "450m"`
- **THEN** the config is accepted and the harness contains a voltage source with DC `450m`

#### Scenario: Invalid DC string rejected
- **WHEN** a source declares `"DC": "5 AC 1"` or `"DC": "abc!"`
- **THEN** the config is rejected with a message naming the source and its `DC` value, and no simulation runs

#### Scenario: Numeric DC unchanged
- **WHEN** a source declares `"DC": 12`
- **THEN** it is accepted and rendered exactly as before this change

#### Scenario: AC magnitude only
- **WHEN** a source `in` on nets `["/in", "GND"]` declares `"DC": 0` and `"AC": 1`
- **THEN** the harness contains `Vin /in GND DC 0 AC 1`

#### Scenario: AC magnitude and phase
- **WHEN** a source declares `"AC": {"mag": "500m", "phase": -90}`
- **THEN** the harness contains that source with `AC 500m -90` after its DC part

#### Scenario: AC with a stimulus
- **WHEN** a source declares `"DC": 0`, `"AC": 1` and a `SIN` stimulus with `vo` 0 and `va` 1
- **THEN** the harness contains `DC 0 AC 1 SIN(0 1)` on that source's line

#### Scenario: Invalid AC rejected
- **WHEN** a source declares `"AC": "1 90"`, `"AC": {"phase": 90}`, `"AC": {"mag": 1, "deg": 90}` or `"AC": true`
- **THEN** the config is rejected with a message naming the source and its `AC` field, and no simulation runs

#### Scenario: AC accepted in a tran study
- **WHEN** a `tran` study declares a source with `"AC": 1` and a `PULSE` stimulus
- **THEN** the config is accepted and the transient result is the same as without the `AC` key

#### Scenario: SPICE strings in stimulus parameters
- **WHEN** a source declares a `PULSE` stimulus with `v1` 0, `v2` `"3.3"`, `td` `"1u"`, `tr` `"10n"`, `tf` `"10n"`, `pw` `"2u"` and `per` `"5u"`
- **THEN** the config is accepted and the harness contains `PULSE(0 3.3 1u 10n 10n 2u 5u)`

#### Scenario: Parameter string that is not one value
- **WHEN** a `SIN` stimulus declares `va` as `"1 AC 1"` or `"1)"`
- **THEN** the config is rejected with a message naming the source, the parameter and its value, and no simulation runs

#### Scenario: SIN without frequency
- **WHEN** a `SIN` stimulus declares only `vo` 0 and `va` 1
- **THEN** the config is accepted and the harness contains `SIN(0 1)`

#### Scenario: Gap filled with the default
- **WHEN** a `PULSE` stimulus declares `v1` 0, `v2` 5 and `pw` `"1m"` but not `td`, `tr` or `tf`
- **THEN** the harness contains `PULSE(0 5 0 0 0 1m)`, which ngspice runs with its default delay, rise and fall times

#### Scenario: Gap without a default value
- **WHEN** a `PULSE` stimulus declares `v1`, `v2` and `per` but not `pw`
- **THEN** the config is rejected with a message naming `pw` and `per`, and no simulation runs

#### Scenario: Piece-wise linear source
- **WHEN** a source declares a `PWL` stimulus with `points` `[[0, 0], ["1u", 5], ["2u", 5], ["3u", 0]]` and `params` `{"r": 0, "td": "10u"}`
- **THEN** the harness contains `PWL(0 0 1u 5 2u 5 3u 0) r=0 td=10u`

#### Scenario: Every supported function runs
- **WHEN** a `tran` study declares one source of each supported type, each with only its required parameters (and `points` for `PWL`)
- **THEN** the study runs without a simulator error

#### Scenario: Unsupported function rejected
- **WHEN** a source declares a stimulus of type `EXTERNAL` or `SAW`
- **THEN** the config is rejected with a message naming the type and listing the supported types

### Requirement: Run through a generated harness netlist
When a study of any supported type declares one or more `sources`, the command SHALL generate a harness netlist in the study's private temporary directory and run the simulator on it. The harness SHALL include the DUT netlist (with the study's `parameters` overrides applied), contain the declared sources, and contain the study's analysis statement. The DUT netlist file supplied by the user SHALL NOT be modified, and no source line SHALL be added to the DUT netlist itself. Probe results SHALL be reported exactly as for a study without sources. A study without `sources` SHALL run as before.

#### Scenario: Transient study with a harness source
- **WHEN** a `"tran"` study on `clk_pulse` declares the `/IN` sinusoid source and probes `/SHIFTED`
- **THEN** the study succeeds and the waveform of `/SHIFTED` responds to the stimulus

#### Scenario: Operating-point study with harness sources
- **WHEN** an `"op"` study declares DC-only sources that supply the rails of a DUT whose netlist contains no supply sources, and probes a node
- **THEN** the study succeeds and the probed value reflects those rails

#### Scenario: AC study driven by a harness source
- **WHEN** an `"ac"` study on `rc_lowpass` declares a source on its input with `"AC": 1` and probes the output
- **THEN** the study succeeds, and the output's magnitude at the corner frequency is within 1% of 1/√2 and its phase within 1° of −45°

#### Scenario: Parameter overrides apply inside the harness
- **WHEN** a study declares both `parameters` and `sources`
- **THEN** the simulated DUT reflects the overridden values and the user's netlist file is unchanged

#### Scenario: Study without sources unchanged
- **WHEN** a study declares no `sources`
- **THEN** the command behaves as it did before this capability existed

### Requirement: Source nets must exist in the DUT
Each source net SHALL name a node present in the DUT netlist (ground aliases such as `GND` and `0` excepted as present in the netlist). A study referencing an absent net SHALL be reported as an error outcome for that study identifying the net, and other studies SHALL still run.

#### Scenario: Unknown source net
- **WHEN** a source lists the net `/NOPE` that is not in the DUT netlist
- **THEN** that study reports an error naming `/NOPE` and other studies still run

### Requirement: External libraries are referenced, not copied
Model libraries included by the DUT netlist SHALL be resolved in place, using the include path as written in the netlist; the command SHALL NOT expand environment variables in include paths. The command SHALL NOT copy library files into the repository, the output directory, or the temporary run directory. The repository SHALL ignore `.env` files so local library paths are not committed.

#### Scenario: Library not copied
- **WHEN** a study on a DUT that includes an external library runs
- **THEN** no library file appears in the output directory or the repository working tree

#### Scenario: Local environment file ignored
- **WHEN** a `.env` file exists in the repository root
- **THEN** git does not report it as untracked
