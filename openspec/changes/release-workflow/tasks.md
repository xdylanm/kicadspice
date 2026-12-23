## 1. Release helper

- [ ] 1.1 Add `scripts/release.py` with importable functions and the subcommands `check --tag`, `notes VERSION` and `dev-version N`, as in design.md. Version and tag patterns: `X.Y.Z` with no leading zeros, and tag `vX.Y.Z`. Each error is one line, with exit 1.
- [ ] 1.2 Add `tests/test_release.py`. Cover:
  - a matching tag and dated entry pass;
  - a tag/version mismatch;
  - a malformed tag;
  - an undated ("Unreleased") or missing entry;
  - an invalid date;
  - notes extraction: middle section, last section, link-reference block, missing version;
  - `dev-version` rewriting only `__version__` and printing the new version, on a copy of `__init__.py`.

## 2. Distribution check

- [ ] 2.1 Add `--dist DIR` to `scripts/check_dist.py`. Use the given files instead of building. Fail one check naming what was found unless there is exactly one sdist and one wheel. Update its module docstring.
- [ ] 2.2 Test `--dist` against a folder with two wheels, and an empty one: it fails with a clear message, without building or needing the network. Run the full check once by hand with `--dist` on files from `python -m build`.

## 3. Workflow

- [ ] 3.1 Add `.github/workflows/release.yml` with the triggers, jobs, environments and least-privilege permissions in design.md. Pin actions to the same majors as `ci.yml`, plus `pypa/gh-action-pypi-publish@release/v1`.
- [ ] 3.2 Validate the YAML: it parses, and `actionlint` passes if it is available locally. Don't install it into the dev venv. Check by reading that a dispatch never reaches `publish-pypi` or `github-release`, and a tag never reaches `publish-testpypi`.

## 4. Docs

- [ ] 4.1 Add a "Releasing" section to `docs/developers.md`:
  - the one-time setup: trusted publishers on PyPI and TestPyPI (owner, repo, workflow `release.yml`, environment `pypi` or `testpypi`), and the GitHub environments, with a required reviewer on `pypi` once the repo is public;
  - the rehearsal;
  - the release-prep PR: date the CHANGELOG entry, and remove the `git+https` notes from `README.md` and `docs/usage.md`;
  - tagging (`git tag v0.1.0 && git push origin v0.1.0`);
  - what each failure means, and that a published version can be yanked but not reused.
- [ ] 4.2 Mention `--dist` where `docs/developers.md` describes `check_dist.py`.
- [ ] 4.3 `CHANGELOG.md`: add to the 0.1.0 Packaging entry that releases are published from a tag by a workflow, with the files the distribution check passed.

## 5. Verify

- [ ] 5.1 Run `tests/test_release.py`, `tests/test_docs.py`, `tests/test_version.py`, and the full suite (3 parallel parts).
- [ ] 5.2 `openspec validate release-workflow --strict`.
