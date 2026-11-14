## ADDED Requirements

### Requirement: Simulator settings editing
When a project config is open, the study list SHALL show a "Simulator settings" entry pinned above the studies. It SHALL show a one-line summary of the config's `simulator` object, such as `psa · 2 options`, or `defaults` when none is set. Selecting the entry SHALL show the settings editor in the config panel in place of a study's editors, and SHALL NOT change which studies are checked for running. The entry SHALL have no run button, and SHALL NOT be counted as a study or offered by the "copy sources" picker.

The editor SHALL offer:
- a compatibility picker with `None` and each dialect (PSpice `ps`, HSpice `hs`, LTspice `lt`, LTspice + PSpice `ltps`, Spectre `spe`, Spice3 `s3`, KiCad `ki`, EAGLE `eg`), together with a "Whole netlist (a)" checkbox. Together they produce the accepted `compatibility` values, so `None` with the checkbox gives `a`.
- a list of solver options that can be added to and removed from, each with a name and a value. A blank value SHALL be saved as `true` (an option that takes no value).

The editor SHALL follow the setDc rule for values:
- a value the user did not edit SHALL be saved exactly as loaded, so a number stays a number;
- an edited value SHALL be saved as the text entered.

Choosing `None` with the checkbox cleared SHALL remove `compatibility`. Removing the last option SHALL remove `options`. When neither remains, the `simulator` key SHALL be removed. An untouched config SHALL be saved with its `simulator` content exactly as loaded. Settings SHALL be validated on save with the same rules as `kicadspice run`, and a rejected save SHALL show the validation message. Because runs use the saved config, a run started after a settings edit SHALL save first and use the new settings. Results shown from earlier runs SHALL be left as they are.

The editor SHALL fit the config panel's 280 px minimum width without horizontal scrolling. It SHALL include a short note that the settings apply to every study, and that `.spiceinit` files on the machine are not read.

#### Scenario: Set PSpice compatibility
- **WHEN** the user selects "Simulator settings", picks PSpice, ticks "Whole netlist (a)" and saves
- **THEN** the saved config contains `"simulator": {"compatibility": "psa"}`, and the entry's summary reads `psa`

#### Scenario: Add a solver option
- **WHEN** the user adds an option named `reltol` with value `1e-4` and another named `klu` with a blank value, and saves
- **THEN** the saved config contains `"options": {"reltol": "1e-4", "klu": true}`

#### Scenario: Clearing settings removes the key
- **WHEN** a config with `"simulator": {"compatibility": "psa"}` is loaded, the user picks `None` with the checkbox cleared, and saves
- **THEN** the saved config has no `simulator` key

#### Scenario: Untouched settings round-trip
- **WHEN** a config with `"simulator": {"options": {"itl1": 500}}` is loaded, a study is renamed, and the config is saved
- **THEN** the saved `simulator` object is exactly `{"options": {"itl1": 500}}`, with `500` still a number

#### Scenario: Invalid option rejected on save
- **WHEN** the user enters an option value `1e-4 abstol=1` and saves
- **THEN** the save is rejected, the file is unchanged, and the message names `simulator.options` and the option

#### Scenario: Settings entry is not a study
- **WHEN** the user selects "Simulator settings" and chooses "Run all"
- **THEN** every runnable study runs and the settings entry shows no run status
