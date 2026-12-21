## ADDED Requirements

### Requirement: Derived project files stay inside the root
The server SHALL use a project file that it finds from the schematic's path — the `<name>.json` config, the `_spice` netlist of the whole design or of a sheet, the old netlist beside the schematic, and the netlist export's target — only when that path resolves inside the root, following symbolic links (including a link whose target does not exist, and a linked `_spice` folder). A symbolic link that resolves inside the root SHALL work as the file it points to: a save SHALL write the file the link points to and leave the link in place. For a path that resolves outside the root, the server SHALL NOT read the file's content, SHALL NOT write through it or into a folder it leads to, and:
- the error SHALL name the file (root-relative), say it resolves outside the project root through a symbolic link, and say what to do: replace the link with a real file or folder, or start kicadspice with a root that contains its target;
- loading, saving or running the project's config SHALL fail with that error; it SHALL NOT be reported as a missing config, and the file's content SHALL NOT appear in the response;
- the project listing SHALL report such a config as present (`has_config` true), as it does a config that fails to load, so that the UI shows the load error instead of offering to create a config; a link inside the root whose target does not exist SHALL still count as no config;
- creating the project's config SHALL fail with that error and write nothing;
- the project listing SHALL report the project as having no netlist for such a netlist;
- netlist information SHALL say the netlist is unavailable, with that reason, and SHALL return none of its content; the starter study of a new config SHALL get no `parameters` from it;
- netlist status and netlist export SHALL fail with that error, and export SHALL write nothing outside the root;
- an old netlist beside the schematic that resolves outside the root SHALL NOT be reported;
- the config's version SHALL NOT be computed from such a file, so no `config` event carries it.

A config whose `project` names a schematic outside the root SHALL likewise be refused, before any file outside the root is looked at, when the server resolves its netlist, with an error saying it is outside the project root and to start kicadspice with a root that contains it. The netlist export's temporary file SHALL have a name that cannot be predicted, so a symbolic link planted in the `_spice` folder is never written through.

#### Scenario: Config symlinked outside the root
- **WHEN** `amp/amp.json` is a symbolic link to a JSON file outside the root and a client loads the config of `amp/amp.kicad_sch`
- **THEN** the request fails with an error saying `amp/amp.json` resolves outside the project root and to replace the link or start kicadspice with a root that contains its target, the response holds none of the file's content, and the status is not the missing-config one

#### Scenario: Outside config listed as present
- **WHEN** `amp/amp.json` is a symbolic link to a file outside the root and the user opens the project `amp/amp.kicad_sch` in the UI
- **THEN** the listing marks it as having a config, the UI shows the load error, and it does not offer to create a config

#### Scenario: No config created over an outside link
- **WHEN** `amp/amp.json` is a symbolic link to a file outside the root and a client creates the config of `amp/amp.kicad_sch`, or saves one with Overwrite
- **THEN** the request fails with that error, the link is unchanged, and the file outside the root is unchanged

#### Scenario: Netlist symlinked outside the root
- **WHEN** `amp/_spice/amp.cir`, or the `amp/_spice` folder, is a symbolic link that resolves outside the root
- **THEN** the listing marks the project as having no netlist, netlist information says it is unavailable because the netlist resolves outside the project root, netlist status and export fail with that error, and nothing is written outside the root

#### Scenario: Planted link at the export's temporary name
- **WHEN** `amp/_spice/.amp.cir.kicadspice-tmp` is a symbolic link to a file outside the root and the netlist is exported
- **THEN** the export succeeds, the file outside the root is unchanged, and `amp/_spice/amp.cir` is a regular file holding the new netlist

#### Scenario: Symlink inside the root keeps working
- **WHEN** `amp/amp.json` is a symbolic link to `shared/amp.json` inside the root
- **THEN** the config loads, runs and is listed as present, and a save writes `shared/amp.json` and leaves `amp/amp.json` a link to it
