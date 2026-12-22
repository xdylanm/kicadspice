## Context

- `docs/usage.md` has 24 headings, the top-level ones in the order the features were added. Prerequisites, Study Configuration, Current Probes, Project layout, Exporting the Netlist, and so on through Web UI, `kicadspice ui` and the agent section.
- The web UI workflow is one long numbered list (steps 1–8, with sub-paragraphs).
- Only four intra-guide links exist. `kicad_plugin/plugin.py`'s help text names the section "KiCad plugin".
- The README opens with the design principles, and is also the PyPI long description.

## Goals / Non-Goals

**Goals:**
- the structure from #152;
- the new install, overview and quick-start content;
- a test that keeps links and the contents list honest.

**Non-Goals:**
- rewriting the reference text for style;
- changes to `docs/api.md` beyond link fixes;
- enforcing the minimum KiCad version in code (a #95 matrix item);
- the config format version and schema (#151), which document themselves in their own change.

## Decisions

- **Move, then add:** the restructure is done in separate commits so that review is practical:
  1. move sections and change heading levels only, with no text edits beyond link targets;
  2. turn the web UI's numbered list into subsections;
  3. add the overview, installation and quick start;
  4. update the README and the version wording.

  A move-only commit reviews well with `git diff --color-moved`.
- **Heading levels:** the seven top-level sections are `##` headings under the `# Usage` title. Former `##` sections become `###`, and former `###` become `####`. The title becomes "kicadspice user guide".
- **Section names kept where the code refers to them:** "KiCad plugin" stays as it is, as a `###` under Installation.
- **Contents list:** hand-written, so it can skip deep headings and stay readable. It goes down to `###`. `tests/test_docs.py` checks that it lists exactly the `##` and `###` headings, in order.
  - *Alternative:* a generated contents list (GitHub's own outline button). Rejected because the button isn't visible in every renderer, and PyPI shows only the README.
- **Anchor rules:** the test turns headings into anchors the way GitHub does: lowercase, punctuation other than `-` and `_` removed, spaces turned into `-`, and `-1`, `-2` added to repeats. It checks every `](#…)` link in the guide and every `usage.md#…` link in `README.md`, `docs/api.md` and `kicad_plugin/README.md`.
- **Install commands:**
  - `uv tool install kicadspice` is the recommended way, with `pipx install kicadspice` and `pip install kicadspice` (in a venv) as alternatives. These work once 0.1.0 is on PyPI.
  - Until then, a one-line note gives the `git+https://github.com/xdylanm/kicadspice` form. The release change removes the note.
- **Windows facts:** the ngspice steps follow what CI does. Download `ngspice-47_64.7z` from the ngspice SourceForge files, extract it, and put `Spice64\bin` on `PATH`, where kicadspice prefers `ngspice_con`.
  - kicad-cli is in `<KiCad install>\bin\kicad-cli.exe`, `C:\Program Files\KiCad\<version>\bin` by default. It is not on `PATH`, so the guide says to set `KICAD_CLI`.
  - The Windows session or the user checks these paths on a Windows machine before the change is archived.
- **Quick start examples:** two test assets, copied into one folder out of a clone or a downloaded repository archive. Neither needs a model library.
  - **`tests/assets/bjt_inverter`** is a KiCad project (`.kicad_pro`) with a DC supply and a pulse input, using the built-in BJT model.
    1. The reader deletes the copy's `bjt_inverter.json`, opens the project with `kicadspice ui bjt_inverter.kicad_pro` (or the plugin), and exports the netlist.
    2. They create the config and build an `op` study, a `tran` study, and a sweep of a resistor value.
  - **`tests/assets/rc_lowpass`** covers `ac`: its shipped `rc_lowpass.json` drives `/in` with a harness AC source, and the reader runs its Bode study in the same UI.
    - The folder must keep `rc_lowpass.json`: without it the UI doesn't list the project, because it has no `.kicad_pro`.
    - `kicadspice serve --root <folder>` lists both projects. `kicadspice run rc_lowpass/rc_lowpass_sweep.json` then shows the command line.
  - *Alternative:* a dedicated `examples/` project, saved by KiCad 9, with all three study types. Cleaner, but it needs a new KiCad-saved project, so it is left as a follow-up.
- **README opening:** a short paragraph on what kicadspice does, the beta notice as a blockquote, a three-line install, and links to the guide. "Principles" and the development sections stay below, unchanged.

## Risks / Trade-offs

- [A large diff hides an accidental text change] → move-only commits, checked with `git diff --color-moved=dimmed-zebra`. The implementer confirms that the moved commit changes no lines outside headings and links.
- [Windows paths written from CI knowledge are wrong on a normal install] → they get a check on a Windows machine before the change is archived, recorded in tasks.
- [An `ac` study on `bjt_inverter` needs an AC source the schematic doesn't have] → the AC step uses `rc_lowpass`, whose config already has one.

## Open Questions

- Whether to add a dedicated `examples/` KiCad project for the quick start and the plugin. This can follow without changing this structure.
