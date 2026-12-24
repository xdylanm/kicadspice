"""AC runs in the web server: run summary, unwrapped phase, windowed magnitude/phase, cursor values and CSV."""

import cmath
import json
import math
import shutil
from array import array
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from spiceanalyst.web import projects
from spiceanalyst.web.runs import AcProbe, AcRun, RunStore, unwrap_degrees
from spiceanalyst.web.server import create_app
from tests.support import needs_sim

ASSETS = Path(__file__).parent / "assets"
RC = "rc_lowpass/rc_lowpass.kicad_sch"
DIVIDER = "basic_R_divider/basic_R_divider.kicad_sch"


@pytest.fixture
def root(tmp_path):
    base = tmp_path / "root"
    for name in ("rc_lowpass", "basic_R_divider"):
        shutil.copytree(ASSETS / name, base / name)
    return base


@pytest.fixture
def client(root):
    return TestClient(create_app(root))


def run(client, study_id="bode", path=RC):
    response = client.post("/api/projects/run", json={"path": path, "study_id": study_id})
    assert response.status_code == 200, response.text
    return response.json()


def files_under(root: Path) -> set[str]:
    return {str(p.relative_to(root)) for p in root.rglob("*")}


# --- unwrap -----------------------------------------------------------------------------------


def test_unwrap_keeps_steps_within_180():
    values = [cmath.rect(1, math.radians(d)) for d in (0, -90, -170, -190, -260, -350, -370)]
    assert unwrap_degrees(values) == pytest.approx([0, -90, -170, -190, -260, -350, -370])


def test_unwrap_first_point_in_range():
    assert unwrap_degrees([complex(-1, 0)]) == [180.0]
    assert unwrap_degrees([complex(-1, -0.0)]) == [180.0]
    assert unwrap_degrees([cmath.rect(1, math.radians(-100))]) == pytest.approx([-100])


# --- AcRun unit behaviour ---------------------------------------------------------------------


def two_point_run():
    probe = AcProbe("/out", array("d", [1, 0.1]), array("d", [0, 0]), array("d", [1, 0.1]), array("d", [0, -90]))
    return AcRun("r", array("d", [1e3, 1e4]), {("voltage", "/out"): probe}, stem="bode_ac")


def test_measure_interpolates_in_log_frequency():
    result = two_point_run().measure("/out", [10 ** 3.5], log=True)
    assert result["values"][0]["magnitude"] == pytest.approx(0.55)
    assert result["values"][0]["phase"] == pytest.approx(-45)


def test_measure_interpolates_in_linear_frequency():
    result = two_point_run().measure("/out", [5500], log=False)
    assert result["values"][0]["magnitude"] == pytest.approx(0.55)


def test_measure_outside_the_sweep():
    result = two_point_run().measure("/out", [5e6, 10], log=True)
    assert result["values"] == [{"f": 5e6, "magnitude": None, "phase": None}, {"f": 10, "magnitude": None, "phase": None}]


# --- runs through the server ------------------------------------------------------------------


@needs_sim
def test_ac_run_returns_a_summary(client, root):
    before = files_under(root)
    result = run(client)
    assert result["status"] == "ok" and result["type"] == "ac"
    assert result["f0"] == pytest.approx(10) and result["f1"] == pytest.approx(1e6)
    assert result["points"] == 101 and result["variation"] == "dec"
    out = result["probes"]["voltage"]["/out"]
    assert out["max"] == pytest.approx(1, abs=1e-3) and out["min"] == pytest.approx(1e-3, rel=0.01)  # one pole at 1 MHz
    assert files_under(root) == before  # no CSV or working file under the root


@needs_sim
def test_phase_unwrapped_past_minus_180(client):
    result = run(client, "three")
    body = {"traces": [{"probe": "/out3"}], "width": 1000}
    data = client.post(f"/api/runs/{result['run_id']}/waveforms", json=body).json()
    phase = data["traces"][0]["phase"]
    assert min(phase) < -200
    assert all(abs(b - a) < 180 for a, b in zip(phase, phase[1:]))
    assert -180 < phase[0] <= 180


@needs_sim
def test_ac_rerun_discards_previous(client):
    first = run(client)["run_id"]
    second = run(client)["run_id"]
    body = {"traces": [{"probe": "/out"}], "width": 100}
    assert client.post(f"/api/runs/{second}/waveforms", json=body).status_code == 200
    assert client.post(f"/api/runs/{first}/waveforms", json=body).status_code == 404


@needs_sim
def test_waveforms_full_resolution(client):
    run_id = run(client)["run_id"]
    data = client.post(f"/api/runs/{run_id}/waveforms", json={"traces": [{"probe": "/out"}], "width": 500}).json()
    assert data["decimated"] is False and data["points"] == 101 and data["scale"] == "log"
    assert len(data["frequency"]) == 101
    trace = data["traces"][0]
    assert trace["probe"] == "/out" and len(trace["magnitude"]) == len(trace["phase"]) == 101
    corner = min(range(101), key=lambda i: abs(math.log10(data["frequency"][i] / 1e3)))
    assert trace["magnitude"][corner] == pytest.approx(1 / math.sqrt(2), rel=0.01)
    assert trace["phase"][corner] == pytest.approx(-45, abs=1)


@needs_sim
def test_waveforms_decimate_on_log_columns(client):
    run_id = run(client)["run_id"]
    data = client.post(f"/api/runs/{run_id}/waveforms", json={"traces": [{"probe": "/out"}], "width": 10}).json()
    assert data["decimated"] is True
    assert len(data["frequency"]) <= 2 * 2 * 10 + 2  # magnitude and phase extremes per column, plus edges


@needs_sim
@pytest.mark.parametrize(
    "body",
    [{"t0": 0, "t1": 1}, {"scale": "log", "f0": 0}, {"scale": "ln"}, {"f0": 1e5, "f1": 1e3}],
)
def test_waveforms_bad_ac_window(client, body):
    run_id = run(client)["run_id"]
    response = client.post(f"/api/runs/{run_id}/waveforms", json={"traces": [{"probe": "/out"}], "width": 100, **body})
    assert response.status_code == 400


@needs_sim
def test_get_waveform_refused_for_ac(client):
    run_id = run(client)["run_id"]
    response = client.get(f"/api/runs/{run_id}/waveform", params={"probe": "/out", "width": 100})
    assert response.status_code == 400
    assert f"POST /api/runs/{run_id}/waveforms" in response.json()["error"]


@needs_sim
def test_tran_run_refuses_frequency_parameters(client, root):
    config = json.loads((root / "basic_R_divider/basic_R_divider.json").read_text())
    config["studies"].append(
        {"id": "tr", "name": "T", "type": "tran", "probes": ["/Vout"], "analysis": {"tstep": "1u", "tstop": "10u"}}
    )
    (root / "basic_R_divider/basic_R_divider.json").write_text(json.dumps(config))
    run_id = run(client, "tr", DIVIDER)["run_id"]
    response = client.post(f"/api/runs/{run_id}/waveforms", json={"traces": [{"probe": "/Vout"}], "width": 100, "f0": 1})
    assert response.status_code == 400
    assert client.get(f"/api/runs/{run_id}/csv", params={"probe": "/Vout", "f0": 1}).status_code == 400
    assert client.post(f"/api/runs/{run_id}/measure", json={"probe": "/Vout", "frequencies": [1]}).status_code == 400


@needs_sim
def test_measure_at_the_corner(client):
    run_id = run(client)["run_id"]
    data = client.post(f"/api/runs/{run_id}/measure", json={"probe": "/out", "frequencies": [1000, 5e6]}).json()
    assert data["values"][0]["magnitude"] == pytest.approx(1 / math.sqrt(2), rel=0.01)
    assert data["values"][0]["phase"] == pytest.approx(-45, abs=1)
    assert data["values"][1] == {"f": 5e6, "magnitude": None, "phase": None}


@needs_sim
@pytest.mark.parametrize("extra", [{"gate": {"t0": 0, "t1": 1}}, {"times": [1]}, {"options": {}}])
def test_measure_refuses_time_fields(client, extra):
    run_id = run(client)["run_id"]
    response = client.post(f"/api/runs/{run_id}/measure", json={"probe": "/out", "frequencies": [1000], **extra})
    assert response.status_code == 400
    assert next(iter(extra)) in response.json()["error"]


@needs_sim
def test_csv_whole_sweep(client, root):
    before = files_under(root)
    run_id = run(client)["run_id"]
    response = client.get(f"/api/runs/{run_id}/csv", params={"probe": "/out"})
    assert response.status_code == 200
    assert 'filename="bode_ac__out.csv"' in response.headers["content-disposition"]
    lines = response.text.strip().splitlines()
    assert lines[0] == "frequency,/out_re,/out_im"
    assert len(lines) == 102
    assert files_under(root) == before


@needs_sim
def test_csv_several_probes_over_a_range(client, root):
    config = json.loads((root / "rc_lowpass/rc_lowpass.json").read_text())
    config["studies"][0]["probes"] = {"voltage": ["/in", "/out"]}
    (root / "rc_lowpass/rc_lowpass.json").write_text(json.dumps(config))
    run_id = run(client)["run_id"]
    response = client.get(f"/api/runs/{run_id}/csv", params={"probe": ["/in", "/out"], "f0": 100, "f1": 1000})
    lines = response.text.strip().splitlines()
    assert lines[0] == "frequency,/in_re,/in_im,/out_re,/out_im"
    frequencies = [float(line.split(",")[0]) for line in lines[1:]]
    assert 100 <= frequencies[0] < 113 and frequencies[-1] <= 1000 and len(frequencies) >= 20


@needs_sim
def test_csv_time_range_refused_for_ac(client):
    run_id = run(client)["run_id"]
    assert client.get(f"/api/runs/{run_id}/csv", params={"probe": "/out", "t0": 0}).status_code == 400


def test_failed_ac_run_keeps_nothing(root, monkeypatch):
    store = RunStore(root.parent / "scratch")
    (root.parent / "scratch").mkdir()

    def fail(*args, **kwargs):
        raise RuntimeError("simulated AC failure")

    monkeypatch.setattr(projects, "simulate_ac", fail)
    result = projects.run_project_study(root, RC, "bode", store)
    assert result.pop("result_id")  # the failure is the study's latest result, but no run is kept
    assert result == {"id": "bode", "name": "Bode", "status": "error", "error": "simulated AC failure"}
