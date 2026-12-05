## ADDED Requirements

### Requirement: Copy probes between studies
The UI SHALL offer a "Copy probes from…" action in the Probes section of an `op`, `tran` or `ac` study. It SHALL list the other studies that have at least one voltage or current probe, each with its probe count. Choosing one SHALL append that study's voltage probes to the current study's voltage probes, then its current probes to the current study's current probes, in the order they appear there. Probes the current study already has of the same kind SHALL be skipped, compared case-insensitively. The copy SHALL be an unsaved edit, SHALL NOT ask the user anything, and SHALL leave no link to the source study. The action SHALL NOT be offered when no other study has probes.

#### Scenario: Copy into a study with no probes
- **WHEN** study `a` probes voltages `/IN` and `/OUT` and current `R1`, study `b` has no probes, and the user copies probes from `a` into `b`
- **THEN** `b` probes voltages `/IN` and `/OUT` and current `R1`, the UI shows unsaved edits, and removing a probe from `b` does not change `a`

#### Scenario: Probes already present are skipped
- **WHEN** the current study probes voltage `/out`, and the user copies from a study probing voltages `/IN` and `/OUT`
- **THEN** the current study probes `/out` and `/IN`, in that order, and no choice is asked

#### Scenario: Kinds are kept apart
- **WHEN** the current study probes voltage `R1`, and the user copies from a study probing current `R1`
- **THEN** the current study probes voltage `R1` and current `R1`

#### Scenario: No study to copy from
- **WHEN** no other study in the config has a probe
- **THEN** the Probes section offers no "Copy probes from…" action

### Requirement: Copy parameters between studies
The UI SHALL offer a "Copy parameters from…" action in the Parameters section of an `op`, `tran` or `ac` study. It SHALL list the other studies that have at least one parameter entry with a non-empty `ref`, `model` or `param`, each with the count of those entries. Choosing one SHALL merge copies of those entries into the current study as an unsaved edit. Each entry SHALL be copied by value, including its `value`, `params`, `dc` and `ac`, and SHALL keep no link to the source study. Entries whose `ref`, `model` and `param` are all empty SHALL NOT be copied.

Two entries SHALL clash when both are component entries with the same `ref`, both are model entries with the same `model`, or both are `.param` entries with the same `param`, compared case-insensitively. Copied entries that clash with none of the current study's entries SHALL be appended in their order in the source study. When one or more copied entries clash, the UI SHALL ask the user once for that copy to choose **Skip** (keep the existing entry and do not copy the clashing one) or **Overwrite** (replace the existing entry, in its position, with the copy). Cancelling the choice SHALL leave the study unchanged. The action SHALL NOT be offered when no other study has such an entry.

#### Scenario: Copy into a study with no parameters
- **WHEN** study `a` has entries for `R1` (`value` `47k`), model `__RV1` (`position` `0.2`) and `.param` `R_base` (`10k`), study `b` has none, and the user copies parameters from `a` into `b`
- **THEN** `b` has the same three entries in the same order, the UI shows unsaved edits, and editing them does not change `a`

#### Scenario: Merge without clashes
- **WHEN** the current study has an entry for `R2`, and the user copies from a study with entries for `R1` and `C1`
- **THEN** the current study has `R2`, `R1` and `C1`, and no choice is asked

#### Scenario: Clash skipped
- **WHEN** the current study has `R1` with `value` `1k`, and the user copies from a study with `r1` (`value` `47k`) and `C1`, and chooses Skip
- **THEN** the current study keeps `R1` with `1k` and receives `C1`

#### Scenario: Clash overwritten
- **WHEN** the current study has entries `R2` then `R1` (`value` `1k`), and the user copies from a study with `R1` (`value` `47k`, `params` `{"tc1": "0.01"}`) and chooses Overwrite
- **THEN** the current study has `R2` then `R1` with `value` `47k` and `params` `{"tc1": "0.01"}`, and nothing else from its old `R1` entry

#### Scenario: Different kinds of entry do not clash
- **WHEN** the current study has a `.param` entry `R1`, and the user copies from a study with a component entry for `R1`
- **THEN** both entries are present and no choice is asked

#### Scenario: Cancel
- **WHEN** the user cancels the clash choice
- **THEN** the current study's parameters are unchanged

#### Scenario: Unnamed entries are not copied
- **WHEN** the source study has an entry for `R1` and a new entry whose `ref` is still empty
- **THEN** the picker counts that study as having 1 entry, and copying from it adds only `R1`

### Requirement: Copy clash prompt
A clash choice for a copy of sources or parameters SHALL appear in the section being copied into. At most one clash choice SHALL be open at a time. Starting another copy, in any section, or selecting another study SHALL dismiss an open choice and leave the study it belonged to unchanged.

#### Scenario: Prompt shows in its own section
- **WHEN** copying parameters from another study finds a clash
- **THEN** the Skip / Overwrite / Cancel choice appears in the Parameters section, not in the Test harness sources section

#### Scenario: A new copy replaces an open prompt
- **WHEN** a clash choice for copied sources is open and the user starts copying parameters
- **THEN** the sources choice is dismissed, the current study's sources are unchanged, and the parameter copy proceeds

#### Scenario: Switching study dismisses the prompt
- **WHEN** a clash choice is open and the user selects another study
- **THEN** the choice is dismissed and the first study is unchanged
