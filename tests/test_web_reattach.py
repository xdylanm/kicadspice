"""Latest results kept per study, and the request that lets a reloaded page show them again."""

import threading

import pytest

from kicadspice.web import runs
from tests.support import needs_sim
from tests.test_web_sweep_runs import (  # noqa: F401 - fixtures
    DIVIDER,
    DIVIDER_SWEEP,
    KEY,
    RC,
    _add_tran,
    _follow,
    _set_study,
    _start,
    _study,
    _wait,
    client,
    fake_points,
    root,
    store,
)

# --- the store ------------------------------------------------------------------------------------


def _tran(store, key=KEY, run_id="r1"):
    return store.add(key, run_id, [0.0, 1e-3], {"voltage": {"/out": [0.0, 1.0]}, "current": {}})


def test_recorded_tran_response_is_listed(store):
    run = _tran(store)
    response = {"id": "s", "name": "S", "status": "ok", "type": "tran", **run.summary()}
    assert store.record(KEY, response, {"id": "s", "v": 1})
    assert store.results("p.kicad_sch") == {"s": {"result": response, "study": {"id": "s", "v": 1}, "run_id": "r1"}}
    assert store.results("other.kicad_sch") == {}


def test_unrecorded_run_is_not_listed(store):
    _tran(store)
    assert store.results("p.kicad_sch") == {}


def test_stale_record_changes_nothing(store):
    old = _tran(store, run_id="old")
    _tran(store, run_id="new")
    assert not store.record(KEY, {"status": "ok", **old.summary()}, {"v": 1})
    assert store.results("p.kicad_sch") == {}


def test_op_record_replaces_a_sweep(store, tmp_path, fake_points):
    job = store.start_sweep(KEY, _study(), tmp_path / "x.cir")
    _wait(store, job.sweep_id)
    point_run = job.point_runs[0]
    assert store.results("p.kicad_sch")["s"]["state"] == "done"
    assert store.record(KEY, {"id": "s", "status": "ok", "probes": {}}, {"v": 2})
    kept = store.results("p.kicad_sch")["s"]
    run_id = kept.pop("run_id")
    assert run_id != job.sweep_id
    assert kept == {"result": {"id": "s", "status": "ok", "probes": {}, "result_id": run_id}, "study": {"v": 2}}
    with pytest.raises(runs.RunNotFound):
        store.get(point_run)
    with pytest.raises(runs.RunNotFound):
        store.sweep(job.sweep_id)


def test_record_is_a_copy(store):
    response, study = {"status": "error", "error": "x"}, {"v": 1}
    store.record(KEY, response, study)
    response["error"], study["v"] = "changed", 2
    kept = store.results("p.kicad_sch")["s"]
    assert kept["result"] == {"status": "error", "error": "x", "result_id": kept["run_id"]} and kept["study"] == {"v": 1}


# --- the run and results requests -----------------------------------------------------------------


def _results(client, path):
    response = client.get("/api/projects/results", params={"path": path})
    assert response.status_code == 200, response.text
    return response.json()["results"]


@needs_sim
def test_nominal_results_are_kept(client, root):
    op = _start(client, DIVIDER, "op")
    kept = _results(client, DIVIDER)["op"]
    assert kept["result"] == op
    # The divider's config has list-form probes: the study is given as the UI loads it.
    assert kept["study"]["probes"] == {"voltage": ["/Vout"], "current": []}

    _add_tran(root)
    tran = _start(client, RC, "step", nominal=True)
    ac = _start(client, RC, "bode")
    kept = _results(client, RC)
    assert kept["step"]["result"] == tran and kept["bode"]["result"] == ac
    assert "state" not in kept["step"]
    wave = client.get(f"/api/runs/{kept['step']['result']['run_id']}/waveform", params={"probe": "/out", "width": 20})
    assert wave.status_code == 200
    assert set(_results(client, DIVIDER)) == {"op"}  # the other project's studies are left out


@needs_sim
def test_failed_run_is_kept_as_its_error(client, root):
    _set_study(root, DIVIDER, "op", probes={"voltage": ["/nope"], "current": []})
    failed = _start(client, DIVIDER, "op")
    assert failed["status"] == "error"
    assert _results(client, DIVIDER)["op"]["result"] == failed

    _add_tran(root)
    _set_study(root, RC, "step", probes={"voltage": ["/nope"], "current": []})
    failed_tran = _start(client, RC, "step", nominal=True)
    assert failed_tran["status"] == "error"
    assert _results(client, RC)["step"]["result"] == failed_tran


@needs_sim
def test_rerun_replaces_the_result(client, root):
    _start(client, DIVIDER, "op")
    _set_study(root, DIVIDER, "op", name="Renamed")
    second = _start(client, DIVIDER, "op")
    kept = _results(client, DIVIDER)
    assert kept["op"]["result"] == second and kept["op"]["study"]["name"] == "Renamed"


def test_running_sweep_is_listed(client, root, fake_points):
    gate = fake_points.gate[1] = threading.Event()
    _set_study(root, DIVIDER, "op", sweep=DIVIDER_SWEEP)
    started = _start(client, DIVIDER, "op")
    kept = _results(client, DIVIDER)["op"]
    assert kept["result"] == started and kept["state"] == "running"
    assert kept["study"]["sweep"] == DIVIDER_SWEEP
    gate.set()
    _follow(client, started["sweep"]["sweep_id"])
    assert _results(client, DIVIDER)["op"]["state"] == "done"


def test_results_for_unknown_and_unrun_projects(client):
    assert _results(client, DIVIDER) == {}
    assert client.get("/api/projects/results", params={"path": "nope/nope.kicad_sch"}).status_code == 404


def test_canonical_ignores_key_order(tmp_path):
    import json
    import subprocess
    from pathlib import Path

    static = Path(__file__).parent.parent / "src" / "kicadspice" / "web" / "static"
    script = tmp_path / "canon.mjs"
    script.write_text("""
const { canonical } = await import(process.argv[2]);
const a = { id: "s", type: "tran", sweep: [{ targets: [{ ref: "R1", field: "value" }], values: ["1k", "2k"] }] };
const b = { sweep: [{ values: ["1k", "2k"], targets: [{ field: "value", ref: "R1" }] }], type: "tran", id: "s" };
const c = { ...b, sweep: [{ values: ["1k", "3k"], targets: [{ field: "value", ref: "R1" }] }] };
const d = { ...a, sweep: [{ targets: [{ ref: "R1", field: "value" }], values: ["2k", "1k"] }] };
console.log(JSON.stringify([canonical(a) === canonical(b), canonical(a) === canonical(c), canonical(a) === canonical(d)]));
""")
    result = subprocess.run(["node", str(script), (static / "workspace.js").as_uri()], capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == [True, False, False]  # key order ignored; values and array order count


# --- result identifiers ---------------------------------------------------------------------------


def test_result_ids(store, tmp_path, fake_points):
    assert store.result_id(KEY) is None
    store.record(KEY, {"id": "s", "status": "ok", "probes": {}}, {"v": 1})
    first = store.results("p.kicad_sch")["s"]["run_id"]
    assert store.result_id(KEY) == first
    store.record(KEY, {"id": "s", "status": "ok", "probes": {}}, {"v": 1})
    assert store.results("p.kicad_sch")["s"]["run_id"] != first
    run = _tran(store, run_id="r9")
    store.record(KEY, {"status": "ok", **run.summary()}, {"v": 1})
    assert store.results("p.kicad_sch")["s"]["run_id"] == "r9" == store.result_id(KEY)
    job = store.start_sweep(KEY, _study(), tmp_path / "x.cir")
    _wait(store, job.sweep_id)
    assert store.results("p.kicad_sch")["s"]["run_id"] == job.sweep_id


@needs_sim
def test_run_response_names_its_result(client, root):
    op = _start(client, DIVIDER, "op")
    assert op["result_id"] == _results(client, DIVIDER)["op"]["run_id"]
    _add_tran(root)
    tran = _start(client, RC, "step", nominal=True)
    assert tran["result_id"] == tran["run_id"] == _results(client, RC)["step"]["run_id"]


def test_sweep_response_names_its_result(client, root, fake_points):
    _set_study(root, DIVIDER, "op", sweep=DIVIDER_SWEEP)
    started = _start(client, DIVIDER, "op")
    assert started["result_id"] == started["sweep"]["sweep_id"] == _results(client, DIVIDER)["op"]["run_id"]
    _follow(client, started["sweep"]["sweep_id"])
