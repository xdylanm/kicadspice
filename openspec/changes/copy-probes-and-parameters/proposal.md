## Why

Setting up a new study often means re-entering the probes and parameter overrides of one that already exists. Sources already have a "Copy sources from…" action. Probes (#16) and parameters (#53) have nothing like it, so the user retypes them chip by chip and row by row. Both issues ask for the same thing, so they are done together, with one copy control the three sections share. This lands before the config panel layout work (#43), so that work places one control and not three different ones.

## What Changes

- Add a **Copy probes from…** action to the Probes section of an `op`, `tran` or `ac` study. It lists the other studies that have at least one probe. Choosing one appends that study's voltage and current probes that the current study lacks, in order, compared case-insensitively. Nothing is asked, because a probe is only a name and two copies of it can't disagree.
- Add a **Copy parameters from…** action to the Parameters section. It lists the other studies with at least one named parameter entry. Choosing one appends copies of that study's entries by value. An entry clashes when it targets the same thing as an existing entry: the same `ref`, the same `model`, or the same `.param` name, compared case-insensitively. When entries clash, the UI asks once: **Skip** or **Overwrite** (replace in place), or the user cancels. There is no **Keep both**: two entries for one target would only override each other.
- Use one control and one clash prompt for sources, probes and parameters. The prompt appears in the section being copied into. Only one prompt is open at a time. Starting another copy or switching study dismisses it without changing anything.
- Copy sources keeps its current behavior, including Keep both.
- No server, API or config format changes. Copies are unsaved edits, like any other edit.

## Capabilities

### New Capabilities
<!-- none -->

### Modified Capabilities
- `web-ui`: adds requirements for copying probes and parameters between studies, and one for where a copy's clash prompt appears and when it is dismissed, shared with the existing copy-sources requirement. That requirement's text stays as it is.

## Impact

- `src/kicadspice/web/static/editors.js`: copy logic for probes and parameters, generalized from the copy-sources code; a shared copy-picker component.
- `src/kicadspice/web/static/app.js`: the template uses the shared picker and prompt in the Probes, Parameters and Test harness sources sections.
- `src/kicadspice/web/static/app.css`: minor styling for the picker row and the prompt placement.
- `tests/test_web.py`: tests for the copy rules.
- `docs/usage.md`: the web UI section mentions the new copy actions.
