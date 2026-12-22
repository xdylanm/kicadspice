## 1. Version and metadata

- [x] 1.1 Set `__version__ = "0.1.0"` in `src/kicadspice/__init__.py` and make `pyproject.toml` read it (`dynamic = ["version"]`, `[tool.hatch.version]`, `hatchling>=1.27`); add a test that `pyproject.toml` has no static version and points at that file, and verify `kicadspice --version` prints `kicadspice 0.1.0`.
- [x] 1.2 Update the metadata: `license = "MIT"`, `license-files`, `authors = [{ name = "xdylanm" }]`, the Homepage/Source/Issues/Documentation/Changelog URLs, the Beta classifier, Python 3.13 and 3.14 classifiers, and a description; remove the `License ::` classifier. Verify by building a wheel and reading its `METADATA`.
- [x] 1.3 Add `LICENSE` (the standard MIT text, "Copyright (c) 2026 xdylanm") and verify it appears in the wheel's license files.

## 2. Third-party notices

- [x] 2.1 Add `src/kicadspice/web/static/vendor/LICENSES/vue.txt`, `uplot.txt` and `material-symbols.txt`, with the license texts taken from upstream at the pinned versions (Vue 3.5.13 and uPlot 1.6.32 from their npm packages, Material Symbols from `google/material-design-icons`), each headed by the asset, its version and its source URL. Verify each text against its source.
- [x] 2.2 Add a `License file:` line for each asset to `vendor/VERSION.txt`, and add the texts to `license-files`; verify they appear in the wheel's license files.

## 3. Distribution contents and check

- [x] 3.1 Add the explicit sdist include list, and verify that an sdist built in this worktree has no `.claude/`, `.venv/` or `openspec/` entries.
- [x] 3.2 Add `build` and `twine` to the `dev` extra, and write `scripts/check_dist.py` as described in the design (build, `twine check`, wheel contents against the source static files and the `VERSION.txt` license files, fresh-venv install, `--version`, and `serve` serving `/` and a vendored asset, with a timeout and cleanup). Verify it passes locally, and that it fails naming the file when a static file is excluded from the wheel (try it, then revert).
- [x] 3.3 Add the `package` job to `.github/workflows/ci.yml` running the script, and verify the workflow file parses.

## 4. Changelog and docs

- [x] 4.1 Add `CHANGELOG.md` (Keep a Changelog, `## [0.1.0] - Unreleased`) summarizing the first release's features by area, taken from `openspec/specs/`; verify every summary line matches a shipped capability.
- [x] 4.2 Give `scripts/check_dist.py` a docstring and `--help` that say what it checks and how to run it; if `docs/developers.md` exists on `main` when this change is archived (the docs restructure merged first), rebase and add a short "Checking a distribution" section there; verify `python scripts/check_dist.py --help`.

## 5. Verification

- [x] 5.1 Run the full test suite and verify it passes.
