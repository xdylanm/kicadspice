"""Relative .include/.lib paths resolve against the netlist's directory."""

import json
import shutil
from pathlib import Path

import pytest

from kicadspice.cli import main
from tests.support import needs_sim

ASSETS = Path(__file__).parent / "assets" / "relative_include"
SOURCE = {"name": "vx", "type": "V", "nets": ["aux", "0"], "DC": 1}


@pytest.fixture
def project(tmp_path):
    folder = tmp_path / "proj"
    shutil.copytree(ASSETS, folder)
    return folder


def listing(folder: Path) -> list[str]:
    """Files in the folder, ignoring the CSV results that `kicadspice run` writes for tran and ac studies."""
    return sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.suffix != ".csv")


def run_studies(folder: Path, name: str, studies: list[dict], capsys) -> tuple[int, dict]:
    config = folder / "study.json"
    config.write_text(json.dumps({"project": f"{name}.kicad_sch", "studies": studies}))
    code = main(["run", "--json", str(config)])
    return code, json.loads(capsys.readouterr().out)


OP = {"id": "op", "name": "OP", "type": "op", "probes": ["out"]}
TRAN = {"id": "tran", "name": "Tran", "type": "tran", "probes": ["out"], "analysis": {"tstep": 1e-4, "tstop": 1e-3}}
AC = {"id": "ac", "name": "AC", "type": "ac", "probes": ["out"], "analysis": {"variation": "dec", "points": 5, "fstart": 10, "fstop": "10k"}}


@needs_sim
@pytest.mark.parametrize("name", ["relative_include", "relative_include_models"])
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
        assert "missing.lib" in message and str(project.resolve()) in message
        assert "absolute path" in message and "Simulator output:" in message
