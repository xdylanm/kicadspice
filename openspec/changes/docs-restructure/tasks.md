## 1. Links test

- [x] 1.1 Add `tests/test_docs.py`, covering GitHub anchors for the guide's headings, and every link between `README.md`, `docs/usage.md`, `docs/api.md`, `docs/design.md`, `docs/developers.md` and `kicad_plugin/README.md` (relative or full GitHub URLs; a missing doc is skipped until it exists); verify it passes on the current docs and fails, naming the link, when a link is broken by hand.

## 2. Move sections (move-only commit)

- [x] 2.1 Reorder `docs/usage.md` into the seven top-level sections from the spec, moving existing text only and adjusting heading levels and link targets: Prerequisites, the plugin and Project layout under Installation; the configuration subsections in UI order under Study Configuration and Batch Execution; `serve`, `ui`, the launcher troubleshooting, "Editing and running sweeps in the web UI" and the plotting text under Web UI; the agent section as Agentic Interface (MCP). Verify with `git diff --color-moved` that only headings and link targets changed, and that the links test passes.
- [x] 2.2 Commit the move on its own.

## 3. Web UI workflow subsections

- [x] 3.1 Turn the web UI's numbered steps into `####` subsections with short titles, keeping their text, and put the traces and plotting material in one subsection; verify that no paragraph is lost (compare word counts of the section before and after) and that the links test passes.

## 4. New content

- [x] 4.1 Add Contents (down to `###`) and extend the docs test to check that it matches the `##`/`###` headings in order; verify the test passes.
- [x] 4.2 Write the Overview (ways to run, boundaries as in the spec).
- [x] 4.3 Write the Installation requirements and install steps for Linux and Windows (kicadspice, ngspice 47, kicad-cli with `KICAD_CLI`, per-version path variables), with the pre-release `git+https` note; verify the Linux commands in a fresh venv and record the Windows paths to be checked.
- [x] 4.4 Fix "Study Configuration" to list `op`, `tran` and `ac` and say more will follow; verify by reading.
- [x] 4.5 Write the Quick start on `tests/assets/bjt_inverter` (op, tran, sweep built in the UI) and `tests/assets/rc_lowpass` (its shipped Bode study, then `kicadspice run rc_lowpass_sweep.json`) as in the design; verify by following it in a scratch copy, outside the repository, with the installed `kicadspice`.

## 5. README and versions

- [x] 5.1 Move the README's "Principles" into `docs/design.md` and "Continuous integration" with "Testing KiCad versions" into `docs/developers.md` (move-only commit); verify with `git diff --color-moved` and a script that the principle lines are identical, and that the links test passes.
- [x] 5.2 Rewrite `README.md` as the brief overview (summary, beta notice, install, Documentation list with full GitHub URLs); verify the links test checks every README link.
- [x] 5.3 Point `openspec/config.yaml`, `.github/agents/implement-from-spec.agent.md`, `.github/agents/review-implementation.agent.md`, the `kicad` marker help in `pyproject.toml` and the `tests/test_workflows.py` docstring at the new documents; verify with `git grep -n "README"` that nothing still points at a section the README no longer has.
- [ ] 5.4 If the package-metadata change has merged, rebase and add a "Checking a distribution" section on `scripts/check_dist.py` to `docs/developers.md`, and verify its command runs; otherwise note in the PR that the package-metadata change adds it.
- [x] 5.5 Replace "KiCad 8" with "KiCad 9" in the guide, `kicad_plugin/README.md` and the two `kicad.py` messages, and update `tests/test_sheets.py`; verify with `grep -rn "KiCad 8"` that only historical references remain (such as saving a KiCad 6 project in a newer KiCad).

## 6. Verification

- [x] 6.1 Check the Windows install paths and steps on a Windows machine (user or the Windows session), and fix any difference. (Checked by the user on Windows: the ngspice archive extracts to `Spice64\bin` with `ngspice_con`, and kicad-cli is in the documented folders. `uv tool install` works; `pipx` untested.)
- [x] 6.2 Run the full test suite and verify it passes.
