## ADDED Requirements

### Requirement: Netlist write errors name the netlist and cause
When a netlist export cannot write one of its files, it SHALL fail with a `NetlistExportError` whose message is one line that names the file the user knows (the netlist, the `_spice` folder, or the schematic or project file being copied) and the likely cause, and the message SHALL NOT name kicadspice's temporary files. The causes SHALL be told apart as the `cli-node-voltage` capability's "Output folder and file errors name the path and cause" requires for output files, except that a netlist open in another program SHALL be reported as open in another program without the "(such as Excel)" example, with a hint to close it there and run again.

- When the netlist cannot be replaced (the rename of the temporary file over it fails), the message SHALL name the netlist. On Windows, a netlist that another program holds open without sharing SHALL be reported as open in another program; a read-only netlist SHALL be reported as read-only; a folder where the netlist goes SHALL be reported as a folder.
- When the `_spice` folder cannot be created, the message SHALL name the folder, as for an output folder.
- When a temporary file cannot be created (the netlist's temporary file in `_spice`, or a sheet export's temporary copy of a schematic or project file), the message SHALL name the netlist or the copied file and the folder the temporary file was to go in.

This SHALL apply to whole-design and sheet exports alike. The error SHALL reach the user as any other export failure does: `kicadspice export-netlist` SHALL print it to standard error and exit non-zero; `kicadspice run --export-netlist` SHALL print it, run no study and exit non-zero; the web UI's export endpoint SHALL return it as the error; and the MCP server's `export_netlist` tool SHALL fail with it. No traceback SHALL be printed. As for any failed export, the previous netlist SHALL be left unchanged and no temporary file SHALL remain.

#### Scenario: Netlist open in another program
- **WHEN** `_spice/opa.cir` is held open without sharing by another program on Windows, and the user runs `kicadspice run --export-netlist study.json`
- **THEN** stderr has one line saying the netlist export failed and naming `_spice/opa.cir`, saying it is open in another program and to close it there and run again, no study runs, the exit status is non-zero, the netlist is unchanged, and no `.kicadspice-tmp` file is left in `_spice`

#### Scenario: Netlist that cannot be replaced from export-netlist
- **WHEN** the user runs `kicadspice export-netlist opa.kicad_sch` and the netlist cannot be replaced
- **THEN** stderr has one line naming `_spice/opa.cir` and the cause, not the temporary file, and the exit status is non-zero

#### Scenario: A file in the way of the _spice folder
- **WHEN** a regular file named `_spice` is in the schematic's directory and its netlist is exported
- **THEN** the export fails with one line naming the `_spice` folder and saying that file is not a folder

#### Scenario: Temporary schematic copy cannot be written
- **WHEN** a sheet is exported and its temporary schematic copy cannot be written beside the schematic
- **THEN** the export fails with one line naming the sheet's schematic file, the folder and the cause, not the temporary file's name, and no temporary file is left

#### Scenario: Web UI and MCP export
- **WHEN** the netlist cannot be replaced and the export is requested from the web UI or with the MCP `export_netlist` tool
- **THEN** the endpoint returns, and the tool fails with, the same one-line message naming the netlist
