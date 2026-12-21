## ADDED Requirements

### Requirement: Derived project files stay inside the root
The server SHALL use a project file that it finds from the schematic's path — the `<name>.json` config, the `_spice` netlist of the whole design or of a sheet, the old netlist beside the schematic, and the netlist export's target — only when that path resolves inside the root, following symbolic links (including a link whose target does not exist, and a linked `_spice` folder). A symbolic link that resolves inside the root SHALL work as the file it points to. For a path that resolves outside the root, the server SHALL NOT read the file's content, SHALL NOT write through it or into a folder it leads to, and:
- loading, saving or running the project's config SHALL fail with an error naming the file and saying it resolves outside the project root; the error SHALL NOT be reported as a missing config, and the file's content SHALL NOT appear in the response;
- creating the project's config SHALL fail with that error and write nothing;
- the project listing SHALL report the project as having no config (or no netlist) for such a file, and SHALL NOT list a schematic on account of such a config alone;
- netlist information SHALL say the netlist is unavailable, with that reason, and SHALL return none of its content; the starter study of a new config SHALL get no `parameters` from it;
- netlist status and netlist export SHALL fail with that error, and export SHALL write nothing outside the root;
- an old netlist beside the schematic that resolves outside the root SHALL NOT be reported;
- the config's version SHALL NOT be computed from such a file, so no `config` event carries it.

A config whose `project` names a schematic outside the root SHALL likewise be refused when the server resolves its netlist, as netlist status and export already refuse it.

#### Scenario: Config symlinked outside the root
- **WHEN** `amp/amp.json` is a symbolic link to a JSON file outside the root and a client loads the config of `amp/amp.kicad_sch`
- **THEN** the request fails with an error saying `amp.json` resolves outside the project root, the response holds none of the file's content, and the status is not the missing-config one

#### Scenario: No config created over an outside link
- **WHEN** `amp/amp.json` is a symbolic link to a file outside the root and a client creates the config of `amp/amp.kicad_sch`, or saves one with Overwrite
- **THEN** the request fails with that error, the link is unchanged, and the file outside the root is unchanged

#### Scenario: Listing does not count an outside config
- **WHEN** `amp/amp.kicad_pro` exists and `amp/amp.json` is a symbolic link to a file outside the root
- **THEN** the listing includes `amp/amp.kicad_sch` marked as having no config

#### Scenario: Netlist symlinked outside the root
- **WHEN** `amp/_spice/amp.cir`, or the `amp/_spice` folder, is a symbolic link that resolves outside the root
- **THEN** the listing marks the project as having no netlist, netlist information says it is unavailable because the netlist resolves outside the project root, netlist status and export fail with that error, and nothing is written outside the root

#### Scenario: Symlink inside the root keeps working
- **WHEN** `amp/amp.json` is a symbolic link to `shared/amp.json` inside the root
- **THEN** the config loads, saves and runs as if the file were in place, and the listing marks the project as having a config
