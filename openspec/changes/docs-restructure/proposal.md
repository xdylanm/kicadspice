## Why

The usage guide (`docs/usage.md`, about 1800 lines) grew one feature at a time:
- It has no table of contents, overview or installation section.
- The prerequisites say "KiCad 8 or later" and don't mention ngspice 47.
- "Study Configuration" lists two study types out of three.
- The configuration reference is in a different order from the web UI.

A new user can't tell how to install kicadspice, which ways of running it exist, or what it doesn't do. #152 lists the fixes for the beta. #95 ("Documentation for new users", and the Windows install docs) asks for an install guide per platform, a quick start and a beta notice.

## What Changes

- **Restructure `docs/usage.md`** as #152 lays out. The top-level sections are:
  1. **Contents:** links to every top-level section and its subsections.
  2. **Overview:** the ways to run kicadspice (`run` from the command line, the web UI through `serve` or `ui`, the KiCad plugin, an agent through `mcp`), and the current boundaries:
     - single runs and sweeps are supported, but yield analysis, optimization and reduced-order model training must be built on top, outside kicadspice;
     - plots cover common traces for single runs and sweeps, and more complex visualizations are built outside it.
  3. **Installation:**
     - requirements: Python 3.13+, ngspice 47 or later, and **KiCad 9 or later**;
     - installing kicadspice (`uv tool install`, `pipx` or `pip`);
     - ngspice on Linux and **Windows** (the official build, `ngspice_con` on `PATH` or `NGSPICE_EXE`);
     - kicad-cli on Linux and Windows (`KICAD_CLI`, and path variables read per KiCad version);
     - the KiCad plugin (moved here);
     - the project layout (moved here).
  4. **Quick start:** an example project from schematic to op, tran and ac results and a sweep.
  5. **Study Configuration and Batch Execution:** the command line and the config reference, in the order of the web UI's workflow:
     - general structure (project, studies list, simulator settings);
     - study definition (name, description, and type: `op`, `tran` and `ac`, with more to follow);
     - analyses (op, tran, ac);
     - probes (voltage and current);
     - parameters;
     - sweeps;
     - test harness sources;
     - other operations (netlist export, simulating one sheet of a hierarchy, library paths).
  6. **Web UI:**
     - starting it with `serve` and `ui`, with the launcher's troubleshooting;
     - the workflow, with the numbered list turned into subsections and "Editing and running sweeps in the web UI" moved here;
     - traces and plotting.
  7. **Agentic Interface (MCP):** from "Driving kicadspice from an agent".
- **Mostly moving, not rewriting:** text moves with its examples, heading levels change, and intra-guide links are updated. Only the parts listed above are new or rewritten.
- **README:**
  - opens with what kicadspice does, a **beta notice** (what's stable, that the config format may still change, and where to report issues), install commands, and links into the guide;
  - keeps the design principles and development sections below. The README is also the PyPI project description.
- **Minimum KiCad version stated as 9.0 everywhere users see it:** the guide, the plugin README, and the "kicad-cli was not found" and old-format messages in `kicad.py`, which still say "KiCad 8". Enforcing the minimum stays a #95 matrix item.
- **A docs test:** every in-guide link and every link into the guide from the README, `docs/api.md` and `kicad_plugin/README.md` must point to an existing heading, and the contents list must match the top-level sections.

## Capabilities

### New Capabilities

- `user-guide`: the structure and required content of the user documentation: the usage guide's sections and contents, the installation instructions per platform, the quick start, the README's beta notice, the stated supported versions, and the check that links into the guide resolve.

### Modified Capabilities

- None at requirement level. The plugin's error text keeps naming the guide section "KiCad plugin", which keeps its title, and `netlist-export`'s requirements don't state the KiCad version in the message.

## Impact

- `docs/usage.md`: reorganized and partly new.
- `README.md`: new opening section. The package-metadata change adds one paragraph to the development section, so the two don't overlap.
- `kicad_plugin/README.md`: links and the minimum version.
- `src/kicadspice/kicad.py`: two messages change from KiCad 8 to KiCad 9, along with the matching test in `tests/test_sheets.py`.
- New test: `tests/test_docs.py`.
- Readers: anchors into the old guide (`#exporting-the-netlist` and the like) change. Nothing outside the repository links to them yet.
