## 1. CI workflow

- [x] 1.1 Create `.github/workflows/ci.yml` with job `test` (ubuntu-latest, Python 3.13, pip cache), triggered on `pull_request` to `main` and `push` to `main`
- [x] 1.2 Add steps: install `ngspice` via apt, `pip install -e ".[dev]"`, run `pytest`
- [x] 1.3 Add `"netlistmod>=0.5.0"` to `dependencies` in `pyproject.toml`; in the local venv, reinstall from PyPI (replacing the editable sibling install) and confirm tests still pass

## 2. Verify on a clean runner

- [x] 2.1 Push the workflow on a branch, open a PR, and fix any tests that fail only because of the clean environment (confirm external-library tests skip)
- [ ] 2.2 Confirm a deliberately failing test turns the check red, then revert it

## 3. Documentation

- [x] 3.1 Document the CI gate (what runs, how to reproduce locally with `pytest`) in `README.md` or `docs/`
- [x] 3.2 Update the README reference to `netlistmod (../netlistmod)` to point to PyPI
- [x] 3.3 Update the source-control convention in `openspec/config.yaml` to say features merge to `main` only via a PR with passing CI
- [x] 3.4 Correct the README sentence that says `main` is protected, and drop "(no direct pushes)" from the `openspec/config.yaml` convention, so both state that merging on green CI is a convention until branch protection is enabled
