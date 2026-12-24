"""The project's former name, kicadspice: nothing answers to it but the last release, which explains the rename."""

import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from spiceanalyst import kicad, launcher

ROOT = Path(__file__).resolve().parent.parent
COMPAT = ROOT / "compat" / "kicadspice"
needs_compat = pytest.mark.skipif(not COMPAT.is_dir(), reason="the sdist does not hold compat/")


def test_former_cache_variable_is_ignored(tmp_path):
    former = {"KICADSPICE_CACHE_DIR": str(tmp_path / "old")}
    assert launcher.cache_dir(former, "linux", tmp_path) == tmp_path / ".cache" / "spiceanalyst"
    assert launcher.cache_dir({**former, "SPICEANALYST_CACHE_DIR": str(tmp_path / "new")}, "linux", tmp_path) == tmp_path / "new"


def test_former_kicad_cli_hint_is_ignored(tmp_path, monkeypatch):
    hint = tmp_path / "kicad-cli"
    hint.write_text("#!/bin/sh\n", encoding="utf-8")
    hint.chmod(0o755)
    monkeypatch.delenv("KICAD_CLI", raising=False)
    monkeypatch.delenv("SPICEANALYST_KICAD_CLI", raising=False)
    monkeypatch.setenv("PATH", "")
    monkeypatch.setattr(kicad, "_standard_kicad_clis", lambda: [])
    monkeypatch.setenv("KICADSPICE_KICAD_CLI", str(hint))
    with pytest.raises(kicad.KicadCliError, match="not found"):
        kicad.find_kicad_cli()


@needs_compat
@pytest.mark.parametrize("arguments", [[], ["run", "config.json"], ["ui", "amp.kicad_pro"], ["--version"]])
def test_last_kicadspice_release_only_explains_the_rename(arguments, tmp_path):
    result = subprocess.run([sys.executable, str(COMPAT / "kicadspice.py"), *arguments], cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert result.returncode == 1 and result.stdout == ""
    assert "uv tool install spiceanalyst" in result.stderr and "#upgrading-from-kicadspice" in result.stderr


@needs_compat
def test_last_kicadspice_release_metadata():
    project = tomllib.loads((COMPAT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert (project["name"], project["version"]) == ("kicadspice", "0.1.1")
    assert "dependencies" not in project and "spiceanalyst" in project["description"]
    assert (COMPAT / "LICENSE").read_bytes() == (ROOT / "LICENSE").read_bytes()
