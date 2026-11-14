# current-probing Specification

## Purpose

Let a study probe the currents through the elements of its circuit, alongside node voltages, without changing the circuit's topology.

## Requirements

### Requirement: Probe categories
A study's `probes` SHALL be an object whose optional keys are `voltage` and `current`, each a list of non-empty strings. `voltage` entries SHALL be net names. `current` entries SHALL be current probe entries (see "Current probe entries"). A missing key SHALL mean no probes of that kind. A `probes` object with any other key, or with a value under `voltage` or `current` that is not a list of non-empty strings, SHALL be a config validation failure that names the study and the offending key. For compatibility, a `probes` value that is a list of non-empty strings SHALL be accepted everywhere a config is read and SHALL be treated exactly as `{"voltage": <that list>}`. Results SHALL report each kind under the same key: voltages under `voltage`, currents under `current`.

#### Scenario: Both kinds probed
- **WHEN** an `op` study declares `"probes": {"voltage": ["/Vout"], "current": ["R1"]}`
- **THEN** the study reports `/Vout`'s voltage and `R1`'s current

#### Scenario: Old list form still accepted
- **WHEN** a study declares `"probes": ["/Vout"]`
- **THEN** the study runs exactly as if it declared `"probes": {"voltage": ["/Vout"]}`

#### Scenario: Unknown probe kind rejected
- **WHEN** a study declares `"probes": {"voltage": ["/Vout"], "power": ["R1"]}`
- **THEN** config validation fails, naming the study and `power`

#### Scenario: Malformed probe list rejected
- **WHEN** a study declares `"probes": {"current": "R1"}`
- **THEN** config validation fails, naming the study and `current`

### Requirement: Current probe entries
A current probe entry SHALL name an element of the simulated circuit by its designator, matched case-insensitively. That element is either a component in the study's netlist or one of the study's harness sources, which is named `V<name>`. Whether an element can be probed, and which terminals it has, SHALL be decided by its element type as the netlist editing layer reports it, and not by its designator's first letter. The supported element types SHALL be:

- **Two-terminal elements**, written as the bare designator (for example `R1`):
  - resistors
  - capacitors
  - inductors
  - independent voltage and current sources
  - diodes
  - behavioural sources
  - the four kinds of controlled source (E, F, G, H)
- **Bipolar transistors**, written with terminal `c`, `b` or `e` (for example `Q1:c`).
- **MOSFETs**, written with terminal `d`, `g`, `s` or `b` (for example `M1:d`).
- **JFETs**, written with terminal `d`, `g` or `s` (for example `J1:g`).

Terminal letters SHALL be matched case-insensitively.

The following SHALL fail that study, isolated from other requested studies:

- an entry whose designator matches no element
- an entry for an element type not listed above, such as a subcircuit instance
- a transistor entry without a terminal, or with a terminal its type does not have
- a two-terminal entry with a terminal

The error SHALL name the entry and say why it cannot be probed. For a transistor entry without a terminal, it SHALL list the valid entries, for example `Q1:c`, `Q1:b`, `Q1:e`. Each current probe SHALL be labelled `I(<entry>)` wherever it is shown or named (for example `I(R1)`, `I(Q1:c)`), using the entry as the config spells it.

#### Scenario: Resistor current
- **WHEN** an `op` study of `basic_R_divider` (5 V across two 10 kΩ resistors) probes current `R1`
- **THEN** the study reports `I(R1)` as 250 µA

#### Scenario: Transistor terminal current
- **WHEN** a `tran` study of a circuit containing bipolar transistor `Q1` probes currents `Q1:c` and `Q1:b`
- **THEN** the study reports a waveform for each of `I(Q1:c)` and `I(Q1:b)`

#### Scenario: Transistor without a terminal
- **WHEN** a study probes current `Q1`, where `Q1` is a bipolar transistor
- **THEN** that study fails with an error naming `Q1` and listing `Q1:c`, `Q1:b` and `Q1:e`, and other requested studies still run

#### Scenario: Subcircuit instance not supported
- **WHEN** a study probes current `XU1`, a subcircuit instance
- **THEN** that study fails with an error naming `XU1` and saying that subcircuit instances cannot be probed for current

#### Scenario: Unknown element
- **WHEN** a study probes current `R99` and the circuit has no element `R99`
- **THEN** that study fails with an error naming `R99`

#### Scenario: Harness source current
- **WHEN** a study with harness source `p12` probes current `Vp12`
- **THEN** the study reports the current through that harness source

### Requirement: Currents without changing the circuit
Current probes SHALL NOT add, remove or reconnect any element of the simulated circuit. In particular, no sense source SHALL be inserted. Each current SHALL be read from the simulator's own result vectors. When a probed current is not among the vectors the simulator saves by default, the simulated copy of the netlist SHALL gain one output-save directive, added through the netlist editing layer. That directive SHALL keep every vector saved by default and add the probed device currents. The edited copy SHALL have the same topology as the netlist it was made from. The project's netlist file SHALL never be changed. A probed current that is still absent from the simulator's results SHALL fail that study with an error naming the probe, isolated from other requested studies.

#### Scenario: Topology unchanged
- **WHEN** a study probes the currents of `R1`, `V1` and `Q1:c`
- **THEN** the simulated copy has the same elements, nodes and connections as the project's netlist, and the project's netlist file is unchanged

#### Scenario: Voltages still available alongside device currents
- **WHEN** a study probes voltage `/Vout` and current `R1`
- **THEN** both `/Vout` and `I(R1)` are reported

#### Scenario: Current missing from the results
- **WHEN** a probed MOSFET terminal current is not produced by the simulator for that device's model
- **THEN** that study fails with an error naming the probe, and other requested studies still run

### Requirement: Current units and sign
Currents SHALL be reported in amperes as the simulator reports them, without changing their sign. For a two-terminal element, a current is positive when it flows into the element's first node and out of its second, as they appear on the element's netlist line. For a voltage source, this means a source that delivers power to the circuit reports a negative current. For a transistor terminal, a current is positive when it flows into the device at that terminal. `docs/usage.md` SHALL state this convention with an example.

#### Scenario: Supply current is negative
- **WHEN** an `op` study of `basic_R_divider` probes current `V1`
- **THEN** the study reports `I(V1)` as −250 µA

#### Scenario: Resistor current follows its node order
- **WHEN** a study probes current `R1`, whose netlist line is `R1 VCC /Vout 10k`, and current flows from `VCC` to `/Vout`
- **THEN** `I(R1)` is positive
