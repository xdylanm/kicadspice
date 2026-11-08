## Purpose

Let a study apply test stimulus to a circuit module that the schematic does not contain, by running the simulation through a generated harness netlist that wraps the module netlist, without altering the module's topology or copying external model libraries.

## Requirements

### Requirement: Harness source declaration
A study MAY declare a `sources` list. Each entry SHALL be an object with a non-empty `name`, a `type` of `"V"`, a `nets` list of exactly two node names (positive, negative), and an optional `DC` (default 0). `DC` SHALL be either a number or a non-empty string holding a SPICE value such as `"450m"`. A string `DC` SHALL be validated by the netlist parser as a single value, and a string that is not a valid SPICE value (or that would add anything other than a value to the source line) SHALL be rejected with a message naming the source. An entry MAY declare a `stimulus` object with a `type` (`"SIN"` or `"PULSE"`) and a `params` object of named numeric parameters. For `SIN`, the parameters are `vo`, `va`, `f` (required) and `td`, `theta`, `phase` (optional). For `PULSE`, the parameters are `v1`, `v2` (required) and `td`, `tr`, `tf`, `pw`, `per` (optional). Source names SHALL be unique within a study.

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

### Requirement: Run through a generated harness netlist
When a study of any supported type declares one or more `sources`, the command SHALL generate a harness netlist in the study's private temporary directory and run the simulator on it. The harness SHALL include the DUT netlist (with the study's `parameters` overrides applied), contain the declared sources, and contain the study's analysis statement. The DUT netlist file supplied by the user SHALL NOT be modified, and no source line SHALL be added to the DUT netlist itself. Probe results SHALL be reported exactly as for a study without sources. A study without `sources` SHALL run as before.

#### Scenario: Transient study with a harness source
- **WHEN** a `"tran"` study on `clk_pulse` declares the `/IN` sinusoid source and probes `/SHIFTED`
- **THEN** the study succeeds and the waveform of `/SHIFTED` responds to the stimulus

#### Scenario: Operating-point study with harness sources
- **WHEN** an `"op"` study declares DC-only sources that supply the rails of a DUT whose netlist contains no supply sources, and probes a node
- **THEN** the study succeeds and the probed value reflects those rails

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
