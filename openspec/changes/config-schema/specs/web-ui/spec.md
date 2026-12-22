## MODIFIED Requirements

### Requirement: Create a project config
The server SHALL create a project config by writing `<name>.json` beside an existing `<name>.kicad_sch`. The new file SHALL begin with `"$schema"`, the URL of kicadspice's schema for the current config format, and `"format_version"`, the current format (see the `config-schema` capability), in that order. It SHALL name the project by its name, the schematic's file name without `.kicad_sch`, as `project` (see the `cli-node-voltage` capability's "Project name in a configuration") and SHALL contain one `op` study with id `op`, name `Operating point` and no probes, written as `"probes": {"voltage": [], "current": []}`, so the file passes the same validation as the CLI. When the project's netlist resolves and can be read, that study SHALL also have `parameters` holding one `{"param": <name>, "value": <value>}` entry per top-level `.param` definition the netlist information gives, in the same order, with the same spelling and value text. When the netlist has no top-level `.param`, is absent, or cannot be read, the study SHALL have no `parameters`, and creating the config SHALL still succeed. The server SHALL NOT overwrite an existing config and SHALL report an error when the schematic does not exist.

#### Scenario: Create beside a schematic
- **WHEN** a user creates a project for `a/b.kicad_sch` and `a/b.json` does not exist
- **THEN** `a/b.json` is written starting with `$schema` and `"format_version": 1`, with `project` `b` and a single `op` study, and `kicadspice run a/b.json` accepts it

#### Scenario: Config already exists
- **WHEN** a user creates a project for a schematic whose `<name>.json` already exists
- **THEN** the request fails with an error and the existing file is unchanged

#### Scenario: Starter study gets the netlist's .param entries
- **WHEN** a user creates a project for the `param_divider` schematic and its config does not exist
- **THEN** the starter `op` study has `parameters` `[{"param": "n", "value": "2"}, {"param": "m", "value": "2"}, {"param": "R_base", "value": "10k"}]`, and `kicadspice run` accepts the config

#### Scenario: Starter study without .param entries
- **WHEN** a user creates a project for a schematic whose netlist has no top-level `.param`, or has no netlist
- **THEN** the config is written with a starter `op` study that has no `parameters`

### Requirement: Load and save a project config
The server SHALL return a project's config as parsed JSON together with its version: an opaque identifier of the file's content. Two different contents SHALL get different versions, however close together they were written; writing the same bytes again (a save that changes nothing, a touch, or an outside edit that restores the content) SHALL keep the version. A load's version SHALL never be newer than the config it returns, and a save's response SHALL give the version of the content that save wrote. A save SHALL validate the supplied config with the same rules as `kicadspice run` and, when valid, replace the file's contents with the supplied config, preserving every field the UI did not edit (such as `description`, non-`op` studies, `analysis`, `sources` and `sweep`). When the loaded config has a study whose `probes` is in the older list form, the server SHALL return that study's `probes` as `{"voltage": <the list>, "current": []}`. The UI SHALL NOT mark that as an unsaved edit, and the file SHALL NOT be rewritten until the user next saves, which then writes every study's `probes` in the object form. A save SHALL write `format_version` as the current format, whether the supplied config has one or not. A save SHALL keep a supplied `$schema` as it is, except that one that is kicadspice's schema URL for another format SHALL be replaced by the current format's URL; a save SHALL NOT add a `$schema` to a config that has none. A load of a config that kicadspice refuses for its `format_version` (see the `config-schema` capability) SHALL fail with that message and SHALL NOT change the file. A config that fails validation SHALL NOT be written, and the response SHALL carry the validation message. A save SHALL be refused when the file's current version differs from the version supplied with it, leaving the file unchanged and letting the user choose to reload or to overwrite explicitly.

A save request MAY name the page that sends it with the `X-Kicadspice-Page` header. A successful save's response SHALL be `{"version", "unsaved_pages"}`, where `unsaved_pages` is the number of open pages, other than the saving page, that show the saved project, had unsaved edits, and were sent a `config` event for this save (see "Detecting config changes"); it SHALL be `0` when there are none. Those pages keep their edits and show the "changed on disk" banner (see "Following config changes in the page").

#### Scenario: Round-trip preserves unedited content
- **WHEN** a config containing a `tran` study, `sources` and a `description` is loaded, an `op` study is renamed in the UI, and the config is saved
- **THEN** the written file contains the new name and every other field and study exactly as they were

#### Scenario: Round-trip preserves a sweep
- **WHEN** a config whose study has a `sweep` is loaded, that study's parameters are edited in the UI, and the config is saved
- **THEN** the written file has the study's `sweep` exactly as it was

#### Scenario: Invalid sweep is not written
- **WHEN** a save supplies a study whose `sweep` axis has `"step": 0`
- **THEN** the save is rejected with the sweep validation message and the file on disk is unchanged

#### Scenario: Old probes list migrated on save
- **WHEN** a config whose studies have `"probes": ["/Vout"]` is loaded, the file is not changed by loading, and the user renames a study and saves
- **THEN** the written file has `"probes": {"voltage": ["/Vout"], "current": []}` for each such study, and `kicadspice run` accepts it

#### Scenario: Invalid config is not written
- **WHEN** a save supplies two studies with the same `id`
- **THEN** the save is rejected with the duplicate-id message and the file on disk is unchanged

#### Scenario: Config changed on disk since load
- **WHEN** the file is modified outside the UI after it was loaded and the UI then saves
- **THEN** the save is refused as a conflict and the file keeps the externally made change

#### Scenario: Stale save within one file-time step
- **WHEN** a page loads the config, the file is then rewritten with different content, and the file's modification time is the same as at the load (both writes fell within one step of the file clock), and the page saves with the version it loaded
- **THEN** the save is refused as a conflict and the file keeps the rewritten content, and a save with Overwrite replaces it

#### Scenario: Two saves within one file-time step
- **WHEN** a config is saved twice with different content and both writes leave the file with the same modification time
- **THEN** the two saves return different versions, and each returned version is accepted by the next save

#### Scenario: Explicit overwrite
- **WHEN** the user chooses Overwrite after a conflict
- **THEN** the supplied config replaces the file's contents

#### Scenario: Unsaved pages counted
- **WHEN** pages `p1` and `p2` show `a.kicad_sch`, `p1` has unsaved edits and `p2` has none, and a client with no page id saves `a.kicad_sch`'s config
- **THEN** the response's `unsaved_pages` is 1, `p1` shows the "changed on disk" banner and keeps its edits, and `p2` reloads quietly

#### Scenario: No pages open
- **WHEN** no page shows `a.kicad_sch` and its config is saved
- **THEN** the response's `unsaved_pages` is 0

#### Scenario: Saving page not counted
- **WHEN** page `p1`, the only page showing `a.kicad_sch`, saves with its page id in `X-Kicadspice-Page`
- **THEN** the response's `unsaved_pages` is 0

#### Scenario: Save writes the format version
- **WHEN** a config without `format_version` and without `$schema` is loaded and saved
- **THEN** the written file has `"format_version": 1` and no `$schema`

#### Scenario: Save keeps a schema reference
- **WHEN** a config whose `$schema` is a URL that is not kicadspice's is loaded and saved
- **THEN** the written file has the same `$schema`

#### Scenario: Load of a newer format refused
- **WHEN** the UI loads a project whose config has `"format_version": 2`
- **THEN** the load fails with a message saying to update kicadspice, and the file is unchanged
