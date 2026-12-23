## Why

kicadspice 0.1.0 is ready to publish apart from the release itself (#95). Building, checking and uploading the package by hand is easy to get wrong: a tag that doesn't match `__version__`, an undated changelog, or files uploaded that the distribution check never saw. A release should take one tag, so that what reaches PyPI is exactly what was checked.

## What Changes

- **A release workflow** (`.github/workflows/release.yml`), started by pushing a tag `vX.Y.Z`. It:
  - refuses to publish unless:
    - the tag matches the package version;
    - `CHANGELOG.md` has a dated entry for that version;
    - the tagged commit is on `main`;
    - CI passed for that commit.
  - builds the sdist and wheel once, and runs the distribution check on those same files;
  - publishes them to PyPI through trusted publishing, with no stored token;
  - creates a GitHub release named for the tag, with that version's changelog section as notes and the files attached.
- **A rehearsal run** (started by hand). It builds the current `main` as a dev version (`X.Y.Z.devN`), checks it, and publishes it to TestPyPI. That tries the whole publishing path without a real release, and can be repeated.
- **`scripts/check_dist.py --dist DIR`** checks already-built files instead of building its own. This is how the release checks the files it uploads.
- **`scripts/release.py`** holds the release checks and the release-notes extraction. It is plain Python with tests, not shell inside the workflow.
- **The developer guide gains a "Releasing" section:**
  - the one-time PyPI and TestPyPI trusted-publisher setup, and the GitHub `pypi` and `testpypi` environments;
  - the release-prep PR: date the changelog, and remove the pre-release `git+https` install notes;
  - tagging, and what to do if a run fails.

The pre-release install notes stay until the release-prep PR. Removing them now would leave the README pointing at a package that isn't on PyPI yet.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `packaging`: adds requirements for the release workflow, its rehearsal on TestPyPI, and checking pre-built files.

## Impact

- **New:** `.github/workflows/release.yml`, `scripts/release.py`, `tests/test_release.py`.
- **Changed:** `scripts/check_dist.py` (`--dist`), `docs/developers.md` (Releasing), `CHANGELOG.md` (Packaging entry).
- **Outside the repo, done by the owner:**
  - register the trusted publishers on PyPI and TestPyPI;
  - create the `pypi` and `testpypi` environments, ideally with a required reviewer on `pypi`.
  
  The workflow can merge before that. A run then fails at the publish step with PyPI's own error.
- **No change** to the package, the CI workflow or the merge gate.
