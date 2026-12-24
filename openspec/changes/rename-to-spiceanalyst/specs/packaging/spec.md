## MODIFIED Requirements

### Requirement: One package version

The package version SHALL be defined in exactly one place in the source. The built distribution's version, the installed package metadata, and the output of `spiceanalyst --version` SHALL all report that version. The first release under the name `spiceanalyst` SHALL be `0.2.0`, following `kicadspice` `0.1.0`.

#### Scenario: Version reported by the CLI
- **WHEN** a user runs `spiceanalyst --version` from an installed wheel of version 0.2.0
- **THEN** it prints `spiceanalyst 0.2.0`, the same version as the wheel's file name and `importlib.metadata.version("spiceanalyst")`

#### Scenario: Version changed in the source
- **WHEN** a maintainer changes the version in its one place and rebuilds
- **THEN** the wheel, the metadata and `spiceanalyst --version` all report the new version, with no other file edited

## ADDED Requirements

### Requirement: Project name

The distribution, its import package and its command SHALL be named `spiceanalyst`. The project's own environment variables SHALL start with `SPICEANALYST_`, and its cache folder, MCP server and KiCad plugin SHALL carry the name `spiceanalyst`. The distribution SHALL NOT install a `kicadspice` command or import package, and SHALL NOT read `KICADSPICE_*` variables. The package description and keywords SHALL name KiCad and ngspice, so users searching for either can find it.

#### Scenario: Clean install
- **WHEN** the wheel is installed into a fresh environment
- **THEN** the `spiceanalyst` command runs, and there is no `kicadspice` command or import package

#### Scenario: Former variable set
- **WHEN** `KICADSPICE_CACHE_DIR` is set and `SPICEANALYST_CACHE_DIR` is not
- **THEN** the default `spiceanalyst` cache folder is used

### Requirement: Final release under the former name

The repository SHALL hold the source of a final `kicadspice` release, version `0.1.1`, with no dependencies. Its `kicadspice` command SHALL, whatever its arguments, print to standard error that the project is now `spiceanalyst`, how to install it, and where the upgrade notes are, then exit with status 1. Its package description SHALL say the same. It SHALL NOT be part of the `spiceanalyst` distribution.

#### Scenario: Former command after an upgrade
- **WHEN** a user upgrades `kicadspice` to 0.1.1 and runs `kicadspice run config.json`
- **THEN** nothing is simulated, standard error names `spiceanalyst` and how to install it, and the exit status is 1

#### Scenario: Former KiCad plugin
- **WHEN** a user with the 0.1.0 plugin and `kicadspice` 0.1.1 clicks the plugin's button
- **THEN** the plugin's error dialog shows the rename message

### Requirement: Upgrade notes

The 0.2.0 changelog entry and the usage guide SHALL tell a user of `kicadspice` 0.1.0 how to switch: stop a running server, replace the package, replace the KiCad plugin folder, rename environment variables, register the MCP server again, and change a config's `$schema` line to the new URL. They SHALL say that saved browser layouts are not carried over.

#### Scenario: Upgrading from 0.1.0
- **WHEN** a user of 0.1.0 follows the upgrade notes
- **THEN** the command, the KiCad button and the MCP server work under the new name, and their configs run unchanged
