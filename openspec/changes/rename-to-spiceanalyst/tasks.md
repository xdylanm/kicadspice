## 1. Move and sweep

- [x] 1.1 On branch `feat/rename-to-spiceanalyst`, `git mv` `src/kicadspice` to `src/spiceanalyst` and the plugin icons to `spiceanalyst-*.png`; verify `git status` shows only renames, and commit
- [x] 1.2 Replace the name in its three spellings in all tracked text files except `openspec/`, the 0.1.0 changelog entry and vendored files, including `pyproject.toml`, `plugin.json`, workflows, issue templates and `.claude/agents`; verify `git grep -i kicadspice` lists only the exceptions
- [x] 1.3 Read the sweep's diff for text that no longer reads right (line wraps, sorted imports, "a"/"an", the CLI's "KiCad SPICE utilities" heading) and for lengths or anchors that depend on the name, such as `#opening-the-ui-for-a-project-...`; verify the usage guide's links resolve
- [x] 1.4 Reinstall the development environment (`pip install -e ".[dev]"`) and verify `spiceanalyst --version` runs and the full test suite passes with ngspice 47

## 2. Behavior

- [x] 2.1 Verify the schema's `$id`, `SCHEMA_URL_PREFIX`, docs and test configs all use the URL under `xdylanm/spiceanalyst`, with the existing schema tests passing and no reference to the old URL left
- [x] 2.2 Add a test that `KICADSPICE_*` variables are ignored, and verify it passes
- [x] 2.3 Set the version to 0.2.0 and add `keywords` naming KiCad, ngspice and SPICE to `pyproject.toml`; verify `scripts/check_dist.py` passes and extend it to fail when the wheel has a `kicadspice` command or package

## 3. Final kicadspice release

- [x] 3.1 Add `compat/kicadspice/` (0.1.1, no dependencies, README, one module and the command); verify a test runs it with and without arguments and checks the message and exit status 1
- [x] 3.2 Build it, run `twine check`, and install the wheel in a fresh environment; verify `kicadspice ui x` prints the message, and that the `spiceanalyst` sdist does not contain `compat/`

## 4. Documentation and specs

- [x] 4.1 Add the 0.2.0 changelog entry (Unreleased) and an "Upgrading from kicadspice" section in `docs/usage.md`; verify they cover every step in the "Upgrade notes" requirement
- [x] 4.2 Update "Releasing" in `docs/developers.md` with the new publisher settings and the one-time upload of `kicadspice` 0.1.1; verify its commands against `scripts/release.py`
- [x] 4.3 Sweep the name in `openspec/specs/`, headings and purposes included, as its own commit; verify `openspec validate --all --strict` reports nothing new (two specs already had a placeholder Purpose) and no old name remains except where a delta puts it

## 5. Integration

- [x] 5.1 Start the web UI and verify the title, the page's own requests (renamed headers), a study run, and a saved layout after a reload
- [ ] 5.2 Install the plugin in KiCad 9, 10 and 11 and verify the button opens the UI in each
- [x] 5.3 Connect an agent to `spiceanalyst mcp` and verify it lists projects and runs a study
- [ ] 5.4 Open the pull request and verify CI passes on Linux and Windows

## 6. Release (maintainer)

- [ ] 6.1 Merge, rename the GitHub repository and update its description; verify an old link redirects and `git fetch` works with the updated remote
- [ ] 6.2 Check PyPI's trusted publisher (already set up) names repository `spiceanalyst`, add TestPyPI's, and run a rehearsal; verify `spiceanalyst 0.2.0.devN` installs from TestPyPI
- [ ] 6.3 Date the changelog entry and tag `v0.2.0`; verify a clean `uv tool install spiceanalyst` works
- [ ] 6.4 Upload `kicadspice` 0.1.1; verify `uv tool upgrade kicadspice` leads to the rename message
