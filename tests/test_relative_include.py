"""Relative .include/.lib paths resolve against the netlist's directory."""

import json
import shutil
from pathlib import Path

import pytest

from spiceanalyst.cli import main
from tests.support import needs_sim

ASSETS = Path(__file__).parent / "assets" / "relative_include"
SOURCE = {"name": "vx", "type": "V", "nets": ["aux", "0"], "DC": 1}


@pytest.fixture
def project(tmp_path):
    folder = tmp_path / "proj"
    shutil.copytree(ASSETS, folder)
    return folder


def listing(folder: Path) -> list[str]:
    """Files in the folder, ignoring the results that `spiceanalyst run` writes to `_spice/data/` and any CSVs."""
    found = (str(p.relative_to(folder)) for p in folder.rglob("*") if p.suffix != ".csv")
    return sorted(name for name in found if Path(name).parts[:2] != ("_spice", "data"))


def run_studies(folder: Path, name: str, studies: list[dict], capsys) -> tuple[int, dict]:
    config = folder / "study.json"
    config.write_text(json.dumps({"project": f"{name}.kicad_sch", "studies": studies}))
    code = main(["run", "--json", str(config)])
    return code, json.loads(capsys.readouterr().out)


OP = {"id": "op", "name": "OP", "type": "op", "probes": ["out"]}
TRAN = {"id": "tran", "name": "Tran", "type": "tran", "probes": ["out"], "analysis": {"tstep": 1e-4, "tstop": 1e-3}}
AC = {"id": "ac", "name": "AC", "type": "ac", "probes": ["out"], "analysis": {"variation": "dec", "points": 5, "fstart": 10, "fstop": "10k"}}


@needs_sim
@pytest.mark.parametrize("name", ["relative_include", "relative_include_models", "relative_include_nested"])
@pytest.mark.parametrize("study", [OP, TRAN, AC, {**TRAN, "sources": [SOURCE]}, {**OP, "sources": [SOURCE]}, {**AC, "sources": [SOURCE]}])
def test_relative_include_resolves(project, capsys, name, study):
    before = listing(project)
    code, result = run_studies(project, name, [study], capsys)
    assert code == 0, result
    assert [r["status"] for r in result["studies"]] == ["ok"]
    assert listing(project) == sorted(before + ["study.json"])


@needs_sim
def test_missing_include_is_named_and_isolated(project, capsys):
    code, result = run_studies(project, "relative_include_missing", [OP, TRAN], capsys)
    assert code == 1
    errors = [r["error"] for r in result["studies"] if r["status"] == "error"]
    assert len(errors) == 2
    for message in errors:
        assert "missing.lib" in message and str((project / "_spice").resolve()) in message
        assert "lib" in message and "absolute path" in message and "Simulator output:" in message


@needs_sim
def test_nested_include_resolves_against_the_library_folder(project, capsys):
    # ngspice 47 looks for a relative path inside an included library in that library's folder first
    # (`_spice/lib/models/inner.lib` for `lib/nested.lib`'s `models/inner.lib`).
    code, result = run_studies(project, "relative_include_nested", [OP], capsys)
    assert code == 0, result
    assert [r["status"] for r in result["studies"]] == ["ok"]


@needs_sim
def test_nested_include_falls_back_to_the_netlist_folder(project, capsys):
    # ... and then in the working directory, which is the netlist's folder (`_spice/models/inner.lib`).
    spice = project / "_spice"
    (spice / "models").mkdir()
    shutil.move(spice / "lib" / "models" / "inner.lib", spice / "models" / "inner.lib")
    code, result = run_studies(project, "relative_include_nested", [OP], capsys)
    assert code == 0, result
    assert [r["status"] for r in result["studies"]] == ["ok"]


@needs_sim
def test_nested_include_found_in_neither_folder_is_reported(project, capsys):
    (project / "_spice" / "lib" / "models" / "inner.lib").unlink()
    code, result = run_studies(project, "relative_include_nested", [OP], capsys)
    assert code == 1
    (study,) = result["studies"]
    assert study["status"] == "error" and "inner.lib" in study["error"]


@needs_sim
def test_include_beside_the_schematic_is_not_found(project, capsys):
    (project / "local.lib").write_text((project / "_spice" / "lib" / "local.lib").read_text())
    (project / "_spice" / "relative_include.cir").write_text(
        (project / "_spice" / "relative_include.cir").read_text().replace("lib/local.lib", "local.lib")
    )
    code, result = run_studies(project, "relative_include", [OP], capsys)
    assert code == 1
    (study,) = result["studies"]
    assert study["status"] == "error" and "local.lib" in study["error"]
    assert str((project / "_spice").resolve()) in study["error"]
