## Why

0.1.0 will be published to PyPI (#95, "Packaging and versioning"). The package isn't ready for that yet:
- The version is `0.1` in two places that can drift.
- The author entry has a placeholder email.
- There is no `LICENSE` file, and the vendored Vue, uPlot and Material Symbols ship without their license texts.
- Nothing checks that a built wheel installs and runs outside the repository, so missing package data (static files, vendored assets) would only show up after release.

## What Changes

- **Version 0.1.0 in one place:** `kicadspice/__init__.py` holds `__version__`, and the build reads it from there (a dynamic version in `pyproject.toml`). `kicadspice --version` and the installed metadata always agree.
- **Metadata:**
  - The author is `xdylanm` with no email. Contact is through the project's GitHub Issues URL, so no personal address is published.
  - The license is the SPDX expression `MIT` with a `LICENSE` file (MIT, "Copyright (c) 2026 xdylanm").
  - The project URLs are Homepage, Source, Issues, Documentation (the usage guide) and Changelog.
  - The classifier becomes `Development Status :: 4 - Beta`, and the description says what the package does.
- **Third-party notices:** the full license texts of Vue (MIT), uPlot (MIT) and Material Symbols (Apache-2.0) sit next to the vendored files and in the wheel's license files, and `vendor/VERSION.txt` points to them. The texts are taken from the upstream repositories at the pinned versions.
- **sdist contents:** an explicit list of the source, tests, docs, `README.md`, `LICENSE` and `CHANGELOG.md`, so local folders such as `.claude/` or `openspec/` never end up in a release.
- **CHANGELOG.md:** in Keep a Changelog format, with a 0.1.0 entry that summarizes what the first release offers. Its date is set when the release is tagged.
- **Clean-install check in CI:** a new `package` job does the following:
  - builds the sdist and wheel and runs `twine check`;
  - checks that the wheel holds the static UI files, the vendored assets and the license files;
  - installs the wheel into a fresh venv outside the repository, then runs `kicadspice --version` and starts `kicadspice serve` to fetch the page and a vendored asset.

  The same check runs locally through a script. This covers #95's "Clean-install check".

## Capabilities

### New Capabilities

- `packaging`: what a built kicadspice distribution contains and declares (version, metadata, license and notices, changelog), and the CI check that it installs and runs outside the repository.

### Modified Capabilities

None. The new CI job is part of `packaging`, and the existing `ci-merge-gate` requirements are unchanged.

## Impact

- `pyproject.toml`: dynamic version, PEP 639 license fields, authors, URLs, classifiers, and the sdist include list. This requires hatchling 1.27 or later.
- `src/kicadspice/__init__.py`: `0.1.0`.
- New files: `LICENSE`, `CHANGELOG.md`, `src/kicadspice/web/static/vendor/LICENSES/` (three texts), and a dist-check script.
- `src/kicadspice/web/static/vendor/VERSION.txt`: points to the license texts.
- `.github/workflows/ci.yml`: a new `package` job. Add it to the required checks in #95's branch-protection note.
- Docs: `scripts/check_dist.py` documents itself (its docstring and `--help`). The docs restructure (#152) moves the README's development notes into a new `docs/developers.md`, and whichever of the two changes merges second adds a short "Checking a distribution" section there. This change doesn't edit the README.
- Tests: version agreement, and a metadata check that the dist-check script can also run.
- No runtime behavior changes.
- Not in this change: the release workflow (tag, PyPI trusted publishing, GitHub release), which is a later change that builds on this one, and the usage guide and the README's user-facing text, which the docs restructure (#152) changes.
