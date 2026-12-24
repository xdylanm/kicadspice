#!/usr/bin/env python
"""Check that a built spiceanalyst distribution is complete and runs outside the repository.

What it does, in a temporary folder that is removed afterwards:

1. builds the sdist and the wheel (``python -m build``), or takes already-built ones from the
   folder given with ``--dist``, and runs ``twine check`` on both;
2. checks the wheel: every static UI file of the source tree, the vendored license texts
   and the LICENSE file are in it, its metadata has the version from ``__init__.py``, the
   MIT license expression and no author email; the config schema is in it; and checks that the sdist holds LICENSE and
   CHANGELOG.md but nothing from local folders (``.claude/``, ``.venv/``, ``openspec/``);
3. checks that every asset in ``vendor/VERSION.txt`` names a license file that exists;
4. installs the wheel into a fresh virtual environment, then, from a folder outside the
   repository, runs ``spiceanalyst --version`` and ``spiceanalyst serve`` on a free port, and
   checks that ``spiceanalyst schema`` prints the config schema, and fetches the UI page and a
   vendored asset.

Run it from anywhere, with the dev extras installed (``pip install -e ".[dev]"``, which
provides ``build`` and ``twine``). It needs network access, to install the build backend
and the wheel's dependencies::

    python scripts/check_dist.py

To check files that were built earlier, such as the ones a release uploads, give their folder
(exactly one sdist and one wheel); nothing is built::

    python scripts/check_dist.py --dist dist

It prints one line per check and exits 1 if any failed.
"""

from __future__ import annotations

import argparse
import email
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import venv
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "src" / "spiceanalyst" / "web" / "static"
VENDOR = STATIC / "vendor"
FORBIDDEN_SDIST_PREFIXES = (".claude/", ".venv/", "openspec/", ".git/", ".github/", "compat/")
SERVE_TIMEOUT = 60  # seconds to wait for the server to answer


class Failures(list):
    """Collects failed checks so that one run reports them all."""

    def check(self, ok: bool, label: str, detail: str = "") -> None:
        print(f"{'ok  ' if ok else 'FAIL'} {label}" + (f": {detail}" if detail and not ok else ""))
        if not ok:
            self.append(label if not detail else f"{label}: {detail}")


def source_version() -> str:
    text = (ROOT / "src" / "spiceanalyst" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__ = "([^"]+)"', text, re.M)
    if not match:
        raise SystemExit("No __version__ in src/spiceanalyst/__init__.py")
    return match.group(1)


def run(command: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", **kwargs)


def require_tool(module: str) -> None:
    if run([sys.executable, "-c", f"import {module}"]).returncode:
        raise SystemExit(f"'{module}' is not installed for {sys.executable}; run: pip install -e \".[dev]\"")


def vendored_assets() -> list[tuple[str, str | None]]:
    """(asset line, license file name or None) for each block of vendor/VERSION.txt."""
    text = (VENDOR / "VERSION.txt").read_text(encoding="utf-8")
    assets = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.strip().splitlines()
        name = lines[0].split(" - ")[0].strip()
        licence = next((line.split(":", 1)[1].strip() for line in lines if line.startswith("License file:")), None)
        assets.append((name, licence))
    return assets


def check_manifest(failures: Failures) -> list[str]:
    """Each vendored asset names a license file that exists; returns the license files' paths under vendor/."""
    paths = []
    for name, licence in vendored_assets():
        failures.check(licence is not None, f"license file named for {name}", "no 'License file:' line in vendor/VERSION.txt")
        if licence:
            failures.check((VENDOR / licence).is_file(), f"license file {licence} exists", f"missing for {name}")
            paths.append(licence)
    return paths


def check_wheel(failures: Failures, wheel: Path, licences: list[str]) -> None:
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
        metadata_name = next(n for n in names if n.endswith(".dist-info/METADATA"))
        metadata = email.message_from_string(archive.read(metadata_name).decode("utf-8"))
    expected = {
        f"spiceanalyst/web/static/{path.relative_to(STATIC).as_posix()}"
        for path in STATIC.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    failures.check("spiceanalyst/schemas/config-v1.schema.json" in names, "wheel holds the config schema", "not in the wheel")
    former = sorted(n for n in names if n.startswith("kicadspice/"))
    failures.check(not former, "wheel has no package under the former name", ", ".join(former[:5]))
    missing = sorted(expected - names)
    failures.check(not missing, f"wheel holds all {len(expected)} static files", "missing " + ", ".join(missing))
    for licence in licences:
        failures.check(f"spiceanalyst/web/static/vendor/{licence}" in names, f"wheel holds vendor/{licence}", "not in the wheel")
        failures.check(
            any(n.endswith(f".dist-info/licenses/src/spiceanalyst/web/static/vendor/{licence}") for n in names),
            f"wheel declares {licence} as a license file",
            "not under .dist-info/licenses",
        )
    failures.check(any(n.endswith(".dist-info/licenses/LICENSE") for n in names), "wheel declares LICENSE", "not in the wheel")
    failures.check(metadata["Version"] == source_version(), "wheel version matches __init__.py", f"{metadata['Version']} != {source_version()}")
    failures.check(metadata["License-Expression"] == "MIT", "License-Expression is MIT", str(metadata["License-Expression"]))
    failures.check(metadata["Author-email"] is None, "no Author-email", str(metadata["Author-email"]))
    kinds = {value.split(",")[0].strip() for value in metadata.get_all("Project-URL", [])}
    wanted = {"Homepage", "Source", "Issues", "Documentation", "Changelog"}
    failures.check(wanted <= kinds, "project URLs", "missing " + ", ".join(sorted(wanted - kinds)))


def check_sdist(failures: Failures, sdist: Path) -> None:
    with tarfile.open(sdist) as archive:
        members = [name.split("/", 1)[1] for name in archive.getnames() if "/" in name]
    bad = sorted({m for m in members if m.startswith(FORBIDDEN_SDIST_PREFIXES)})
    failures.check(not bad, "sdist has no local folders", ", ".join(bad[:5]))
    for required in ("LICENSE", "CHANGELOG.md", "README.md", "pyproject.toml"):
        failures.check(required in members, f"sdist holds {required}", "not in the sdist")


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def fetch(url: str) -> tuple[int, bytes]:
    with urllib.request.urlopen(url, timeout=5) as response:
        return response.status, response.read()


def check_install(failures: Failures, wheel: Path, work: Path) -> None:
    env_dir = work / "venv"
    venv.EnvBuilder(with_pip=True).create(env_dir)
    bin_dir = env_dir / ("Scripts" if os.name == "nt" else "bin")
    python = bin_dir / ("python.exe" if os.name == "nt" else "python")
    exe = bin_dir / ("spiceanalyst.exe" if os.name == "nt" else "spiceanalyst")
    outside = work / "outside"  # not under the repository; the check runs from here
    outside.mkdir()
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}

    install = run([str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", str(wheel)], cwd=outside, env=env)
    failures.check(install.returncode == 0, "wheel installs into a fresh venv", (install.stderr or install.stdout).strip()[-600:])
    if install.returncode:
        return

    result = run([str(exe), "--version"], cwd=outside, env=env)
    expected = f"spiceanalyst {source_version()}"
    failures.check(result.stdout.strip() == expected, "spiceanalyst --version", f"printed {result.stdout.strip()!r}, expected {expected!r}")
    failures.check(not list(bin_dir.glob("kicadspice*")), "no command under the former name", "kicadspice is installed")
    printed = run([str(exe), "schema"], cwd=outside, env=env)
    try:
        schema_id = json.loads(printed.stdout).get("$id")
    except ValueError:
        schema_id = None
    expected_id = "https://raw.githubusercontent.com/xdylanm/spiceanalyst/main/src/spiceanalyst/schemas/config-v1.schema.json"
    failures.check(printed.returncode == 0 and schema_id == expected_id, "spiceanalyst schema", f"printed {printed.stdout[:100]!r}")
    where = run([str(python), "-c", "import spiceanalyst; print(spiceanalyst.__file__)"], cwd=outside, env=env).stdout.strip()
    failures.check(Path(where).is_relative_to(env_dir), "installed package is imported, not the source tree", where)

    project = outside / "project"
    project.mkdir()
    port = free_port()
    server = subprocess.Popen(
        [str(exe), "serve", "--root", str(project), "--port", str(port)],
        cwd=outside, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
    )
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + SERVE_TIMEOUT
        page = None
        while time.monotonic() < deadline and server.poll() is None:
            try:
                page = fetch(base + "/")
                break
            except (urllib.error.URLError, OSError):
                time.sleep(0.3)
        failures.check(page is not None and page[0] == 200 and b"<html" in page[1].lower(), "serve returns the UI page", "no page within the timeout")
        asset = None
        try:
            asset = fetch(base + "/vendor/uPlot.min.css")
        except (urllib.error.URLError, OSError) as error:
            asset = (0, str(error).encode())
        failures.check(asset[0] == 200 and len(asset[1]) > 100, "serve returns a vendored asset", asset[1][:100].decode(errors="replace"))
    finally:
        if server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build (or take, with --dist) spiceanalyst's sdist and wheel, check their contents and metadata, and check that the wheel "
        "installs into a fresh virtual environment and runs outside the repository ('spiceanalyst --version' and "
        "'spiceanalyst serve'). Needs the dev extras (build, twine) and network access. Exits 1 if any check fails.",
    )
    parser.add_argument("--keep", action="store_true", help="keep the temporary folder with the built files and print its path")
    parser.add_argument("--dist", type=Path, metavar="DIR", help="check the sdist and wheel already built in DIR (exactly one of each) instead of building")
    args = parser.parse_args(argv)
    if not args.dist:
        require_tool("build")

    failures = Failures()
    work = Path(tempfile.mkdtemp(prefix="spiceanalyst-dist-"))
    try:
        if args.dist:
            dist = args.dist.resolve()  # later steps run in other folders, so a relative path would break
            wheels, sdists = sorted(dist.glob("*.whl")), sorted(dist.glob("*.tar.gz"))
            found = f"{len(sdists)} sdist(s) and {len(wheels)} wheel(s) in {dist}"
            built = len(wheels) == 1 and len(sdists) == 1
            failures.check(built, "one sdist and one wheel to check", f"found {found}, need exactly one of each")
        else:
            dist = work / "dist"
            build = run([sys.executable, "-m", "build", "--outdir", str(dist), str(ROOT)])
            failures.check(build.returncode == 0, "sdist and wheel build", (build.stderr or build.stdout).strip()[-800:])
            wheels, sdists = sorted(dist.glob("*.whl")), sorted(dist.glob("*.tar.gz"))
            built = build.returncode == 0 and bool(wheels and sdists)
        if built:
            require_tool("twine")
            twine = run([sys.executable, "-m", "twine", "check", "--strict", *map(str, wheels + sdists)])
            failures.check(twine.returncode == 0, "twine check", (twine.stdout + twine.stderr).strip())
            licences = check_manifest(failures)
            check_wheel(failures, wheels[0], licences)
            check_sdist(failures, sdists[0])
            check_install(failures, wheels[0], work)
    finally:
        if args.keep:
            print(f"kept {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)

    print(f"\n{'FAILED: ' + str(len(failures)) + ' check(s)' if failures else 'All checks passed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
