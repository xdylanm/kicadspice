"""Sweep runs from the web UI: background jobs in the run store, the run endpoint and the sweep endpoints."""

import threading
import time

import pytest

from spiceanalyst import cli, sweep
from spiceanalyst.web import runs


def _study(kind="tran", values=(1, 2, 3), **extra):
    study = {"id": "s", "name": "Swept", "type": kind, "probes": ["/out"],
             "sweep": [{"targets": [{"param": "a"}], "values": list(values)}], **extra}
    if kind == "tran":
        study["analysis"] = {"tstep": "1u", "tstop": "1m"}
    if kind == "ac":
        study["analysis"] = {"variation": "dec", "points": 10, "fstart": "10", "fstop": "1k"}
    return study


@pytest.fixture
def fake_points(monkeypatch):
    """Each point's simulation returns V(/out) = its value (op), or that value at two samples (tran/ac).

    ``gate`` (a dict of point index -> Event) makes that point wait until its event is set.
    ``started`` lists each point as it begins (before its gate); ``calls`` as it finishes.
    """
    gate: dict[int, threading.Event] = {}
    started = []
    calls = []

    def fake(netlist_path, base, study, simulator, targets, index, values):
        started.append(index)
        if index in gate:
            assert gate[index].wait(10)
        calls.append(index)
        if "fail" in values:
            return sweep.PointResult(index, values, "error", "point failed on purpose")
        v = cli.spice_number(values[0])
        nets = cli.probe_lists(study)[0]
        if study["type"] == "op":
            return sweep.PointResult(index, values, data={"voltage": {n: v for n in nets}, "current": {}})
        if study["type"] == "ac":
            return sweep.PointResult(index, values, data=([10.0, 100.0], {"voltage": {n: [complex(v, 0)] * 2 for n in nets}, "current": {}}))
        return sweep.PointResult(index, values, data=([0.0, 1e-3], {"voltage": {n: [0.0, v] for n in nets}, "current": {}}))

    monkeypatch.setattr(sweep, "_run_point", fake)
    monkeypatch.setattr(sweep, "load_study_netlist", lambda path, parameters: None)
    fake.gate, fake.started, fake.calls = gate, started, calls
    return fake


@pytest.fixture
def store(tmp_path):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    s = runs.RunStore(scratch)
    yield s
    s.close()


def _wait(store, sweep_id, timeout=10):
    job = store.sweep(sweep_id)
    job.thread.join(timeout)
    assert not job.thread.is_alive()
    return store.progress(sweep_id)


KEY = ("p.kicad_sch", "s")


def test_tran_points_become_runs(store, tmp_path, fake_points):
    job = store.start_sweep(KEY, _study(), tmp_path / "x.cir")
    assert job.head() == {"id": "s", "name": "Swept", "status": "running", "type": "tran",
                          "sweep": {"sweep_id": job.sweep_id, "total": 3}}
    progress = _wait(store, job.sweep_id)
    assert (progress["state"], progress["status"], progress["done"], progress["failed"]) == ("done", "ok", 3, 0)
    point = progress["results"][2]
    assert point["values"] == {"a": "3"} and point["t1"] == 1e-3
    run = store.get(point["run_id"])
    assert list(run.probe("/out")[1]) == [0.0, 3.0]
    assert store.progress(job.sweep_id, since=2)["results"] == [point]
    assert store.sweep_file(job.sweep_id, "parquet").name == "swept_tran.parquet"
    assert store.sweep_file(job.sweep_id, "sidecar").name == "swept_tran.sweep.json"
    with pytest.raises(runs.RunNotFound):
        store.sweep_file(job.sweep_id, "csv")


def test_op_points_carry_probes_and_csv(store, tmp_path, fake_points):
    job = store.start_sweep(KEY, _study("op", values=(1, "fail", 3)), tmp_path / "x.cir")
    progress = _wait(store, job.sweep_id)
    assert progress["failed"] == 1 and progress["status"] == "ok"
    assert progress["results"][0]["probes"] == {"voltage": {"/out": 1.0}, "current": {}}
    assert progress["results"][1] == {"point": 1, "values": {"a": "fail"}, "status": "error", "error": "point failed on purpose"}
    assert store.sweep_file(job.sweep_id, "csv").name == "swept_op.csv"


def test_ac_points_become_ac_runs(store, tmp_path, fake_points):
    job = store.start_sweep(KEY, _study("ac"), tmp_path / "x.cir")
    point = _wait(store, job.sweep_id)["results"][1]
    assert point["variation"] == "dec" and store.get(point["run_id"]).type == "ac"


def test_every_point_failed_is_an_error(store, tmp_path, fake_points):
    job = store.start_sweep(KEY, _study("op", values=("fail", "fail")), tmp_path / "x.cir")
    progress = _wait(store, job.sweep_id)
    assert progress["status"] == "error" and progress["error"] == "Every point of the sweep failed."


def test_failure_before_any_point(store, tmp_path, fake_points, monkeypatch):
    def broken(path, parameters):
        raise RuntimeError("netlist could not be loaded")

    monkeypatch.setattr(sweep, "load_study_netlist", broken)
    job = store.start_sweep(KEY, _study(), tmp_path / "x.cir")
    progress = _wait(store, job.sweep_id)
    assert (progress["state"], progress["status"], progress["error"]) == ("error", "error", "netlist could not be loaded")


def test_cancel_stops_after_current_point(store, tmp_path, fake_points):
    fake_points.gate[2] = threading.Event()
    job = store.start_sweep(KEY, _study(values=range(9)), tmp_path / "x.cir")
    while 2 not in fake_points.started:  # cancel while point 2 runs (held at its gate)
        time.sleep(0.01)
    store.cancel(job.sweep_id)
    fake_points.gate[2].set()
    progress = _wait(store, job.sweep_id)
    assert progress["state"] == "cancelled" and progress["cancelled"] is True
    assert [p["point"] for p in progress["results"]] == [0, 1, 2] and fake_points.calls == [0, 1, 2]
    assert store.cancel(job.sweep_id)["state"] == "cancelled"  # cancelling an ended run changes nothing


def test_one_run_per_study(store, tmp_path, fake_points):
    fake_points.gate[0] = threading.Event()
    job = store.start_sweep(KEY, _study(), tmp_path / "x.cir")
    with pytest.raises(runs.StudyRunning):
        store.start_sweep(KEY, _study(), tmp_path / "x.cir")
    with pytest.raises(runs.StudyRunning):
        store.check_idle(KEY)
    other = store.start_sweep(("p.kicad_sch", "t"), {**_study(), "id": "t"}, tmp_path / "x.cir")
    fake_points.gate[0].set()
    assert _wait(store, job.sweep_id)["state"] == "done"
    assert _wait(store, other.sweep_id)["state"] == "done"
    store.check_idle(KEY)


def test_new_run_replaces_sweep(store, tmp_path, fake_points):
    job = store.start_sweep(KEY, _study(), tmp_path / "x.cir")
    run_id = _wait(store, job.sweep_id)["results"][0]["run_id"]
    store.add(KEY, "nominal", [0.0, 1.0], {"voltage": {"/out": [0.0, 1.0]}, "current": {}})
    for lookup in (lambda: store.sweep(job.sweep_id), lambda: store.get(run_id)):
        with pytest.raises(runs.RunNotFound):
            lookup()
    assert not job.directory.exists()


def test_snapshot_is_independent(store, tmp_path, fake_points):
    fake_points.gate[0] = threading.Event()
    study = _study()
    job = store.start_sweep(KEY, study, tmp_path / "x.cir")
    study["sweep"][0]["values"] = [7, 8, 9]
    fake_points.gate[0].set()
    assert [p["values"]["a"] for p in _wait(store, job.sweep_id)["results"]] == ["1", "2", "3"]


def test_close_stops_running_sweep(tmp_path, fake_points):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    store = runs.RunStore(scratch)
    fake_points.gate[1] = threading.Event()
    job = store.start_sweep(KEY, _study(values=range(5)), tmp_path / "x.cir")
    while 1 not in fake_points.started:  # close while point 1 runs (held at its gate)
        time.sleep(0.01)
    threading.Timer(0.1, fake_points.gate[1].set).start()
    store.close()
    assert not job.thread.is_alive() and fake_points.calls in ([0], [0, 1])  # stopped before point 2
    assert not scratch.exists()


# --- endpoints ------------------------------------------------------------------------------------

import json  # noqa: E402
import shutil  # noqa: E402
from pathlib import Path  # noqa: E402

import pyarrow.parquet as pq  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from spiceanalyst.web import projects  # noqa: E402
from spiceanalyst.web.server import create_app  # noqa: E402
from tests.support import needs_sim, run_node  # noqa: E402

ASSETS = Path(__file__).parent / "assets"
DIVIDER = "basic_R_divider/basic_R_divider.kicad_sch"
RC = "rc_lowpass/rc_lowpass.kicad_sch"


@pytest.fixture
def root(tmp_path):
    base = tmp_path / "root"
    for name in ("basic_R_divider", "rc_lowpass"):
        shutil.copytree(ASSETS / name, base / name)
    return base


@pytest.fixture
def client(root):
    with TestClient(create_app(root)) as c:
        yield c


def _set_study(root, path, study_id, **fields):
    loaded = projects.load_project_config(root, path)
    study = next(s for s in loaded["config"]["studies"] if s["id"] == study_id)
    study.update(fields)
    projects.save_project_config(root, path, loaded["config"], loaded["version"])


def _add_tran(root):
    loaded = projects.load_project_config(root, RC)
    loaded["config"]["studies"].append({
        "id": "step", "name": "Step", "type": "tran", "probes": {"voltage": ["/out"]},
        "sources": [{"name": "in", "type": "V", "nets": ["/in", "GND"], "DC": 1}],
        "analysis": {"tstep": "10u", "tstop": "1m"},
        "sweep": [{"targets": [{"ref": "R1", "field": "value"}], "values": ["1k", "2k", "3k"]}],
    })
    projects.save_project_config(root, RC, loaded["config"], loaded["version"])


def _start(client, path, study_id, **extra):
    response = client.post("/api/projects/run", json={"path": path, "study_id": study_id, **extra})
    assert response.status_code == 200, response.text
    return response.json()


def _follow(client, sweep_id, timeout=60):
    deadline = time.monotonic() + timeout
    results, progress = [], None
    while time.monotonic() < deadline:
        progress = client.get(f"/api/sweeps/{sweep_id}", params={"since": len(results)}).json()
        results += progress["results"]
        if progress["state"] != "running":
            return {**progress, "results": results}
        time.sleep(0.05)
    raise AssertionError(f"sweep still running: {progress}")


DIVIDER_SWEEP = [{"targets": [{"ref": "R1", "field": "value"}], "values": ["10k", "30k", "90k"]}]


@needs_sim
def test_op_sweep_runs_in_background(client, root, tmp_path):
    _set_study(root, DIVIDER, "op", sweep=DIVIDER_SWEEP)
    started = _start(client, DIVIDER, "op")
    assert started["status"] == "running" and started["type"] == "op" and started["sweep"]["total"] == 3
    done = _follow(client, started["sweep"]["sweep_id"])
    assert (done["state"], done["status"], done["done"]) == ("done", "ok", 3)
    vout = [p["probes"]["voltage"]["/Vout"] for p in done["results"]]
    assert vout == pytest.approx([2.5, 1.25, 0.5])
    assert not list(root.rglob("*.parquet"))  # nothing written into the project

    files = {}
    for kind in ("parquet", "sidecar", "csv"):
        response = client.get(f"/api/sweeps/{started['sweep']['sweep_id']}/files/{kind}")
        assert response.status_code == 200, kind
        files[kind] = response
    assert 'filename="dc-analysis_op.parquet"' in files["parquet"].headers["content-disposition"]
    downloaded = tmp_path / "ui.parquet"
    downloaded.write_bytes(files["parquet"].content)
    from spiceanalyst.cli import main

    assert main(["run", str(root / DIVIDER.replace(".kicad_sch", ".json")), "--sweep",
                 "--output-dir", str(tmp_path / "cli")]) == 0
    assert pq.read_table(downloaded).equals(pq.read_table(tmp_path / "cli" / "dc-analysis_op.parquet"))
    sidecar = json.loads(files["sidecar"].content)
    assert [p["point"] for p in sidecar["points"]] == [0, 1, 2]


@needs_sim
def test_tran_sweep_points_are_runs(client, root):
    _add_tran(root)
    started = _start(client, RC, "step")
    done = _follow(client, started["sweep"]["sweep_id"])
    assert done["status"] == "ok" and [p["values"] for p in done["results"]] == [{"R1": "1k"}, {"R1": "2k"}, {"R1": "3k"}]
    point = done["results"][2]
    assert point["t1"] == pytest.approx(1e-3)
    wave = client.get(f"/api/runs/{point['run_id']}/waveform", params={"probe": "/out", "width": 50})
    assert wave.status_code == 200 and wave.json()["points"] > 0
    assert client.get(f"/api/sweeps/{started['sweep']['sweep_id']}/files/csv").status_code == 404
    # A new run of the study replaces the sweep and its point runs.
    again = _start(client, RC, "step")
    assert client.get(f"/api/sweeps/{started['sweep']['sweep_id']}").status_code == 404
    assert client.get(f"/api/runs/{point['run_id']}/waveform", params={"probe": "/out", "width": 50}).status_code == 404
    _follow(client, again["sweep"]["sweep_id"])


@needs_sim
def test_all_disabled_sweep_runs_nominal_without_notice(client, root):
    _set_study(root, DIVIDER, "op", sweep=[{**DIVIDER_SWEEP[0], "enabled": False}])
    result = _start(client, DIVIDER, "op")
    assert result["status"] == "ok" and "notice" not in result and "sweep" not in result
    assert result["probes"]["voltage"]["/Vout"] == pytest.approx(2.5)



@needs_sim
def test_nominal_runs_a_swept_study_once(client, root):
    _set_study(root, DIVIDER, "op", sweep=DIVIDER_SWEEP)
    response = client.post("/api/projects/run", json={"path": DIVIDER, "study_id": "op", "nominal": True})
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "ok" and "sweep" not in result
    assert result["probes"]["voltage"]["/Vout"] == pytest.approx(2.5)


def test_nominal_ignores_the_point_limit(client, root, monkeypatch):
    _set_study(root, DIVIDER, "op", sweep=BIG)
    monkeypatch.setattr("spiceanalyst.web.projects.run_study", lambda *a, **k: {"id": "op", "status": "ok"})
    response = client.post("/api/projects/run", json={"path": DIVIDER, "study_id": "op", "nominal": True})
    assert response.status_code == 200 and response.json()["status"] == "ok"

BIG = [{"targets": [{"ref": "R1", "field": "value"}], "start": "1k", "stop": "11k", "step": "1k"},
       {"targets": [{"ref": "R2", "field": "value"}], "start": "1k", "stop": "11k", "step": "1k"}]


def test_large_sweep_needs_force(client, root, fake_points):
    _set_study(root, DIVIDER, "op", sweep=BIG)
    refused = client.post("/api/projects/run", json={"path": DIVIDER, "study_id": "op"})
    assert refused.status_code == 422 and "121 points" in refused.json()["error"]
    assert fake_points.calls == []
    fake_points.gate[0] = threading.Event()
    started = _start(client, DIVIDER, "op", force=True)
    assert started["sweep"]["total"] == 121
    cancelled = client.post(f"/api/sweeps/{started['sweep']['sweep_id']}/cancel").json()
    assert cancelled["state"] == "running"
    fake_points.gate[0].set()
    done = _follow(client, started["sweep"]["sweep_id"])
    assert done["state"] == "cancelled" and done["done"] == 1


def test_running_study_is_refused_and_files_wait(client, root, fake_points):
    _set_study(root, DIVIDER, "op", sweep=DIVIDER_SWEEP)
    fake_points.gate[1] = threading.Event()
    started = _start(client, DIVIDER, "op")
    sweep_id = started["sweep"]["sweep_id"]
    again = client.post("/api/projects/run", json={"path": DIVIDER, "study_id": "op"})
    assert again.status_code == 409 and "still running" in again.json()["error"]
    assert client.get(f"/api/sweeps/{sweep_id}/files/parquet").status_code == 404
    fake_points.gate[1].set()
    assert _follow(client, sweep_id)["state"] == "done"
    assert client.get(f"/api/sweeps/{sweep_id}/files/parquet").status_code == 200
    assert client.get(f"/api/sweeps/{sweep_id}/files/zip").status_code == 400
    assert client.get("/api/sweeps/nope").status_code == 404


def test_since_returns_newer_points(client, root, fake_points):
    _set_study(root, DIVIDER, "op", sweep=DIVIDER_SWEEP)
    sweep_id = _start(client, DIVIDER, "op")["sweep"]["sweep_id"]
    _follow(client, sweep_id)
    tail = client.get(f"/api/sweeps/{sweep_id}", params={"since": 2}).json()
    assert tail["done"] == 3 and [p["point"] for p in tail["results"]] == [2]


# --- the values tile's sweep helpers (workspace.js under Node) ------------------------------------

STATIC = Path(projects.__file__).parent / "static"


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_values_tile_sweep_helpers(tmp_path):
    progress = {
        "sweep_id": "x", "state": "done", "total": 3, "done": 3, "failed": 1,
        "results": [
            {"point": 0, "values": {"R5": "1k"}, "status": "error", "error": "boom"},
            {"point": 1, "values": {"R5": "2k"}, "status": "ok", "run_id": "r1", "t0": 0, "t1": 1, "points": 5, "probes": {}},
            {"point": 2, "values": {"R5": "3k"}, "status": "ok", "run_id": "r2", "t0": 0, "t1": 1, "points": 5, "probes": {}},
        ],
    }
    op_point = {"point": 0, "values": {"vin": "1"}, "status": "ok", "probes": {"voltage": {"/OUT": 2.5}, "current": {"R1": 2.5e-4}}}
    script = tmp_path / "ws.mjs"
    script.write_text(f"""
const {{ Workspace, canonical }} = await import(process.argv[2]);
const M = Workspace.methods;
const study = {{ id: "s", name: "Step", type: "tran", probes: {{ voltage: ["/out"] }},
  sweep: [{{ targets: [{{ ref: "R5", field: "value" }}], values: ["1k", "2k", "3k"] }}] }};
const op = {{ id: "o", name: "Bias", type: "op", probes: {{ voltage: ["/out"], current: ["R1"] }} }};
const results = {{ s: {{ id: "s", name: "Step", type: "tran", status: "ok", ranWith: canonical(study), sweep: {json.dumps(progress)} }} }};
const ws = {{ results, curves: {{}}, tiles: [], pointResults: new Map(), studies: [study, op] }};
for (const name of Object.keys(M)) ws[name] = M[name].bind(ws);
const tile = {{ id: "t", kind: "waveform", study: "s", group: "g", traces: [{{ probe: "/out", kind: "voltage" }}], selected: "voltage:/out" }};
const out = {{}};
out.columns = ws.sweepColumns("s");
out.family = ws.familyOf(tile).curves.map((c) => [c.value, c.status]);
out.measured = ws.tilePoint(tile).point;                  // the selected curve: the first ok one
tile.sweep = {{ family: null, slices: {{ R5: "3k" }} }};
const r = ws.resultOf(tile);
out.result = {{ run_id: r.run_id, status: r.status, type: r.type, hasValues: "values" in r }};
out.same = ws.resultOf(tile) === r;                       // made once, so the plot does not refetch
out.text = ws.pointLabel(tile);
tile.sweep = {{ family: null, slices: {{ R5: "1k" }} }};
out.failed = [ws.resultOf(tile).status, ws.resultOf(tile).error];
out.stale = ws.sweepStale("s");
study.name = "Step 2";
out.staleAfterEdit = ws.sweepStale("s");
out.opProbes = ws.sweepProbes("o");
out.opValues = [ws.probeValue({json.dumps(op_point)}, "voltage", "/out"), ws.probeValue({json.dumps(op_point)}, "current", "R1")];
console.log(JSON.stringify(out));
""")
    result = run_node(script, (STATIC / "workspace.js").as_uri())
    out = json.loads(result.stdout)
    assert out["columns"] == ["R5"]
    assert out["family"] == [["1k", "error"], ["2k", "ok"], ["3k", "ok"]]
    assert out["measured"] == 1
    assert out["result"] == {"run_id": "r2", "status": "ok", "type": "tran", "hasValues": False}
    assert out["same"] is True and out["text"] == "point 2: R5=3k"
    assert out["failed"] == ["error", "boom"]
    assert (out["stale"], out["staleAfterEdit"]) == (False, True)
    assert out["opProbes"] == [["voltage", "/out", "/out"], ["current", "R1", "I(R1)"]]
    assert out["opValues"][0].startswith("2.5") and out["opValues"][0].endswith("V") and out["opValues"][1].endswith("A")
