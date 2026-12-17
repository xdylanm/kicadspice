## ADDED Requirements

### Requirement: Parameter autocomplete in expression fields
In the config panel, every field whose value may be a SPICE brace expression SHALL offer the `.param` names in scope for the study while the user types a name inside braces. These fields are:
- in the Test harness sources section: a source's DC, AC magnitude and AC phase; each stimulus parameter; each PWL point's time and value;
- in the Parameters section: each setting value input (a part entry's `value`, `dc`, AC magnitude and AC phase, each param of a part or model entry, and a `.param` entry's value);
- in the Analysis section: `tstep`, `tstop` and `tstart` of a `tran` study, and `fstart` and `fstop` of an `ac` study;
- in the Sweep section: an axis's values list and each value cell of an axis with several targets.

No other field SHALL offer these suggestions, including fields that hold names (source names, nets, refs, models, setting and `.param` names, sweep column names), an `ac` study's point count, a sweep axis's `start`, `stop`, `step` and `num`, and simulator options.

**Names in scope.** The names offered SHALL be the names of the study's `.param` entries that are not blank, in the study's order, followed by the top-level `.param` definitions of the study's netlist (as the netlist information gives them for the study's sheet) whose names the study's entries do not already have, in netlist order. Names SHALL be compared case-insensitively and each SHALL be offered once, spelled as first found. Each suggestion SHALL show the name's value as a muted note: the value of the study's last `.param` entry with that name, otherwise the netlist's value. While the netlist is unavailable, only the study's entries SHALL be offered. In a `.param` entry's own value input, that entry's name SHALL NOT be offered.

**When the list shows.** The list SHALL be evaluated after each edit of the field's text. It SHALL show when all of these hold: the caret is inside an unclosed brace (the nearest `{` or `}` before the caret is a `{`); the text between the start of the partial name and the caret is empty or a name prefix (a letter or `_`, followed by letters, digits or `_`); the partial name is not empty or the character just before the caret is the `{`; and at least one name in scope starts with the partial name, compared case-insensitively. Otherwise the list SHALL be closed. Typing a character that cannot be part of a name (for example `*`, a space or `}`) SHALL therefore close it, and typing a name character after an operator (`{2*m`) SHALL open it again, filtered by that name. Moving the caret without editing, and leaving the field, SHALL close the list. Suggestions SHALL keep the order of the names in scope.

**Picking.** Picking a suggestion SHALL replace the whole name the caret is in or after (from its start to the end of the name characters following the caret) with the suggested name. When no `}` follows the replaced name before the next `{` or the end of the text, a `}` SHALL be inserted right after the name. The caret SHALL be placed right after the inserted name. The field's text SHALL change exactly as if the user had typed it, so the edit is an unsaved edit and the field's existing handling of the new text (including its validation highlights) applies.

**Keys.** While the list shows: ↓ and ↑ SHALL move the highlight through the suggestions, wrapping; Enter and Tab SHALL pick the highlighted suggestion and keep focus in the field; Escape SHALL close the list and leave the text unchanged, and SHALL have no other effect. With no suggestion highlighted, Enter and Tab SHALL close the list and act as they do without it. No suggestion SHALL be highlighted until the user moves the highlight with the keys or the pointer. A suggestion SHALL also be picked by clicking it. While the list is closed, the keys SHALL act as they do in the field without suggestions. The field SHALL be announced as a combo box whose expanded state follows the list, as the existing suggestion pickers are.

#### Scenario: Typing a brace offers the parameters
- **WHEN** a study has `.param` entries `n` = `1` and `m` = `2`, and the user types `{` in the DC input of a test harness source
- **THEN** a suggestion list opens under the input offering `n` and `m`, in that order, with the notes `1` and `2`

#### Scenario: Picking a parameter completes the expression
- **WHEN** the list offers `n` and `m` after `{` in the DC input, and the user presses ↓ then Enter
- **THEN** the DC input holds `{n}`, the caret is between `n` and `}`, the list is closed, and the source's DC is `{n}` as an unsaved edit

#### Scenario: Typing filters the suggestions
- **WHEN** a study has `.param` entries `n`, `m` and `R_base`, and the user types `{r` in a parameter grid value input
- **THEN** only `R_base` is offered

#### Scenario: A name after an operator
- **WHEN** the user has typed `{2*` in a stimulus parameter input, and then types `m`
- **THEN** the list is closed after `*` and opens after `m` offering `m`; picking it gives `{2*m}`

#### Scenario: Caret in the middle of an expression
- **WHEN** a field holds `{n*2}` and the user places the caret after `n`, deletes it, types `m` and picks `m`
- **THEN** the field holds `{m*2}`, with no second `}`, and the caret is after `m`

#### Scenario: Escape closes without changing the text
- **WHEN** the list is open after `{` in the `tstop` input and the user presses Escape
- **THEN** the list closes and the input still holds `{`

#### Scenario: Netlist parameters are offered
- **WHEN** a study has a `.param` entry `n` = `5`, its netlist defines top-level `.param n=2 R_base=10k`, and the user types `{` in a sweep axis's values list
- **THEN** the list offers `n` with the note `5`, then `R_base` with the note `10k`

#### Scenario: A .param value does not offer itself
- **WHEN** a study has `.param` entries `n` and `m`, and the user types `{` in the value input of `m`
- **THEN** only `n` is offered

#### Scenario: Fields that do not take expressions
- **WHEN** a study has `.param` entries `n` and `m`, and the user types `{` in a source's name, a net picker, a sweep axis's `start`, or a simulator option value
- **THEN** no parameter suggestions are shown

#### Scenario: Nothing in scope
- **WHEN** a study has no `.param` entries, its netlist defines none, and the user types `{` in a DC input
- **THEN** no suggestion list is shown
