## Context

The project is a Python >=3.13 package tested with pytest (`tests/`). There is no CI today. `main` is the integration branch and features use `feat/*` branches. Dependencies: `yaml2plot` (on PyPI, declared), `netlistmod` (imported by `cli.py`; currently installed editable from a local sibling and not declared, but now published on PyPI at 0.5.0), and the `ngspice` binary. Simulation tests in `tests/test_harness.py` already skip when `ngspice` or `~/Source/openjellybean/jellybean.lib` is missing; `test_ngspice.py` uses fake executables.

## Goals / Non-Goals

**Goals:**
- Every PR to `main` runs the test suite automatically.
- Every PR shows a pass/fail check, and changes are merged to `main` only on green (by convention).
- CI is reproducible on a clean runner.

**Non-Goals:**
- Running the simulation tests that need `openjellybean` in CI (they skip).
- Enforcing the gate with branch protection (deferred until the repo is public).
- Linting, type-checking (mypy), coverage thresholds, release automation, multi-OS/matrix builds.

## Decisions

- **GitHub Actions**, single workflow `ci.yml`, one job `test` on `ubuntu-latest`. The repo is hosted on GitHub; no extra service needed. Triggers: `pull_request` (branches: main) and `push` (branches: main). A stable job name (`test`) is what branch protection will require later.
- **Python 3.13** via `actions/setup-python`, with pip caching. No matrix: `requires-python` is `>=3.13` and only one version is supported in practice.
- **ngspice** installed with `apt-get install ngspice` so any non-skipped runner tests have the binary.
- **netlistmod**: declare `netlistmod>=0.5.0` in `pyproject.toml` `dependencies`. CI then gets it from PyPI via the normal install, with no sibling checkout or token. Developers with the old editable sibling install should reinstall from PyPI to verify the declared dependency resolves.
- **Install**: `pip install -e ".[dev]"`, then `pytest`.
- **Branch protection (deferred)**: the repo is private and GitHub does not enforce branch protection for private repos on the free plan. Once the repo is public, enable a ruleset on `main`: require a pull request, require status check `test`, require branch up to date, block force and direct pushes, no admin bypass. Until then the gate is a convention documented in the README and `openspec/config.yaml`.
- **Process**: the source-control convention in `openspec/config.yaml` and the docs state that features land through a PR with green CI, noting it is not yet enforced.

## Risks / Trade-offs

- Skipped simulation tests mean CI does not cover real ngspice+library runs → mitigated by developers still running them locally; revisit by vendoring a minimal model library for tests.
- The gate is unenforced until protection is enabled, so a red or skipped check can still be merged by mistake → mitigated by the documented convention; enable protection when the repo is public.
- The first CI run may expose tests that currently pass only on the author's machine → fix in this change.

## Open Questions

- Enable branch protection on `main` when the repo goes public (follow-up change).
