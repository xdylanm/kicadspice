"""Parameter sweeps: validation, point expansion, targets, the per-point runner, output files and summaries."""

import copy
import csv
import json
import shutil
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from spiceanalyst import cli, sweep
from spiceanalyst.cli import ConfigError, main, validate_config
from tests.support import library_path, localized_project, needs_sim

ASSETS = Path(__file__).parent / "assets"
ATT_DIR = ASSETS / "attenuverters"
RC_DIR = ASSETS / "rc_lowpass"
DIVIDER_DIR = ASSETS / "param_divider"


def _study(**extra):
    return {"id": "s", "name": "Swept", "type": "op", "probes": ["/out"], **extra}


def _validate(sweep_value, **extra):
    validate_config({"project": "x.kicad_sch", "studies": [_study(sweep=sweep_value, **extra)]})


def _axis(**fields):
    return {"targets": [{"param": "a"}], **fields}


# --- validation -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sweep_value", "fragment"),
    [
        ([], "non-empty list of axes"),
        ({"targets": []}, "non-empty list of axes"),
        (["axis"], "must be an object"),
        ([{"values": [1]}], "non-empty 'targets' list"),
        ([{"targets": [], "values": [1]}], "non-empty 'targets' list"),
        ([{"targets": ["a"], "values": [1]}], "must be an object"),
        ([{"targets": [{"ref": "R1"}], "values": [1]}], "not one of the target forms"),
        ([{"targets": [{"param": "a", "model": "M", "ref": "R1"}], "values": [1]}], "not one of the target forms"),
        ([{"targets": [{"ref": "R1", "field": "phase"}], "values": [1]}], "'field' must be 'value', 'dc' or 'ac'"),
        ([{"targets": [{"param": ""}], "values": [1]}], "'param' must be a non-empty string"),
        ([{"targets": [{"param": "a", "name": ""}], "values": [1]}], "'name' must be a non-empty string"),
        ([{"targets": [{"param": "a"}]}], "exactly one of 'step', 'num' or 'values'"),
        ([_axis(start=0, stop=1, step=0.1, num=3)], "exactly one of 'step', 'num' or 'values'"),
        ([_axis(values=[1], num=3, start=0, stop=1)], "exactly one of 'step', 'num' or 'values'"),
        ([_axis(stop=1, step=0.1)], "needs both 'start' and 'stop'"),
        ([_axis(start=0, num=3)], "needs both 'start' and 'stop'"),
        ([_axis(start=0, values=[1])], "not with 'values'"),
        ([{"targets": [{"param": "a"}, {"param": "b"}], "start": 0, "stop": 1, "num": 5}], "several targets, so it needs 'values'"),
        ([{"targets": [{"param": "a"}, {"param": "b"}], "start": 0, "stop": 1, "step": 1}], "several targets, so it needs 'values'"),
        ([_axis(start="abc", stop=1, step=0.1)], "'start' 'abc'"),
        ([_axis(start=0, stop="1 2", step=0.1)], "'stop' '1 2'"),
        ([_axis(start=0, stop=1, step=True)], "'step' True"),
        ([_axis(start=0, stop=1, step=0)], "'step' of zero"),
        ([_axis(start=0, stop=1, step=-0.1)], "points away from 'stop'"),
        ([_axis(start=0, stop=1, num=1)], "at least 2"),
        ([_axis(start=0, stop=1, num=2.5)], "at least 2"),
        ([_axis(start=0, stop=1, num=True)], "at least 2"),
        ([_axis(start=1, stop=10, num=3, scale="exp")], "'lin' or 'log'"),
        ([_axis(start=1, stop=10, step=1, scale="log")], "only applies with 'num'"),
        ([_axis(values=[1], scale="lin")], "only applies with 'num'"),
        ([_axis(start=0, stop=10, num=3, scale="log")], "nonzero with the same sign"),
        ([_axis(start=-1, stop=10, num=3, scale="log")], "nonzero with the same sign"),
        ([_axis(values=[])], "non-empty 'values' list"),
        ([_axis(values=[True])], "'values' item True"),
        ([_axis(values=[""])], "'values' item ''"),
        ([_axis(values=["1\n2"])], "single-line"),
        ([_axis(values=[[1]])], "'values' item [1]"),
        ([{"targets": [{"param": "a"}, {"param": "b"}, {"param": "c"}], "values": [[1, 2]]}], "[1, 2]"),
        ([{"targets": [{"param": "a"}, {"param": "b"}], "values": [1]}], "list of 2 values"),
        ([{"targets": [{"param": "a"}, {"param": "b"}], "values": [[1, None]]}], "holding None"),
        ([_axis(values=[1]), {"targets": [{"param": "a"}], "values": [2]}], "column name 'a'"),
        ([{"targets": [{"param": "x", "name": "vin"}, {"param": "y", "name": "vin"}], "values": [[1, 2]]}], "'vin'"),
        ([{"targets": [{"param": "time"}], "values": [1]}], "'time', which is reserved"),
        ([{"targets": [{"param": "a", "name": "point"}], "values": [1]}], "'point', which is reserved"),
        ([{"targets": [{"param": "a", "name": "/out"}], "values": [1]}], "same as a probe column"),
        ([{"targets": [{"param": "a", "label": "   "}], "values": [1]}], "'label' must be a non-empty single-line"),
        ([{"targets": [{"param": "a", "label": 5}], "values": [1]}], "'label' must be a non-empty single-line"),
        ([{"targets": [{"param": "a", "label": "a\nb"}], "values": [1]}], "'label' must be a non-empty single-line"),
    ],
)
def test_invalid_sweep_rejected(sweep_value, fragment):
    with pytest.raises(ConfigError) as caught:
        _validate(sweep_value)
    assert "'Swept'" in str(caught.value)
    assert fragment in str(caught.value)


def test_range_on_zipped_axis_message_names_study():
    with pytest.raises(ConfigError, match=r"Study 'Swept' .*several targets, so it needs 'values'"):
        _validate([{"targets": [{"param": "a"}, {"param": "b"}], "start": 0, "stop": 1, "num": 5}])


def test_valid_sweeps_accepted():
    _validate([
        {"targets": [{"model": "__RV1", "param": "position", "name": "pos"}], "start": 0, "stop": 1, "num": 11},
        {"targets": [{"param": "vin"}], "values": [-5, "0", "{2*R}"]},
        {"targets": [{"ref": "R5", "field": "value"}], "start": "1k", "stop": "10k", "step": "1k"},
        {"targets": [{"ref": "V1", "field": "dc"}, {"ref": "X1", "param": "gain"}], "values": [[1, 2], ["3", "4"]]},
        {"targets": [{"ref": "C1", "field": "value"}], "start": "1n", "stop": "1u", "num": 4, "scale": "log"},
    ])


def test_labels_may_repeat_and_look_reserved():
    _validate([
        {"targets": [{"param": "a", "label": "Gain"}, {"param": "b", "label": "Gain"}], "values": [[1, 2]]},
        {"targets": [{"param": "c", "label": "time"}], "values": [1]},
    ])


def test_display_name():
    assert sweep.display_name({"param": "a", "label": "  Gain pot "}) == "Gain pot"
    assert sweep.display_name({"model": "__RV8", "param": "position"}) == "__RV8.position"
    target = {"param": "a", "name": "vin", "label": "Input"}
    assert sweep.display_name(target) == "Input" and sweep.column_name(target) == "vin"


def test_invalid_sweep_rejected_by_run_without_sweep_flag(tmp_path, capsys):
    config = tmp_path / "c.json"
    config.write_text(json.dumps({
        "project": "x.kicad_sch",
        "studies": [_study(sweep=[_axis(start=0, stop=1, step=0)])],
    }))
    assert main(["run", str(config)]) == 1
    error = capsys.readouterr().err
    assert "'Swept'" in error and "'step' of zero" in error


def test_example_configs_are_valid():
    for path in (ATT_DIR / "attenuverters_sweep.json", RC_DIR / "rc_lowpass_sweep.json"):
        validate_config(json.loads(path.read_text()))


# --- expansion ------------------------------------------------------------------------------------


def test_nested_axes_form_outer_product():
    points = sweep.expand_points([
        {"targets": [{"param": "a"}], "values": [1, 2]},
        {"targets": [{"param": "b"}], "values": [10, 20, 30]},
    ])
    assert points == [("1", "10"), ("1", "20"), ("1", "30"), ("2", "10"), ("2", "20"), ("2", "30")]


def test_step_range_reaches_stop():
    values = sweep.axis_values(_axis(start=0, stop=1, step=0.1))
    assert [v for (v,) in values] == ["0", "0.1", "0.2", "0.3", "0.4", "0.5", "0.6", "0.7", "0.8", "0.9", "1"]


def test_step_range_negative_going():
    assert sweep.axis_values(_axis(start=1, stop=-1, step=-0.5)) == [("1",), ("0.5",), ("0",), ("-0.5",), ("-1",)]


def test_step_range_spice_numbers_and_partial_last_step():
    assert sweep.axis_values(_axis(start="1k", stop="3.5k", step="1k")) == [("1000",), ("2000",), ("3000",)]


def test_num_range_linear():
    assert sweep.axis_values(_axis(start=0, stop=1, num=5)) == [("0",), ("0.25",), ("0.5",), ("0.75",), ("1",)]


def test_log_range():
    values = sweep.axis_values(_axis(start="1k", stop="1Meg", num=4, scale="log"))
    assert values == [("1000",), ("10000",), ("100000",), ("1000000",)]


def test_log_range_negative():
    assert sweep.axis_values(_axis(start=-1, stop=-100, num=3, scale="log")) == [("-1",), ("-10",), ("-100",)]


def test_zipped_tuples():
    axis = {"targets": [{"param": "a"}, {"param": "b"}, {"param": "c"}], "values": [[1, 2, 3], [4, 5, 6]]}
    assert sweep.expand_points([axis]) == [("1", "2", "3"), ("4", "5", "6")]


def test_expression_values_pass_through():
    assert sweep.expand_points([_axis(values=["{R}", "{2*R}"])]) == [("{R}",), ("{2*R}",)]


def test_values_need_not_be_monotonic_and_floats_keep_their_value():
    assert sweep.axis_values(_axis(values=[3, 1.5, 2])) == [("3",), ("1.5",), ("2",)]


def test_point_count():
    assert sweep.point_count([_axis(start=0, stop=1, num=11), {"targets": [{"param": "b"}], "values": [1, 2]}]) == 22


# --- targets --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("target", "column", "entry"),
    [
        ({"param": "vin"}, "vin", {"param": "vin", "value": "5"}),
        ({"model": "__RV1", "param": "position"}, "__RV1.position", {"model": "__RV1", "params": {"position": "5"}}),
        ({"ref": "R5", "field": "value"}, "R5", {"ref": "R5", "value": "5"}),
        ({"ref": "V1", "field": "dc"}, "V1.dc", {"ref": "V1", "dc": "5"}),
        ({"ref": "V1", "field": "ac"}, "V1.ac", {"ref": "V1", "ac": "5"}),
        ({"ref": "X1", "param": "gain"}, "X1.gain", {"ref": "X1", "params": {"gain": "5"}}),
        ({"param": "vin", "name": "Vin"}, "Vin", {"param": "vin", "value": "5"}),
    ],
)
def test_target_column_and_parameter_entry(target, column, entry):
    assert sweep.column_name(target) == column
    produced = sweep.parameter_entry(target, "5")
    assert produced == entry
    # The entry is one cli's own validation accepts.
    validate_config({"project": "x", "studies": [_study(parameters=[produced])]})


# --- running (simulation) -------------------------------------------------------------------------


@pytest.fixture
def att_sweep(tmp_path):
    """The attenuverters project, library localized, with attenuverters_sweep.json beside it."""
    library = library_path()
    if library is None:
        pytest.skip("the openjellybean model library is unavailable")
    schematic = localized_project(ATT_DIR, tmp_path / "att", "attenuverters", library)
    config = schematic.parent / "attenuverters_sweep.json"
    shutil.copy(ATT_DIR / "attenuverters_sweep.json", config)
    return config


def _divider_config(tmp_path, studies):
    config = tmp_path / "divider.json"
    config.write_text(json.dumps({"project": str(DIVIDER_DIR / "param_divider.kicad_sch"), "studies": studies}))
    return config


def _rc_config(tmp_path, studies=None):
    data = json.loads((RC_DIR / "rc_lowpass_sweep.json").read_text())
    data["project"] = str(RC_DIR / "rc_lowpass.kicad_sch")
    if studies is not None:
        data["studies"] = studies
    tmp_path.mkdir(parents=True, exist_ok=True)
    config = tmp_path / "rc.json"
    config.write_text(json.dumps(data))
    return config


def _run_json(capsys, *args):
    code = main(["run", *map(str, args), "--json"])
    return code, json.loads(capsys.readouterr().out)["studies"]


@needs_sim
def test_attenuverters_wiper_sweep(att_sweep, tmp_path, capsys):
    out = tmp_path / "out"
    code, studies = _run_json(capsys, att_sweep, "--study-id", "wiper", "--sweep", "--output-dir", out)
    assert code == 0
    (result,) = studies
    assert result["status"] == "ok"
    assert result["sweep"]["points"] == 11 and result["sweep"]["failed"] == 0
    table = pq.read_table(out / "rv1-wiper-sweep_op.parquet")
    assert table.column_names == ["point", "__RV1.position", "/YA"]
    assert table.num_rows == 11
    assert table.column("point").to_pylist() == list(range(11))
    assert table.column("__RV1.position").to_pylist() == pytest.approx([i / 10 for i in range(11)])
    ya = table.column("/YA").to_pylist()
    assert ya[0] != pytest.approx(ya[10])
    with (out / "rv1-wiper-sweep_op.csv").open() as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == ["point", "__RV1.position", "/YA"]
    assert len(rows) == 12
    assert [float(row[2]) for row in rows[1:]] == pytest.approx(ya)
    assert sorted(p.name for p in out.iterdir()) == [
        "rv1-wiper-sweep_op.csv", "rv1-wiper-sweep_op.parquet", "rv1-wiper-sweep_op.sweep.json",
    ]


@needs_sim
def test_swept_value_replaces_nominal(att_sweep, tmp_path, capsys):
    data = json.loads(att_sweep.read_text())
    study = data["studies"][0]  # parameters set position 0.2
    study["sweep"] = [{"targets": [{"model": "__RV1", "param": "position"}], "values": [0.2, 0, 1]}]
    att_sweep.write_text(json.dumps(data))
    _, nominal = _run_json(capsys, att_sweep, "--study-id", "wiper", "--output-dir", tmp_path / "n")
    _, swept = _run_json(capsys, att_sweep, "--study-id", "wiper", "--sweep", "--output-dir", tmp_path / "s")
    ya = pq.read_table(tmp_path / "s" / "rv1-wiper-sweep_op.parquet").column("/YA").to_pylist()
    assert ya[0] == pytest.approx(nominal[0]["probes"]["voltage"]["/YA"])
    assert ya[1] != pytest.approx(ya[0]) and ya[2] != pytest.approx(ya[0])


@needs_sim
def test_two_axis_sweep_with_source_through_param(att_sweep, tmp_path, capsys):
    code = main(["run", str(att_sweep), "--study-id", "wiper_vin", "--sweep", "--output-dir", str(tmp_path / "o")])
    text = capsys.readouterr().out
    assert code == 0
    assert "== RV1 wiper against input (op, sweep: 9 points) ==" in text
    assert "point 0: pos=0, vin=-5  ok" in text
    assert "point 8: pos=1, vin=5  ok" in text
    table = pq.read_table(tmp_path / "o" / "rv1-wiper-against-input_op.parquet").to_pylist()
    assert [(row["pos"], row["vin"]) for row in table][:3] == [(0, -5), (0, 0), (0, 5)]
    # At each wiper position the output moves with the input.
    for pos in (0, 0.5, 1):
        by_vin = {row["vin"]: row["/YA"] for row in table if row["pos"] == pos}
        assert by_vin[-5] != pytest.approx(by_vin[5])


@needs_sim
def test_expression_values_reach_the_netlist(tmp_path, capsys):
    config = _divider_config(tmp_path, [{
        "id": "op", "name": "Div", "type": "op", "probes": ["/Vout"],
        "sweep": [{"targets": [{"param": "n"}], "values": ["{m}", "{2*m}"]}],
    }])
    code, (result,) = _run_json(capsys, config, "--sweep", "--output-dir", tmp_path / "o")
    assert code == 0
    table = pq.read_table(tmp_path / "o" / "div_op.parquet")
    assert table.schema.field("n").type == "string"
    assert table.column("n").to_pylist() == ["{m}", "{2*m}"]
    assert table.column("/Vout").to_pylist() == pytest.approx([2.5, 5 / 3])


@needs_sim
def test_one_point_fails_others_written(tmp_path, capsys):
    config = _divider_config(tmp_path, [{
        "id": "op", "name": "Div", "type": "op", "probes": ["/Vout"],
        "sweep": [{"targets": [{"param": "n"}], "values": ["2", "{undefined_q}", "6"]}],
    }])
    out = tmp_path / "o"
    code, (result,) = _run_json(capsys, config, "--sweep", "--output-dir", out)
    assert code == 1
    assert result["status"] == "ok"
    assert result["sweep"]["points"] == 3 and result["sweep"]["failed"] == 1
    statuses = [entry["status"] for entry in result["sweep"]["results"]]
    assert statuses == ["ok", "error", "ok"]
    assert "undefined_q" in result["sweep"]["results"][1]["error"]
    table = pq.read_table(out / "div_op.parquet")
    assert table.column("point").to_pylist() == [0, 2]
    assert table.column("/Vout").to_pylist() == pytest.approx([2.5, 1.25])
    sidecar = json.loads((out / "div_op.sweep.json").read_text())
    assert sidecar["study"] == {"id": "op", "name": "Div", "type": "op"}
    assert sidecar["sweep"] == [{"targets": [{"param": "n"}], "values": ["2", "{undefined_q}", "6"]}]
    assert sidecar["columns"] == [{"name": "n", "target": {"param": "n"}}]
    assert [p["point"] for p in sidecar["points"]] == [0, 1, 2]
    assert sidecar["points"][1]["status"] == "error" and "undefined_q" in sidecar["points"][1]["error"]
    assert sidecar["points"][0] == {"point": 0, "values": {"n": "2"}, "status": "ok"}
    with (out / "div_op.csv").open() as handle:
        rows = list(csv.reader(handle))
    assert [row[0] for row in rows[1:]] == ["0", "2"]


@needs_sim
def test_missing_target_fails_every_point_and_other_studies_run(tmp_path, capsys):
    config = _divider_config(tmp_path, [
        {"id": "r99", "name": "R99", "type": "op", "probes": ["/Vout"],
         "sweep": [{"targets": [{"ref": "R99", "field": "value"}], "values": ["1k", "2k"]}]},
        {"id": "op", "name": "Div", "type": "op", "probes": ["/Vout"]},
    ])
    code, (missing, other) = _run_json(capsys, config, "--sweep", "--output-dir", tmp_path / "o")
    assert code == 1
    assert missing["status"] == "error"
    assert missing["sweep"]["failed"] == 2
    assert all("R99" in entry["error"] for entry in missing["sweep"]["results"])
    assert other["status"] == "ok"


@needs_sim
def test_base_parameter_failure_is_a_study_error(tmp_path, capsys):
    config = _divider_config(tmp_path, [{
        "id": "op", "name": "Div", "type": "op", "probes": ["/Vout"],
        "parameters": [{"ref": "R99", "value": "1k"}],
        "sweep": [{"targets": [{"param": "n"}], "values": ["1", "2"]}],
    }])
    code = main(["run", str(config), "--sweep", "--output-dir", str(tmp_path / "o")])
    text = capsys.readouterr().out
    assert code == 1
    assert "== Div (op, sweep: 2 points) ==" in text and "ERROR: Cannot set value '1k' on 'R99'" in text
    assert not (tmp_path / "o").exists() or not list((tmp_path / "o").iterdir())


@needs_sim
def test_parallel_run_gives_same_rows(tmp_path, capsys):
    config = _divider_config(tmp_path, [{
        "id": "op", "name": "Div", "type": "op", "probes": ["/Vout"],
        "sweep": [{"targets": [{"param": "n"}], "start": 1, "stop": 3, "num": 5},
                  {"targets": [{"param": "m"}], "values": [1, 2]}],
    }])
    assert main(["run", str(config), "--sweep", "--jobs", "1", "--output-dir", str(tmp_path / "a")]) == 0
    assert main(["run", str(config), "--sweep", "--jobs", "4", "--output-dir", str(tmp_path / "b")]) == 0
    capsys.readouterr()
    one = pq.read_table(tmp_path / "a" / "div_op.parquet")
    four = pq.read_table(tmp_path / "b" / "div_op.parquet")
    assert one.equals(four)
    assert one.column("point").to_pylist() == list(range(10))
    assert pq.ParquetFile(tmp_path / "b" / "div_op.parquet").num_row_groups == 10


@needs_sim
def test_tran_sweep_is_long_format(tmp_path, capsys):
    out = tmp_path / "o"
    code = main(["run", str(_rc_config(tmp_path)), "--study-id", "step_r1", "--sweep", "--output-dir", str(out)])
    text = capsys.readouterr().out
    assert code == 0
    assert "== Step response vs R1 (tran, sweep: 3 points) ==" in text
    assert "point 1: R1=2k  ok" in text
    path = out / "step-response-vs-r1_tran.parquet"
    table = pq.read_table(path)
    assert table.column_names == ["point", "R1", "time", "/out"]
    assert table.column("R1").type == "double"
    assert pq.ParquetFile(path).num_row_groups == 3
    rows = table.to_pylist()
    for point, r1 in enumerate((1000.0, 2000.0, 4000.0)):
        samples = [row for row in rows if row["point"] == point]
        assert samples and all(row["R1"] == r1 for row in samples)
        times = [row["time"] for row in samples]
        assert times == sorted(times) and times[-1] == pytest.approx(1e-3)
    # A larger R charges more slowly, so the output at the end is lower.
    final = [max((r for r in rows if r["point"] == p), key=lambda r: r["time"])["/out"] for p in range(3)]
    assert final[0] > final[1] > final[2]
    assert sorted(p.name for p in out.iterdir()) == [
        "step-response-vs-r1_tran.parquet", "step-response-vs-r1_tran.sweep.json",
    ]
    assert f"Parquet: {path}" in text and "CSV:" not in text


@needs_sim
def test_ac_sweep_columns(tmp_path, capsys):
    out = tmp_path / "o"
    assert main(["run", str(_rc_config(tmp_path)), "--study-id", "bode_r1", "--sweep", "--output-dir", str(out)]) == 0
    capsys.readouterr()
    table = pq.read_table(out / "bode-vs-r1_ac.parquet")
    assert table.column_names == ["point", "R1", "frequency", "/out_re", "/out_im"]
    assert table.num_rows == 3 * 21
    assert sorted(p.name for p in out.iterdir()) == ["bode-vs-r1_ac.parquet", "bode-vs-r1_ac.sweep.json"]


@needs_sim
def test_without_sweep_flag_output_is_unchanged(tmp_path, capsys):
    plain = json.loads((RC_DIR / "rc_lowpass_sweep.json").read_text())
    for study in plain["studies"]:
        del study["sweep"]
    with_sweep = _rc_config(tmp_path)
    without = _rc_config(tmp_path / "plain", plain["studies"])
    assert main(["run", str(with_sweep), "--output-dir", str(tmp_path / "a")]) == 0
    text_a = capsys.readouterr().out
    assert main(["run", str(without), "--output-dir", str(tmp_path / "b")]) == 0
    text_b = capsys.readouterr().out
    names = ["bode-vs-r1_ac__out.csv", "step-response-vs-r1_tran__out.csv"]
    assert sorted(p.name for p in (tmp_path / "a").iterdir()) == names
    assert sorted(p.name for p in (tmp_path / "b").iterdir()) == names
    for name in names:
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()
    assert text_a.replace(str(tmp_path / "a"), "") == text_b.replace(str(tmp_path / "b"), "")
    assert "sweep:" not in text_a and ".parquet" not in text_a


# --- CLI limits, stems and summaries (simulation replaced) ----------------------------------------


@pytest.fixture
def fake_points(monkeypatch):
    """Replace each point's simulation with V(/out) = the sum of its numeric values; record the calls."""
    calls = []

    def fake(netlist_path, base, study, simulator, targets, index, values):
        calls.append(values)
        if "fail" in values:
            return sweep.PointResult(index, values, "error", "point failed on purpose")
        total = sum(cli.spice_number(v) or 0.0 for v in values)
        return sweep.PointResult(index, values, data={"voltage": {"/out": total}, "current": {}})

    monkeypatch.setattr(sweep, "_run_point", fake)
    monkeypatch.setattr(sweep, "load_study_netlist", lambda path, parameters: None)
    return calls


def _fake_config(tmp_path, studies):
    (tmp_path / "_spice").mkdir(exist_ok=True)
    (tmp_path / "_spice" / "x.cir").write_text(".title x\nR1 /out 0 1k\n.end\n")
    config = tmp_path / "c.json"
    config.write_text(json.dumps({"project": "x.kicad_sch", "studies": studies}))
    return config


BIG_SWEEP = [{"targets": [{"param": "a"}], "start": 0, "stop": 10, "step": 1},
             {"targets": [{"param": "b"}], "start": 0, "stop": 10, "step": 1}]


def test_sweep_runs_only_with_flag(tmp_path, capsys, fake_points, monkeypatch):
    config = _fake_config(tmp_path, [_study(sweep=[_axis(start=0, stop=1, num=11)])])
    nominal = []
    monkeypatch.setattr(cli, "run_operating_point",
                        lambda *a, **k: nominal.append(a) or {"voltage": {"/out": 1.0}, "current": {}})
    assert main(["run", str(config), "--output-dir", str(tmp_path / "o")]) == 0
    assert len(nominal) == 1 and fake_points == []
    assert not (tmp_path / "o").exists() or list((tmp_path / "o").iterdir()) == []
    assert "sweep:" not in capsys.readouterr().out
    assert main(["run", str(config), "--sweep", "--output-dir", str(tmp_path / "o")]) == 0
    assert len(fake_points) == 11
    assert (tmp_path / "o" / "swept_op.parquet").is_file()


def test_large_sweep_stopped(tmp_path, capsys, fake_points):
    config = _fake_config(tmp_path, [_study(sweep=BIG_SWEEP), {**_study(id="t"), "name": "Small"}])
    assert main(["run", str(config), "--sweep"]) == 1
    error = capsys.readouterr().err
    assert "'Swept'" in error and "121 points" in error and "--force-sweep" in error
    assert fake_points == []


def test_large_sweep_ignored_without_sweep_flag(tmp_path, capsys, monkeypatch):
    config = _fake_config(tmp_path, [_study(sweep=BIG_SWEEP)])
    monkeypatch.setattr(cli, "run_operating_point", lambda *a, **k: {"voltage": {"/out": 1.0}, "current": {}})
    assert main(["run", str(config), "--output-dir", str(tmp_path / "o")]) == 0


def test_large_sweep_forced(tmp_path, capsys, fake_points):
    config = _fake_config(tmp_path, [_study(sweep=BIG_SWEEP)])
    assert main(["run", str(config), "--sweep", "--force-sweep", "--output-dir", str(tmp_path / "o")]) == 0
    assert len(fake_points) == 121
    assert pq.read_table(tmp_path / "o" / "swept_op.parquet").num_rows == 121


@pytest.mark.parametrize("jobs", ["0", "-1", "two"])
def test_jobs_must_be_positive(tmp_path, capsys, jobs):
    config = _fake_config(tmp_path, [_study()])
    with pytest.raises(SystemExit) as caught:
        main(["run", str(config), "--sweep", "--jobs", jobs])
    assert caught.value.code != 0
    assert "--jobs" in capsys.readouterr().err


def test_same_name_studies_get_distinct_files(tmp_path, capsys, fake_points):
    axis = [_axis(values=[1, 2])]
    config = _fake_config(tmp_path, [_study(id="one", sweep=axis), _study(id="two", sweep=axis)])
    assert main(["run", str(config), "--sweep", "--output-dir", str(tmp_path / "o")]) == 0
    names = sorted(p.name for p in (tmp_path / "o").iterdir())
    assert names == [
        "swept_op_one.csv", "swept_op_one.parquet", "swept_op_one.sweep.json",
        "swept_op_two.csv", "swept_op_two.parquet", "swept_op_two.sweep.json",
    ]


def test_one_target_op_sweep_prints_table(tmp_path, capsys, fake_points):
    config = _fake_config(tmp_path, [_study(sweep=[_axis(start=0, stop=1, num=5)])])
    assert main(["run", str(config), "--sweep", "--output-dir", str(tmp_path / "o")]) == 0
    lines = capsys.readouterr().out.splitlines()
    out = tmp_path / "o"
    assert lines == [
        "== Swept (op, sweep: 5 points) ==",
        "a     /out",
        "0     0 V",
        "0.25  0.25 V",
        "0.5   0.5 V",
        "0.75  0.75 V",
        "1     1 V",
        f"CSV: {out / 'swept_op.csv'}",
        f"Parquet: {out / 'swept_op.parquet'}",
        f"Sidecar: {out / 'swept_op.sweep.json'}",
    ]


def test_labelled_op_table_and_json_keys(tmp_path, capsys, fake_points):
    config = _fake_config(tmp_path, [_study(sweep=[{"targets": [{"param": "a", "label": " Gain pot "}], "values": [1, 2]}])])
    assert main(["run", str(config), "--sweep", "--output-dir", str(tmp_path / "o")]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[1] == "Gain pot  /out" and lines[2] == "1         1 V"
    code, (result,) = _run_json(capsys, config, "--sweep", "--output-dir", tmp_path / "o")
    assert [r["values"] for r in result["sweep"]["results"]] == [{"a": "1"}, {"a": "2"}]


def test_labelled_sidecar_columns(tmp_path, capsys, fake_points):
    axis = {"targets": [{"param": "a", "label": " Gain "}, {"param": "b"}], "values": [[1, 2]]}
    config = _fake_config(tmp_path, [_study(sweep=[axis])])
    assert main(["run", str(config), "--sweep", "--output-dir", str(tmp_path / "o")]) == 0
    capsys.readouterr()
    sidecar = json.loads((tmp_path / "o" / "swept_op.sweep.json").read_text())
    assert sidecar["columns"] == [
        {"name": "a", "label": "Gain", "target": {"param": "a"}},
        {"name": "b", "target": {"param": "b"}},
    ]
    assert sidecar["points"][0]["values"] == {"a": "1", "b": "2"}
    assert (tmp_path / "o" / "swept_op.csv").read_text().splitlines()[0].startswith("point,a,b")


def test_failed_point_in_table_and_exit_status(tmp_path, capsys, fake_points):
    config = _fake_config(tmp_path, [_study(sweep=[_axis(values=[1, "fail", 3])])])
    assert main(["run", str(config), "--sweep", "--output-dir", str(tmp_path / "o")]) == 1
    text = capsys.readouterr().out
    assert "fail  ERROR: point failed on purpose" in text
    assert "3     3 V" in text


def test_multi_target_sweep_lists_points(tmp_path, capsys, fake_points):
    axis = {"targets": [{"param": "a"}, {"param": "b"}], "values": [[1, 2], ["fail", 4]]}
    config = _fake_config(tmp_path, [_study(sweep=[axis])])
    assert main(["run", str(config), "--sweep", "--output-dir", str(tmp_path / "o")]) == 1
    text = capsys.readouterr().out
    assert "point 0: a=1, b=2  ok" in text
    labelled = {"targets": [{"param": "a", "label": "Gain"}, {"param": "b"}], "values": [[1, 2]]}
    config = _fake_config(tmp_path, [_study(sweep=[labelled])])
    assert main(["run", str(config), "--sweep", "--output-dir", str(tmp_path / "o2")]) == 0
    assert "point 0: Gain=1, b=2  ok" in capsys.readouterr().out
    assert "point 1: a=fail, b=4  ERROR: point failed on purpose" in text


def test_json_summary(tmp_path, capsys, fake_points):
    config = _fake_config(tmp_path, [_study(sweep=[_axis(values=[1, "fail", 3])])])
    code, (result,) = _run_json(capsys, config, "--sweep", "--output-dir", tmp_path / "o")
    out = tmp_path / "o"
    assert code == 1
    assert result["id"] == "s" and result["name"] == "Swept" and result["status"] == "ok"
    assert result["sweep"]["points"] == 3 and result["sweep"]["failed"] == 1
    assert result["sweep"]["files"] == {
        "parquet": str(out / "swept_op.parquet"),
        "sidecar": str(out / "swept_op.sweep.json"),
        "csv": str(out / "swept_op.csv"),
    }
    assert result["sweep"]["results"] == [
        {"point": 0, "values": {"a": "1"}, "status": "ok"},
        {"point": 1, "values": {"a": "fail"}, "status": "error", "error": "point failed on purpose"},
        {"point": 2, "values": {"a": "3"}, "status": "ok"},
    ]
    assert set(result) == {"id", "name", "status", "sweep"}


def test_every_point_failed_is_study_error(tmp_path, capsys, fake_points):
    config = _fake_config(tmp_path, [_study(sweep=[_axis(values=["fail"])])])
    code, (result,) = _run_json(capsys, config, "--sweep", "--output-dir", tmp_path / "o")
    assert code == 1 and result["status"] == "error"
    assert pq.read_table(tmp_path / "o" / "swept_op.parquet").num_rows == 0


def test_text_target_column_when_any_value_is_not_a_number(tmp_path, capsys, fake_points):
    config = _fake_config(tmp_path, [_study(sweep=[_axis(values=["1k", "{R}"])])])
    main(["run", str(config), "--sweep", "--output-dir", str(tmp_path / "o")])
    capsys.readouterr()
    table = pq.read_table(tmp_path / "o" / "swept_op.parquet")
    assert table.schema.field("a").type == "string"
    assert table.column("a").to_pylist() == ["1k", "{R}"]


def test_sweep_config_is_not_mutated(tmp_path, capsys, fake_points):
    study = _study(sweep=[_axis(start=0, stop=1, num=3)])
    before = copy.deepcopy(study)
    config = _fake_config(tmp_path, [study])
    main(["run", str(config), "--sweep", "--output-dir", str(tmp_path / "o")])
    capsys.readouterr()
    sidecar = json.loads((tmp_path / "o" / "swept_op.sweep.json").read_text())
    assert sidecar["sweep"] == before["sweep"]


def test_cli_import_does_not_load_pyarrow():
    import subprocess
    import sys

    code = "import sys, spiceanalyst.cli; sys.exit(1 if 'pyarrow' in sys.modules else 0)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


def _documented_sweep_studies():
    text = (Path(__file__).parent.parent / "docs" / "usage.md").read_text()
    section = text.split("\n### Parameter Sweeps", 1)[1].split("\n### ", 1)[0]
    blocks = section.split("```json\n")[1:]
    return [json.loads(block.split("```", 1)[0]) for block in blocks]


def test_documented_sweep_examples_are_valid():
    studies = _documented_sweep_studies()
    assert len(studies) == 4
    validate_config({"project": "x.kicad_sch", "studies": studies})
    counts = {study["id"]: sweep.point_count(study["sweep"]) for study in studies}
    assert counts == {"wiper": 11, "nested": 18, "load": 5, "pos_only": 3}
    nested = sweep.expand_points(studies[1]["sweep"])
    assert nested[:3] == [("0", "-5", "10k", "10k"), ("0", "-5", "4.7k", "22k"), ("0", "0", "10k", "10k")]
    assert sweep.axis_values(studies[2]["sweep"][0]) == [("100",), ("1000",), ("10000",), ("100000",), ("1000000",)]


# --- disabled axes (sweep-editor) -----------------------------------------------------------------


def test_enabled_must_be_boolean():
    with pytest.raises(ConfigError, match=r"'Swept'.*'enabled' 'no' that must be true or false"):
        _validate([_axis(values=[1], enabled="no")])


def test_disabled_axis_still_validated():
    with pytest.raises(ConfigError, match="zero"):
        _validate([_axis(values=[1]), {**_axis(start=0, stop=1, step=0), "enabled": False}])


def test_disabled_axis_names_count_for_clashes():
    with pytest.raises(ConfigError, match="'a'"):
        _validate([_axis(values=[1]), {**_axis(values=[2]), "enabled": False}])


def test_disabled_axis_left_out_of_points():
    sweep_value = [
        {"targets": [{"param": "a"}], "values": [1, 2]},
        {"targets": [{"param": "b"}], "values": [10, 20, 30], "enabled": False},
    ]
    _validate(sweep_value)
    assert sweep.point_count(sweep_value) == 2
    assert sweep.sweep_targets(sweep_value) == [{"param": "a"}]
    assert sweep.expand_points(sweep_value) == [("1",), ("2",)]


def test_disabled_axis_run_has_no_column(tmp_path, capsys, fake_points):
    sweep_value = [
        {"targets": [{"param": "a"}], "values": [1, 2]},
        {"targets": [{"param": "b"}], "values": [10, 20, 30], "enabled": False},
    ]
    study = _study(parameters=[{"param": "b", "value": "5"}], sweep=sweep_value)
    config = _fake_config(tmp_path, [study])
    assert main(["run", str(config), "--sweep", "--output-dir", str(tmp_path / "o")]) == 0
    assert fake_points == [("1",), ("2",)]
    table = pq.read_table(tmp_path / "o" / "swept_op.parquet")
    assert table.column_names == ["point", "a", "/out"]
    sidecar = json.loads((tmp_path / "o" / "swept_op.sweep.json").read_text())
    assert sidecar["sweep"] == sweep_value
    assert all(set(point["values"]) == {"a"} for point in sidecar["points"])


def test_disabled_axis_not_counted_for_limit(tmp_path, capsys, fake_points):
    sweep_value = [BIG_SWEEP[0], {**BIG_SWEEP[1], "enabled": False}]
    config = _fake_config(tmp_path, [_study(sweep=sweep_value)])
    assert main(["run", str(config), "--sweep", "--output-dir", str(tmp_path / "o")]) == 0
    assert len(fake_points) == 11


def test_all_axes_disabled_runs_unswept(tmp_path, capsys, fake_points, monkeypatch):
    nominal = []
    monkeypatch.setattr(cli, "run_operating_point",
                        lambda *a, **k: nominal.append(a) or {"voltage": {"/out": 1.0}, "current": {}})
    disabled = _study(sweep=[{**BIG_SWEEP[0], "enabled": False}])
    plain = _study()
    config = _fake_config(tmp_path, [disabled])
    assert main(["run", str(config), "--sweep", "--output-dir", str(tmp_path / "a")]) == 0
    text_a = capsys.readouterr().out
    (tmp_path / "p").mkdir()
    config_plain = _fake_config(tmp_path / "p", [plain])
    assert main(["run", str(config_plain), "--sweep", "--output-dir", str(tmp_path / "b")]) == 0
    text_b = capsys.readouterr().out
    assert fake_points == [] and len(nominal) == 2
    assert sorted(p.name for p in (tmp_path / "a").iterdir()) == sorted(p.name for p in (tmp_path / "b").iterdir())
    assert "sweep:" not in text_a
    assert text_a.replace(str(tmp_path / "a"), "") == text_b.replace(str(tmp_path / "b"), "")


# --- hooks for UI runs ----------------------------------------------------------------------------


def _hook_study(tmp_path, values):
    (tmp_path / "x.cir").write_text(".title x\nR1 /out 0 1k\n.end\n")
    study = _study(sweep=[_axis(values=values)])
    validate_config({"project": "x.kicad_sch", "studies": [study]})
    return tmp_path / "x.cir", study


def test_on_point_sees_each_point_in_order(tmp_path, fake_points):
    netlist, study = _hook_study(tmp_path, [1, 2, 3, 4, 5])
    seen = []
    result = sweep.run_sweep_study(netlist, study, tmp_path, on_point=lambda p: seen.append((p.point, p.data)))
    assert [point for point, _ in seen] == [0, 1, 2, 3, 4]
    assert seen[2][1] == {"voltage": {"/out": 3.0}, "current": {}}
    assert "cancelled" not in result and result["sweep"]["points"] == 5


def test_should_stop_keeps_points_that_ran(tmp_path, fake_points):
    netlist, study = _hook_study(tmp_path, [1, 2, 3, 4, 5])
    seen = []
    result = sweep.run_sweep_study(netlist, study, tmp_path, on_point=lambda p: seen.append(p.point),
                                   should_stop=lambda: len(seen) >= 2)
    assert seen == [0, 1] and len(fake_points) == 2
    assert result["cancelled"] is True and result["sweep"]["points"] == 2
    assert pq.read_table(tmp_path / "swept_op.parquet").column("point").to_pylist() == [0, 1]
    sidecar = json.loads((tmp_path / "swept_op.sweep.json").read_text())
    assert [p["point"] for p in sidecar["points"]] == [0, 1]
    assert [row[0] for row in csv.reader((tmp_path / "swept_op.csv").open())][1:] == ["0", "1"]


def test_stop_after_last_point_is_not_cancelled(tmp_path, fake_points):
    netlist, study = _hook_study(tmp_path, [1, 2])
    result = sweep.run_sweep_study(netlist, study, tmp_path, should_stop=lambda: True)
    assert len(fake_points) == 1 and result["cancelled"] is True
    netlist, study = _hook_study(tmp_path, [1])
    result = sweep.run_sweep_study(netlist, study, tmp_path, should_stop=lambda: True)
    assert "cancelled" not in result and result["sweep"]["points"] == 1
