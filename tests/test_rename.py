"""The project's former name, kicadspice: its environment variables are not read."""

import pytest

from spiceanalyst import kicad, launcher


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
