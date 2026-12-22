## Context

- `pyproject.toml` uses hatchling with a static `version = "0.1"`, and `src/kicadspice/__init__.py` repeats `__version__ = "0.1"`, which `kicadspice --version` prints.
- The license is the legacy table form `{ text = "MIT" }` plus an OSI license classifier. There is no `LICENSE` file.
- The vendored web assets are in `src/kicadspice/web/static/vendor/`, listed in `VERSION.txt` with their versions and licenses but without the license texts. The Material Symbols paths are inlined in `icons.js`.
- CI installs the package editable (`pip install -e ".[dev]"`), so packaging mistakes are invisible to the test suite.
- Tests often run from source with `PYTHONPATH=src`, where an installed distribution's metadata may belong to a different checkout.

## Goals / Non-Goals

**Goals:** a wheel and sdist that are correct for PyPI, with every packaging mistake caught by CI before a release.

**Non-Goals:**
- Tagging, publishing and GitHub releases. A later release-workflow change builds on the `package` job.
- Changing runtime behavior.
- Windows packaging checks. The wheel is pure Python and the same on every platform, and the Windows jobs already exercise the code.

## Decisions

- **Version source:** `__init__.py` keeps a literal `__version__ = "0.1.0"`, and hatchling reads it (`dynamic = ["version"]`, `[tool.hatch.version] path = "src/kicadspice/__init__.py"`).
  - *Alternative:* `__version__` from `importlib.metadata`. Rejected because it reports the wrong version, or fails, when the code runs from source with `PYTHONPATH=src` while another checkout is installed, which is how this repository's tests and worktrees run.
  - A test checks that `pyproject.toml` declares the version dynamic from that file, so a static version can't come back.
- **License fields:** use PEP 639, with `license = "MIT"` and `license-files` covering `LICENSE` and the vendored license texts. Require `hatchling>=1.27`, and drop the `License ::` classifier, which PEP 639 deprecates alongside a license expression.
- **Author without email:** `authors = [{ name = "xdylanm" }]`, the standard PEP 621 form. Contact goes through the Issues URL.
  - *Alternative:* a GitHub noreply address. Rejected because it adds nothing that a public Issues link doesn't, and it needs the account's numeric id.
- **Notices layout:** `src/kicadspice/web/static/vendor/LICENSES/` holds `vue.txt`, `uplot.txt` and `material-symbols.txt`, each with a header naming the asset, its version and its upstream source. `VERSION.txt` gains a `License file:` line for each asset.
  - The texts are taken from the upstream repositories at the pinned versions: Vue 3.5.13, uPlot 1.6.32, and `google/material-design-icons`. They are not written from memory.
  - The server serves the folder like any other static file. That is harmless, and it keeps the notices with the files they cover.
- **sdist include list:** `[tool.hatch.build.targets.sdist] include = [...]`, an explicit list, so the sdist doesn't depend on which ignore files a builder reads. Worktrees under `.claude/` are excluded only via `.git/info/exclude`, which hatch doesn't read.
- **Dist check script:** `scripts/check_dist.py`, run by CI and locally. It:
  - builds into a temporary folder (`python -m build`) and runs `twine check`;
  - checks the wheel's file list against the static files in the source tree and the license-file list in `VERSION.txt`;
  - creates a fresh venv in a temporary folder and installs the wheel, then, from a folder outside the repository, runs `kicadspice --version` and `kicadspice serve --root <empty tmp> --port <free port>`;
  - fetches `/` and one vendored asset, then stops the server it started.

  `build` and `twine` join the `dev` extra, so the script works in the project venv.
  - *Alternative:* inline YAML steps. Rejected because they can't be run locally.
- **CI job:** `package`, on `ubuntu-latest`, with `actions/setup-python` set to the project's Python, running the script. It doesn't need ngspice or KiCad, so it's fast.
- **CHANGELOG:** in Keep a Changelog format, with the heading `## [0.1.0] - Unreleased`. The release change replaces "Unreleased" with the tag date. The entry groups the first release's features by area: studies and the CLI, the netlist export, the web UI, the launcher and the KiCad plugin, and the MCP server.

## Risks / Trade-offs

- [`twine check` or `build` aren't installed where the script runs] → They're in the `dev` extra, and the script names the missing tool and how to install it.
- [The `serve` smoke test hangs CI] → The script uses a timeout, waits for the port, and always stops the server it started.
- [A license text fetched from the wrong upstream version] → Each file's header records the source URL and version, so a reviewer can check it.

## Migration Plan

None. The change only affects how the package is built. Once it merges, add `package` to the required checks in #95's branch-protection note.
