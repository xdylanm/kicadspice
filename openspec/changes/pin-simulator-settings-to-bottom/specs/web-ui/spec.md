## MODIFIED Requirements

### Requirement: Simulator settings editing
When a project config is open, the studies panel SHALL show a "Simulator settings" entry pinned to the bottom of the panel, below the list of studies. The entry SHALL stay at the bottom edge of the panel and remain visible however many studies there are and however the study list is scrolled; the study list SHALL fill the space above it and scroll on its own. The entry SHALL show a one-line summary of the config's `simulator` object, such as `psa · 2 options`, or `defaults` when none is set. The entry SHALL have no run button or checkbox, and SHALL NOT be counted as a study or offered by the "copy sources" picker.

Selecting the entry SHALL open the settings editor inline in the studies panel, between the study list and the entry, so that it grows upward from the bottom of the panel; the study list SHALL shrink to make room and SHALL still scroll. Selecting the entry again SHALL close the editor. The entry SHALL indicate whether the editor is open. The settings editor SHALL NOT be shown in the config panel: the config panel SHALL keep showing the selected study's editors while the settings are open, the selected study SHALL stay selected, and selecting a study SHALL NOT close the settings. Opening or closing the settings SHALL NOT change which studies are checked for running and SHALL NOT discard unsaved edits. Loading a config SHALL show the settings closed.

The open editor SHALL take at most 60% of the studies panel's height and SHALL scroll within itself when its content is taller; the study list SHALL keep room for at least two study rows. Collapsing the studies panel SHALL hide the settings with it, and expanding the panel SHALL show them open or closed as they were.

The editor SHALL offer:
- a compatibility picker with `None` and each dialect (PSpice `ps`, HSpice `hs`, LTspice `lt`, LTspice + PSpice `ltps`, Spectre `spe`, Spice3 `s3`, KiCad `ki`, EAGLE `eg`), together with a "Whole netlist (a)" checkbox. Together they produce the accepted `compatibility` values, so `None` with the checkbox gives `a`.
- a list of solver options that can be added to and removed from, each with a name and a value. A blank value SHALL be saved as `true` (an option that takes no value).

The editor SHALL follow the setDc rule for values:
- a value the user did not edit SHALL be saved exactly as loaded, so a number stays a number;
- an edited value SHALL be saved as the text entered.

Choosing `None` with the checkbox cleared SHALL remove `compatibility`. Removing the last option SHALL remove `options`. When neither remains, the `simulator` key SHALL be removed. An untouched config SHALL be saved with its `simulator` content exactly as loaded. Settings SHALL be validated on save with the same rules as `kicadspice run`, and a rejected save SHALL show the validation message. Because runs use the saved config, a run started after a settings edit SHALL save first and use the new settings. Results shown from earlier runs SHALL be left as they are.

The editor SHALL fit the studies panel's 160 px minimum width without horizontal scrolling; its fields MAY stack or wrap to fit. It SHALL include a short note that the settings apply to every study, and that `.spiceinit` files on the machine are not read.

#### Scenario: Settings open inline and grow upward
- **WHEN** study `a` is selected and the user selects the "Simulator settings" entry
- **THEN** the settings editor opens in the studies panel directly above the entry, the study list above it becomes shorter, the config panel still shows study `a`'s editors, and `a` is still shown as selected

#### Scenario: Toggle closes the settings
- **WHEN** the settings editor is open and the user selects the "Simulator settings" entry again
- **THEN** the editor closes and the study list regains the height

#### Scenario: Selecting a study keeps the settings open
- **WHEN** the settings editor is open and the user selects study `b`
- **THEN** the config panel shows study `b`'s editors and the settings editor stays open

#### Scenario: Editor height is capped
- **WHEN** the settings have more solver options than fit in 60% of the studies panel's height
- **THEN** the editor scrolls within itself, and at least two study rows remain visible above it and the study list still scrolls

#### Scenario: Collapsing the panel keeps the settings state
- **WHEN** the settings editor is open with an unsaved edit and the user collapses and then expands the studies panel
- **THEN** the editor is shown open again with the edit intact and the unsaved-changes indicator still shown

#### Scenario: Editor fits the minimum panel width
- **WHEN** the studies panel is at its 160 px minimum width and the settings editor is open with solver options
- **THEN** the compatibility picker, the "Whole netlist (a)" checkbox and every option's name, value and remove control can be read and used without scrolling horizontally

#### Scenario: Entry pinned to the bottom of the studies panel
- **WHEN** a project config with three studies is open
- **THEN** the "Simulator settings" entry is shown at the bottom edge of the studies panel, below the last study, with empty space between them when the panel is taller than the list

#### Scenario: Entry stays visible while the list scrolls
- **WHEN** a config has more studies than fit in the studies panel and the user scrolls the study list
- **THEN** the studies scroll and the "Simulator settings" entry stays in place at the bottom of the panel

#### Scenario: Set PSpice compatibility
- **WHEN** the user opens "Simulator settings", picks PSpice, ticks "Whole netlist (a)" and saves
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
- **WHEN** the user opens "Simulator settings" and chooses "Run all"
- **THEN** every runnable study runs and the settings entry shows no run status
