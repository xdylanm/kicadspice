## Context

The project is a Python >=3.13 package tested with pytest (`tests/`). There is no CI today. `main` is the integration branch and features use `feat/*` branches. Dependencies: `yaml2plot` (on PyPI, declared), `netlistmod` (imported by `cli.py`; currently installed editable from a local sibling and not declared, but now published on PyPI at 0.5.0), and the `ngspice` binary. Simulation tests in `tests/test_harness.py` already skip when `ngspice` or `~/Source/openjellybean/jellybean.lib` is missing; `test_ngspice.py` uses fake executables.

## Goals / Non-Goals

**Goals:**
- Every PR to `main` runs the test suite automatically.
- Merging to `main` is blocked unless that check passes.
- CI is reproducible on a clean runner.

**Non-Goals:**
- Running the simulation tests that need `openjellybean` in CI (they skip).
- Linting, type-checking (mypy), coverage thresholds, release automation, multi-OS/matrix builds.

## Decisions

- **GitHub Actions**, single workflow `ci.yml`, one job `test` on `ubuntu-latest`. The repo is hosted on GitHub; no extra service needed. Triggers: `pull_request` (branches: main) and `push` (branches: main). A stable job name (`test`) is what branch protection requires.
- **Python 3.13** via `actions/setup-python`, with pip caching. No matrix: `requires-python` is `>=3.13` and only one version is supported in practice.
- **ngspice** installed with `apt-get install ngspice` so any non-skipped runner tests have the binary.
- **netlistmod**: declare `netlistmod>=0.5.0` in `pyproject.toml` `dependencies`. CI then gets it from PyPI via the normal install, with no sibling checkout or token. Developers with the old editable sibling install should reinstall from PyPI to verify the declared dependency resolves.
- **Install**: `pip install -e ".[dev]"`, then `pytest`.
- **Branch protection** via a ruleset/branch protection on `main`: require a pull request, require status check `test`, require branch up to date, block force pushes and direct pushes. It is a repo setting, applied once with `gh api` or the web UI by an admin, and documented. Admin bypass is left off so the gate is real for the owner too.
- **Process**: the source-control convention in `openspec/config.yaml` and the docs state that features land through a PR with green CI.

## Risks / Trade-offs

- Skipped simulation tests mean CI does not cover real ngspice+library runs → mitigated by developers still running them locally; revisit by vendoring a minimal model library for tests.
- Branch protection on a solo repo adds PR friction → accepted; it is the point of the change.
- The first CI run may expose tests that currently pass only on the author's machine → fix in this change.

## Open Questions

None.
