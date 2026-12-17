"""Family-of-curves requests on a sweep: one probe's curves at several points, and an ac family as a CSV table."""

import json
import subprocess
import threading
from pathlib import Path

import pytest

from kicadspice.web import runs
from tests.support import needs_sim
from tests.test_web_sweep_runs import (  # noqa: F401 - fixtures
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


def test_tran_curves_share_one_x(store, tmp_path, fake_points):
    job = store.start_sweep(KEY, _study(values=(1, 2, 3)), tmp_path / "x.cir")
    _wait(store, job.sweep_id)
    out = store.curves(job.sweep_id, "/out", "voltage", [0, 1, 2], 50)
    assert (out["t0"], out["t1"]) == (0.0, 1e-3)
    assert len(out["x"]) == 2 * 50 + 2
    assert [c["point"] for c in out["curves"]] == [0, 1, 2]
    assert all(len(c["values"]) == len(out["x"]) for c in out["curves"])
    assert out["curves"][2]["values"][-1] == 3.0  # V(/out) reaches the point's value at t1


def test_failed_and_pending_points(store, tmp_path, fake_points):
    fake_points.gate[2] = threading.Event()
    job = store.start_sweep(KEY, _study(values=(1, "fail", 3)), tmp_path / "x.cir")
    try:
        for _ in range(200):
            if store.progress(job.sweep_id)["done"] == 2:
                break
            threading.Event().wait(0.02)
        out = store.curves(job.sweep_id, "/out", "voltage", [2, 1, 0], 10)
        assert out["curves"][0] == {"point": 2, "status": "pending"}
        assert out["curves"][1] == {"point": 1, "status": "error", "error": "point failed on purpose"}
        assert "values" in out["curves"][2]
    finally:
        fake_points.gate[2].set()
    _wait(store, job.sweep_id)


def test_no_finished_point_gives_no_x(store, tmp_path, fake_points):
    job = store.start_sweep(KEY, _study(values=("fail",)), tmp_path / "x.cir")
    _wait(store, job.sweep_id)
    out = store.curves(job.sweep_id, "/out", "voltage", [0], 10)
    assert out["x"] == [] and out["curves"][0]["status"] == "error"


def test_ac_curves_have_magnitude_and_phase(store, tmp_path, fake_points):
    job = store.start_sweep(KEY, _study("ac", values=(1, 2)), tmp_path / "x.cir")
    _wait(store, job.sweep_id)
    out = store.curves(job.sweep_id, "/out", "voltage", [0, 1], 4, log=True)
    assert (out["f0"], out["f1"], out["scale"]) == (10.0, 100.0, "log")
    curve = out["curves"][1]
    assert len(curve["magnitude"]) == len(curve["phase"]) == len(out["x"])
    assert curve["magnitude"][0] == pytest.approx(2.0)


@pytest.mark.parametrize("points", [[], list(range(201)), [3], [-1]])
def test_bad_point_lists_refused(store, tmp_path, fake_points, points):
    job = store.start_sweep(KEY, _study(), tmp_path / "x.cir")
    _wait(store, job.sweep_id)
    with pytest.raises(runs.InvalidRequest):
        store.curves(job.sweep_id, "/out", "voltage", points, 10)


def test_unknown_probe_and_sweep_not_found(store, tmp_path, fake_points):
    job = store.start_sweep(KEY, _study(), tmp_path / "x.cir")
    _wait(store, job.sweep_id)
    with pytest.raises(runs.RunNotFound):
        store.curves(job.sweep_id, "/nope", "voltage", [0], 10)
    with pytest.raises(runs.RunNotFound):
        store.curves("missing", "/out", "voltage", [0], 10)


def test_op_sweep_and_bad_window_refused(store, tmp_path, fake_points):
    job = store.start_sweep(KEY, _study("op"), tmp_path / "x.cir")
    _wait(store, job.sweep_id)
    with pytest.raises(runs.InvalidRequest):
        store.curves(job.sweep_id, "/out", "voltage", [0], 10)
    tran = store.start_sweep(("q.kicad_sch", "s"), _study(), tmp_path / "x.cir")
    _wait(store, tran.sweep_id)
    with pytest.raises(runs.InvalidRequest):
        store.curves(tran.sweep_id, "/out", "voltage", [0], 10, 1e-3, 1e-3)


# --- the family CSV --------------------------------------------------------------------------------


def _csv(store, *args, **kwargs):
    name, rows = store.curves_csv(*args, **kwargs)
    return name, "".join(rows).splitlines()


def test_ac_family_csv(store, tmp_path, fake_points):
    job = store.start_sweep(KEY, _study("ac", values=("1", "2")), tmp_path / "x.cir")
    _wait(store, job.sweep_id)
    name, lines = _csv(store, job.sweep_id, "/out", "voltage", [0, 1], ["a"])
    assert name == "swept_ac__out_by_a.csv"
    assert lines[0] == "frequency,/out a=1_re,/out a=1_im,/out a=2_re,/out a=2_im"
    assert lines[1:] == ["10.0,1.0,0.0,2.0,0.0", "100.0,1.0,0.0,2.0,0.0"]
    _, window = _csv(store, job.sweep_id, "/out", "voltage", [1], ["a"], f0=50.0)
    assert window[1:] == ["100.0,2.0,0.0"]


def test_family_csv_refusals(store, tmp_path, fake_points):
    tran = store.start_sweep(KEY, _study(), tmp_path / "x.cir")
    _wait(store, tran.sweep_id)
    with pytest.raises(runs.InvalidRequest, match="Parquet"):
        store.curves_csv(tran.sweep_id, "/out", "voltage", [0], ["a"])
    ac = store.start_sweep(("q.kicad_sch", "s"), _study("ac", values=("1", "fail")), tmp_path / "x.cir")
    _wait(store, ac.sweep_id)
    with pytest.raises(runs.InvalidRequest, match="failed"):
        store.curves_csv(ac.sweep_id, "/out", "voltage", [0, 1], ["a"])
    with pytest.raises(runs.InvalidRequest, match="no column"):
        store.curves_csv(ac.sweep_id, "/out", "voltage", [0], ["b"])


def test_family_csv_needs_one_frequency_grid(store, tmp_path, fake_points):
    ac = store.start_sweep(KEY, _study("ac", values=("1", "2")), tmp_path / "x.cir")
    _wait(store, ac.sweep_id)
    second = store.get(store.progress(ac.sweep_id)["results"][1]["run_id"])
    second.frequency[1] = 200.0
    with pytest.raises(runs.InvalidRequest, match="Parquet"):
        store.curves_csv(ac.sweep_id, "/out", "voltage", [0, 1], ["a"])


# --- the endpoints ---------------------------------------------------------------------------------


@needs_sim
def test_curves_endpoint_for_a_tran_sweep(client, root):
    _add_tran(root)
    started = _start(client, RC, "step")
    sweep_id = started["sweep"]["sweep_id"]
    _follow(client, sweep_id)
    response = client.post(f"/api/sweeps/{sweep_id}/curves", json={"probe": "/out", "points": [0, 1, 2], "width": 400})
    assert response.status_code == 200, response.text
    out = response.json()
    assert len(out["x"]) <= 802 and out["t1"] == pytest.approx(1e-3)
    assert all(len(c["values"]) == len(out["x"]) for c in out["curves"])
    # the study's source is a 1 V DC source, so every point sits at 1 V
    assert all(v == pytest.approx(1.0) for c in out["curves"] for v in c["values"])

    def post(**body):
        return client.post(f"/api/sweeps/{sweep_id}/curves", json={"probe": "/out", "points": [0], "width": 10, **body})

    assert post(points=list(range(201))).status_code == 400
    assert post(points=[3]).status_code == 400
    assert post(f0=10).status_code == 400
    assert post(t0=1e-3, t1=1e-4).status_code == 400
    assert post(kind="power").status_code == 400
    assert post(probe="/nope").status_code == 404
    assert client.post("/api/sweeps/missing/curves", json={"probe": "/out", "points": [0], "width": 10}).status_code == 404
    csv = client.get(f"/api/sweeps/{sweep_id}/curves/csv", params={"probe": "/out", "point": [0]})
    assert csv.status_code == 400 and "Parquet" in csv.json()["error"]


@needs_sim
def test_curves_and_csv_endpoints_for_an_ac_sweep(client, root):
    _set_study(root, RC, "bode", sweep=[{"targets": [{"ref": "R1", "field": "value"}], "values": ["1k", "2k"]}])
    started = _start(client, RC, "bode")
    sweep_id = started["sweep"]["sweep_id"]
    _follow(client, sweep_id)
    out = client.post(f"/api/sweeps/{sweep_id}/curves", json={"probe": "/out", "points": [0, 1], "width": 100}).json()
    assert out["scale"] == "log" and len(out["curves"][0]["phase"]) == len(out["x"])
    assert client.post(f"/api/sweeps/{sweep_id}/curves", json={"probe": "/out", "points": [0], "width": 10, "t0": 0}).status_code == 400
    csv = client.get(f"/api/sweeps/{sweep_id}/curves/csv", params={"probe": "/out", "point": [0, 1], "column": "R1"})
    assert csv.status_code == 200, csv.text
    assert 'filename="bode_ac__out_by_R1.csv"' in csv.headers["content-disposition"]
    lines = csv.text.splitlines()
    assert lines[0] == "frequency,/out R1=1k_re,/out R1=1k_im,/out R1=2k_re,/out R1=2k_im"
    assert len(lines) == 1 + 101  # 20 points per decade from 10 Hz to 1 MHz


# --- the family helpers (Node) ---------------------------------------------------------------------

STATIC = Path(runs.__file__).parent / "static"


def _node(tmp_path, body, module="family.js"):
    script = tmp_path / "t.mjs"
    script.write_text(f"const M = await import(process.argv[2]);\nglobalThis.window ??= {{ crypto: globalThis.crypto }};\nconst out = {{}};\n{body}\nconsole.log(JSON.stringify(out));\n")
    result = subprocess.run(["node", str(script), (STATIC / module).as_uri()], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


RAN = {"id": "s", "type": "tran", "sweep": [
    {"targets": [{"ref": "R1", "field": "value"}], "values": ["1k", "2k", "3k"]},
    {"targets": [{"ref": "C1", "field": "value"}], "values": ["1n", "10n"]},
    {"targets": [{"param": "off"}], "values": [1, 2], "enabled": False},
]}
POINTS = [{"point": i, "values": {"R1": r, "C1": c}, "status": "ok"} for i, (r, c) in
          enumerate((r, c) for r in ("1k", "2k", "3k") for c in ("1n", "10n"))]


def test_axes_and_default_roles(tmp_path):
    out = _node(tmp_path, f"""
const axes = M.sweepAxes({json.dumps(RAN)}, {json.dumps(POINTS)});
out.axes = axes;
out.defaults = M.resolveRoles(axes, null);
out.stale = M.resolveRoles(axes, {{ family: "nope", slices: {{ C1: "99n" }} }});
out.none = M.resolveRoles(axes, {{ family: null, slices: {{ R1: "2k" }} }});
const roles = M.resolveRoles(axes, {{ slices: {{ C1: "10n" }} }});
out.point = M.pointAt(axes, {json.dumps(POINTS)}, roles, "2k").point;
""")
    assert [(a["key"], a["values"], a["numeric"]) for a in out["axes"]] == [("R1", ["1k", "2k", "3k"], True), ("C1", ["1n", "10n"], True)]
    assert out["defaults"] == {"family": "R1", "slices": {"C1": "1n"}}
    assert out["stale"] == {"family": "R1", "slices": {"C1": "1n"}}
    assert out["none"] == {"family": None, "slices": {"R1": "2k", "C1": "1n"}}
    assert out["point"] == 3  # R1=2k, C1=10n


def test_role_swaps(tmp_path):
    out = _node(tmp_path, f"""
const axes = M.sweepAxes({json.dumps(RAN)}, {json.dumps(POINTS)});
out.toC = M.setFamily({{ slices: {{ C1: "10n" }} }}, axes, "C1", "2k");
out.toNone = M.setFamily({{ slices: {{ C1: "10n" }} }}, axes, null, "3k");
out.fromNone = M.setFamily({{ family: null, slices: {{ R1: "3k", C1: "10n" }} }}, axes, "R1", null);
out.viaSlice = M.setSliceAxis({{}}, axes, "C1", "R1", "2k");
out.otherSlice = M.setSliceAxis({{}}, axes, "C1", "C1", "2k");
out.slice = M.setSlice({{ family: "R1" }}, "C1", "10n");
""")
    assert out["toC"] == {"stored": {"family": "C1", "slices": {"R1": "2k"}}, "selected": "10n"}
    assert out["toNone"] == {"stored": {"family": None, "slices": {"C1": "10n", "R1": "3k"}}, "selected": None}
    assert out["fromNone"] == {"stored": {"family": "R1", "slices": {"C1": "10n"}}, "selected": "3k"}
    assert out["viaSlice"] == {"stored": {"family": "C1", "slices": {"R1": "2k"}}, "selected": "1n"}
    assert out["otherSlice"]["stored"] == {}
    assert out["slice"] == {"family": "R1", "slices": {"C1": "10n"}}


def test_zipped_and_text_axes(tmp_path):
    ran = {"sweep": [{"targets": [{"ref": "R1", "field": "value"}, {"ref": "C1", "field": "value"}], "values": [["1k", "1n"], ["2k", "2n"]]},
                     {"targets": [{"param": "g"}], "values": ["{2*R}", "{3*R}"]}]}
    points = [{"point": 0, "values": {"R1": "1k", "C1": "1n", "g": "{2*R}"}}, {"point": 1, "values": {"R1": "1k", "C1": "1n", "g": "{3*R}"}},
              {"point": 2, "values": {"R1": "2k", "C1": "2n", "g": "{2*R}"}}]
    out = _node(tmp_path, f"""
const axes = M.sweepAxes({json.dumps(ran)}, {json.dumps(points)});
out.axes = axes.map((a) => [a.key, a.name, a.values, a.numeric, M.defaultScheme(a)]);
""")
    assert out["axes"] == [["R1", "R1, C1", ["1k, 1n", "2k, 2n"], False, "categorical"],
                           ["g", "g", ["{2*R}", "{3*R}"], False, "categorical"]]


def test_subsets_and_thinning(tmp_path):
    out = _node(tmp_path, """
const v = (n) => Array.from({ length: n }, (_, i) => String(i));
out.all101 = M.shownFamily(v(101), { mode: "all" });
out.nth4 = M.shownFamily(v(10), { mode: "nth", n: 4 }).indices;
out.range = M.shownFamily(v(10), { mode: "range", from: "7", to: "3" }).indices;
out.pick = M.shownFamily(v(10), { mode: "pick", pick: ["8", "1"] }).indices;
const big = M.shownFamily(v(450), { mode: "pick", pick: v(450) });
out.big = [big.indices.length, big.thinned, big.indices[0], big.indices[big.indices.length - 1]];
out.small = M.shownFamily(v(5), undefined);
""")
    assert len(out["all101"]["indices"]) == 18 and out["all101"]["thinned"] is True and out["all101"]["total"] == 101
    assert out["all101"]["indices"][:3] == [0, 6, 12] and out["all101"]["indices"][-1] == 100
    assert out["nth4"] == [0, 4, 8, 9]
    assert out["range"] == [3, 4, 5, 6, 7]
    assert out["pick"] == [1, 8]
    assert out["big"][0] <= 200 and out["big"][1:] == [True, 0, 449]
    assert out["small"] == {"indices": [0, 1, 2, 3, 4], "thinned": False, "total": 5}


def test_curve_styles(tmp_path):
    out = _node(tmp_path, """
out.ranks = [0, 1, 2, 3].map((i) => M.gradientPosition(i, 4, "light"));
out.single = M.gradientPosition(0, 1, "dark");
out.ends = [M.curveStyle(0, 4, "gradient", "light").colour, M.viridis(0), M.curveStyle(3, 4, "gradient", "dark").colour, M.viridis(1)];
out.cat = [0, 7, 8, 9, 16, 24].map((i) => M.curveStyle(i, 30, "categorical"));
out.scheme = [M.schemeOf({ colours: "categorical" }, { numeric: true }), M.schemeOf({}, { numeric: true }), M.schemeOf(null, { numeric: false })];
out.stops = M.gradientStops("light", 3).length;
""")
    lo, hi = 0, 0.82
    assert out["ranks"] == pytest.approx([lo, lo + (hi - lo) / 3, lo + 2 * (hi - lo) / 3, hi])
    assert out["single"] == pytest.approx(0.6)  # middle of the dark clip [0.2, 1]
    assert out["ends"][0] == out["ends"][1] and out["ends"][2] == out["ends"][3]
    assert [c["palette"] for c in out["cat"]] == [0, 7, 0, 1, 0, 0]
    assert [c["dash"] for c in out["cat"]] == [[], [], [6, 3], [6, 3], [1.5, 3], []]
    assert out["scheme"] == ["categorical", "gradient", "categorical"]
    assert out["stops"] == 3


def test_layout_keeps_the_sweep_view(tmp_path):
    out = _node(tmp_path, """
const study = { id: "s", name: "Step", type: "tran" };
const layout = M.emptyLayout();
const [tile] = M.addWaveformTiles(layout, "s", [{ probe: "/out", kind: "voltage" }]);
tile.sweep = { family: "C1", slices: { R1: "2k", bad: 3 }, subset: { mode: "nth", n: 2 }, colours: "gradient", junk: 1 };
const [plain] = M.addWaveformTiles(layout, "s", [{ probe: "/in", kind: "voltage" }]);
const [none] = M.addWaveformTiles(layout, "s", [{ probe: "/x", kind: "voltage" }]);
none.sweep = { family: null, subset: { mode: "bogus" } };
const read = M.parseLayout(JSON.parse(JSON.stringify(layout)), [study]);
const tiles = read.trees.s.tiles || read.trees.s.children.flatMap((c) => c.tiles);
out.sweeps = tiles.map((t) => t.sweep ?? "absent");
""", module="workspace.js")
    assert out["sweeps"] == [{"family": "C1", "slices": {"R1": "2k"}, "subset": {"mode": "nth", "n": 2}, "colours": "gradient"},
                             "absent", {"family": None}]


def test_slices_shared_within_an_x_group(tmp_path):
    progress = {"sweep_id": "x", "state": "done", "total": 6, "done": 6, "failed": 0,
                "results": [{**p, "run_id": f"r{p['point']}", "t0": 0, "t1": 1, "points": 5, "probes": {}} for p in POINTS]}
    out = _node(tmp_path, f"""
const study = {{ id: "s", name: "Step", type: "tran", probes: {{ voltage: ["/in", "/out"] }}, sweep: {json.dumps(RAN["sweep"])} }};
const results = {{ s: {{ id: "s", name: "Step", type: "tran", status: "ok", ranWith: M.canonical(study), sweep: {json.dumps(progress)} }} }};
const tile = (id, group, probe) => ({{ id, kind: "waveform", study: "s", group, traces: [{{ probe, kind: "voltage" }}], selected: "voltage:" + probe }});
const a = tile("a", "g1", "/in"), b = tile("b", "g1", "/out"), c = tile("c", "g2", "/out");
const ws = {{ results, curves: {{}}, tiles: [a, b, c], pointResults: new Map(), studies: [study] }};
for (const name of Object.keys(M.Workspace.methods)) ws[name] = M.Workspace.methods[name].bind(ws);
ws.stepSlice(a, "C1", 1);
out.afterStep = [a, b, c].map((t) => ws.rolesOf(t).slices.C1);
ws.stepSlice(a, "C1", 1);                         // already at the last value
out.atEnd = ws.rolesOf(a).slices.C1;
ws.chooseFamily(b, "C1");                         // b's family is now C1: it no longer has C1 as a slice
ws.stepSlice(a, "C1", -1);
out.notShared = [ws.rolesOf(a).slices.C1, ws.rolesOf(b).family];
c.group = "g1";
ws.regroup(c, "g1");                              // joining takes the group's slice values
out.joined = ws.rolesOf(c).slices.C1;
out.label = ws.pointLabel(a);
out.addTrace = M.traceChoices(a, ws.studyOf(a)).filter((e) => !e.checked).map((e) => e.label);
""", module="workspace.js")
    assert out["afterStep"] == ["10n", "10n", "1n"]
    assert out["atEnd"] == "10n"
    assert out["notShared"] == ["1n", "C1"]
    assert out["joined"] == "1n"
    assert out["label"] == "C1=1n"
    assert out["addTrace"] == ["/out"]  # offered in a family view too


def test_short_values(tmp_path):
    out = _node(tmp_path, """
out.values = ["0.56234132519", "10", "2k", "0.05", "1e-9", "0.000123456", "-1.23456", "12.5000", "1k, 0.56234", "0.125"].map(M.shortValue);
""")
    assert out["values"] == ["0.562", "10", "2k", "0.05", "1e-9", "0.000123", "-1.235", "12.5", "1k, 0.562", "0.125"]


def test_short_values_leave_expressions_whole(tmp_path):
    # A plain number inside an expression's arguments is part of the expression, not a value of its own (#88).
    out = _node(tmp_path, """
out.values = ["{max(a, 0.12345)}", "{f(0.12345, b)}, 0.56234", "1k,0.56234"].map(M.shortValue);
""")
    assert out["values"] == ["{max(a, 0.12345)}", "{f(0.12345, b)}, 0.562", "1k,0.562"]


def test_point_labels_shorten_long_values(tmp_path):
    ran = {"id": "s", "type": "ac", "sweep": [{"targets": [{"param": "n"}], "values": ["0.56234132519", "1"]}]}
    points = [{"point": 0, "values": {"n": "0.56234132519"}, "status": "ok", "run_id": "r0", "f0": 1, "f1": 10, "points": 5},
              {"point": 1, "values": {"n": "1"}, "status": "ok", "run_id": "r1", "f0": 1, "f1": 10, "points": 5}]
    progress = {"sweep_id": "x", "state": "done", "total": 2, "done": 2, "failed": 0, "results": points}
    out = _node(tmp_path, f"""
const study = {{ id: "s", name: "Bode", type: "ac", probes: {{ voltage: ["/out"] }}, sweep: {json.dumps(ran["sweep"])} }};
const results = {{ s: {{ id: "s", name: "Bode", type: "ac", status: "ok", ranWith: M.canonical(study), sweep: {json.dumps(progress)} }} }};
const tile = {{ id: "t", kind: "waveform", study: "s", group: "g", traces: [{{ probe: "/out", kind: "voltage" }}], selected: "voltage:/out", sweep: {{ family: null, slices: {{}} }} }};
const ws = {{ results, curves: {{}}, tiles: [tile], pointResults: new Map(), studies: [study] }};
for (const name of Object.keys(M.Workspace.methods)) ws[name] = M.Workspace.methods[name].bind(ws);
out.short = ws.pointLabel(tile);
out.full = ws.pointLabel(tile, true);
""", module="workspace.js")
    assert out["short"] == "point 0: n=0.562"
    assert out["full"] == "point 0: n=0.56234132519"


def test_log_axis_ticks_when_zoomed(tmp_path):
    out = _node(tmp_path, """
const at = (a, b) => { const s = M.logSplits(a, b); return [s, M.logTicks(s, "Hz", a, b).filter(Boolean)]; };
out.wide = at(10, 1e6);
out.offset = at(37.2, 4100);
out.under = at(120, 340);
out.narrow = at(120, 140);
""", module="plot.js")
    wide_splits, wide_labels = out["wide"]
    assert wide_splits[:3] == [10, 20, 30] and wide_labels == ["10Hz", "100Hz", "1kHz", "10kHz", "100kHz", "1MHz"]
    offset_splits, offset_labels = out["offset"]
    # a view starting off a decade still has its ticks on round values, and its decades labelled
    assert offset_splits[:3] == [40, 50, 60] and offset_splits[-1] == 4000
    assert offset_labels == ["100Hz", "1kHz"]
    assert out["under"] == [[150, 200, 250, 300], ["150Hz", "200Hz", "250Hz", "300Hz"]]
    assert out["narrow"][1] == ["120Hz", "125Hz", "130Hz", "135Hz", "140Hz"]


# --- display names (labels) -----------------------------------------------------------------------

LABELLED_RAN = {"id": "s", "type": "tran", "sweep": [
    {"targets": [{"ref": "R1", "field": "value", "label": "Ran R"}], "values": ["1k", "2k", "3k"]},
    {"targets": [{"ref": "C1", "field": "value", "label": "Ran C"}, {"param": "g", "label": "Gain"}], "values": [["1n", 1], ["10n", 2]]},
]}
LABELLED_POINTS = [{"point": i, "values": {"R1": r, "C1": c, "g": str(j + 1)}, "status": "ok"} for i, (r, (j, c)) in
                   enumerate((r, e) for r in ("1k", "2k", "3k") for e in enumerate(("1n", "10n")))]


def test_display_names_resolve_current_then_ran_then_column(tmp_path):
    current = {"sweep": [
        {"targets": [{"ref": "R1", "field": "value", "label": " Top R "}], "values": [1], "enabled": False},
        {"targets": [{"ref": "C1", "field": "value"}, {"param": "g", "name": "gain2", "label": "Other"}], "values": [[1, 1]]},
    ]}
    out = _node(tmp_path, f"""
const nameOf = M.displayNames({json.dumps(current)}, {json.dumps(LABELLED_RAN)});
out.names = ["R1", "C1", "g", "gain2", "zzz"].map(nameOf);
out.noCurrent = ["R1", "C1", "g"].map(M.displayNames(null, {json.dumps(LABELLED_RAN)}));
out.neither = M.displayNames(null, null)("R1");
const axes = M.sweepAxes({json.dumps(LABELLED_RAN)}, {json.dumps(LABELLED_POINTS)}, nameOf);
out.axes = axes.map((a) => [a.key, a.name, a.label, a.columns, a.values]);
const plain = M.sweepAxes({json.dumps(LABELLED_RAN)}, {json.dumps(LABELLED_POINTS)});
out.plain = plain.map((a) => [a.key, a.name, a.label, a.columns, a.values]);
""")
    # current label wins (even on a disabled axis); a cleared current label gives the column;
    # "g" was renamed in the current study, so it does not match and falls back to the ran label
    assert out["names"] == ["Top R", "C1", "Gain", "Other", "zzz"]
    assert out["noCurrent"] == ["Ran R", "Ran C", "Gain"]
    assert out["neither"] == "R1"
    assert out["axes"][0][:3] == ["R1", "R1", "Top R"]
    assert out["axes"][1][:3] == ["C1", "C1, g", "C1, Gain"]
    # keys, names, columns and values never change with the labels
    assert [a[:2] + a[3:] for a in out["axes"]] == [a[:2] + a[3:] for a in out["plain"]]
    assert out["plain"][1][2] == "C1, g"


def test_csv_header_uses_column_names_for_a_labelled_axis(tmp_path):
    ran = {"sweep": [{"targets": [{"ref": "R1", "field": "value", "label": "Gain pot"}], "values": ["1k", "2k"]}]}
    points = [{"point": 0, "values": {"R1": "1k"}}, {"point": 1, "values": {"R1": "2k"}}]
    out = _node(tmp_path, f"""
const axes = M.sweepAxes({json.dumps(ran)}, {json.dumps(points)}, (c) => c === "R1" ? "Gain pot" : c);
out.axis = axes[0];
out.header = `v R1=1k`;
""")
    axis = out["axis"]
    assert axis["label"] == "Gain pot" and axis["name"] == "R1" and axis["columns"] == ["R1"]
    # workspace.js builds series names from axis.name (the column), never axis.label
    source = (STATIC / "workspace.js").read_text()
    assert "${traceLabel(trace)} ${family.axis.name}=${c.value}" in source
