"""MCP run tools against real ngspice runs: summaries, data files, sweeps and measure."""

import csv
import json
import math
import threading
from pathlib import Path

import pytest

from tests.mcp_support import copy_assets, make_env
from tests.support import needs_sim
from tests.test_mcp import DIVIDER, RC, has_long_list

pytestmark = needs_sim


@pytest.fixture
def root(tmp_path):
    return copy_assets(tmp_path / "root", "basic_R_divider", "rc_lowpass", sweep=True)


@pytest.fixture
def plain_root(tmp_path):
    return copy_assets(tmp_path / "root", "basic_R_divider", "rc_lowpass")


def header(path):
    with open(path, newline="") as handle:
        return next(csv.reader(handle))


def test_op_summary_has_values_and_no_file(plain_root):
    with make_env(plain_root, DIVIDER) as env:
        error, result = env.call("run_study", study_id="op")
    assert not error and result["state"] == "done" and result["status"] == "ok"
    assert result["values"] == [{"name": "/Vout", "kind": "voltage", "unit": "V", "value": pytest.approx(2.5)}]
    assert "data_file" not in result and not (plain_root / "basic_R_divider" / "_spice" / "data").exists()


def test_ac_run_writes_a_csv_and_the_ui_sees_the_run(plain_root):
    with make_env(plain_root, RC) as env:
        error, result = env.call("run_study", study_id="bode")
        assert not error and result["state"] == "done"
        assert result["x"]["unit"] == "Hz" and result["x"]["quantity"] == "frequency"
        data = result["data_file"]
        assert data["path"] == str(plain_root / "rc_lowpass" / "_spice" / "data" / "bode_ac_bode.csv")
        assert data["columns"] == ["frequency", "/out_re", "/out_im"] == header(data["path"])
        assert not has_long_list(result, 3)
        shown = env.client.get("/api/projects/results", params={"path": RC}).json()["results"]["bode"]["result"]
    assert shown["status"] == "ok"


def test_tran_run_writes_a_csv_and_measures(root):
    with make_env(root, RC) as env:
        error, result = env.call("run_study", study_id="step_r1", nominal=True)
        assert not error and result["x"]["unit"] == "s" and "sweep" not in result
        assert result["data_file"]["columns"] == ["time", "/out"]
        assert Path(result["data_file"]["path"]).parts[-4:] == ("rc_lowpass", "_spice", "data", "step-response-vs-r1_tran_step_r1.csv")
        assert header(result["data_file"]["path"]) == ["time", "/out"]
        assert not has_long_list(result, 3)
        error, measured = env.call("measure", run_id=result["run_id"], probe="/out", times=[5e-4], gate={"t0": 0, "t1": 1e-3})
        assert not error and measured["unit"] == "V" and measured["run_id"] == result["run_id"]
        assert 0 < measured["values"][0]["value"] < 1 and measured["gate"]["max"] >= measured["gate"]["mean"]
        error, message = env.call("measure", run_id=result["run_id"], probe="/out", frequencies=[100])
        assert error and "frequencies" in message


def test_ac_measure(plain_root):
    with make_env(plain_root, RC) as env:
        _, result = env.call("run_study", study_id="bode")
        error, measured = env.call("measure", run_id=result["run_id"], probe="/out", frequencies=[1000])
        assert not error and measured["unit"] == "V" and measured["phase_unit"] == "deg"
        value = measured["values"][0]
        assert value["magnitude"] == pytest.approx(0.707, abs=0.02) and value["phase"] == pytest.approx(-45, abs=3)
        error, message = env.call("measure", run_id=result["run_id"], probe="/out", times=[1e-3])
        assert error and "times" in message


def test_ac_measure_in_db(plain_root):
    with make_env(plain_root, RC) as env:
        _, result = env.call("run_study", study_id="bode")
        error, measured = env.call("measure", run_id=result["run_id"], probe="/out", frequencies=[1000, 10000], magnitude="db")
        assert not error and measured["unit"] == "dBV" and measured["magnitude"] == "db" and measured["phase_unit"] == "deg"
        corner, decade = measured["values"]
        assert corner["magnitude"] == pytest.approx(-3.0, abs=0.2) and corner["phase"] == pytest.approx(-45, abs=3)
        assert decade["magnitude"] == pytest.approx(-20.0, abs=0.3)
        error, linear = env.call("measure", run_id=result["run_id"], probe="/out", frequencies=[1000], magnitude="abs", scale="lin")
        assert not error and linear["unit"] == "V" and linear["values"][0]["magnitude"] == pytest.approx(0.707, abs=0.02)
        error, outside = env.call("measure", run_id=result["run_id"], probe="/out", frequencies=[1e9], magnitude="db")
        assert not error and outside["values"][0]["magnitude"] is None


def test_ac_current_measure_in_dba(plain_root):
    study = json.loads((plain_root / "rc_lowpass" / "rc_lowpass.json").read_text())["studies"][0]
    study = {**study, "id": "bode_i", "probes": {"voltage": ["/out"], "current": ["Vin"]}}
    with make_env(plain_root, RC) as env:
        assert not env.call("upsert_study", study=study)[0]
        _, result = env.call("run_study", study_id="bode_i")
        assert result.get("status") == "ok", json.dumps(result)
        error, measured = env.call("measure", run_id=result["run_id"], probe="Vin", kind="current", frequencies=[1000], magnitude="db")
        assert not error, measured
        _, linear = env.call("measure", run_id=result["run_id"], probe="Vin", kind="current", frequencies=[1000])
    # The source feeds both filters in the netlist, so compare with its own linear magnitude (in A).
    amps = linear["values"][0]["magnitude"]
    assert linear["unit"] == "A" and 1e-4 < amps < 1e-2
    assert measured["unit"] == "dBA" and measured["values"][0]["magnitude"] == pytest.approx(20 * math.log10(amps))


def test_db_on_a_tran_run_is_refused(root):
    with make_env(root, RC) as env:
        _, result = env.call("run_study", study_id="step_r1", nominal=True)
        error, message = env.call("measure", run_id=result["run_id"], probe="/out", times=[1e-3], magnitude="db")
        assert error and "ac" in message
        error, measured = env.call("measure", run_id=result["run_id"], probe="/out", times=[1e-3], magnitude="abs")
    assert not error and measured["unit"] == "V"  # the default, harmless on a tran run


def test_non_blocking_run_matches_the_blocking_summary(plain_root):
    with make_env(plain_root, RC) as env:
        _, blocking = env.call("run_study", study_id="bode")
        error, started = env.call("run_study", study_id="bode", wait=False)
        assert not error and started["state"] in ("running", "done")
        error, status = env.call("run_status", run_id=started["run_id"], wait_seconds=60)
    assert status["state"] == "done"
    drop = {"run_id"}
    assert {k: v for k, v in status.items() if k not in drop} == {k: v for k, v in blocking.items() if k not in drop}


def test_sweep_writes_files_and_measures_a_point(root):
    gate = threading.Event()

    def wrap(transport):
        def wrapped(port, method, path, *rest):
            if method == "GET" and path.startswith("/sweeps/") and "/files/" not in path and not gate.is_set():
                assert gate.wait(60)
            return transport(port, method, path, *rest)

        return wrapped

    with make_env(root, RC, wrap) as env:
        error, started = env.call("run_study", study_id="step_r1", wait=False)
        assert not error and started["state"] == "running"
        gate.set()
        error, result = env.call("run_status", run_id=started["run_id"], wait_seconds=60)
        assert not error and result["state"] == "done" and result["sweep"]["total"] == 3 and result["sweep"]["done"] == 3
        assert result["sweep"]["columns"] == {"R1": ["1k", "2k", "4k"]}
        names = sorted(Path(f["path"]).name for f in result["data_files"])
        assert names == ["step-response-vs-r1_tran.parquet", "step-response-vs-r1_tran.sweep.json"]
        folder = root / "rc_lowpass" / "_spice" / "data"
        assert all((folder / name).is_file() for name in names)
        assert json.loads((folder / "step-response-vs-r1_tran.sweep.json").read_text())
        assert not has_long_list(result, 5)
        error, message = env.call("measure", run_id=started["run_id"], probe="/out", times=[1e-3])
        assert error and "point" in message
        error, measured = env.call("measure", run_id=started["run_id"], probe="/out", point=1, times=[1e-3])
        assert not error and measured["values"][0]["value"] > 0
        error, message = env.call("measure", run_id=started["run_id"], probe="/out", point=9, times=[1e-3])
        assert error and "point 9" in message.lower()


def test_op_run_cannot_be_measured(plain_root):
    with make_env(plain_root, DIVIDER) as env:
        _, result = env.call("run_study", study_id="op")
        error, message = env.call("measure", run_id=result["run_id"], probe="/Vout")
    assert error and "op results" in message


def test_measure_after_a_newer_run_says_replaced(root):
    with make_env(root, RC) as env:
        _, first = env.call("run_study", study_id="step_r1", nominal=True)
        again = env.client.post("/api/projects/run", json={"path": RC, "study_id": "step_r1", "nominal": True})
        assert again.status_code == 200
        error, message = env.call("measure", run_id=first["run_id"], probe="/out", times=[1e-3])
    assert error and "replaced by a newer run" in message


def test_data_file_replaced_before_it_is_fetched(plain_root):
    def wrap(transport):
        def wrapped(port, method, path, query, body, timeout, sink=None):
            if method == "GET" and path.endswith("/csv") and path.startswith("/runs/"):
                return 404, {}, json.dumps({"error": "No run with id"}).encode()
            return transport(port, method, path, query, body, timeout, sink)

        return wrapped

    with make_env(plain_root, RC, wrap) as env:
        error, result = env.call("run_study", study_id="bode")
    assert not error and result["state"] == "done" and result["data_file"] is None and "replaced" in result["data_note"]


def test_failed_simulation_is_done_with_status_error(plain_root):
    with make_env(plain_root, RC) as env:
        config = env.client.get("/api/projects/config", params={"path": RC}).json()
        config["config"]["studies"][0]["probes"] = {"voltage": ["/nonexistent"], "current": []}
        assert env.client.put("/api/projects/config", params={"path": RC}, json=config).status_code == 200
        error, result = env.call("run_study", study_id="bode")
    assert not error and result["state"] == "done" and result["status"] == "error" and "/nonexistent" in result["error"]
    assert "data_file" not in result


def test_measure_unknown_probe_passes_the_servers_message_through(plain_root):
    with make_env(plain_root, RC) as env:
        _, result = env.call("run_study", study_id="bode")
        error, message = env.call("measure", run_id=result["run_id"], probe="/nowhere", frequencies=[1000])
    assert error and "/nowhere" in message and "replaced" not in message
