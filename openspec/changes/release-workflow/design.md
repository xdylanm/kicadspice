## Context

The version is set only in `src/kicadspice/__init__.py`, and `pyproject.toml` reads it from there (hatch). `scripts/check_dist.py` builds the sdist and wheel into a temporary folder and checks them: `twine check --strict`, contents, metadata, and a fresh-venv install that runs `--version`, `schema` and `serve`. The CI `package` job runs it on every PR and push to `main`.

`CHANGELOG.md` follows Keep a Changelog with `## [0.1.0] - Unreleased`. The repository is still private, and has no environments, branch protection or PyPI project yet. Pull requests are merged by rebase, so `main` is linear.

## Goals / Non-Goals

**Goals:**
- One tag releases a version. The files published are the files checked.
- Mistakes are caught before anything is published.
- The publishing path can be tried on TestPyPI as often as needed.

**Non-Goals:**
- Changing the version automatically, or writing the changelog. The maintainer does both in a release-prep PR.
- Signing or SBOMs beyond what the publish action does by default. `pypa/gh-action-pypi-publish` makes PEP 740 attestations under trusted publishing, which is enough for now.
- Releasing from branches other than `main`, or pre-release tags (`v0.2.0rc1`). These can come later; the tag pattern only accepts `vX.Y.Z`.

## Decisions

**One workflow, two triggers.** `release.yml` runs on `push: tags: ['v*.*.*']` and on `workflow_dispatch`. Jobs:

```
check ─► build ─► publish-pypi ─► github-release   (tag)
          build ─► publish-testpypi                (dispatch)
```

- **`check`** (tag only): runs `scripts/release.py check --tag "$GITHUB_REF_NAME"`. Then it checks the tagged commit:
  - It must be an ancestor of `origin/main`: `git merge-base --is-ancestor`, with a full fetch.
  - The `CI` workflow must have a successful `push` run for that commit: `gh run list --workflow ci.yml --commit $SHA --event push --json conclusion`, with `actions: read`.

  The commit checks are shell. The version and changelog checks are Python, so they can be tested.
- **`build`:** on a dispatch, first rewrites `__version__` in the checkout to `X.Y.Z.dev<run_number>`, with `scripts/release.py dev-version`. The rewrite stays in the runner and is never committed. Then it runs `python -m build`, then `scripts/check_dist.py --dist dist`, and uploads `dist/` as an artifact. `run_number` increases with every run of the workflow, so each rehearsal has a new version and TestPyPI never refuses it as a duplicate.
- **`publish-pypi` / `publish-testpypi`:** download the artifact and use `pypa/gh-action-pypi-publish@release/v1`, with `id-token: write`. Each runs in a GitHub environment, `pypi` or `testpypi`, and the trusted publisher is registered for that environment. A required reviewer on `pypi` gives the owner one last "approve" click before a real upload, without slowing rehearsals.
- **`github-release`:** `gh release create "$TAG" dist/* --title "$TAG" --notes-file notes.md --verify-tag`. The notes come from `scripts/release.py notes X.Y.Z`. It runs after PyPI, so a GitHub release never points at a version PyPI doesn't have.

Least privilege: workflow-level `permissions: {}`. Each job asks only for what it needs: `contents: read` (plus `actions: read` for `check`); `id-token: write` for the publish jobs; `contents: write` for the release job.

**`scripts/release.py`, with tests.** Subcommands:
- `check --tag vX.Y.Z`: the tag matches `vX.Y.Z` and equals `v` + `__version__`. The changelog has `## [X.Y.Z] - YYYY-MM-DD` with a real date.
- `notes X.Y.Z`: prints that version's section, without its heading, up to the next `## [` heading or a link-reference block.
- `dev-version N`: rewrites `__version__ = "X.Y.Z"` to `"X.Y.Z.devN"` and prints the new version.

Each failure is one plain line ending in a non-zero exit, as in `check_dist.py`. The functions are importable, so `tests/test_release.py` tests them directly against small changelog and `__init__.py` texts.

**`check_dist.py --dist DIR`.** It skips the build and uses the files in `DIR`, which must hold exactly one `*.tar.gz` and one `*.whl`. Otherwise one check fails, naming what it found. `twine check`, the wheel, sdist and manifest checks, and the install check run unchanged. The wheel's expected version still comes from `source_version()`, which reads the checkout's `__init__.py`. On a dispatch that is the rewritten dev version, so the check still matches.

**Why rehearse on TestPyPI with a dev version.** The alternative was uploading `0.1.0` itself to TestPyPI. That works once, after which TestPyPI refuses the same file name forever. A `.devN` version is a valid PEP 440 pre-release, it sorts before `0.1.0`, and `pip` doesn't pick it up without `--pre`.

**Install notes.** `README.md` and `docs/usage.md` keep their "before the first PyPI release: `git+https`" notes until the release-prep PR, which also dates the changelog. The developer guide's Releasing checklist says so.

## Risks / Trade-offs

- [The repo is private while this is built] → The workflow can merge and its pure-Python parts are tested, but nothing can be published until the owner sets up the trusted publishers and environments. On a private repo, environments with required reviewers need a paid plan, so the reviewer step is added after going public. The rehearsal is the first real test of the YAML.
- [The `gh run list` check sees a CI run that is still in progress] → The check requires a `completed` and `success` conclusion. Otherwise it fails with "CI has not passed for <sha> yet; re-run this workflow once it has", and re-running the failed job is enough.
- [A tag pushed by mistake] → The checks stop most mistakes. Once a version is on PyPI it can be yanked, but its number can't be reused. The Releasing section says this, and the `pypi` environment's reviewer is the last guard.
- [`release/v1` is a moving branch of the publish action] → It is PyPA's documented reference. Dependabot (#172) watches it too.
