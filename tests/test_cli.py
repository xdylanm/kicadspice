"""Command-line interface tests."""

import json
from pathlib import Path

import pytest

from kicadspice import cli
from kicadspice.cli import main
from spicelib.raw.raw_classes import SpiceReadException


ASSETS_DIR = Path(__file__).parent / "assets" / "basic_R_divider"
DIVIDER_NETLIST = ASSETS_DIR / "basic_R_divider.cir"
DIVIDER_SCHEMATIC = ASSETS_DIR / "basic_R_divider.kicad_sch"

BJT_DIR = Path(__file__).parent / "assets" / "bjt_inverter"
BJT_NETLIST = BJT_DIR / "bjt_inverter.cir"
BJT_SCHEMATIC = BJT_DIR / "bjt_inverter.kicad_sch"


def write_config(tmp_path: Path, data: dict, name: str = "study.json") -> Path:
    config_path = tmp_path / name
    config_path.write_text(json.dumps(data))
    return config_path


def divider_config(studies: list[dict]) -> dict:
    return {"project": str(DIVIDER_SCHEMATIC), "studies": studies}


def op_study(study_id: str = "dc", probes: list[str] | None = None) -> dict:
    return {
        "id": study_id,
        "name": "DC analysis",
        "type": "op",
        "probes": probes if probes is not None else ["/Vout"],
    }


# --- successful runs ---


def test_run_reports_kicad_node(tmp_path, capsys):
    original_contents = DIVIDER_NETLIST.read_bytes()
    config_path = write_config(tmp_path, divider_config([op_study()]))

    assert main(["run", str(config_path)]) == 0

    captured = capsys.readouterr()
    assert captured.out == "== DC analysis (dc) ==\n/Vout: 2.5 V\n"
    assert captured.err == ""
    assert DIVIDER_NETLIST.read_bytes() == original_contents


def _parse_voltage_line(line: str) -> float:
    return float(line.split(":", 1)[1].rstrip(" V").strip())


def test_run_reports_multiple_probes_in_one_study(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        {
            "project": str(BJT_SCHEMATIC),
            "studies": [op_study(probes=["/Vb", "/Vout"])],
        },
    )

    assert main(["run", str(config_path)]) == 0

    captured = capsys.readouterr()
    lines = {line.split(":", 1)[0]: line for line in captured.out.strip().split("\n")[1:]}
    assert "/Vb" in lines
    assert "/Vout" in lines
    assert _parse_voltage_line(lines["/Vb"]) == pytest.approx(0, abs=1e-3)
    assert _parse_voltage_line(lines["/Vout"]) == pytest.approx(5, abs=1e-2)


def test_run_runs_all_studies_by_default(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        divider_config([op_study("dc"), op_study("dc2")]),
    )

    assert main(["run", str(config_path)]) == 0

    captured = capsys.readouterr()
    assert "== DC analysis (dc) ==" in captured.out
    assert "== DC analysis (dc2) ==" in captured.out


def test_run_selects_single_study_with_flag(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        divider_config([op_study("dc"), op_study("dc2")]),
    )

    assert main(["run", "--study", "dc2", str(config_path)]) == 0

    captured = capsys.readouterr()
    assert "== DC analysis (dc2) ==" in captured.out
    assert "(dc) ==" not in captured.out


def test_operating_point_reports_hierarchical_node(tmp_path, capsys):
    netlist = tmp_path / "hierarchical.cir"
    netlist.write_text(
        ".title hierarchical divider\n"
        "R1 /sub/Vin 0 1k\n"
        "V1 /sub/Vin 0 DC 5\n"
        ".end\n"
    )
    schematic = tmp_path / "hierarchical.kicad_sch"
    schematic.write_text("")
    config_path = write_config(
        tmp_path,
        {
            "project": str(schematic),
            "studies": [op_study(probes=["/sub/Vin"])],
        },
    )

    assert main(["run", str(config_path)]) == 0

    captured = capsys.readouterr()
    assert captured.out == "== DC analysis (dc) ==\n/sub/Vin: 5 V\n"
    assert captured.err == ""


# --- config-level failures ---


def test_run_rejects_missing_config_file(capsys):
    assert main(["run", "missing.json"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Cannot read config file" in captured.err


def test_run_rejects_malformed_json(tmp_path, capsys):
    config_path = tmp_path / "study.json"
    config_path.write_text("{not json")

    assert main(["run", str(config_path)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Cannot parse config file" in captured.err


def test_run_rejects_missing_project_field(tmp_path, capsys):
    config_path = write_config(tmp_path, {"studies": [op_study()]})

    assert main(["run", str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "'project'" in captured.err


def test_run_rejects_missing_studies_field(tmp_path, capsys):
    config_path = write_config(tmp_path, {"project": str(DIVIDER_SCHEMATIC)})

    assert main(["run", str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "'studies'" in captured.err


@pytest.mark.parametrize("missing_field", ["id", "name", "type", "probes"])
def test_run_rejects_study_missing_required_field(tmp_path, capsys, missing_field):
    study = op_study()
    del study[missing_field]
    config_path = write_config(tmp_path, divider_config([study]))

    assert main(["run", str(config_path)]) == 1

    captured = capsys.readouterr()
    assert f"'{missing_field}'" in captured.err


def test_run_rejects_duplicate_study_ids(tmp_path, capsys):
    config_path = write_config(
        tmp_path, divider_config([op_study("dc"), op_study("dc")])
    )

    assert main(["run", str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "Duplicate study id" in captured.err


def test_run_rejects_unsupported_study_type(tmp_path, capsys):
    study = op_study()
    study["type"] = "sweep"
    config_path = write_config(tmp_path, divider_config([study]))

    assert main(["run", str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "unsupported type" in captured.err


def test_run_rejects_missing_netlist_sibling(tmp_path, capsys):
    schematic = tmp_path / "orphan.kicad_sch"
    schematic.write_text("")
    config_path = write_config(
        tmp_path, {"project": str(schematic), "studies": [op_study()]}
    )

    assert main(["run", str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "does not exist" in captured.err


def test_run_rejects_unknown_study_id(tmp_path, capsys):
    config_path = write_config(tmp_path, divider_config([op_study("dc")]))

    assert main(["run", "--study", "missing", str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "No study with id 'missing'" in captured.err


# --- per-study execution and failure isolation ---


def test_run_isolates_study_failures(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        divider_config(
            [op_study("dc", probes=["/Vout"]), op_study("bad", probes=["/missing"])]
        ),
    )

    assert main(["run", str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "/Vout: 2.5 V" in captured.out
    assert "ERROR:" in captured.out
    assert "/missing" in captured.out


def test_run_reports_simulation_failure(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        cli,
        "run_operating_point",
        lambda *_: (_ for _ in ()).throw(RuntimeError("ngspice failed")),
    )
    config_path = write_config(tmp_path, divider_config([op_study()]))

    assert main(["run", str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "ngspice failed" in captured.out


def test_run_reports_raw_result_failure(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        cli,
        "run_operating_point",
        lambda *_: (_ for _ in ()).throw(SpiceReadException("invalid raw file")),
    )
    config_path = write_config(tmp_path, divider_config([op_study()]))

    assert main(["run", str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "invalid raw file" in captured.out


# --- JSON output ---


def test_run_json_output_single_success(tmp_path, capsys):
    config_path = write_config(tmp_path, divider_config([op_study()]))

    assert main(["run", "--json", str(config_path)]) == 0

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload == {
        "studies": [
            {"id": "dc", "name": "DC analysis", "status": "ok", "probes": {"/Vout": 2.5}}
        ]
    }


def test_run_json_output_mixed_success_and_failure(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        divider_config(
            [op_study("dc", probes=["/Vout"]), op_study("bad", probes=["/missing"])]
        ),
    )

    assert main(["run", "--json", str(config_path)]) == 1

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["studies"][0] == {
        "id": "dc",
        "name": "DC analysis",
        "status": "ok",
        "probes": {"/Vout": 2.5},
    }
    assert payload["studies"][1]["id"] == "bad"
    assert payload["studies"][1]["status"] == "error"
    assert "/missing" in payload["studies"][1]["error"]


# --- run_operating_point (3.2) ---


def test_run_operating_point_returns_multiple_voltages():
    voltages = cli.run_operating_point(BJT_NETLIST, ["/Vb", "/Vout"])

    assert voltages["/Vb"] == pytest.approx(0, abs=1e-6)
    assert voltages["/Vout"] == pytest.approx(5, rel=0.01)


# --- op subcommand removed (4.1) ---


def test_op_subcommand_is_removed(capsys):
    with pytest.raises(SystemExit) as error:
        main(["op", str(DIVIDER_NETLIST), "/Vout"])

    assert error.value.code == 2
    captured = capsys.readouterr()
    assert "invalid choice: 'op'" in captured.err


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as error:
        main(["--version"])

    captured = capsys.readouterr()
    assert error.value.code == 0
    assert captured.out == "kicadspice 0.1\n"