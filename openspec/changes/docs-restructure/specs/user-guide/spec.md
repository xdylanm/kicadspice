## Purpose

The user documentation that a new user needs: a usage guide with a fixed structure (contents, overview, installation, quick start, configuration reference, web UI, agent interface), installation instructions for Linux and Windows, the supported versions stated consistently, and a README that says what kicadspice is and that it is in beta.

## ADDED Requirements

### Requirement: Usage guide structure

`docs/usage.md` SHALL have these top-level sections, in this order: Contents, Overview, Installation, Quick start, Study Configuration and Batch Execution, Web UI, Agentic Interface (MCP). The Contents section SHALL link to every top-level section and its subsections, and only to headings that exist.

The Study Configuration and Batch Execution section SHALL describe the configuration in the order of the web UI's workflow:
1. general structure (project, studies list, simulator settings);
2. study definition (name, description, type);
3. analyses (op, tran, ac);
4. probes (voltage, current);
5. parameters;
6. sweeps;
7. test harness sources;
8. other operations (netlist export, simulating one sheet of a hierarchy, library paths).

It SHALL list every supported study type (`op`, `tran` and `ac`) and say that more will follow.

#### Scenario: Contents match the guide
- **WHEN** a heading is added, renamed or removed under a top-level section
- **THEN** the docs test fails until the Contents section links to it under its new name, or no longer links to it

#### Scenario: Study types listed
- **WHEN** a reader looks up which study types exist
- **THEN** the study definition subsection lists `op`, `tran` and `ac`, and says other types will follow

### Requirement: Links into the guide resolve

Every link to a heading of `docs/usage.md`, whether from the guide itself, `README.md`, `docs/api.md` or `kicad_plugin/README.md`, SHALL point to a heading that exists, using GitHub's anchor rules.

#### Scenario: A heading is renamed
- **WHEN** a heading that something links to is renamed
- **THEN** the docs test fails and names the broken link and the file it is in

### Requirement: Overview and boundaries

The Overview SHALL describe each way to run kicadspice:
- `kicadspice run` from the command line or a script;
- the web UI through `kicadspice serve` and `kicadspice ui`;
- the KiCad plugin;
- an agent through `kicadspice mcp`.

It SHALL also state the current boundaries:
- single runs and parameter sweeps are supported, but yield analysis, optimization and reduced-order model training must be built on top of kicadspice, outside it;
- the plots cover common traces for single runs and sweeps, and more complex visualizations are built from the exported data, outside kicadspice.

#### Scenario: A user wants a Monte Carlo yield analysis
- **WHEN** a reader checks whether kicadspice does yield analysis
- **THEN** the Overview says it doesn't, and that it is composed outside kicadspice from runs and sweeps

### Requirement: Installation per platform

The Installation section SHALL give, for Linux and for Windows:
- the requirements: Python 3.13 or later, ngspice 47 or later, and KiCad 9 or later for `kicad-cli`;
- how to install kicadspice as a command;
- how to install ngspice 47 and make kicadspice find it. On Windows this means the official build, with `ngspice_con` on `PATH` or `NGSPICE_EXE` set to `ngspice_con.exe`, because the Windows `ngspice.exe` is a GUI program;
- how kicadspice finds `kicad-cli`, through `KICAD_CLI` or `PATH`, including where KiCad installs it on Windows. It SHALL also say that each KiCad version reads its own path variables;
- how to install the KiCad plugin;
- the project layout and the recommended `.gitignore` lines.

#### Scenario: A Windows user installs ngspice
- **WHEN** a Windows user follows the ngspice instructions
- **THEN** they download the official ngspice 47 build, put its `Spice64\bin` folder on `PATH` (or set `NGSPICE_EXE` to `ngspice_con.exe`), and `kicadspice` runs studies without opening an ngspice window

#### Scenario: Minimum KiCad version
- **WHEN** a reader looks for the supported KiCad versions
- **THEN** the guide says KiCad 9 or later, and no user-facing text in the guide, the READMEs or kicadspice's messages names an older minimum

### Requirement: Quick start

The Quick start SHALL take a new user from a KiCad project to results using only the guide:
1. export the netlist;
2. create a config;
3. run an `op`, a `tran` and an `ac` study and a sweep in the web UI;
4. run the same config with `kicadspice run`.

It SHALL use example projects that the user can get from the repository and that need no external model library, and link to the reference sections for each step.

#### Scenario: Following the quick start
- **WHEN** a new user with kicadspice, ngspice and KiCad installed follows the quick start on the example project
- **THEN** they see op values, a transient waveform, a Bode plot and a sweep in the web UI, and the same studies' results from `kicadspice run`

### Requirement: README for new users

`README.md`, which is also the PyPI project description, SHALL open with:
- what kicadspice does;
- a beta notice saying what is stable, that the configuration format may still change before 1.0, and where to report issues (the GitHub issue tracker);
- the install command;
- links to the usage guide's Installation, Quick start and Overview sections.

The design principles and the development notes SHALL follow.

#### Scenario: A user reads the PyPI page
- **WHEN** a user opens the project's PyPI page
- **THEN** the first screen says what kicadspice is, that it is a beta whose config format may change, how to install it, and where to report issues
