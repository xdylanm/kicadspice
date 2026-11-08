"""Harness source rendering, validation, and run-path tests."""

import json
from pathlib import Path

import pytest

from kicadspice import cli
from kicadspice.cli import main
from kicadspice.harness import SourceError, missing_nets, render_harness, render_source, validate_sources
from tests.support import CLK_RAILS, needs_sim

CLK_DIR = Path(__file__).parent / "assets" / "clk_pulse"
CLK_SCHEMATIC = CLK_DIR / "clk_pulse.kicad_sch"
CLK_NETLIST = CLK_DIR / "clk_pulse.cir"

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
        (lambda s: s["stimulus"]["params"].pop("f"), "'f'"),
        (lambda s: s["stimulus"]["params"].update(bogus=1), "unknown parameter"),
        (lambda s: s["stimulus"]["params"].update(f="8"), "numeric"),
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

    def fake_run(netlist, description, timeout=300.0):
        seen["netlist"] = netlist
        seen["text"] = netlist.read_text()
        seen["dut"] = [p.name for p in netlist.parent.iterdir()]
        raise RuntimeError("stop")

    monkeypatch.setattr(cli, "run_ngspice", fake_run)
    main(["run", "--output-dir", str(tmp_path / "out"), str(clk_config(tmp_path, [SIN_SOURCE]))])
    assert seen["netlist"].name == "clk_pulse.harness.cir"
    assert "Vaudio /IN GND DC 0 SIN(-4.5 4 8)" in seen["text"]
    assert ".tran 0.0001 0.005" in seen["text"]
    assert "clk_pulse.cir" in seen["dut"]
    assert CLK_NETLIST.read_bytes() == before


def test_op_study_sources_route_through_harness(tmp_path, monkeypatch):
    seen = {}

    def fake_run(netlist, description, timeout=300.0):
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
    assert seen["name"] == "clk_pulse.harness.cir"
    assert "Vp12 /VBUS_+12 GND DC 12" in seen["text"]
    assert "Vn12 GND /VBUS_-12 DC 12" in seen["text"]
    assert "Vp5 +5V GND DC 450m" in seen["text"]
    assert ".op" in seen["text"]


def test_no_sources_runs_directly_on_edited_dut(tmp_path, monkeypatch):
    seen = {}

    def fake_run(netlist, description, timeout=300.0):
        seen["name"] = netlist.name
        raise RuntimeError("stop")

    monkeypatch.setattr(cli, "run_ngspice", fake_run)
    main(["run", "--output-dir", str(tmp_path / "out"), str(clk_config(tmp_path, None))])
    assert seen["name"] == "clk_pulse.cir"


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
    assert "== A (a) ==\nERROR" in out
    assert "== B (b) ==\n/SHIFTED:" in out


# --- integration ---


@needs_sim
def test_op_study_rails_from_harness_sources(tmp_path, capsys, clk_project):
    rails = [*CLK_RAILS[:2], {**CLK_RAILS[2], "DC": "5000m"}]
    study = {"id": "op", "name": "Op", "type": "op", "probes": ["/VBUS_+12", "/VBUS_-12", "+5V"], "sources": rails}
    config = tmp_path / "study.json"
    config.write_text(json.dumps({"project": str(clk_project), "studies": [study]}))
    assert main(["run", "--output-dir", str(tmp_path / "out"), "--json", str(config)]) == 0
    probes = json.loads(capsys.readouterr().out)["studies"][0]["probes"]
    assert probes == pytest.approx({"/VBUS_+12": 12.0, "/VBUS_-12": -12.0, "+5V": 5.0})

@needs_sim
def test_clk_pulse_harness_source_drives_circuit(tmp_path, clk_project):
    out = tmp_path / "out"
    assert main(["run", "--output-dir", str(out), str(clk_config(tmp_path, [SIN_SOURCE, *CLK_RAILS], clk_project, analysis={"tstep": 1e-4, "tstop": 20e-3}))]) == 0
    rows = [float(r.split(",")[1]) for r in (out / "tran._SHIFTED.csv").read_text().splitlines()[1:]]
    assert max(rows) - min(rows) > 1.0
    assert sorted(p.name for p in out.iterdir()) == ["tran._SHIFTED.csv"]
