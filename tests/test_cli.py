"""Command-line interface tests."""

import csv
import json
from pathlib import Path

import pytest

from kicadspice import cli
from kicadspice.cli import main
from kicadspice.rawfile import RawReadError
from tests.support import ATTENUVERTER_SOURCES, CLK_RAILS, library_path, localized_project, needs_kicad, needs_sim, shell_exe


ASSETS_DIR = Path(__file__).parent / "assets" / "basic_R_divider"
DIVIDER_NETLIST = ASSETS_DIR / "_spice" / "basic_R_divider.cir"
DIVIDER_SCHEMATIC = ASSETS_DIR / "basic_R_divider.kicad_sch"

BJT_DIR = Path(__file__).parent / "assets" / "bjt_inverter"
BJT_NETLIST = BJT_DIR / "_spice" / "bjt_inverter.cir"
BJT_SCHEMATIC = BJT_DIR / "bjt_inverter.kicad_sch"


def write_config(tmp_path: Path, data: dict, name: str = "study.json") -> Path:
    config_path = tmp_path / name
    config_path.write_text(json.dumps(data))
    return config_path


def divider_config(studies: list[dict]) -> dict:
    return {"project": str(DIVIDER_SCHEMATIC), "studies": studies}


def op_study(
    study_id: str = "dc",
    probes: list[str] | None = None,
    parameters: list[dict] | None = None,
    name: str = "DC analysis",
) -> dict:
    study = {
        "id": study_id,
        "name": name,
        "type": "op",
        "probes": probes if probes is not None else ["/Vout"],
    }
    if parameters is not None:
        study["parameters"] = parameters
    return study


def tran_study(
    study_id: str = "tran",
    probes: list[str] | None = None,
    tstep: float = 1e-8,
    tstop: float = 5e-7,
    analysis_overrides: dict | None = None,
) -> dict:
    analysis = {"tstep": tstep, "tstop": tstop}
    if analysis_overrides is not None:
        analysis.update(analysis_overrides)
    return {
        "id": study_id,
        "name": "Transient analysis",
        "type": "tran",
        "probes": probes if probes is not None else ["/Vout"],
        "analysis": analysis,
    }


def bjt_config(studies: list[dict]) -> dict:
    return {"project": str(BJT_SCHEMATIC), "studies": studies}


def read_csv_rows(path: Path) -> list[list[str]]:
    with path.open(newline="") as handle:
        return list(csv.reader(handle))


# --- successful runs ---


def test_run_reports_kicad_node(tmp_path, capsys):
    original_contents = DIVIDER_NETLIST.read_bytes()
    config_path = write_config(tmp_path, divider_config([op_study()]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 0

    captured = capsys.readouterr()
    assert captured.out == "== DC analysis (op) ==\n/Vout: 2.5 V\n"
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

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 0

    captured = capsys.readouterr()
    lines = {line.split(":", 1)[0]: line for line in captured.out.strip().split("\n")[1:]}
    assert "/Vb" in lines
    assert "/Vout" in lines
    assert _parse_voltage_line(lines["/Vb"]) == pytest.approx(0, abs=1e-3)
    assert _parse_voltage_line(lines["/Vout"]) == pytest.approx(5, abs=1e-2)


def test_run_runs_all_studies_by_default(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        divider_config([op_study("dc", name="First"), op_study("dc2", name="Second")]),
    )

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 0

    captured = capsys.readouterr()
    assert "== First (op) ==" in captured.out
    assert "== Second (op) ==" in captured.out


def test_run_selects_single_study_with_flag(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        divider_config([op_study("dc", name="First"), op_study("dc2", name="Second")]),
    )

    assert main(["run", "--output-dir", str(tmp_path), "--study", "Second", str(config_path)]) == 0

    captured = capsys.readouterr()
    assert "== Second (op) ==" in captured.out
    assert "First" not in captured.out


def test_operating_point_reports_hierarchical_node(tmp_path, capsys):
    (tmp_path / "_spice").mkdir()
    netlist = tmp_path / "_spice" / "hierarchical.cir"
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

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 0

    captured = capsys.readouterr()
    assert captured.out == "== DC analysis (op) ==\n/sub/Vin: 5 V\n"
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

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Cannot parse config file" in captured.err


def test_run_rejects_missing_project_field(tmp_path, capsys):
    config_path = write_config(tmp_path, {"studies": [op_study()]})

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "'project'" in captured.err


@pytest.mark.parametrize("project", ["", "  ", 5])
def test_run_rejects_empty_project(tmp_path, capsys, project):
    config_path = write_config(tmp_path, {"project": project, "studies": [op_study()]})

    assert main(["run", "--output-dir", str(tmp_path / "out"), str(config_path)]) == 1

    err = capsys.readouterr().err
    assert "'project'" in err and "non-empty project name" in err
    assert not (tmp_path / "out").exists()


def test_run_rejects_missing_studies_field(tmp_path, capsys):
    config_path = write_config(tmp_path, {"project": str(DIVIDER_SCHEMATIC)})

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "'studies'" in captured.err


@pytest.mark.parametrize("missing_field", ["id", "name", "type", "probes"])
def test_run_rejects_study_missing_required_field(tmp_path, capsys, missing_field):
    study = op_study()
    del study[missing_field]
    config_path = write_config(tmp_path, divider_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert f"'{missing_field}'" in captured.err


def test_run_rejects_duplicate_study_ids(tmp_path, capsys):
    config_path = write_config(
        tmp_path, divider_config([op_study("dc"), op_study("dc")])
    )

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "Duplicate study id" in captured.err


def test_run_rejects_unsupported_study_type(tmp_path, capsys):
    study = op_study()
    study["type"] = "sweep"
    config_path = write_config(tmp_path, divider_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "unsupported type" in captured.err


def test_run_unsupported_study_type_message_names_both_supported_types(tmp_path, capsys):
    study = op_study()
    study["type"] = "sweep"
    config_path = write_config(tmp_path, divider_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "'op'" in captured.err
    assert "'tran'" in captured.err


def test_run_rejects_tran_study_missing_analysis(tmp_path, capsys):
    study = tran_study()
    del study["analysis"]
    config_path = write_config(tmp_path, bjt_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "analysis" in captured.err


def test_run_rejects_tran_study_analysis_not_an_object(tmp_path, capsys):
    study = tran_study()
    study["analysis"] = "not-an-object"
    config_path = write_config(tmp_path, bjt_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "analysis" in captured.err


def test_run_rejects_tran_study_missing_tstep(tmp_path, capsys):
    study = tran_study()
    del study["analysis"]["tstep"]
    config_path = write_config(tmp_path, bjt_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "tstep" in captured.err


def test_run_rejects_tran_study_missing_tstop(tmp_path, capsys):
    study = tran_study()
    del study["analysis"]["tstop"]
    config_path = write_config(tmp_path, bjt_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "tstop" in captured.err


def test_run_accepts_spice_value_strings_in_tran_analysis(tmp_path):
    study = tran_study(analysis_overrides={"tstep": "10n", "tstop": "500n", "tstart": "0", "uic": False})
    config_path = write_config(tmp_path, bjt_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 0
    rows = read_csv_rows(tmp_path / "transient-analysis_tran__Vout.csv")
    assert float(rows[-1][0]) == pytest.approx(5e-7)


def test_validate_config_accepts_numeric_tran_analysis():
    cli.validate_config(bjt_config([tran_study(analysis_overrides={"tstart": 0, "uic": True})]))


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("tstep", "1 u", "not a single SPICE value"),
        ("tstop", "500n\n.include /etc/passwd", "not a single SPICE value"),
        ("tstart", "", "not a single SPICE value"),
        ("tstep", True, "expected a number or a SPICE value"),
        ("tstop", ["1m"], "expected a number or a SPICE value"),
        ("uic", "yes", "expected true or false"),
    ],
)
def test_run_rejects_invalid_tran_analysis_value(tmp_path, capsys, field, value, reason):
    study = tran_study(analysis_overrides={field: value})
    config_path = write_config(tmp_path, bjt_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert f"'analysis.{field}'" in captured.err
    assert "'Transient analysis'" in captured.err
    assert reason in captured.err
    assert captured.out == ""


def test_run_rejects_missing_netlist_sibling(tmp_path, capsys):
    schematic = tmp_path / "orphan.kicad_sch"
    schematic.write_text("")
    config_path = write_config(
        tmp_path, {"project": str(schematic), "studies": [op_study()]}
    )

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "does not exist" in captured.err


def test_run_rejects_unknown_study_name(tmp_path, capsys):
    config_path = write_config(tmp_path, divider_config([op_study("dc")]))

    assert main(["run", "--output-dir", str(tmp_path), "--study", "missing", str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "No study named 'missing'" in captured.err


def test_run_rejects_unknown_study_id(tmp_path, capsys):
    config_path = write_config(tmp_path, divider_config([op_study("dc")]))

    assert main(["run", "--output-dir", str(tmp_path), "--study-id", "missing", str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "No study with id 'missing'" in captured.err


def test_run_selects_study_by_id(tmp_path, capsys):
    config_path = write_config(
        tmp_path, divider_config([op_study("dc", name="Same"), op_study("dc2", name="Same")])
    )

    assert main(["run", "--output-dir", str(tmp_path), "--study-id", "dc2", str(config_path)]) == 0

    assert capsys.readouterr().out.count("== Same (op) ==") == 1


def test_run_study_name_runs_every_study_with_that_name_in_order(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        divider_config(
            [op_study("a", name="Same"), op_study("b", name="Other"), op_study("c", name="Same")]
        ),
    )

    assert main(["run", "--output-dir", str(tmp_path), "--json", "--study", "Same", str(config_path)]) == 0

    studies = json.loads(capsys.readouterr().out)["studies"]
    assert [s["id"] for s in studies] == ["a", "c"]


def test_run_rejects_study_and_study_id_together(tmp_path, capsys):
    config_path = write_config(tmp_path, divider_config([op_study("dc")]))

    with pytest.raises(SystemExit) as exit_info:
        main(["run", "--output-dir", str(tmp_path), "--study", "DC analysis", "--study-id", "dc", str(config_path)])

    assert exit_info.value.code == 2
    assert "not allowed with" in capsys.readouterr().err


def test_run_accepts_duplicate_names_and_a_description(tmp_path, capsys):
    studies = [op_study("a", name="Same"), op_study("b", name="Same")]
    studies[0]["description"] = "Line one\nline two"
    config_path = write_config(tmp_path, divider_config(studies))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 0

    assert capsys.readouterr().out.count("== Same (op) ==") == 2


def test_run_text_hides_the_id_and_json_keeps_its_keys(tmp_path, capsys):
    config_path = write_config(tmp_path, divider_config([op_study("k7q2m9xd")]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 0
    assert "k7q2m9xd" not in capsys.readouterr().out

    assert main(["run", "--output-dir", str(tmp_path), "--json", str(config_path)]) == 0
    entry = json.loads(capsys.readouterr().out)["studies"][0]
    assert set(entry) == {"id", "name", "status", "probes"}


def test_kebab_name_examples():
    assert cli.kebab_name("Transient analysis", "t1") == "transient-analysis"
    assert cli.kebab_name("  Clock / 10 MHz!", "t1") == "clock-10-mhz"
    assert cli.kebab_name("***", "t1") == "t1"


def two_check_studies(probe="/out"):
    return [
        {**tran_study(study_id=sid, probes=[probe]), "name": "Check"} for sid in ("a1", "b2")
    ]


@needs_sim
def test_clashing_csv_names_get_the_id_added(tmp_path):
    config_path = write_config(tmp_path, bjt_config(two_check_studies("/Vout")))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 0

    assert sorted(p.name for p in tmp_path.glob("*.csv")) == ["check_tran__Vout_a1.csv", "check_tran__Vout_b2.csv"]


@needs_sim
def test_one_of_two_clashing_studies_has_no_id_suffix(tmp_path):
    config_path = write_config(tmp_path, bjt_config(two_check_studies("/Vout")))

    assert main(["run", "--output-dir", str(tmp_path), "--study-id", "a1", str(config_path)]) == 0

    assert [p.name for p in tmp_path.glob("*.csv")] == ["check_tran__Vout.csv"]


def test_plan_csv_names_adds_the_id_only_to_clashes():
    plan = cli.plan_csv_names(two_check_studies("/out"))

    assert plan[("a1", "voltage", "/out")] == "check_tran__out_a1.csv"
    assert plan[("b2", "voltage", "/out")] == "check_tran__out_b2.csv"
    assert cli.plan_csv_names(two_check_studies("/out")[:1])[("a1", "voltage", "/out")] == "check_tran__out.csv"


# --- config-level failures: parameters shape validation ---


def test_run_rejects_non_list_parameters(tmp_path, capsys):
    study = op_study()
    study["parameters"] = "R1"
    config_path = write_config(tmp_path, divider_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "parameters" in captured.err.lower()


def test_run_rejects_non_object_parameters_entry(tmp_path, capsys):
    study = op_study(parameters=["R1"])
    config_path = write_config(tmp_path, divider_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "parameters" in captured.err.lower()


def test_run_rejects_parameters_entry_missing_ref(tmp_path, capsys):
    study = op_study(parameters=[{"value": "40k"}])
    config_path = write_config(tmp_path, divider_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "parameters" in captured.err.lower()


def test_run_rejects_parameters_entry_missing_value(tmp_path, capsys):
    study = op_study(parameters=[{"ref": "R1"}])
    config_path = write_config(tmp_path, divider_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "parameters" in captured.err.lower()


def test_run_rejects_parameters_entry_with_empty_ref(tmp_path, capsys):
    study = op_study(parameters=[{"ref": "", "value": "40k"}])
    config_path = write_config(tmp_path, divider_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "parameters" in captured.err.lower()


def test_run_rejects_parameters_entry_with_empty_value(tmp_path, capsys):
    study = op_study(parameters=[{"ref": "R1", "value": ""}])
    config_path = write_config(tmp_path, divider_config([study]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "parameters" in captured.err.lower()


# --- per-study execution and failure isolation ---


def test_run_isolates_study_failures(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        divider_config(
            [op_study("dc", probes=["/Vout"]), op_study("bad", probes=["/missing"])]
        ),
    )

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "/Vout: 2.5 V" in captured.out
    assert "ERROR:" in captured.out
    assert "/missing" in captured.out


def test_run_isolates_study_failure_for_unknown_parameter_ref(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        divider_config(
            [
                op_study("dc", probes=["/Vout"]),
                op_study(
                    "bad", probes=["/Vout"], parameters=[{"ref": "R99", "value": "1k"}]
                ),
            ]
        ),
    )

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "/Vout: 2.5 V" in captured.out
    assert "ERROR:" in captured.out
    assert "R99" in captured.out


def test_run_reports_simulation_failure(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        cli,
        "run_operating_point",
        lambda *_: (_ for _ in ()).throw(RuntimeError("ngspice failed")),
    )
    config_path = write_config(tmp_path, divider_config([op_study()]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "ngspice failed" in captured.out


def test_run_reports_raw_result_failure(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        cli,
        "run_operating_point",
        lambda *_: (_ for _ in ()).throw(RawReadError("invalid raw file")),
    )
    config_path = write_config(tmp_path, divider_config([op_study()]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "invalid raw file" in captured.out


# --- JSON output ---


def test_run_json_output_single_success(tmp_path, capsys):
    config_path = write_config(tmp_path, divider_config([op_study()]))

    assert main(["run", "--output-dir", str(tmp_path), "--json", str(config_path)]) == 0

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload == {
        "studies": [
            {"id": "dc", "name": "DC analysis", "status": "ok", "probes": {"voltage": {"/Vout": 2.5}, "current": {}}}
        ]
    }


def test_run_json_output_mixed_success_and_failure(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        divider_config(
            [op_study("dc", probes=["/Vout"]), op_study("bad", probes=["/missing"])]
        ),
    )

    assert main(["run", "--output-dir", str(tmp_path), "--json", str(config_path)]) == 1

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["studies"][0] == {
        "id": "dc",
        "name": "DC analysis",
        "status": "ok",
        "probes": {"voltage": {"/Vout": 2.5}, "current": {}},
    }
    assert payload["studies"][1]["id"] == "bad"
    assert payload["studies"][1]["status"] == "error"
    assert "/missing" in payload["studies"][1]["error"]


# --- run_operating_point (3.2) ---


def test_run_operating_point_returns_multiple_voltages():
    voltages = cli.run_operating_point(BJT_NETLIST, ["/Vb", "/Vout"])["voltage"]

    assert voltages["/Vb"] == pytest.approx(0, abs=1e-6)
    assert voltages["/Vout"] == pytest.approx(5, rel=0.01)


# --- parameter overrides (study value parameterization) ---


def test_run_operating_point_applies_parameter_override():
    original_contents = DIVIDER_NETLIST.read_bytes()

    voltages = cli.run_operating_point(
        DIVIDER_NETLIST, ["/Vout"], parameters=[{"ref": "R1", "value": "40k"}]
    )["voltage"]

    assert voltages["/Vout"] == pytest.approx(1.0, rel=0.01)
    assert DIVIDER_NETLIST.read_bytes() == original_contents


def test_run_reports_parameter_override_result(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        divider_config(
            [op_study("dc", parameters=[{"ref": "R1", "value": "40k"}])]
        ),
    )

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 0

    captured = capsys.readouterr()
    assert captured.out == "== DC analysis (op) ==\n/Vout: 1 V\n"
    assert captured.err == ""


def test_run_parameters_are_isolated_per_study(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        divider_config(
            [
                op_study("low", parameters=[{"ref": "R1", "value": "40k"}]),
                op_study("high", parameters=[{"ref": "R1", "value": "90k"}]),
            ]
        ),
    )

    assert main(["run", "--output-dir", str(tmp_path), "--json", str(config_path)]) == 0

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    results = {study["id"]: study["probes"]["voltage"]["/Vout"] for study in payload["studies"]}
    assert results["low"] == pytest.approx(1.0, rel=0.01)
    assert results["high"] == pytest.approx(0.5, rel=0.01)


# --- transient studies: config validation and result rendering ---


def test_run_reports_tran_study_csv_path_in_text_output(tmp_path, capsys):
    config_path = write_config(tmp_path, bjt_config([tran_study()]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 0

    captured = capsys.readouterr()
    expected_csv = tmp_path / "transient-analysis_tran__Vout.csv"
    assert captured.out == f"== Transient analysis (tran) ==\n/Vout: {expected_csv}\n"
    assert captured.err == ""


def test_run_json_output_for_successful_tran_study(tmp_path, capsys):
    config_path = write_config(tmp_path, bjt_config([tran_study()]))

    assert main(["run", "--output-dir", str(tmp_path), "--json", str(config_path)]) == 0

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    expected_csv = str(tmp_path / "transient-analysis_tran__Vout.csv")
    assert payload == {
        "studies": [
            {
                "id": "tran",
                "name": "Transient analysis",
                "status": "ok",
                "probes": {"voltage": {"/Vout": expected_csv}, "current": {}},
            }
        ]
    }


def test_run_tran_study_missing_probe_isolates_failure(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        bjt_config(
            [
                op_study("dc", probes=["/Vout"]),
                tran_study("tran", probes=["/missing"]),
            ]
        ),
    )

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert "/Vout: 5" in captured.out
    assert "== Transient analysis (tran) ==" in captured.out
    assert "ERROR:" in captured.out
    assert "/missing" in captured.out
    assert not (tmp_path / "transient-analysis_tran__missing.csv").exists()


# --- transient studies: CSV output and --output-dir ---


def test_run_writes_one_csv_per_probe_with_header_and_rows(tmp_path):
    config_path = write_config(
        tmp_path, bjt_config([tran_study(probes=["/Vin", "/Vout"])])
    )

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 0

    for probe, filename in [("/Vin", "transient-analysis_tran__Vin.csv"), ("/Vout", "transient-analysis_tran__Vout.csv")]:
        csv_path = tmp_path / filename
        assert csv_path.is_file()
        rows = read_csv_rows(csv_path)
        assert rows[0] == ["time", probe]
        assert len(rows) > 2
        for row in rows[1:]:
            assert len(row) == 2
            float(row[0])
            float(row[1])


def _bjt_copy(tmp_path: Path) -> Path:
    """A copy of the bjt_inverter asset (schematic and `_spice/` netlist) in ``tmp_path / "board"``."""
    import shutil

    folder = tmp_path / "board"
    shutil.copytree(BJT_DIR, folder, ignore=shutil.ignore_patterns("*-backups", "*.kicad_prl"))
    return folder / "bjt_inverter.kicad_sch"


def test_run_tran_csv_defaults_to_spice_data(tmp_path):
    schematic = _bjt_copy(tmp_path)
    config_path = write_config(schematic.parent, {"project": schematic.name, "studies": [tran_study()]})

    assert main(["run", str(config_path)]) == 0

    assert (schematic.parent / "_spice" / "data" / "transient-analysis_tran__Vout.csv").is_file()
    assert not list(schematic.parent.glob("*.csv"))


def test_run_default_output_follows_the_schematic_not_the_config(tmp_path):
    schematic = _bjt_copy(tmp_path)
    (tmp_path / "studies").mkdir()
    config_path = write_config(
        tmp_path / "studies", {"project": "../board/bjt_inverter.kicad_sch", "studies": [tran_study()]}
    )

    assert main(["run", str(config_path)]) == 0

    assert (schematic.parent / "_spice" / "data" / "transient-analysis_tran__Vout.csv").is_file()
    assert sorted(p.name for p in (tmp_path / "studies").iterdir()) == ["study.json"]


def test_run_output_dir_creates_no_spice_data(tmp_path):
    schematic = _bjt_copy(tmp_path)
    config_path = write_config(schematic.parent, {"project": schematic.name, "studies": [tran_study()]})

    assert main(["run", "--output-dir", str(tmp_path / "out"), str(config_path)]) == 0

    assert (tmp_path / "out" / "transient-analysis_tran__Vout.csv").is_file()
    assert not (schematic.parent / "_spice" / "data").exists()


def test_run_config_error_creates_no_spice_data(tmp_path):
    schematic = _bjt_copy(tmp_path)
    bad = {**tran_study(), "type": "nonsense"}
    config_path = write_config(schematic.parent, {"project": schematic.name, "studies": [bad]})

    assert main(["run", str(config_path)]) == 1

    assert not (schematic.parent / "_spice" / "data").exists()


def test_run_missing_netlist_creates_no_spice_data(tmp_path):
    schematic = _bjt_copy(tmp_path)
    (schematic.parent / "_spice" / "bjt_inverter.cir").unlink()
    config_path = write_config(schematic.parent, {"project": schematic.name, "studies": [op_study()]})

    assert main(["run", str(config_path)]) == 1

    assert not (schematic.parent / "_spice" / "data").exists()


def test_run_missing_netlist_without_old_netlist_gives_no_hint(tmp_path, capsys):
    schematic = _bjt_copy(tmp_path)
    (schematic.parent / "_spice" / "bjt_inverter.cir").unlink()
    config_path = write_config(schematic.parent, {"project": schematic.name, "studies": [op_study()]})

    assert main(["run", str(config_path)]) == 1

    err = capsys.readouterr().err
    assert str(schematic.parent / "_spice" / "bjt_inverter.cir") in err and "does not exist" in err
    assert "beside the schematic" not in err


def test_run_missing_netlist_names_old_netlist_beside_the_schematic(tmp_path, capsys):
    schematic = _bjt_copy(tmp_path)
    (schematic.parent / "_spice" / "bjt_inverter.cir").rename(schematic.parent / "bjt_inverter.cir")
    config_path = write_config(schematic.parent, {"project": schematic.name, "studies": [op_study()]})

    assert main(["run", str(config_path)]) == 1

    err = capsys.readouterr().err
    assert str(schematic.parent / "_spice" / "bjt_inverter.cir") in err
    assert str(schematic.parent / "bjt_inverter.cir") in err
    assert "now live in the _spice folder" in err and "Export the netlist again" in err
    assert (schematic.parent / "bjt_inverter.cir").is_file()  # left alone


def test_export_help_names_the_spice_folder(capsys):
    with pytest.raises(SystemExit):
        main(["export-netlist", "--help"])
    out = capsys.readouterr().out
    assert "_spice/<name>.<sheet>.cir" in out
    with pytest.raises(SystemExit):
        main(["run", "--help"])
    assert "_spice/data" in " ".join(capsys.readouterr().out.split())


def test_run_tran_csv_written_to_output_dir_when_given(tmp_path):
    config_path = write_config(tmp_path, bjt_config([tran_study()]))
    output_dir = tmp_path / "out"

    assert main(["run", "--output-dir", str(output_dir), str(config_path)]) == 0

    assert (output_dir / "transient-analysis_tran__Vout.csv").is_file()
    assert not (tmp_path / "transient-analysis_tran__Vout.csv").exists()


def test_run_help_shows_output_dir_flag(capsys):
    with pytest.raises(SystemExit):
        main(["run", "--help"])

    captured = capsys.readouterr()
    assert "--output-dir" in captured.out


# --- run_transient and sanitize_probe_name (2.1, 2.2, 3.1) ---


def test_run_transient_returns_waveform_with_multiple_points():
    waveforms = cli.run_transient(
        BJT_NETLIST, ["/Vout"], {"tstep": 1e-8, "tstop": 5e-7}
    )["voltage"]

    assert len(waveforms["/Vout"]) > 1
    for time, _value in waveforms["/Vout"]:
        assert isinstance(time, float)


def test_run_transient_raises_lookup_error_for_missing_probe():
    with pytest.raises(LookupError):
        cli.run_transient(BJT_NETLIST, ["/missing"], {"tstep": 1e-8, "tstop": 5e-7})


def test_sanitize_probe_name_replaces_slash():
    assert cli.sanitize_probe_name("/Vout") == "_Vout"


def test_sanitize_probe_name_replaces_other_unsafe_characters():
    assert cli.sanitize_probe_name("V(out)") == "V_out_"


def test_sanitize_probe_name_preserves_safe_characters():
    assert cli.sanitize_probe_name("R1.node-2_a") == "R1.node-2_a"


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

# --- netlist editor / simulator failure scenarios ---


def test_run_reports_unloadable_netlist_for_each_study(tmp_path, capsys):
    project = tmp_path / "bad.kicad_sch"
    project.write_text("")
    (tmp_path / "_spice").mkdir()
    (tmp_path / "_spice" / "bad.cir").write_text(".title t\nR1 a 0\n.end\n")
    config_path = write_config(
        tmp_path,
        {
            "project": str(project),
            "studies": [op_study(), {**op_study(), "id": "dc2"}],
        },
    )

    assert main(["run", "--output-dir", str(tmp_path), "--json", str(config_path)]) == 1

    results = json.loads(capsys.readouterr().out)["studies"]
    assert [r["status"] for r in results] == ["error", "error"]
    assert all(r["error"] for r in results)


def test_run_reports_simulator_failure_with_output(monkeypatch, tmp_path, capsys):
    exe = shell_exe(tmp_path / "fake-ngspice", 'echo "fatal: singular matrix" > "$5"\nexit 1\n')
    monkeypatch.setenv("NGSPICE_EXE", str(exe))
    config_path = write_config(tmp_path, divider_config([op_study()]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    out = capsys.readouterr().out
    assert "could not complete" in out and "singular matrix" in out


# --- component params (set parameters on a component) ---

CLK_DIR = Path(__file__).parent / "assets" / "clk_pulse"
CLK_NETLIST = CLK_DIR / "_spice" / "clk_pulse.cir"
CLK_SCHEMATIC = CLK_DIR / "clk_pulse.kicad_sch"


def clk_config(studies: list[dict], schematic: Path = CLK_SCHEMATIC) -> dict:
    return {"project": str(schematic), "studies": studies}


def _prepared_text(parameters: list[dict]) -> str:
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as directory:
        path = cli._prepare_netlist(CLK_NETLIST, ".op", parameters, directory)
        return path.read_text()


@pytest.mark.parametrize(
    "entry",
    [
        {"ref": "XRV1"},
        {"ref": "XRV1", "params": {}},
        {"ref": "XRV1", "params": ["POS"]},
        {"ref": "XRV1", "params": {"POS": 0.3}},
        {"ref": "XRV1", "params": {"": "0.3"}},
        {"ref": "R1", "value": 5},
    ],
)
def test_run_rejects_malformed_params_entries(tmp_path, capsys, entry):
    config_path = write_config(tmp_path, divider_config([op_study(parameters=[entry])]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "parameters" in captured.err.lower()


def test_prepare_netlist_sets_subcircuit_param():
    text = _prepared_text([{"ref": "XRV1", "params": {"POS": "0.3"}}])

    line = next(l for l in text.splitlines() if l.startswith("XRV1"))
    assert "POS=0.3" in line
    assert "R=100k" in line


def test_prepare_netlist_applies_value_and_params_in_order():
    text = _prepared_text([{"ref": "R2", "value": "22k", "params": {"tc1": "0.001"}}])

    line = next(l for l in text.splitlines() if l.startswith("R2"))
    assert "22k" in line
    assert "tc1=0.001" in line


@needs_sim
def test_params_only_study_runs_and_is_isolated_per_study(tmp_path, capsys, clk_project):
    def study(study_id, pos):
        return {
            "id": study_id,
            "name": study_id,
            "type": "op",
            "probes": ["/SHIFTED"],
            "parameters": [{"ref": "XRV1", "params": {"POS": pos}}],
            "sources": CLK_RAILS,
        }

    config_path = write_config(
        tmp_path, clk_config([study("low", "0.1"), study("high", "0.9")], clk_project), "clk.json"
    )

    assert main(["run", "--output-dir", str(tmp_path), "--json", str(config_path)]) == 0

    results = {s["id"]: s["probes"]["voltage"]["/SHIFTED"] for s in json.loads(capsys.readouterr().out)["studies"]}
    assert results["low"] != pytest.approx(results["high"])


def test_editing_layer_rejection_names_ref_and_param_and_is_isolated(tmp_path, capsys):
    config_path = write_config(
        tmp_path,
        divider_config(
            [
                op_study("ok"),
                op_study("bad", parameters=[{"ref": "R1", "params": {"nosuch": "1"}, "value": "1k"}]),
                op_study("bad2", parameters=[{"ref": "V1", "params": {"x": "1"}}]),
            ]
        ),
    )

    assert main(["run", "--output-dir", str(tmp_path), "--json", str(config_path)]) == 1

    studies = {s["id"]: s for s in json.loads(capsys.readouterr().out)["studies"]}
    assert studies["ok"]["status"] == "ok"
    assert studies["bad2"]["status"] == "error"
    assert "V1" in studies["bad2"]["error"] and "'x'" in studies["bad2"]["error"]


@needs_sim
def test_simulator_rejection_of_setting_is_reported_for_that_study(tmp_path, capsys, clk_project):
    bad = {
        "id": "bad",
        "name": "bad",
        "type": "op",
        "probes": ["/SHIFTED"],
        "parameters": [{"ref": "XRV1", "params": {"POS": "{undefined_var}"}}],
        "sources": CLK_RAILS,
    }
    good = {"id": "good", "name": "good", "type": "op", "probes": ["/SHIFTED"], "sources": CLK_RAILS}
    config_path = write_config(tmp_path, clk_config([bad, good], clk_project), "clk.json")

    assert main(["run", "--output-dir", str(tmp_path), "--json", str(config_path)]) == 1

    studies = {s["id"]: s for s in json.loads(capsys.readouterr().out)["studies"]}
    assert studies["good"]["status"] == "ok"
    assert studies["bad"]["status"] == "error"
    assert "undefined_var" in studies["bad"]["error"].lower() or "undefined" in studies["bad"]["error"].lower()


# --- source dc / ac settings ---

def _divider_prepared(parameters: list[dict]) -> str:
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as directory:
        return cli._prepare_netlist(DIVIDER_NETLIST, ".op", parameters, directory).read_text()


def _v1_line(text: str) -> str:
    return next(l for l in text.splitlines() if l.startswith("V1"))


def test_prepare_netlist_sets_source_dc_and_ac():
    line = _v1_line(_divider_prepared([{"ref": "V1", "dc": "9", "ac": "1"}]))

    assert "DC 9" in line
    assert "AC 1" in line


@pytest.mark.parametrize("keys", [("DC", "AC"), ("Dc", "aC"), ("dc", "ac")])
def test_source_keys_are_case_insensitive(keys):
    line = _v1_line(_divider_prepared([{"ref": "V1", keys[0]: "9", keys[1]: "1"}]))

    assert "DC 9" in line and "AC 1" in line


def test_last_spelling_of_a_source_key_wins():
    line = _v1_line(_divider_prepared([{"ref": "V1", "dc": "3", "DC": "9"}]))

    assert "DC 9" in line and "DC 3" not in line


def test_dc_only_entry_is_accepted_and_changes_result(tmp_path, capsys):
    config = divider_config([op_study(probes=["/Vout"], parameters=[{"ref": "V1", "DC": "10"}])])
    config_path = write_config(tmp_path, config)

    assert main(["run", "--output-dir", str(tmp_path), "--json", str(config_path)]) == 0

    assert json.loads(capsys.readouterr().out)["studies"][0]["probes"]["voltage"]["/Vout"] == pytest.approx(5.0)


@pytest.mark.parametrize("entry", [{"ref": "V1", "dc": ""}, {"ref": "V1", "AC": 1}, {"ref": "V1", "ac": None}])
def test_run_rejects_malformed_dc_ac(tmp_path, capsys, entry):
    config_path = write_config(tmp_path, divider_config([op_study(parameters=[entry])]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "parameters" in captured.err.lower()


def test_dc_on_a_resistor_fails_only_that_study(tmp_path, capsys):
    config = divider_config([
        op_study("bad", probes=["/Vout"], parameters=[{"ref": "R1", "dc": "5"}]),
        op_study("good", probes=["/Vout"]),
    ])
    config_path = write_config(tmp_path, config)

    assert main(["run", "--output-dir", str(tmp_path), "--json", str(config_path)]) != 0

    out = capsys.readouterr().out
    assert "R1" in out and "dc" in out
    assert '"good"' in out


# --- netlist export ----------------------------------------------------------------------------

NEW_DIVIDER = ".title KiCad schematic\nR1 VCC /Vout 10k\nR2 /Vout 0 30k\nV1 VCC 0 DC 5\n.end\n"


@pytest.fixture
def divider_copy(tmp_path):
    """A copy of basic_R_divider whose fake kicad-cli export changes R2 to 30k."""
    import shutil

    project = tmp_path / "proj"
    shutil.copytree(ASSETS_DIR, project)
    (project / "basic_R_divider.src.cir").write_text(NEW_DIVIDER)
    return project


def test_export_netlist_command(tmp_path, monkeypatch, capsys, divider_copy):
    from tests.support import fake_kicad_cli

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    schematic = divider_copy / "basic_R_divider.kicad_sch"
    assert main(["export-netlist", str(schematic)]) == 0
    assert capsys.readouterr().out.strip() == f"Exported {divider_copy / '_spice' / 'basic_R_divider.cir'}"
    assert "R2 /Vout 0 30k" in (divider_copy / "_spice" / "basic_R_divider.cir").read_text()


def test_export_netlist_command_failure(tmp_path, monkeypatch, capsys, divider_copy):
    from tests.support import fake_kicad_cli

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, 'echo "Failed to load schematic"; exit 3\n')))
    assert main(["export-netlist", str(divider_copy / "basic_R_divider.kicad_sch")]) != 0
    captured = capsys.readouterr()
    assert captured.out == "" and "Failed to load schematic" in captured.err


@needs_sim
@pytest.mark.parametrize("first_export", [False, True])
def test_run_exports_netlist_first(tmp_path, monkeypatch, capsys, divider_copy, first_export):
    from tests.support import fake_kicad_cli

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    if first_export:
        (divider_copy / "_spice" / "basic_R_divider.cir").unlink()
    config = write_config(divider_copy, {"project": "basic_R_divider.kicad_sch", "studies": [op_study()]})
    assert main(["run", "--output-dir", str(tmp_path), "--export-netlist", str(config)]) == 0
    out = capsys.readouterr().out
    assert _parse_voltage_line(out.splitlines()[1]) == pytest.approx(3.75)  # R2 30k: the new netlist


def test_run_stops_when_export_fails(tmp_path, monkeypatch, capsys, divider_copy):
    monkeypatch.delenv("KICAD_CLI", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    calls = []
    monkeypatch.setattr(cli, "run_study", lambda *a, **k: calls.append(a))
    config = write_config(divider_copy, {"project": "basic_R_divider.kicad_sch", "studies": [op_study()]})
    assert main(["run", "--output-dir", str(tmp_path), "--export-netlist", str(config)]) != 0
    assert "kicad-cli was not found" in capsys.readouterr().err
    assert calls == []


@needs_sim
def test_run_without_flag_does_not_export(tmp_path, monkeypatch, capsys, divider_copy):
    from tests.support import fake_kicad_cli

    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, calls=calls)))
    config = write_config(divider_copy, {"project": "basic_R_divider.kicad_sch", "studies": [op_study()]})
    assert main(["run", "--output-dir", str(tmp_path), str(config)]) == 0
    assert not calls.exists()
    assert _parse_voltage_line(capsys.readouterr().out.splitlines()[1]) == pytest.approx(2.5)


# --- model parameters (set parameters on a .model card) ---

ATT_DIR = Path(__file__).parent / "assets" / "attenuverters"
ATT_NETLIST = ATT_DIR / "_spice" / "attenuverters.cir"
ATT_SCHEMATIC = ATT_DIR / "attenuverters.kicad_sch"


def _att_prepared(parameters: list[dict]) -> str:
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as directory:
        return cli._prepare_netlist(ATT_NETLIST, ".op", parameters, directory).read_text()


def _model_line(text: str, name: str) -> str:
    return next(l for l in text.splitlines() if l.lower().startswith(f".model {name.lower()} "))


@pytest.mark.parametrize(
    "entry",
    [
        {"ref": "ARV1", "model": "__RV1", "params": {"position": "0.2"}},
        {"model": "", "params": {"position": "0.2"}},
        {"model": 5, "params": {"position": "0.2"}},
        {"model": "__RV1"},
        {"model": "__RV1", "params": {}},
        {"model": "__RV1", "params": ["position"]},
        {"model": "__RV1", "params": {"position": 0.2}},
        {"model": "__RV1", "params": {"position": "0.2"}, "value": "1k"},
        {"model": "__RV1", "params": {"position": "0.2"}, "dc": "1"},
        {"model": "__RV1", "params": {"position": "0.2"}, "DC": "1"},
        {"model": "__RV1", "params": {"position": "0.2"}, "ac": "1"},
    ],
)
def test_run_rejects_malformed_model_entries(tmp_path, capsys, entry):
    config_path = write_config(tmp_path, divider_config([op_study(parameters=[entry])]))

    assert main(["run", "--output-dir", str(tmp_path), str(config_path)]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "malformed 'parameters' entry" in captured.err


def test_model_entry_is_accepted_without_checking_the_model():
    study = op_study(parameters=[{"model": "__NOPE", "params": {"anything": "1"}}])
    cli.validate_config({"project": str(DIVIDER_SCHEMATIC), "studies": [study]})


def test_prepare_netlist_sets_model_param_on_that_model_only():
    text = _att_prepared([{"model": "__RV1", "params": {"position": "0.2"}}])

    assert "position=0.2" in _model_line(text, "__RV1")
    assert "position=0.5" in _model_line(text, "__RV2")
    assert "position=0.5" in _model_line(text, "__RV3")


def test_prepare_netlist_matches_model_name_in_any_case():
    lower = _att_prepared([{"model": "__rv1", "params": {"position": "0.2"}}])
    upper = _att_prepared([{"model": "__RV1", "params": {"position": "0.2"}}])

    assert lower == upper


def test_prepare_netlist_adds_unlisted_model_param():
    text = _att_prepared([{"model": "__RV1", "params": {"tc1": "0.001"}}])

    line = _model_line(text, "__RV1")
    assert "tc1=0.001" in line and "position=0.5" in line


def test_prepare_netlist_applies_model_and_component_entries_in_order():
    text = _att_prepared([{"ref": "R1a1", "value": "47k"}, {"model": "__RV1", "params": {"position": "0.2"}}])

    assert next(l for l in text.splitlines() if l.startswith("R1a1")).endswith("47k")
    assert "position=0.2" in _model_line(text, "__RV1")


def test_model_edit_errors_name_model_and_parameter_and_reason():
    with pytest.raises(cli.SpiceNetlistError) as unknown:
        _att_prepared([{"model": "__RV9", "params": {"position": "0.2"}}])
    assert "'__RV9'" in str(unknown.value) and "no model" in str(unknown.value)

    with pytest.raises(cli.SpiceNetlistError) as bad:
        _att_prepared([{"model": "__RV1", "params": {"position": "abc def"}}])
    assert "'__RV1'" in str(bad.value) and "'position'" in str(bad.value)


@pytest.fixture
def att_project(tmp_path):
    library = library_path()
    if library is None:
        pytest.skip("the openjellybean model library is unavailable")
    return localized_project(ATT_DIR, tmp_path / "att_project", "attenuverters", library)


@needs_sim
def test_attenuverters_config_wiper_study_differs_from_nominal(tmp_path, capsys, att_project):
    before = ATT_NETLIST.read_bytes()
    config = json.loads((ATT_DIR / "attenuverters.json").read_text())
    config["project"] = str(att_project)
    config_path = write_config(tmp_path, config, "att.json")

    assert main(["run", "--output-dir", str(tmp_path), "--json", str(config_path)]) == 0

    studies = {s["id"]: s for s in json.loads(capsys.readouterr().out)["studies"]}
    assert studies["nominal"]["status"] == studies["wiper_low"]["status"] == "ok"
    assert studies["nominal"]["probes"]["voltage"]["/YA"] != pytest.approx(
        studies["wiper_low"]["probes"]["voltage"]["/YA"]
    )
    assert ATT_NETLIST.read_bytes() == before


@needs_sim
def test_unknown_model_fails_only_that_study(tmp_path, capsys, att_project):
    def study(study_id, parameters):
        return {"id": study_id, "name": study_id, "type": "op", "probes": ["/YA"],
                "parameters": parameters, "sources": ATTENUVERTER_SOURCES}

    config = {"project": str(att_project), "studies": [
        study("bad", [{"model": "__RV9", "params": {"position": "0.2"}}]),
        study("good", [{"model": "__RV1", "params": {"position": "0.2"}}]),
    ]}
    config_path = write_config(tmp_path, config, "att.json")

    assert main(["run", "--output-dir", str(tmp_path), "--json", str(config_path)]) == 1

    studies = {s["id"]: s for s in json.loads(capsys.readouterr().out)["studies"]}
    assert studies["bad"]["status"] == "error" and "__RV9" in studies["bad"]["error"]
    assert studies["good"]["status"] == "ok"


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ({"ref": "R1", "params": {"": "10k"}}, "(ref 'R1'): a param with setting '10k' has no name."),
        ({"ref": "R1", "params": {"w": ""}}, "(ref 'R1'): param 'w' has no setting."),
        ({"ref": "R1", "params": {"": ""}}, "(ref 'R1'): a param has neither a name nor a setting; remove it."),
        ({"model": "__RV1", "params": {"": "0.2"}}, "(model '__RV1'): a param with setting '0.2' has no name."),
        ({"model": "__RV1", "params": {"position": ""}}, "(model '__RV1'): param 'position' has no setting."),
        ({"param": "R_base", "value": ""}, "(.param 'R_base'): a .param entry needs 'value'"),
        ({"ref": "R1"}, "(ref 'R1'): needs a 'value', 'params', 'dc' or 'ac'."),
    ],
)
def test_blank_param_errors_name_the_entry_and_param(entry, message):
    # Issue #15: the error says which entry and which param is incomplete, not just an index.
    study = op_study(parameters=[{"ref": "R2", "value": "1k"}, entry])
    with pytest.raises(cli.ConfigError) as raised:
        cli.validate_config({"project": str(DIVIDER_SCHEMATIC), "studies": [study]})
    assert "malformed 'parameters' entry at index 1 " + message in str(raised.value)


# --- studies on a sheet of a hierarchy -------------------------------------------------------

HIER_DIR = Path(__file__).parent / "assets" / "hier"


@pytest.fixture
def hier_copy(tmp_path):
    import shutil

    project = tmp_path / "hier"
    shutil.copytree(HIER_DIR, project, ignore=shutil.ignore_patterns("*-backups", "*.kicad_prl"))
    return project


def _sheet_study(study_id: str, sheet=None, probes=None) -> dict:
    study = op_study(study_id=study_id, name=study_id, probes=probes or ["/BIAS"])
    if sheet is not None:
        study["sheet"] = sheet
    return study


def _capture_runs(monkeypatch) -> list:
    runs = []

    def fake_run(netlist_path, study, *rest, **kwargs):
        runs.append((study["id"], Path(netlist_path).name))
        return {"id": study["id"], "name": study["name"], "status": "ok", "results": {}}

    monkeypatch.setattr(cli, "run_study", fake_run)
    monkeypatch.setattr(cli, "render_text", lambda *a, **k: "")
    return runs


def test_study_on_a_sheet_uses_its_netlist(hier_copy, monkeypatch):
    runs = _capture_runs(monkeypatch)
    (hier_copy / "_spice" / "hier.amp.bias.cir").write_text(".title x\n.end\n")
    studies = [_sheet_study("whole"), _sheet_study("bias", "/amp/bias/"), _sheet_study("short", "amp/bias")]
    config = write_config(hier_copy, {"project": "hier.kicad_sch", "studies": studies})
    assert main(["run", str(config)]) == 0
    assert runs == [("whole", "hier.cir"), ("bias", "hier.amp.bias.cir"), ("short", "hier.amp.bias.cir")]


@pytest.mark.parametrize("root", ["", "/"])
def test_empty_or_slash_sheet_is_the_whole_design(hier_copy, monkeypatch, root):
    runs = _capture_runs(monkeypatch)
    config = write_config(hier_copy, {"project": "hier.kicad_sch", "studies": [_sheet_study("s", root)]})
    assert main(["run", str(config)]) == 0
    assert runs == [("s", "hier.cir")]


def test_non_string_sheet_rejected(hier_copy, monkeypatch, capsys):
    runs = _capture_runs(monkeypatch)
    config = write_config(hier_copy, {"project": "hier.kicad_sch", "studies": [_sheet_study("s", 3)]})
    assert main(["run", str(config)]) != 0
    err = capsys.readouterr().err
    assert "'s'" in err and "'sheet'" in err
    assert runs == []


def test_missing_sheet_netlist_named(hier_copy, monkeypatch, capsys):
    runs = _capture_runs(monkeypatch)
    config = write_config(hier_copy, {"project": "hier.kicad_sch", "studies": [_sheet_study("a", "/amp/")]})
    assert main(["run", str(config)]) != 0
    assert "hier.amp.cir" in capsys.readouterr().err
    assert runs == []


def test_only_selected_studies_netlists_required(hier_copy, monkeypatch):
    runs = _capture_runs(monkeypatch)
    studies = [_sheet_study("whole"), _sheet_study("a", "/amp/")]
    config = write_config(hier_copy, {"project": "hier.kicad_sch", "studies": studies})
    assert main(["run", "--study-id", "whole", str(config)]) == 0
    assert runs == [("whole", "hier.cir")]


def test_two_paths_with_the_same_netlist_name(hier_copy, monkeypatch, capsys):
    runs = _capture_runs(monkeypatch)
    studies = [_sheet_study("a", "/a b/"), _sheet_study("b", "/a_b/")]
    config = write_config(hier_copy, {"project": "hier.kicad_sch", "studies": studies})
    assert main(["run", str(config)]) != 0
    err = capsys.readouterr().err
    assert "/a b/" in err and "/a_b/" in err
    assert runs == []


def test_run_exports_each_sheet_once(tmp_path, hier_copy, monkeypatch, capsys):
    from tests.support import fake_kicad_cli

    runs = _capture_runs(monkeypatch)
    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, calls=calls)))
    (hier_copy / "_spice" / "hier.cir").unlink()
    studies = [_sheet_study("a1", "/amp/"), _sheet_study("whole"), _sheet_study("a2", "/amp")]
    config = write_config(hier_copy, {"project": "hier.kicad_sch", "studies": studies})
    assert main(["run", "--output-dir", str(tmp_path), "--export-netlist", str(config)]) == 0
    exports = calls.read_text().splitlines()
    assert len(exports) == 2
    assert (hier_copy / "_spice" / "hier.cir").is_file() and (hier_copy / "_spice" / "hier.amp.cir").is_file()
    assert [name for _, name in runs] == ["hier.amp.cir", "hier.cir", "hier.amp.cir"]


def test_run_stops_when_a_sheet_does_not_resolve(tmp_path, hier_copy, monkeypatch, capsys):
    from tests.support import fake_kicad_cli

    runs = _capture_runs(monkeypatch)
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    config = write_config(hier_copy, {"project": "hier.kicad_sch", "studies": [_sheet_study("x", "/nope/")]})
    assert main(["run", "--output-dir", str(tmp_path), "--export-netlist", str(config)]) != 0
    assert "nope" in capsys.readouterr().err
    assert runs == []


def test_export_netlist_command_with_sheet(tmp_path, hier_copy, monkeypatch, capsys):
    from tests.support import fake_kicad_cli

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    assert main(["export-netlist", str(hier_copy / "hier.kicad_sch"), "--sheet", "/amp/bias/"]) == 0
    written = hier_copy / "_spice" / "hier.amp.bias.cir"
    assert capsys.readouterr().out.strip() == f"Exported {written}"
    assert written.is_file()


@needs_kicad
def test_real_export_netlist_command_with_sheet(hier_copy, monkeypatch, capsys):
    monkeypatch.delenv("KICAD_CLI", raising=False)
    assert main(["export-netlist", str(hier_copy / "hier.kicad_sch"), "--sheet", "/amp/bias/"]) == 0
    text = (hier_copy / "_spice" / "hier.amp.bias.cir").read_text()
    assert "R6 /BIAS" in text and "_NO_NET_" not in text


@needs_sim
@needs_kicad
def test_real_run_on_a_sheet(hier_copy, monkeypatch, capsys):
    monkeypatch.delenv("KICAD_CLI", raising=False)
    study = _sheet_study("bias", "/amp/bias/", probes=["/BIAS"])
    study["sources"] = [{"name": "half", "type": "V", "nets": ["V_HALF", "GND"], "DC": 4}]
    config = write_config(hier_copy, {"project": "hier.kicad_sch", "studies": [study]})
    assert main(["run", "--export-netlist", str(config)]) == 0
    assert _parse_voltage_line(capsys.readouterr().out.splitlines()[1]) == pytest.approx(2.0)


# --- the 'project' name ---

def _project_dir(tmp_path, *names):
    for name in names:
        (tmp_path / name).touch()
    return tmp_path / "study.json"


@pytest.mark.parametrize(
    "project, expected",
    [
        ("amp", "amp.kicad_sch"),
        ("amp.kicad_pro", "amp.kicad_sch"),
        ("amp.kicad_sch", "amp.kicad_sch"),
        ("amp.v2", "amp.v2.kicad_sch"),
        ("amp.KICAD_PRO", "amp.KICAD_PRO.kicad_sch"),
    ],
)
def test_resolve_schematic_forms(tmp_path, project, expected):
    config = _project_dir(tmp_path, "amp.kicad_sch", "amp.v2.kicad_sch", "amp.KICAD_PRO.kicad_sch")
    assert cli.resolve_schematic(config, project) == tmp_path / expected


def test_resolve_schematic_relative_and_absolute(tmp_path):
    (tmp_path / "board").mkdir()
    (tmp_path / "board" / "board.kicad_sch").touch()
    (tmp_path / "cfg").mkdir()
    config = tmp_path / "cfg" / "study.json"
    assert cli.resolve_schematic(config, "../board/board") == tmp_path / "cfg" / ".." / "board" / "board.kicad_sch"
    assert cli.resolve_schematic(config, str(tmp_path / "board" / "board")) == tmp_path / "board" / "board.kicad_sch"


@pytest.mark.parametrize("project", ["amp", "amp.kicad_pro"])
def test_resolve_schematic_missing_is_an_error(tmp_path, project):
    with pytest.raises(cli.ConfigError) as error:
        cli.resolve_schematic(tmp_path / "study.json", project)
    assert str(tmp_path / "amp.kicad_sch") in str(error.value) and repr(project) in str(error.value)


def test_resolve_schematic_missing_legacy_is_not_checked(tmp_path):
    assert cli.resolve_schematic(tmp_path / "study.json", "gone.kicad_sch") == tmp_path / "gone.kicad_sch"


@needs_sim
@pytest.mark.parametrize("project", ["basic_R_divider", "basic_R_divider.kicad_pro"])
def test_run_with_project_name(divider_copy, capsys, project):
    config = write_config(divider_copy, {"project": project, "studies": [op_study()]})
    assert main(["run", str(config)]) == 0
    assert _parse_voltage_line(capsys.readouterr().out.splitlines()[1]) == pytest.approx(2.5)


def test_run_export_passes_the_schematic(tmp_path, monkeypatch, divider_copy):
    from tests.support import fake_kicad_cli

    runs = _capture_runs(monkeypatch)
    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, calls=calls)))
    config = write_config(divider_copy, {"project": "basic_R_divider.kicad_pro", "studies": [op_study()]})
    assert main(["run", "--export-netlist", str(config)]) == 0
    assert calls.read_text().split()[-1] == str(divider_copy / "basic_R_divider.kicad_sch")
    assert runs


def test_run_sheet_study_with_kicad_pro_project(hier_copy, monkeypatch):
    (hier_copy / "_spice" / "hier.amp.cir").write_text(".title x\n.end\n")
    runs = _capture_runs(monkeypatch)
    config = write_config(hier_copy, {"project": "hier.kicad_pro", "studies": [_sheet_study("a", "/amp/")]})
    assert main(["run", str(config)]) == 0
    assert runs == [("a", "hier.amp.cir")]


def test_run_missing_schematic_fails_before_anything_runs(tmp_path, monkeypatch, capsys, divider_copy):
    from tests.support import fake_kicad_cli

    runs = _capture_runs(monkeypatch)
    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, calls=calls)))
    config = write_config(divider_copy, {"project": "gone", "studies": [op_study()]})
    assert main(["run", "--export-netlist", str(config)]) == 1
    assert "gone.kicad_sch" in capsys.readouterr().err
    assert runs == [] and not calls.exists()
