## Why

Feature branches (`feat/*`) are merged to `main` with no automated check. The repo has no CI workflow, so a feature can land with failing tests or an unimportable package. Every PR to `main` should run CI and be merged only on green so `main` stays green. Enforcement through branch protection is deferred until the repo is public.

## What Changes

- Add a GitHub Actions workflow (`.github/workflows/ci.yml`) that runs on pull requests targeting `main` (and on pushes to `main`), installs the package with dev extras, and runs `pytest`.
- Make the CI job's dependencies reproducible: declare `netlistmod>=0.5.0` (now published on PyPI) in `pyproject.toml`, replacing the undeclared local sibling checkout, and install `ngspice` on the runner.
- **Deferred:** enforce the gate with branch protection on `main` (require PR and the `test` check) once the repo is public; until then merging on green is a convention.
- Document the gate in the README/docs and update the source-control convention so new features always go through a PR.

## Capabilities

### New Capabilities
- `ci-merge-gate`: CI runs the test suite for every change proposed to `main`. Enforcing that `main` accepts only passing changes is deferred.

### Modified Capabilities

## Impact

- New: `.github/workflows/ci.yml`.
- `pyproject.toml` gains `netlistmod>=0.5.0`; the `README.md` reference to the local `../netlistmod` copy is updated; CI documentation in `README.md`/`docs/`.
- Tests that need `~/Source/openjellybean/jellybean.lib` already skip when it is absent, so they will be skipped in CI.
