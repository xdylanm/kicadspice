"""Sweep plots for op sweeps (sweep-xy-plots): the pure helpers in static/family.js."""

import json

from tests.test_web_family import _node

RAN = {"id": "b", "type": "op", "sweep": [
    {"targets": [{"ref": "R1", "field": "value"}], "values": ["2k", "1k", "3k"]},
    {"targets": [{"ref": "C1", "field": "value"}], "values": ["1n", "10n"]},
    {"targets": [{"ref": "V1", "field": "value"}], "values": ["1", "5"]},
]}


def _point(i, r, c, v, status="ok"):
    out = 1.0 * float(r[:-1]) + (10 if c == "10n" else 0) + float(v) / 10
    point = {"point": i, "values": {"R1": r, "C1": c, "V1": v}, "status": status}
    if status == "ok":
        point["probes"] = {"voltage": {"/OUT": out, "/in": -out}, "current": {"R1": out / 1000}}
    return point


POINTS = [_point(i, r, c, v) for i, (r, c, v) in enumerate(
    (r, c, v) for r in ("2k", "1k", "3k") for c in ("1n", "10n") for v in ("1", "5"))]


def _setup(points=POINTS, ran=RAN):
    return f"const axes = M.sweepAxes({json.dumps(ran)}, {json.dumps(points)});\nconst points = {json.dumps(points)};\n"


def test_x_roles_and_defaults(tmp_path):
    one = {"id": "b", "type": "op", "sweep": RAN["sweep"][:1]}
    two = {"id": "b", "type": "op", "sweep": RAN["sweep"][:2]}
    out = _node(tmp_path, _setup() + f"""
out.three = M.resolveXRoles(axes, null);
out.two = M.resolveXRoles(M.sweepAxes({json.dumps(two)}, points), null);
out.one = M.resolveXRoles(M.sweepAxes({json.dumps(one)}, points), null);
out.stale = M.resolveXRoles(axes, {{ x: "nope", family: "R1", slices: {{ V1: "9" }} }});
out.familyIsX = M.resolveXRoles(axes, {{ x: "C1", family: "C1" }});
out.none = M.resolveXRoles(axes, {{ family: null }});
""")
    assert out["three"] == {"x": "R1", "family": "C1", "slices": {"V1": "1"}}
    assert out["two"] == {"x": "R1", "family": "C1", "slices": {}}
    assert out["one"] == {"x": "R1", "family": None, "slices": {}}
    # A stale x falls back to the first axis; the family then cannot be x, so it is the next axis.
    assert out["stale"] == {"x": "R1", "family": "C1", "slices": {"V1": "1"}}
    assert out["familyIsX"] == {"x": "C1", "family": "R1", "slices": {"V1": "1"}}
    assert out["none"] == {"x": "R1", "family": None, "slices": {"C1": "1n", "V1": "1"}}


def test_x_swaps(tmp_path):
    out = _node(tmp_path, _setup() + """
const withFamily = M.setX({ scale: "log" }, axes, "C1");
out.withFamily = M.resolveXRoles(axes, withFamily);
out.scaleReset = "scale" in withFamily;
const withSlice = M.setX({ slices: { V1: "5" } }, axes, "V1");
out.withSlice = M.resolveXRoles(axes, withSlice);
out.same = M.setX({ x: "R1", family: "C1" }, axes, "R1");
out.unknown = M.setX({ x: "R1" }, axes, "nope");
""")
    assert out["withFamily"] == {"x": "C1", "family": "R1", "slices": {"V1": "1"}}
    assert out["scaleReset"] is False
    # The old x takes the slice's place, at its first value.
    assert out["withSlice"] == {"x": "V1", "family": "C1", "slices": {"R1": "2k"}}
    assert out["same"] == {"x": "R1", "family": "C1"}
    assert out["unknown"] == {"x": "R1"}


def test_scale_options(tmp_path):
    zipped = {"id": "b", "type": "op", "sweep": [
        {"targets": [{"ref": "R1", "field": "value"}, {"ref": "C1", "field": "value"}], "values": [["1k", "1n"], ["2k", "2n"]]}]}
    zpoints = [{"point": 0, "values": {"R1": "1k", "C1": "1n"}, "status": "ok"}, {"point": 1, "values": {"R1": "2k", "C1": "2n"}, "status": "ok"}]
    signed = {"id": "b", "type": "op", "sweep": [{"targets": [{"param": "vin"}], "values": ["-1", "0", "1"]}]}
    spoints = [{"point": i, "values": {"vin": v}, "status": "ok"} for i, v in enumerate(["-1", "0", "1"])]
    text = {"id": "b", "type": "op", "sweep": [{"targets": [{"ref": "U1", "field": "model"}], "values": ["fast", "slow"]}]}
    tpoints = [{"point": i, "values": {"U1": v}, "status": "ok"} for i, v in enumerate(["fast", "slow"])]
    out = _node(tmp_path, _setup() + f"""
out.positive = M.scaleOptions(axes[0]);
out.zipped = M.scaleOptions(M.sweepAxes({json.dumps(zipped)}, {json.dumps(zpoints)})[0]);
out.signed = M.scaleOptions(M.sweepAxes({json.dumps(signed)}, {json.dumps(spoints)})[0]);
out.text = M.scaleOptions(M.sweepAxes({json.dumps(text)}, {json.dumps(tpoints)})[0]);
out.default = M.resolveScale(axes[0], null);
out.kept = M.resolveScale(axes[0], {{ scale: "log" }});
out.fallback = M.resolveScale(M.sweepAxes({json.dumps(signed)}, {json.dumps(spoints)})[0], {{ scale: "log" }});
""")
    assert out["positive"] == ["lin", "log", "ordinal"]
    assert out["zipped"] == ["ordinal"]
    assert out["signed"] == ["lin", "ordinal"]
    assert out["text"] == ["ordinal"]
    assert (out["default"], out["kept"], out["fallback"]) == ("lin", "log", "lin")


def test_xy_curves(tmp_path):
    points = [p for p in POINTS if not (p["values"]["R1"] == "3k" and p["values"]["C1"] == "10n" and p["values"]["V1"] == "1")]
    failed = _point(99, "1k", "1n", "1", status="error")
    points = [failed if (p["values"]["R1"], p["values"]["C1"], p["values"]["V1"]) == ("1k", "1n", "1") else p for p in points]
    out = _node(tmp_path, _setup(points) + """
const roles = M.resolveXRoles(axes, null);
const family = M.xyCurves(axes, points, roles, "lin", [
  { key: "a", probe: "/out", kind: "voltage", family: "1n" }, { key: "b", probe: "/out", kind: "voltage", family: "10n" }]);
out.lin = { order: family.order, x: family.x, curves: family.curves };
const ordinal = M.xyCurves(axes, points, roles, "ordinal", [{ key: "a", probe: "/out", kind: "voltage", family: "1n" }]);
out.ordinal = { order: ordinal.order, x: ordinal.x };
const none = M.resolveXRoles(axes, { family: null, slices: { C1: "10n", V1: "5" } });
const traces = M.xyCurves(axes, points, none, "lin", [{ key: "v", probe: "/IN", kind: "voltage" }, { key: "i", probe: "R1", kind: "current" }]);
out.traces = traces.curves;
""")
    assert out["lin"]["order"] == ["1k", "2k", "3k"]
    assert out["lin"]["x"] == [1000, 2000, 3000]
    # Point (1k, 1n, 1) failed and (3k, 10n, 1) has not finished: both are gaps.
    assert out["lin"]["curves"] == [{"key": "a", "values": [None, 2.1, 3.1]}, {"key": "b", "values": [11.1, 12.1, None]}]
    assert out["ordinal"] == {"order": ["2k", "1k", "3k"], "x": [0, 1, 2]}
    assert out["traces"][0] == {"key": "v", "values": [-11.5, -12.5, -13.5]}
    assert [round(v, 6) for v in out["traces"][1]["values"]] == [0.0115, 0.0125, 0.0135]


def test_xy_value_at(tmp_path):
    out = _node(tmp_path, """
const xs = [1000, 2000, 3000, 4000];
const ys = [1, 2, null, 4];
out.atPoint = M.xyValueAt(2000, xs, ys);
out.half = M.xyValueAt(1500, xs, ys);
out.gap = M.xyValueAt(2500, xs, ys);
out.outside = M.xyValueAt(500, xs, ys);
out.atFailed = M.xyValueAt(3000, xs, ys);
out.log = M.xyValueAt(Math.sqrt(10) * 100, [100, 1000], [0, 1], true);
out.snap = [M.snapOrdinal(1.4, 3), M.snapOrdinal(1.6, 3), M.snapOrdinal(-2, 3), M.snapOrdinal(9, 3)];
""")
    assert out["atPoint"] == {"value": 2, "exact": True}
    assert out["half"] == {"value": 1.5, "exact": False}
    assert out["gap"] is None and out["outside"] is None and out["atFailed"] is None
    assert abs(out["log"]["value"] - 0.5) < 1e-9 and out["log"]["exact"] is False
    assert out["snap"] == [1, 2, 0, 2]


def test_xy_csv(tmp_path):
    points = [p for p in POINTS if p["values"]["V1"] == "1"]
    points = [_point(p["point"], "2k", "10n", "1", status="error") if (p["values"]["R1"], p["values"]["C1"]) == ("2k", "10n") else p for p in points]
    zipped = {"id": "b", "type": "op", "sweep": [
        {"targets": [{"ref": "R1", "field": "value"}, {"ref": "C1", "field": "value"}], "values": [["1k", "1n"], ["2k", "2n"]]}]}
    zpoints = [{"point": i, "values": {"R1": r, "C1": c}, "status": "ok", "probes": {"voltage": {"/out": i + 0.5}}} for i, (r, c) in enumerate([("1k", "1n"), ("2k", "2n")])]
    out = _node(tmp_path, _setup(points) + f"""
const roles = M.resolveXRoles(axes, null);
const series = [{{ key: "a", probe: "/out", kind: "voltage", family: "1n", name: "/out C1=1n" }},
  {{ key: "b", probe: "/out", kind: "voltage", family: "10n", name: "/out C1=10n" }}];
out.family = M.xyCsv(axes, points, roles, "lin", series);
out.range = M.xyCsv(axes, points, roles, "lin", series, [1500, 2500]);
const none = M.resolveXRoles(axes, {{ family: null }});
out.traces = M.xyCsv(axes, points, none, "lin", [{{ key: "v", probe: "/out", kind: "voltage", name: "/out" }}, {{ key: "i", probe: "R1", kind: "current", name: "I(R1)" }}]).split("\\n")[0];
const zaxes = M.sweepAxes({json.dumps(zipped)}, {json.dumps(zpoints)});
out.zipped = M.xyCsv(zaxes, {json.dumps(zpoints)}, M.resolveXRoles(zaxes, null), "ordinal", [{{ key: "v", probe: "/out", kind: "voltage", name: "/out" }}]);
""")
    assert out["family"].splitlines() == ["R1,/out C1=1n,/out C1=10n", "1k,1.1,11.1", "2k,2.1,", "3k,3.1,13.1"]
    assert out["range"].splitlines() == ["R1,/out C1=1n,/out C1=10n", "2k,2.1,"]
    assert out["traces"] == "R1,/out,I(R1)"
    assert out["zipped"].splitlines() == ["R1,C1,/out", "1k,1n,0.5", "2k,2n,1.5"]


def test_sweep_view_keeps_x_and_scale(tmp_path):
    out = _node(tmp_path, """
out.kept = M.readSweepView({ x: "C1", scale: "log", family: "R1" });
out.dropped = M.readSweepView({ x: 3, scale: "cubic", family: "R1" });
""")
    assert out["kept"] == {"x": "C1", "scale": "log", "family": "R1"}
    assert out["dropped"] == {"family": "R1"}


def test_ordinal_ticks_thin_to_fit(tmp_path):
    out = _node(tmp_path, """
const measure = (t) => t.length * 6;
out.few = M.ordinalTicks(-0.3, 2.4, ["1k", "2k", "3k"], 300, measure);
const long = Array.from({ length: 40 }, (_, i) => `${1000 + i}.5k, 10n`);
const many = M.ordinalTicks(0, 39, long, 400, measure);
out.many = { splits: many.splits.length, labelled: many.labels.map((l, i) => (l ? i : -1)).filter((i) => i >= 0) };
out.zoomed = M.ordinalTicks(1.2, 3.7, ["a", "b", "c", "d", "e"], 300, measure);
""", module="plot.js")
    assert out["few"] == {"splits": [0, 1, 2], "labels": ["1k", "2k", "3k"]}
    # 12-character labels take 80 px each, so 400 px fits 5: every 8th of the 40 ticks is labelled.
    assert out["many"] == {"splits": 40, "labelled": [0, 8, 16, 24, 32]}
    assert out["zoomed"] == {"splits": [2, 3], "labels": ["c", "d"]}


def _workspace(points, sweep=RAN["sweep"], study_sweep=None, state="done"):
    progress = {"sweep_id": "x", "state": state, "total": len(points), "done": len(points), "failed": 0, "results": points}
    study = {"id": "b", "name": "Bias", "type": "op", "probes": {"voltage": ["/out", "/in"], "current": ["R1"]},
             "sweep": sweep if study_sweep is None else study_sweep}
    return f"""
const study = {json.dumps(study)};
const ran = {{ ...study, sweep: {json.dumps(sweep)} }};
const results = {{ b: {{ id: "b", name: "Bias", type: "op", status: "ok", ranWith: M.canonical(ran), sweep: {json.dumps(progress)} }} }};
const layout = M.emptyLayout(["b"]);
const ws = {{ results, curves: {{}}, views: {{}}, statuses: {{}}, layout, studies: [study], pointResults: new Map(), theme: "light",
  get tiles() {{ return Object.values(layout.trees).flatMap((root) => M.allTiles(root)); }} }};
for (const name of Object.keys(M.Workspace.methods)) ws[name] = M.Workspace.methods[name].bind(ws);
"""


def test_op_tiles_in_the_workspace(tmp_path):
    out = _node(tmp_path, _workspace(POINTS) + """
out.addable = ws.addable("b").map((a) => a.label);
M.addWaveformTiles(layout, "b", [{ probe: "/out", kind: "voltage" }]);
const tile = ws.tiles.find((t) => t.kind === "waveform");
out.addableAfter = ws.addable("b").map((a) => a.label);
out.roles = ws.rolesOf(tile);
const view = ws.opView(tile);
out.family = view.family.curves.map((c) => [c.value, c.status]);
out.order = view.order;
out.scale = [view.scale, view.scales];
out.state = ws.waveState(tile);
out.label = ws.pointLabel(tile);
out.key = ws.viewKey(tile).split("|").slice(1);
const unchecked = (t) => M.traceChoices(t, ws.studyOf(t)).filter((e) => !e.checked).map((e) => e.label);
out.addTrace = unchecked(tile);
ws.chooseFamily(tile, "");
out.none = [ws.familyOf(tile), ws.pointLabel(tile), unchecked(tile)];
ws.chooseX(tile, "C1");
out.swapped = [ws.rolesOf(tile), ws.xScaleOf(tile)];
ws.chooseScale(tile, "log");
out.logKey = ws.viewKey(tile).split("|").slice(1);
out.exports = ws.exportChoices(tile).map(([kind]) => kind);
""", module="workspace.js")
    assert out["addable"] == ["Values", "/out (sweep plot)", "/in (sweep plot)", "I(R1) (sweep plot)"]
    assert out["addableAfter"] == ["Values", "/in (sweep plot)", "I(R1) (sweep plot)"]
    assert out["roles"] == {"x": "R1", "family": "C1", "slices": {"V1": "1"}}
    assert out["family"] == [["1n", "ok"], ["10n", "ok"]]
    assert out["order"] == ["1k", "2k", "3k"]
    assert out["scale"] == ["lin", ["lin", "log", "ordinal"]]
    assert out["state"] == "ok"
    assert out["label"] == "V1=1"
    assert out["key"] == ["R1", "lin"]
    assert out["addTrace"] == ["/in", "I(R1)"]
    assert out["none"][0] is None and out["none"][1] == "C1=1n, V1=1"
    assert out["none"][2] == ["/in", "I(R1)"]
    assert out["swapped"] == [{"x": "C1", "family": None, "slices": {"R1": "2k", "V1": "1"}}, "lin"]
    assert out["logKey"] == ["C1", "log"]
    assert out["exports"] == ["png", "csv-visible", "csv-run"]


def test_adding_a_trace_to_a_family_switches_to_none(tmp_path):
    out = _node(tmp_path, _workspace(POINTS) + """
M.addWaveformTiles(layout, "b", [{ probe: "/out", kind: "voltage" }]);
const tile = ws.tiles.find((t) => t.kind === "waveform");
// What the traces list does through the add_trace / remove_trace actions: add_trace calls prepareTrace first.
const toggleTraceOf = (t, key) => {
  const [kind, probe] = key.split(/:(.*)/s);
  if (!M.tileHasTrace(t, probe, kind)) ws.prepareTrace(t);
  M.toggleTraceKey(t, key);
};
out.before = ws.rolesOf(tile).family;
toggleTraceOf(tile, "current:R1");
out.after = [ws.rolesOf(tile), tile.traces.map((t) => t.kind + ":" + t.probe), tile.selected];
ws.chooseFamily(tile, "C1");                      // back to a family view, plotting /out
toggleTraceOf(tile, "voltage:/out");           // unchecking the plotted trace keeps the family
out.removed = [ws.rolesOf(tile).family, tile.traces.map((t) => t.kind + ":" + t.probe), tile.selected];
toggleTraceOf(tile, "current:R1");             // the only trace is never removed
out.kept = tile.traces.length;
""", module="workspace.js")
    assert out["before"] == "C1"
    assert out["after"] == [{"x": "R1", "family": None, "slices": {"C1": "1n", "V1": "1"}},
                            ["voltage:/out", "current:R1"], "voltage:/out"]
    assert out["removed"] == ["C1", ["current:R1"], "current:R1"]
    assert out["kept"] == 1


def test_op_tile_states(tmp_path):
    failed = [{**p, "status": "error", "error": "boom"} if p["values"]["V1"] == "1" else p for p in POINTS]
    for p in failed:
        p.pop("probes", None) if p["status"] != "ok" else None
    out = _node(tmp_path, _workspace(failed) + """
M.addWaveformTiles(layout, "b", [{ probe: "/out", kind: "voltage" }]);
const tile = ws.tiles.find((t) => t.kind === "waveform");
out.nothing = ws.waveState(tile);
out.curves = ws.familyOf(tile).curves.map((c) => [c.status, c.error]);
tile.sweep = { slices: { V1: "5" } };
out.ok = ws.waveState(tile);
results.b = { id: "b", name: "Bias", type: "op", status: "ok", probes: { voltage: { out: 1 } } };
out.single = ws.waveState(tile);
delete results.b;
out.idle = ws.waveState(tile);
ws.statuses.b = "running";
out.running = ws.waveState(tile);
""", module="workspace.js")
    assert out["nothing"] == "nothing"
    assert out["curves"] == [["error", "boom"], ["error", "boom"]]
    assert out["ok"] == "ok"
    assert out["single"] == "single"
    assert out["idle"] == "idle"
    assert out["running"] == "running"


def test_unswept_op_study_offers_no_sweep_plots(tmp_path):
    out = _node(tmp_path, _workspace([], study_sweep=[]) + """
delete results.b;
out.addable = ws.addable("b").map((a) => a.label);
""", module="workspace.js")
    assert out["addable"] == ["Values"]


def test_op_export_file_names(tmp_path):
    out = _node(tmp_path, """
const study = { id: "b", name: "Bias", type: "op" };
out.family = M.exportName(study, ["/out", "vs", "R1", "by", "C1"], "csv");
out.traces = M.exportName(study, ["/out", "I(R1)", "vs", "R1"], "csv");
""", module="workspace.js")
    assert out["family"] == "bias_op__out_vs_R1_by_C1.csv"
    assert out["traces"] == "bias_op__out_I_R1__vs_R1.csv"


def test_x_cursor_snaps_to_nearby_points(tmp_path):
    out = _node(tmp_path, """
const px = (v) => v / 10;                          // 10 units per pixel
const xs = [100, 200, 300, 400];
const values = [1, 2, null, 4];                    // no point at 300 on this curve
out.near = M.snapToPoint(205, xs, values, px);     // 0.5 px away
out.edge = M.snapToPoint(260, xs, values, px);     // 6 px from 200
out.far = M.snapToPoint(250, xs, values, px);      // 5 px from 200 and 300: 200 (300 has no value)
out.gap = M.snapToPoint(300, xs, values, px);      // on 300, which has no value; 10 px from the others
out.away = M.snapToPoint(150, xs, null, px);       // 5 px from 100 and 200: the first wins
out.none = M.snapToPoint(170, xs, null, () => NaN);
out.px = M.SNAP_PX;
""", module="workspace.js")
    assert out["near"] == 200
    assert out["edge"] == 200
    assert out["far"] == 200
    assert out["gap"] == 300
    assert out["away"] == 100
    assert out["none"] == 170
    assert out["px"] == 6
