## Purpose

The user documentation that a new user needs: a usage guide with a fixed structure (contents, overview, installation, quick start, configuration reference, web UI, agent interface), installation instructions for Linux and Windows, the supported versions stated consistently, a README that briefly says what spiceanalyst is and that it is in beta and lists the docs, and design and developer documents kept apart from the user guide.

## Requirements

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

### Requirement: Links between the docs resolve

Every link from one of `README.md`, `docs/usage.md`, `docs/api.md`, `docs/design.md`, `docs/developers.md` and `kicad_plugin/README.md` to another of them, or to a heading in one of them, SHALL point to a file and heading that exist. GitHub's anchor rules apply. Links may be relative or full URLs into the project's GitHub repository.

#### Scenario: A heading is renamed
- **WHEN** a heading that something links to is renamed
- **THEN** the docs test fails and names the broken link and the file it is in

### Requirement: Overview and boundaries

The Overview SHALL describe each way to run spiceanalyst:
- `spiceanalyst run` from the command line or a script;
- the web UI through `spiceanalyst serve` and `spiceanalyst ui`;
- the KiCad plugin;
- an agent through `spiceanalyst mcp`.

It SHALL also state the current boundaries:
- single runs and parameter sweeps are supported, but yield analysis, optimization and reduced-order model training must be built on top of spiceanalyst, outside it;
- the plots cover common traces for single runs and sweeps, and more complex visualizations are built from the exported data, outside spiceanalyst.

#### Scenario: A user wants a Monte Carlo yield analysis
- **WHEN** a reader checks whether spiceanalyst does yield analysis
- **THEN** the Overview says it doesn't, and that it is composed outside spiceanalyst from runs and sweeps

### Requirement: Installation per platform

The Installation section SHALL give, for Linux and for Windows:
- the requirements: Python 3.13 or later, ngspice 47 or later, and KiCad 9 or later for `kicad-cli`;
- how to install spiceanalyst as a command;
- how to install ngspice 47 and make spiceanalyst find it. On Windows this means the official build, with `ngspice_con` on `PATH` or `NGSPICE_EXE` set to `ngspice_con.exe`, because the Windows `ngspice.exe` is a GUI program;
- how spiceanalyst finds `kicad-cli` (`KICAD_CLI`, else one chosen per project from the plugin's KiCad, `PATH` and KiCad's standard install folders), including where KiCad installs it on Windows. It SHALL also say that each KiCad version reads its own path variables;
- how to install the KiCad plugin;
- the project layout and the recommended `.gitignore` lines.

#### Scenario: A Windows user installs ngspice
- **WHEN** a Windows user follows the ngspice instructions
- **THEN** they download the official ngspice 47 build, put its `Spice64\bin` folder on `PATH` (or set `NGSPICE_EXE` to `ngspice_con.exe`), and `spiceanalyst` runs studies without opening an ngspice window

#### Scenario: Minimum KiCad version
- **WHEN** a reader looks for the supported KiCad versions
- **THEN** the guide says KiCad 9 or later, and no user-facing text in the guide, the READMEs or spiceanalyst's messages names an older minimum

### Requirement: Quick start

The Quick start SHALL take a new user from a KiCad project to results using only the guide:
1. export the netlist;
2. create a config;
3. run an `op`, a `tran` and an `ac` study and a sweep in the web UI;
4. run the same config with `spiceanalyst run`.

It SHALL use example projects that the user can get from the repository and that need no external model library, and link to the reference sections for each step.

#### Scenario: Following the quick start
- **WHEN** a new user with spiceanalyst, ngspice and KiCad installed follows the quick start on the example project
- **THEN** they see op values, a transient waveform, a Bode plot and a sweep in the web UI, and the same studies' results from `spiceanalyst run`

### Requirement: README for new users

`README.md`, which is also the PyPI project description, SHALL be a brief overview containing:
- what spiceanalyst does, drawn from the design principles and the guide's Overview;
- a beta notice saying what is stable, that the configuration format may still change before 1.0, and where to report issues (the GitHub issue tracker);
- the install command;
- a list of the project's documents: the usage guide (with its Installation, Quick start and Overview sections), the API reference, the design principles, the developer guide and the changelog.

It SHALL NOT hold the design principles or the development notes themselves. Its links SHALL be full URLs into the GitHub repository, so they work wherever the README is shown.

#### Scenario: A user reads the PyPI page
- **WHEN** a user opens the project's PyPI page
- **THEN** they see what spiceanalyst is, that it is a beta whose config format may change, how to install it, where to report issues, and links to the docs that open on GitHub

### Requirement: Design and developer documents

`docs/design.md` SHALL hold the project's design principles, word for word as the README had them when they were moved.

`docs/developers.md` SHALL hold what contributors need:
- installing for development and running the tests, with the dev extra, the model library and the ngspice and Node.js requirements;
- the continuous integration jobs;
- testing against each KiCad version (the per-version `KICAD_CLI_<X>_<Y>` variables, workflow tests, AppImage wrappers, and the CI and Windows notes).

Project files that point contributors at these topics (the OpenSpec project context, the agent instructions, the pytest marker help and test docstrings) SHALL name the new documents.

#### Scenario: Principles moved verbatim
- **WHEN** the README's former "Principles" section is compared with `docs/design.md`
- **THEN** the principle text is identical

#### Scenario: A contributor looks for how to test KiCad versions
- **WHEN** a contributor follows the `kicad` pytest marker's help or `tests/test_workflows.py`'s docstring
- **THEN** it names `docs/developers.md`, which has the "Testing KiCad versions" section
