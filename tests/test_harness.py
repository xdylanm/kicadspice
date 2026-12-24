"""Harness source rendering, validation, and run-path tests."""

import json
from pathlib import Path

import pytest

from spiceanalyst import cli
from spiceanalyst.cli import main
from spiceanalyst.harness import (
    STIMULUS_FUNCTIONS,
    SourceError,
    missing_nets,
    render_harness,
    render_source,
    stimulus_functions_json,
    validate_sources,
)
from tests.support import CLK_RAILS, needs_sim

CLK_DIR = Path(__file__).parent / "assets" / "clk_pulse"
CLK_SCHEMATIC = CLK_DIR / "clk_pulse.kicad_sch"
CLK_NETLIST = CLK_DIR / "_spice" / "clk_pulse.cir"

SIN_SOURCE = {
    "name": "audio",
    "type": "V",
    "nets": ["/IN", "GND"],
    "DC": 0,
    "stimulus": {"type": "SIN", "params": {"vo": -4.5, "va": 4, "f": 8}},
}


def clk_config(tmp_path: Path, sources: list | None, schematic: Path = CLK_SCHEMATIC, **study_overrides) -> Path:
    study = {
        "id": "tran",
        "name": "Transient",
        "type": "tran",
        "probes": ["/SHIFTED"],
        "analysis": {"tstep": 1e-4, "tstop": 5e-3},
        **study_overrides,
    }
    if sources is not None:
        study["sources"] = sources
    path = tmp_path / "study.json"
    path.write_text(json.dumps({"project": str(schematic), "studies": [study]}))
    return path


# --- rendering ---


def test_render_sin_source():
    assert render_source(SIN_SOURCE) == "Vaudio /IN GND DC 0 SIN(-4.5 4 8)"


def test_render_dc_only_source():
    assert render_source({"name": "b", "type": "V", "nets": ["a", "0"], "DC": 3}) == "Vb a 0 DC 3"


def test_render_dc_defaults_to_zero():
    assert render_source({"name": "b", "type": "V", "nets": ["a", "0"]}) == "Vb a 0 DC 0"


def test_render_pulse_with_optional_params_fills_gaps():
    source = {"name": "p", "type": "V", "nets": ["a", "0"], "stimulus": {"type": "PULSE", "params": {"v1": 0, "v2": 5, "pw": 1e-3}}}
    assert render_source(source) == "Vp a 0 DC 0 PULSE(0 5 0 0 0 0.001)"


def test_render_harness_includes_dut_sources_and_analysis(tmp_path):
    text = render_harness(tmp_path / "dut.cir", [SIN_SOURCE], ".tran 1u 20m")
    lines = text.splitlines()
    assert f'.include "{(tmp_path / "dut.cir").resolve()}"' in lines
    assert "Vaudio /IN GND DC 0 SIN(-4.5 4 8)" in lines
    assert ".tran 1u 20m" in lines


def _source(stimulus: dict) -> dict:
    return {"name": "s", "type": "V", "nets": ["a", "0"], "stimulus": stimulus}


# The delta spec's table: parameters in SPICE order, required ones marked *.
SPEC_TABLE = {
    "PULSE": "v1* v2* td tr tf pw per np",
    "SIN": "vo* va* f td theta phase",
    "EXP": "v1* v2* td1 tau1 td2 tau2",
    "SFFM": "vo* va* fc mdi fm td phasem phasec",
    "AM": "vo* vmo* vma fm fc td phasem phasec",
    "TRNOISE": "na* nt* nalpha namp rtsam rtscapt rtsemt",
    "TRRANDOM": "type* ts* td param1 param2",
    "PWL": "r td",
}


def test_function_table_matches_spec():
    assert list(STIMULUS_FUNCTIONS) == ["PULSE", "SIN", "EXP", "PWL", "SFFM", "AM", "TRNOISE", "TRRANDOM"]
    for name, spec in SPEC_TABLE.items():
        params = STIMULUS_FUNCTIONS[name].params
        assert " ".join(p.name + ("*" if p.required else "") for p in params) == spec
    assert STIMULUS_FUNCTIONS["PWL"].points and all(p.named for p in STIMULUS_FUNCTIONS["PWL"].params)
    shape = stimulus_functions_json()
    assert shape[0]["name"] == "PULSE" and shape[0]["params"][5] == {
        "name": "pw", "label": "Pulse width", "required": False, "default": "TSTOP", "fillable": False, "fill": None, "named": False,
    }


def test_render_spice_strings_in_pulse():
    params = {"v1": 0, "v2": "3.3", "td": "1u", "tr": "10n", "tf": "10n", "pw": "2u", "per": "5u"}
    source = _source({"type": "PULSE", "params": params})
    validate_sources("tran", [source])
    assert render_source(source).endswith(" PULSE(0 3.3 1u 10n 10n 2u 5u)")


def test_sin_without_frequency():
    source = _source({"type": "SIN", "params": {"vo": 0, "va": 1}})
    validate_sources("tran", [source])
    assert render_source(source).endswith(" SIN(0 1)")


def test_gap_filled_with_default():
    source = _source({"type": "PULSE", "params": {"v1": 0, "v2": 5, "pw": "1m"}})
    validate_sources("tran", [source])
    assert render_source(source).endswith(" PULSE(0 5 0 0 0 1m)")


@pytest.mark.parametrize(
    "stimulus, missing, later",
    [
        ({"type": "PULSE", "params": {"v1": 0, "v2": 5, "per": "5u"}}, "pw", "per"),
        ({"type": "SFFM", "params": {"vo": 0, "va": 1, "fm": "1k"}}, "fc", "fm"),
        ({"type": "TRNOISE", "params": {"na": 0, "nt": "1u", "namp": "1m"}}, "nalpha", "namp"),
    ],
)
def test_gap_without_default_rejected(stimulus, missing, later):
    with pytest.raises(SourceError, match=f"'s'.*sets '{later}' but not '{missing}'"):
        validate_sources("tran", [_source(stimulus)])


def test_constant_default_fills():
    am = _source({"type": "AM", "params": {"vo": 0, "vmo": 1, "fm": "1k", "fc": "100k"}})
    rnd = _source({"type": "TRRANDOM", "params": {"type": 1, "ts": "1u", "param2": "0.5"}})
    validate_sources("tran", [am]); validate_sources("tran", [rnd])
    assert render_source(am).endswith(" AM(0 1 1 1k 100k)")
    assert render_source(rnd).endswith(" TRRANDOM(1 1u 0 1 0.5)")


def test_pwl_rendering():
    source = _source({"type": "PWL", "points": [[0, 0], ["1u", 5], ["2u", 5], ["3u", 0]], "params": {"r": 0, "td": "10u"}})
    validate_sources("tran", [source])
    assert render_source(source).endswith(" PWL(0 0 1u 5 2u 5 3u 0) r=0 td=10u")
    plain = _source({"type": "PWL", "points": [[0, 1]]})
    validate_sources("tran", [plain])
    assert render_source(plain).endswith(" PWL(0 1)")


@pytest.mark.parametrize(
    "points, fragment",
    [(None, "needs 'points'"), ([], "needs 'points'"), ([[1]], "malformed 'points' entry"), ([[0, "1 AC 1"]], r"points\[0\]\[1\]")],
)
def test_pwl_points_rejected(points, fragment):
    stimulus = {"type": "PWL"} if points is None else {"type": "PWL", "points": points}
    with pytest.raises(SourceError, match=fragment):
        validate_sources("tran", [_source(stimulus)])


def test_points_only_for_pwl():
    with pytest.raises(SourceError, match="does not take 'points'"):
        validate_sources("tran", [_source({"type": "SIN", "params": {"vo": 0, "va": 1}, "points": [[0, 0]]})])


# --- net check ---


def test_missing_nets_is_case_insensitive_and_allows_ground():
    assert missing_nets([{"nets": ["/in", "GND"]}], {"/IN"}) == []
    assert missing_nets([{"nets": ["/NOPE", "0"]}], {"/IN"}) == ["/NOPE"]


# --- validation ---


@pytest.mark.parametrize(
    "mutation, fragment",
    [
        (lambda s: s.update(nets=["/IN"]), "exactly two"),
        (lambda s: s.update(type="I"), "unsupported type"),
        (lambda s: s.pop("name"), "'name'"),
        (lambda s: s["stimulus"].update(type="SAW"), "unsupported stimulus type"),
        (lambda s: s["stimulus"]["params"].pop("va"), "'va'"),
        (lambda s: s["stimulus"]["params"].update(bogus=1), "unknown parameter"),
        (lambda s: s["stimulus"]["params"].update(va="1 AC 1"), "'audio' SIN stimulus parameter 'va'.*'1 AC 1'"),
        (lambda s: s["stimulus"]["params"].update(va="1)"), "parameter 'va'.*invalid value"),
        (lambda s: s["stimulus"]["params"].update(va=True), "parameter 'va'"),
        (lambda s: s["stimulus"].update(type="EXTERNAL"), "supported types are PULSE, SIN, EXP, PWL, SFFM, AM, TRNOISE, TRRANDOM"),
        (lambda s: s.update(DC="abc!"), "'DC'"),
        (lambda s: s.update(DC=True), "'DC'"),
    ],
)
def test_validate_sources_rejects(mutation, fragment):
    source = json.loads(json.dumps(SIN_SOURCE))
    mutation(source)
    with pytest.raises(SourceError, match=fragment):
        validate_sources("tran", [source])


@pytest.mark.parametrize("dc", ["450m", "1k", "{2*3}", 12, 0.45])
def test_validate_sources_accepts_spice_value_dc(dc):
    validate_sources("op", [{"name": "r", "type": "V", "nets": ["a", "GND"], "DC": dc}])


@pytest.mark.parametrize("dc", ["abc!", "5 R1", "5 AC 1", "5 SIN(0 1 1)", "", "5\nR1 a 0 1k", "x"])
def test_validate_sources_rejects_bad_dc_strings(dc):
    with pytest.raises(SourceError, match="'r'.*'DC'"):
        validate_sources("op", [{"name": "r", "type": "V", "nets": ["a", "GND"], "DC": dc}])


def test_render_string_dc_as_written_and_number_unchanged():
    assert render_source({"name": "b", "type": "V", "nets": ["a", "0"], "DC": "450m"}) == "Vb a 0 DC 450m"
    assert render_source({"name": "b", "type": "V", "nets": ["a", "0"], "DC": 12}) == "Vb a 0 DC 12"


def test_validate_sources_rejects_duplicates_and_non_list():
    with pytest.raises(SourceError, match="duplicate"):
        validate_sources("tran", [SIN_SOURCE, SIN_SOURCE])
    with pytest.raises(SourceError, match="must be a list"):
        validate_sources("tran", {})
    with pytest.raises(SourceError, match="must be an object"):
        validate_sources("tran", ["x"])


def test_validate_sources_accepts_valid():
    validate_sources("tran", [SIN_SOURCE])


def test_cli_rejects_bad_source_before_running(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, "run_ngspice", lambda *a, **k: pytest.fail("simulator must not run"))
    bad = json.loads(json.dumps(SIN_SOURCE))
    bad["stimulus"]["type"] = "SAW"
    assert main(["run", str(clk_config(tmp_path, [bad]))]) == 1
    assert "SAW" in capsys.readouterr().err


# --- run path (stubbed simulator) ---


def test_sources_route_through_harness_and_leave_netlist_unchanged(tmp_path, monkeypatch):
    before = CLK_NETLIST.read_bytes()
    seen = {}

    def fake_run(netlist, description, timeout=300.0, init="", **kwargs):
        seen["netlist"] = netlist
        seen["text"] = netlist.read_text()
        seen["dut"] = [p.name for p in netlist.parent.iterdir()]
        raise RuntimeError("stop")

    monkeypatch.setattr(cli, "run_ngspice", fake_run)
    main(["run", "--output-dir", str(tmp_path / "out"), str(clk_config(tmp_path, [SIN_SOURCE]))])
    assert seen["netlist"].name == "spiceanalyst-harness.cir"
    assert "Vaudio /IN GND DC 0 SIN(-4.5 4 8)" in seen["text"]
    assert ".tran 0.0001 0.005" in seen["text"]
    assert "spiceanalyst-netlist.cir" in seen["dut"]
    assert CLK_NETLIST.read_bytes() == before


def test_op_study_sources_route_through_harness(tmp_path, monkeypatch):
    seen = {}

    def fake_run(netlist, description, timeout=300.0, init="", **kwargs):
        seen["name"] = netlist.name
        seen["text"] = netlist.read_text()
        raise RuntimeError("stop")

    rails = [
        {"name": "p12", "type": "V", "nets": ["/VBUS_+12", "GND"], "DC": 12},
        {"name": "n12", "type": "V", "nets": ["GND", "/VBUS_-12"], "DC": "12"},
        {"name": "p5", "type": "V", "nets": ["+5V", "GND"], "DC": "450m"},
    ]
    monkeypatch.setattr(cli, "run_ngspice", fake_run)
    config = clk_config(tmp_path, rails)
    data = json.loads(config.read_text())
    data["studies"][0].update(id="op", type="op")
    data["studies"][0].pop("analysis")
    config.write_text(json.dumps(data))
    main(["run", "--output-dir", str(tmp_path / "out"), str(config)])
    assert seen["name"] == "spiceanalyst-harness.cir"
    assert "Vp12 /VBUS_+12 GND DC 12" in seen["text"]
    assert "Vn12 GND /VBUS_-12 DC 12" in seen["text"]
    assert "Vp5 +5V GND DC 450m" in seen["text"]
    assert ".op" in seen["text"]


def test_no_sources_runs_directly_on_edited_dut(tmp_path, monkeypatch):
    seen = {}

    def fake_run(netlist, description, timeout=300.0, init="", **kwargs):
        seen["name"] = netlist.name
        raise RuntimeError("stop")

    monkeypatch.setattr(cli, "run_ngspice", fake_run)
    main(["run", "--output-dir", str(tmp_path / "out"), str(clk_config(tmp_path, None))])
    assert seen["name"] == "spiceanalyst-netlist.cir"


@needs_sim
def test_unknown_source_net_is_per_study_error(tmp_path, capsys, clk_project):
    bad = {**SIN_SOURCE, "nets": ["/NOPE", "GND"]}
    config = tmp_path / "study.json"
    config.write_text(
        json.dumps(
            {
                "project": str(clk_project),
                "studies": [
                    {"id": "a", "name": "A", "type": "tran", "probes": ["/SHIFTED"], "analysis": {"tstep": 1e-4, "tstop": 1e-3}, "sources": [bad]},
                    {"id": "b", "name": "B", "type": "op", "probes": ["/SHIFTED"], "sources": CLK_RAILS},
                ],
            }
        )
    )
    code = main(["run", "--output-dir", str(tmp_path / "out"), str(config)])
    out = capsys.readouterr().out
    assert code == 1
    assert "'/NOPE'" in out
    assert "== A (tran) ==\nERROR" in out
    assert "== B (op) ==\n/SHIFTED:" in out


# --- integration ---


@needs_sim
def test_op_study_rails_from_harness_sources(tmp_path, capsys, clk_project):
    rails = [*CLK_RAILS[:2], {**CLK_RAILS[2], "DC": "5000m"}]
    study = {"id": "op", "name": "Op", "type": "op", "probes": ["/VBUS_+12", "/VBUS_-12", "+5V"], "sources": rails}
    config = tmp_path / "study.json"
    config.write_text(json.dumps({"project": str(clk_project), "studies": [study]}))
    assert main(["run", "--output-dir", str(tmp_path / "out"), "--json", str(config)]) == 0
    probes = json.loads(capsys.readouterr().out)["studies"][0]["probes"]
    assert probes["current"] == {}
    assert probes["voltage"] == pytest.approx({"/VBUS_+12": 12.0, "/VBUS_-12": -12.0, "+5V": 5.0})

@needs_sim
def test_clk_pulse_harness_source_drives_circuit(tmp_path, clk_project):
    out = tmp_path / "out"
    assert main(["run", "--output-dir", str(out), str(clk_config(tmp_path, [SIN_SOURCE, *CLK_RAILS], clk_project, analysis={"tstep": 1e-4, "tstop": 20e-3}))]) == 0
    rows = [float(r.split(",")[1]) for r in (out / "transient_tran__SHIFTED.csv").read_text().splitlines()[1:]]
    assert max(rows) - min(rows) > 1.0
    assert sorted(p.name for p in out.iterdir()) == ["transient_tran__SHIFTED.csv"]
