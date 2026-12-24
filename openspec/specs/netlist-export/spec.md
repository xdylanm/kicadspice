## Purpose

Refresh a project's SPICE netlist from its KiCad schematic without opening the schematic editor, and report when the netlist is older than the schematic, so studies don't silently run on an outdated circuit.
## Requirements
### Requirement: Export a project's netlist with kicad-cli
spiceanalyst SHALL export a project's SPICE netlist by running KiCad's command-line tool as `kicad-cli sch export netlist --format spice` on the project's schematic. It SHALL write the result to the netlist path that `spiceanalyst run` resolves for that schematic, namely `<name>.cir` in the `_spice` sub-folder of the schematic's directory, replacing any existing file. When the `_spice` folder does not exist, the export SHALL create it. The new netlist SHALL first be written to a temporary file in the `_spice` folder and then renamed over the target, so the target is either the complete previous netlist or the complete new one. When the export fails, the previous netlist SHALL be left unchanged, no temporary file SHALL remain (except as said below), and the error SHALL include kicad-cli's exit status and output. The schematic SHALL NOT be modified. An export SHALL be stopped after 60 seconds, together with the programs it started, also when kicad-cli is run through a wrapper script, and SHALL then promptly be reported as failed with an error that says it timed out. On Windows a stopped program can hold its files for a moment longer; the export SHALL wait up to 5 seconds for them before it removes its temporary files. A temporary file that a program still holds locked when it is to be removed SHALL be left in place, and SHALL NOT change the export's result or error. spiceanalyst SHALL NOT create any other file or folder in `_spice` (in particular no `.gitignore` and no `lib` folder), and SHALL NOT create a `.gitignore` anywhere in the project.

#### Scenario: Netlist exported
- **WHEN** the netlist of `basic_R_divider.kicad_sch` is exported
- **THEN** `_spice/basic_R_divider.cir` is written in the schematic's directory and contains the components `R1`, `R2` and `V1` on the nets KiCad assigns

#### Scenario: Export creates the _spice folder
- **WHEN** the netlist of a schematic whose directory has no `_spice` folder is exported
- **THEN** `_spice` is created and the netlist is written in it, and `_spice` contains no other file

#### Scenario: Old netlist beside the schematic is left alone
- **WHEN** `basic_R_divider.cir` exists beside `basic_R_divider.kicad_sch` and the netlist is exported
- **THEN** `_spice/basic_R_divider.cir` is written and the old `basic_R_divider.cir` beside the schematic is unchanged

#### Scenario: Failed export keeps the old netlist
- **WHEN** an export runs on a schematic file that KiCad cannot load, and a netlist already exists
- **THEN** the export reports kicad-cli's exit status and message, the existing netlist is byte-for-byte unchanged, and no temporary file is left in the directory

#### Scenario: Export runs too long behind a wrapper script
- **WHEN** `KICAD_CLI` names a script that starts a program which is still running after 60 seconds, and a netlist already exists
- **THEN** both are stopped, the export fails with an error saying that kicad-cli timed out after 60 s, the existing netlist is unchanged, and no temporary file is left in the directory

### Requirement: Locating kicad-cli
When the `KICAD_CLI` environment variable is set, kicad-cli SHALL be taken from it for every export, whatever its version (one that is too old fails the export, see "Minimum KiCad version"), and an export SHALL fail with a message naming `KICAD_CLI` when it is not an executable file.

Otherwise kicad-cli SHALL be chosen for each export from the schematic being exported. The candidates SHALL be, in this order, each once:
1. the executable named by the `SPICEANALYST_KICAD_CLI` environment variable (set by the KiCad plugin), when it is an executable file; one that is not SHALL be ignored;
2. `kicad-cli` on `PATH`;
3. the kicad-cli of KiCad's standard install folders: on Windows `%ProgramFiles%\KiCad\<version>\bin\kicad-cli.exe` and `%LOCALAPPDATA%\Programs\KiCad\<version>\bin\kicad-cli.exe` for every `<version>` folder present; on macOS `/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli` and the same file in any other `/Applications/KiCad*/KiCad.app`. Linux SHALL have no standard install folders beyond `PATH`.

The schematic's saved version SHALL be the newest `generator_version` of the files it exports, as in "Export of a schematic saved by a newer KiCad". When it is known, the export SHALL use the first of candidates 1 and 2 whose `kicad-cli version` is both that major.minor or later and 9.0 or later; else the first standard install that is new enough, taking them in order of their version folder from oldest to newest, so that the oldest new-enough install (the one of the saved major.minor when installed) is used and newer installs are not run; else the first candidate that is not known to be older than 9.0. When the saved version is unknown, the export SHALL use the first candidate that is not known to be older than 9.0, taking candidates 1 and 2 first and then the standard installs from the newest version folder to the oldest. A candidate whose version can't be read is not known to be older. When every candidate is older than 9.0, the first SHALL be chosen, and the export fails as "Minimum KiCad version" requires. A sheet export SHALL choose by the same rule from the files of the whole design. Two candidate paths that name the same file (including a Windows short 8.3 name and its long name) SHALL count as one. A `kicad-cli version` result SHALL be remembered per executable, by its resolved path, modification time and size, for as long as the spiceanalyst process runs; a version check that times out SHALL NOT be remembered.

When no candidate exists, an export SHALL fail with a message saying kicad-cli was not found on `PATH` or in KiCad's usual install folders and naming `KICAD_CLI`. spiceanalyst SHALL report whether kicad-cli is available and, when it is, its version as printed by `kicad-cli version`, for the kicad-cli chosen without a schematic; one older than 9.0 SHALL be reported as not available, with the reason an export would fail with. Simulation SHALL NOT require kicad-cli.

#### Scenario: kicad-cli missing
- **WHEN** `KICAD_CLI` and `SPICEANALYST_KICAD_CLI` are unset, no `kicad-cli` is on `PATH`, no KiCad is in the standard install folders, and an export is requested
- **THEN** the export fails with a message saying kicad-cli was not found and that `KICAD_CLI` can point to it, and no file is written

#### Scenario: KICAD_CLI wins over PATH
- **WHEN** `KICAD_CLI` names an executable and a different `kicad-cli` is on `PATH`
- **THEN** the export runs the executable named by `KICAD_CLI`

#### Scenario: KICAD_CLI wins even when too old
- **WHEN** `KICAD_CLI` names kicad-cli 9.0, KiCad 10.0 is in a standard install folder, and a schematic saved by KiCad 10.0 is exported
- **THEN** the export runs the executable named by `KICAD_CLI`

#### Scenario: Older kicad-cli on PATH, matching install found
- **WHEN** `KICAD_CLI` is unset, kicad-cli 9.0 is on `PATH`, KiCad 9.0, 10.0 and 11.0 are in `%LOCALAPPDATA%\Programs\KiCad`, and a schematic saved by KiCad 10.0 is exported
- **THEN** the export runs KiCad 10.0's kicad-cli and succeeds

#### Scenario: Plugin's kicad-cli preferred
- **WHEN** `KICAD_CLI` is unset, `SPICEANALYST_KICAD_CLI` names kicad-cli 10.0, kicad-cli 11.0 is on `PATH`, and a schematic saved by KiCad 10.0 is exported
- **THEN** the export runs the executable named by `SPICEANALYST_KICAD_CLI`

#### Scenario: Plugin's kicad-cli too old for another project
- **WHEN** `KICAD_CLI` is unset, `SPICEANALYST_KICAD_CLI` names kicad-cli 10.0, KiCad 11.0 is in a standard install folder, and a schematic saved by KiCad 11.0 is exported
- **THEN** the export runs KiCad 11.0's kicad-cli

#### Scenario: Installed but not on PATH
- **WHEN** `KICAD_CLI` and `SPICEANALYST_KICAD_CLI` are unset, no `kicad-cli` is on `PATH`, and KiCad 10.0 is in a standard install folder
- **THEN** kicad-cli is reported available and an export runs KiCad 10.0's kicad-cli

#### Scenario: Newer installs not run
- **WHEN** `KICAD_CLI` is unset, nothing new enough is given by the plugin or on `PATH`, KiCad 9.0, 10.0 and 11.0 are in standard install folders, and a schematic saved by KiCad 10.0 is exported
- **THEN** the export runs KiCad 10.0's kicad-cli, and KiCad 11.0's `kicad-cli version` is not run

#### Scenario: Versions are checked once
- **WHEN** `KICAD_CLI` is unset and the same schematic is exported twice in one process
- **THEN** `kicad-cli version` runs at most once for each candidate

#### Scenario: Too-old kicad-cli passed over
- **WHEN** `KICAD_CLI` is unset, kicad-cli 8.0 is on `PATH`, KiCad 9.0 is in a standard install folder, and a schematic saved by KiCad 8.0, or one that doesn't say which KiCad saved it, is exported
- **THEN** the export runs KiCad 9.0's kicad-cli

### Requirement: Netlist out-of-date status
spiceanalyst SHALL report the status of a project's netlist, or of the netlist of one of its sheets, as one of:
- `missing`, when the netlist file does not exist;
- `stale`, when one of the schematic files it was exported from was modified after the netlist was written;
- `current` otherwise.

The netlist SHALL be the one in the `_spice` folder (see "Sheet netlist names"); a netlist of the same name beside the schematic SHALL NOT count, so the status is `missing` when only that old file exists (see "Netlists from before the _spice folder").

The schematic files of the whole design's netlist SHALL be the project's schematic and every sub-sheet file it references. The schematic files of a sheet's netlist SHALL be that sheet's file and every sub-sheet file it references. The root schematic SHALL NOT count, so saving a change elsewhere in the design does not mark the sheet's netlist stale.

Sub-sheets SHALL be found by following each sheet's file reference from the referencing file's directory, recursively. A referenced sheet file that does not exist SHALL be ignored, and each file SHALL be read at most once even if it is referenced more than once or in a loop. spiceanalyst's temporary schematic copies SHALL never count.

#### Scenario: Saving the schematic makes the netlist stale
- **WHEN** a project's netlist is current and the schematic file is then saved
- **THEN** the status is `stale`

#### Scenario: Export makes the netlist current
- **WHEN** a stale netlist is exported
- **THEN** the status is `current`

#### Scenario: Saving a sub-sheet makes the netlist stale
- **WHEN** a schematic references a sub-sheet file and only the sub-sheet is saved after the netlist was written
- **THEN** the status is `stale`

#### Scenario: No netlist
- **WHEN** the project's `_spice/<name>.cir` does not exist
- **THEN** the status is `missing`

#### Scenario: Only an old netlist beside the schematic
- **WHEN** `basic_R_divider.cir` exists beside the schematic and `_spice/basic_R_divider.cir` does not
- **THEN** the status is `missing`

#### Scenario: Saving a sheet's file makes its netlist stale
- **WHEN** `_spice/hier.amp.cir` is current and `bias.kicad_sch`, placed inside `amp`, is saved
- **THEN** the status of `/amp/`'s netlist is `stale`

#### Scenario: Saving another sheet leaves a sheet netlist current
- **WHEN** `_spice/hier.amp.cir` is current and only `channel.kicad_sch` and `hier.kicad_sch` are saved
- **THEN** the status of `/amp/`'s netlist is still `current`

### Requirement: Export from the command line
`spiceanalyst export-netlist <schematic>` SHALL export that schematic's netlist into the `_spice` folder beside it (creating the folder when needed), print the path written, and exit with status 0. It SHALL accept `--sheet <hierarchical path>` to export the netlist of that sheet instead, to the name given by "Sheet netlist names". On failure it SHALL print the error to standard error and exit non-zero.

`spiceanalyst run --export-netlist <config>` SHALL export, before running any study, every netlist the selected studies use: the whole design's netlist for studies without a hierarchical path, and each sheet's netlist for studies with one. Each distinct netlist SHALL be exported once, creating the `_spice` folder when needed. When any of these exports fails, it SHALL print the error, run no study, and exit non-zero. Without the flag, `spiceanalyst run` SHALL behave as before.

#### Scenario: Export command
- **WHEN** the user runs `spiceanalyst export-netlist basic_R_divider.kicad_sch` with kicad-cli available
- **THEN** `_spice/basic_R_divider.cir` is written, its path is printed, and the exit status is 0

#### Scenario: Export a sheet from the command line
- **WHEN** the user runs `spiceanalyst export-netlist hier.kicad_sch --sheet /amp/bias/`
- **THEN** `_spice/hier.amp.bias.cir` is written in `hier.kicad_sch`'s directory, its path is printed, and the exit status is 0

#### Scenario: Run refreshes the netlist first
- **WHEN** the schematic was edited after the netlist was exported, and the user runs `spiceanalyst run --export-netlist study.json`
- **THEN** the netlist is exported first and the studies run on the new netlist

#### Scenario: Run exports into a new _spice folder
- **WHEN** the project's directory has no `_spice` folder and the user runs `spiceanalyst run --export-netlist study.json`
- **THEN** `_spice` is created, the netlist is exported into it, and the studies run on it

#### Scenario: Run exports each sheet once
- **WHEN** a config has two studies on `/amp/` and one on the whole design, and the user runs `spiceanalyst run --export-netlist` on it
- **THEN** `_spice/hier.cir` and `_spice/hier.amp.cir` are each exported once before any study runs

#### Scenario: Run stops on a failed export
- **WHEN** `spiceanalyst run --export-netlist study.json` is used and kicad-cli is not found
- **THEN** the error is printed, no study runs, and the exit status is non-zero

### Requirement: Hierarchical paths
A sheet of a hierarchical schematic SHALL be named by its **hierarchical path**: the sheet names (KiCad's `Sheetname`, not the sheet's file name) from the root schematic down to the sheet, separated by `/`. The canonical form SHALL start and end with `/`, e.g. `/dut/` or `/amp/bias/`. A hierarchical path given without the leading or trailing `/` (`dut`, `/dut`, `amp/bias`) SHALL mean the same sheet. An absent hierarchical path, an empty one, and `/` SHALL all mean the root schematic, i.e. the whole design. Sheet names SHALL be matched exactly, case-sensitively.

A hierarchical path SHALL be resolved by starting at the project's schematic and, for each name in turn, finding the sheet with that name placed directly in the current sheet. When a name matches no sheet placed in the current sheet, resolution SHALL fail with a message giving the hierarchical path, the name that was not found, and the sheet names that are placed there. When a name matches more than one sheet placed in the same sheet, resolution SHALL fail and say the name is not unique.

Each placement of a sheet SHALL have its own hierarchical path, even when several placements use the same sheet file.

#### Scenario: Nested sheet resolved
- **WHEN** the root of `hier.kicad_sch` places sheet `amp`, and `amp` places sheet `bias`, and the hierarchical path `/amp/bias/` is resolved
- **THEN** it resolves to the `bias` sheet placed in `amp`

#### Scenario: Short forms are the same path
- **WHEN** `amp/bias`, `/amp/bias` and `/amp/bias/` are resolved
- **THEN** all three resolve to the same sheet

#### Scenario: Root
- **WHEN** a hierarchical path is absent, empty or `/`
- **THEN** it means the whole design

#### Scenario: Unknown sheet name
- **WHEN** the hierarchical path `/amp/nope/` is resolved and `amp` places only `bias`
- **THEN** resolution fails with a message naming `/amp/nope/`, `nope` and the available sheet `bias`

#### Scenario: One file placed twice
- **WHEN** the root places sheets `ch1` and `ch2`, both using `channel.kicad_sch`
- **THEN** `/ch1/` and `/ch2/` are different hierarchical paths, and each resolves to its own placement

### Requirement: Export a sheet's netlist
spiceanalyst SHALL export the netlist of the sheet at a hierarchical path of a project as if that sheet were the root schematic, as KiCad's "current sheet as root" export is meant to do. The exported netlist SHALL contain exactly the components placed in that sheet and in the sheets below it. Each component SHALL have the reference it has in the whole design at that placement. Two pins SHALL be on the same net in the sheet's netlist if and only if they are on the same net in the whole design's netlist, once connections made outside the sheet are left out. No net SHALL be named `_NO_NET_`. A pin that is connected inside the sheet SHALL NOT be reported as unconnected. A net named by a label in the sheet SHALL keep that label's name, now relative to the sheet (`/DUT_OUT`, not `/dut/DUT_OUT`). A hierarchical label on the exported sheet SHALL also name its net this way. Global labels and power nets SHALL keep their names.

The export SHALL be produced by `kicad-cli sch export netlist --format spice` from temporary copies of the schematic files. spiceanalyst SHALL NOT edit the netlist that KiCad writes. The user's schematic and project files SHALL NOT be modified. Every temporary file SHALL be removed when the export ends, whether it succeeds or fails. The one exception is a temporary file that a program still holds locked, as "Export a project's netlist with kicad-cli" says. The netlist SHALL be written by the same rules as a whole-design export: a complete replacement, the previous netlist left in place on failure, and the error including kicad-cli's exit status and output. The export SHALL use the project settings of the project's `.kicad_pro` when one exists, and SHALL resolve paths that are relative to the project, such as `${KIPRJMOD}` in `Sim.Library`, the same as an export of the whole design.

A sheet SHALL be exported this way at any depth, including sheets that place further sheets. Each placement of a sheet file SHALL export with that placement's references.

Exporting the root (no hierarchical path) SHALL be the whole-design export, unchanged.

#### Scenario: Unlabelled nets stay connected
- **WHEN** the sheet `/amp/` of `hier.kicad_sch` is exported, and `amp` has unlabelled nets between its components
- **THEN** each of those nets connects the same pins as in the whole design's netlist, and no net is named `_NO_NET_`

#### Scenario: Labelled net renamed relative to the sheet
- **WHEN** `/amp/` is exported and `amp` labels a net `OUT`
- **THEN** that net is named `/OUT` in the sheet's netlist

#### Scenario: Nested sheets are included
- **WHEN** `/amp/` is exported and `amp` places sheet `bias`
- **THEN** the netlist contains the components of `bias` with their whole-design references, connected to `amp`'s components as in the whole design

#### Scenario: Deeper sheet exported
- **WHEN** `/amp/bias/` is exported
- **THEN** the netlist contains only `bias`'s components, with their whole-design references and connections

#### Scenario: Each placement keeps its own references
- **WHEN** `/ch1/` and then `/ch2/` are exported, and the placement `ch1` of `channel.kicad_sch` annotates its resistors `R11` and `R21` while `ch2` annotates them `R12` and `R22`
- **THEN** the `/ch1/` netlist contains `R11` and `R21` and neither `R12` nor `R22`, and the `/ch2/` netlist contains `R12` and `R22` and neither `R11` nor `R21`

#### Scenario: Schematic files untouched
- **WHEN** a sheet is exported, whether it succeeds or fails
- **THEN** every `.kicad_sch` and `.kicad_pro` file of the project is byte-for-byte unchanged, and no temporary file is left in any of the project's directories

#### Scenario: Unknown hierarchical path
- **WHEN** an export is requested for a hierarchical path that does not resolve
- **THEN** the export fails with the resolution message, kicad-cli is not run, and no file is written

### Requirement: Sheet netlist names
Every netlist of a project SHALL live in the `_spice` sub-folder of the directory of the project's schematic (the root schematic, the same directory as its `.kicad_pro`). The whole design's netlist SHALL be `_spice/<root>.cir`. The netlist of the sheet at a hierarchical path SHALL be `_spice/` followed by the root schematic's base name, then each sheet name of the hierarchical path preceded by a `.`, then `.cir`. In each sheet name, every character other than an ASCII letter, a digit, `-` and `_` SHALL be replaced by `_`. spiceanalyst SHALL NOT read or write a project's netlist at any other location; in particular a netlist beside the schematic SHALL NOT be used.

#### Scenario: Whole design
- **WHEN** the netlist of the whole design of `slew.kicad_sch` is named
- **THEN** it is `_spice/slew.cir`, in `slew.kicad_sch`'s directory

#### Scenario: One level
- **WHEN** the netlist of `/dut/` of `slew.kicad_sch` is named
- **THEN** it is `_spice/slew.dut.cir`, in `slew.kicad_sch`'s directory

#### Scenario: Two levels
- **WHEN** the netlist of `/amp/bias/` of `hier.kicad_sch` is named
- **THEN** it is `_spice/hier.amp.bias.cir`

#### Scenario: Unsafe characters
- **WHEN** the netlist of `/Input stage/` of `hier.kicad_sch` is named
- **THEN** it is `_spice/hier.Input_stage.cir`

### Requirement: Exporting a sub-sheet file as the project
When the schematic being exported as a whole design is itself a sheet file of some other root schematic, spiceanalyst SHALL export it as that sheet, as in "Export a sheet's netlist". A file counts as a sheet file when its symbols' instance data names no hierarchical path starting at the file itself. Its placement SHALL be taken from that instance data, without reading the root schematic. When the instance data shows the file placed exactly once, the export SHALL use that placement. When it shows more than one placement, the export SHALL fail without running kicad-cli. The message SHALL say the sheet is placed more than once, and tell the user to open the root schematic and set the study's hierarchical path. A schematic whose instance data starts at the file itself, or that has no symbols, SHALL be exported as it is. The netlist SHALL be named after the exported file, in the `_spice` folder of that file's directory, as for any project schematic.

#### Scenario: Sub-sheet file placed once
- **WHEN** `dut.kicad_sch`, placed once as `/dut/` in `slew.kicad_sch`, is exported on its own
- **THEN** `_spice/dut.cir` is written with every net connected as in the `/dut/` netlist of `slew.kicad_sch`

#### Scenario: Sub-sheet file placed twice
- **WHEN** `channel.kicad_sch`, placed as both `/ch1/` and `/ch2/`, is exported on its own
- **THEN** the export fails with a message saying it is placed more than once and pointing to the root schematic and the study's hierarchical path, and no netlist is written

#### Scenario: Root schematic unchanged
- **WHEN** `basic_R_divider.kicad_sch`, which is not placed in any other schematic, is exported
- **THEN** the export runs on the file itself, as before

### Requirement: Supported schematic format
Exporting a sheet, and exporting a sub-sheet file as the project, SHALL require schematics that keep their instance data on each symbol, as KiCad 7 and later save them. When a schematic in the export keeps its instance data only in a root-level `symbol_instances` list (KiCad 6), the export SHALL fail. The message SHALL name the file and tell the user to open and save the project in KiCad 9 or later. A whole-design export of a root schematic SHALL NOT be subject to this rule.

#### Scenario: KiCad 6 sheet
- **WHEN** a sheet export involves a schematic saved by KiCad 6
- **THEN** the export fails, naming the file and saying to save it in KiCad 9 or later, and no file is written

### Requirement: Netlists from before the _spice folder
A netlist of the same name beside the project's schematic (`<root>.cir` or `<root>.<sheet names>.cir`, where netlists were kept before the `_spice` folder) SHALL never be read, simulated, moved, modified or deleted by spiceanalyst. When the `_spice` netlist that an operation needs is missing and that old netlist exists, every message that reports the netlist as missing (the `spiceanalyst run` error, the web UI's netlist status and its netlist-unavailable notice) SHALL name the old file and say that netlists now live in the `_spice` folder, and that the user should export the netlist again or move the old file into `_spice`. When no old netlist exists, the message SHALL NOT mention one.

#### Scenario: Old netlist named in the missing message
- **WHEN** `basic_R_divider.cir` exists beside the schematic, `_spice/basic_R_divider.cir` does not, and the netlist is reported missing
- **THEN** the message names `basic_R_divider.cir`, says netlists now live in `_spice/`, and says to export again or move the file

#### Scenario: Old sheet netlist named
- **WHEN** a study is on `/amp/`, `hier.amp.cir` exists beside `hier.kicad_sch` and `_spice/hier.amp.cir` does not
- **THEN** the missing-netlist message names `hier.amp.cir` and the `_spice` folder

#### Scenario: No old netlist, no hint
- **WHEN** neither `_spice/basic_R_divider.cir` nor `basic_R_divider.cir` exists
- **THEN** the missing-netlist message names `_spice/basic_R_divider.cir` and says nothing about an old netlist

#### Scenario: Old netlist never simulated
- **WHEN** only the old `basic_R_divider.cir` beside the schematic exists and a study is run
- **THEN** no study runs on it and the run fails as for a missing netlist

### Requirement: Export of a schematic saved by a newer KiCad
When an export fails, and the schematic files it exports were saved by a newer KiCad version than the kicad-cli that ran it, the error SHALL say that the schematic was saved by a newer KiCad, name the KiCad version that saved it and the kicad-cli version (both as major.minor), and say to use kicad-cli from that KiCad version or later, for example by setting `KICAD_CLI`. When `KICAD_CLI` is unset and other kicad-cli candidates (see "Locating kicad-cli") were checked, the error SHALL also list them as checked ("Also checked: …"), each with its version, or saying its version is unknown. The error SHALL still include kicad-cli's exit status and output. The KiCad version that saved a file SHALL be read from the file's `generator_version`; when several schematic files are involved, the newest SHALL be used. The kicad-cli version SHALL be read from `kicad-cli version`. When either version can't be read, or the schematic is not newer, the error SHALL be the export's usual error. This SHALL apply to every way a netlist is exported, for a whole design and for a sheet.

#### Scenario: Newer project, older kicad-cli
- **WHEN** a project saved by KiCad 11.0 is exported with kicad-cli 10.0, and the export fails
- **THEN** the error says the schematic was saved by KiCad 11.0 and kicad-cli is 10.0, says to use kicad-cli 11.0 or later (for example with `KICAD_CLI`), and still includes kicad-cli's exit status and output

#### Scenario: No install new enough
- **WHEN** `KICAD_CLI` is unset, kicad-cli 9.0 is on `PATH`, KiCad 9.0 is also in a standard install folder, and a project saved by KiCad 10.0 fails to export
- **THEN** the export ran the kicad-cli on `PATH`, and the error says the schematic was saved by KiCad 10.0 and kicad-cli is 9.0, and names the standard install with its version 9.0

#### Scenario: Newer sheet export
- **WHEN** a sheet of a project saved by KiCad 11.0 is exported with kicad-cli 10.0, and the export fails
- **THEN** the error says the schematic was saved by KiCad 11.0 and kicad-cli is 10.0

#### Scenario: Failure with matching versions
- **WHEN** a schematic saved by KiCad 10.0 fails to export with kicad-cli 10.0
- **THEN** the error is the usual export error, with no mention of a newer KiCad

#### Scenario: Version unknown
- **WHEN** an export fails and the schematic has no `generator_version`, or `kicad-cli version` fails
- **THEN** the error is the usual export error

#### Scenario: Newer file that still exports
- **WHEN** `KICAD_CLI` names kicad-cli 10.0 and a schematic whose `generator_version` is 11.0 exports successfully
- **THEN** the netlist is written as usual, and no error is reported

### Requirement: Netlist write errors name the netlist and cause
When a netlist export cannot write one of its files, it SHALL fail with a `NetlistExportError` whose message is one line that names the file the user knows (the netlist, the `_spice` folder, or the schematic or project file being copied) and the likely cause, and the message SHALL NOT name spiceanalyst's temporary files. The causes SHALL be told apart as the `cli-node-voltage` capability's "Output folder and file errors name the path and cause" requires for output files, except that a netlist open in another program SHALL be reported as open in another program without the "(such as Excel)" example, with a hint to close it there and run again.

- When the netlist cannot be replaced (the rename of the temporary file over it fails), the message SHALL name the netlist. On Windows, a netlist that another program holds open without sharing SHALL be reported as open in another program; a read-only netlist SHALL be reported as read-only; a folder where the netlist goes SHALL be reported as a folder.
- When the `_spice` folder cannot be created, the message SHALL name the folder, as for an output folder.
- When a temporary file cannot be created (the netlist's temporary file in `_spice`, or a sheet export's temporary copy of a schematic or project file), the message SHALL name the netlist or the copied file and the folder the temporary file was to go in.

This SHALL apply to whole-design and sheet exports alike. The error SHALL reach the user as any other export failure does: `spiceanalyst export-netlist` SHALL print it to standard error and exit non-zero; `spiceanalyst run --export-netlist` SHALL print it, run no study and exit non-zero; the web UI's export endpoint SHALL return it as the error; and the MCP server's `export_netlist` tool SHALL fail with it. No traceback SHALL be printed. As for any failed export, the previous netlist SHALL be left unchanged and no temporary file SHALL remain.

#### Scenario: Netlist open in another program
- **WHEN** `_spice/opa.cir` is held open without sharing by another program on Windows, and the user runs `spiceanalyst run --export-netlist study.json`
- **THEN** stderr has one line saying the netlist export failed and naming `_spice/opa.cir`, saying it is open in another program and to close it there and run again, no study runs, the exit status is non-zero, the netlist is unchanged, and no `.spiceanalyst-tmp` file is left in `_spice`

#### Scenario: Netlist that cannot be replaced from export-netlist
- **WHEN** the user runs `spiceanalyst export-netlist opa.kicad_sch` and the netlist cannot be replaced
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

### Requirement: Minimum KiCad version
A netlist export SHALL fail when the kicad-cli chosen for it is older than KiCad 9.0, including one named by `KICAD_CLI`. The error SHALL be one line naming the version found (as major.minor), the executable's path and the 9.0 minimum, and saying to install a newer KiCad or set `KICAD_CLI`. The export SHALL NOT be run, and no file or folder SHALL be written. The version SHALL be checked before the export, and remembered as "Locating kicad-cli" says. When the version can't be read (`kicad-cli version` fails, times out or prints no version), the export SHALL go ahead. This SHALL apply to every way a netlist is exported (the command line, the web UI and the MCP server), for a whole design and for a sheet.

#### Scenario: Too-old kicad-cli
- **WHEN** the only kicad-cli is KiCad 8.0's, on `PATH`, and a netlist is exported
- **THEN** the export fails with an error naming 8.0, the path of that kicad-cli and the 9.0 minimum, and any previous netlist is unchanged

#### Scenario: Too-old KICAD_CLI
- **WHEN** `KICAD_CLI` names KiCad 8.0's kicad-cli, KiCad 10.0 is in a standard install folder, and a netlist is exported
- **THEN** the export fails with the same error, naming the path in `KICAD_CLI`

#### Scenario: Run with a too-old kicad-cli
- **WHEN** the user runs `spiceanalyst run --export-netlist study.json` with a kicad-cli older than 9.0
- **THEN** stderr has the error, no study runs and the exit status is non-zero

#### Scenario: Version can't be read
- **WHEN** `kicad-cli version` fails, times out or prints something that is not a version, and the export itself works
- **THEN** the netlist is exported as usual

