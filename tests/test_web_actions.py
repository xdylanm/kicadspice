"""The page's action dispatcher (static/actions.js) and view report, run under Node."""

import json

from spiceanalyst import ui_actions
from tests.test_web_family import STATIC, _node

PRELUDE = """
const W = await import(process.argv[2].replace("actions.js", "workspace.js"));
const CATALOGUE = %s;
const studies = [
  { id: "bode", name: "Bode", type: "ac", probes: { voltage: ["/out", "/in"], current: ["R1"] }, analysis: { variation: "dec" } },
  { id: "step", name: "Step", type: "tran", probes: { voltage: ["/out"], current: [] } },
  { id: "dc", name: "DC", type: "op", probes: { voltage: ["/out"], current: [] } },
  { id: "swp", name: "Swept", type: "tran", probes: { voltage: ["/out"], current: [] },
    sweep: [{ targets: [{ ref: "R1", field: "value" }], values: ["1k", "2k"] }] },
];
function rig(extra = {}) {
  const layout = W.syncTabs(W.emptyLayout(), studies);
  const calls = [];
  const state = { selected: null, unsaved: false, running: false, status: {}, sweeping: {} };
  const ctx = {
    catalogue: CATALOGUE.actions, layout, studies,
    select: (id) => { state.selected = id; }, selectedId: () => state.selected,
    statusOf: (id) => state.status[id] || "idle", isRunning: () => state.running, unsaved: () => state.unsaved,
    isSweeping: (id) => Boolean(state.sweeping[id]), hasSweep: () => false,
    pointTotal: (s) => (s.id === "swp" ? 5000 : 2), pointLimit: 1000,
    startRun: (id, o) => calls.push(["run", id, o]), cancelSweep: (id) => calls.push(["cancel", id]),
    fit: (id) => calls.push(["fit", id]), prepareTrace: () => {}, logUnavailable: () => false, ...extra,
  };
  return { ctx, layout, calls, state };
}
const act = (r, name, target, params, opts) => M.performAction(r.ctx, name, target, params || {}, opts || {});
""" % json.dumps(ui_actions.load())


def run(tmp_path, body):
    return _node(tmp_path, PRELUDE + body, module="actions.js")


def test_handlers_equal_the_catalogue(tmp_path):
    out = run(tmp_path, "out.handlers = Object.keys(M.HANDLERS);")
    assert out["handlers"] == ui_actions.names()


def test_bode_plot_flow(tmp_path):
    out = run(tmp_path, """
const r = rig();
out.select = await act(r, "select_study", "bode");
const add = await act(r, "add_tile", "bode", { traces: [{ probe: "/out" }] });
out.add = add;
out.units = await act(r, "set_ac_units", add.tile, { magnitude: "db" });
out.fit = await act(r, "fit", add.tile);
out.view = M.viewOf("a.kicad_sch", { studies }, r.layout, {}, r.state.selected, false);
out.calls = r.calls;
out.selected = r.state.selected;
out.active = r.layout.panes.active;
""")
    assert out["select"] == {"status": "applied"} and out["selected"] == "bode" and out["active"] == "bode"
    assert out["add"]["status"] == "applied" and out["add"]["tile"]
    assert out["fit"]["status"] == "applied" and out["calls"] == [["fit", out["add"]["tile"]]]
    view = out["view"]
    assert view["selected_study"] == "bode" and view["unsaved"] is False and view["active_pane"] == view["panes"][0]["id"]
    assert view["studies"][0] == {"id": "bode", "name": "Bode", "type": "ac", "status": "idle"}
    [tile] = view["tiles"]
    assert tile["id"] == out["add"]["tile"] and tile["kind"] == "waveform" and tile["study"] == "bode"
    assert tile["title"] == "/out"
    assert tile["traces"] == [{"probe": "/out", "kind": "voltage", "shown": True, "magnitude": True, "phase": True}]
    assert tile["ac"] == {"magnitude": "db", "reference_ohms": 50, "phase": "deg", "x_scale": "log"}


def test_layout_handlers_and_refusals(tmp_path):
    out = run(tmp_path, """
const r = rig();
const t = (await act(r, "add_tile", "bode", { traces: [{ probe: "/OUT" }, { probe: "/in" }] })).tile;
out.t = t;
const tile = () => W.allTiles(r.layout.trees.bode)[0];
out.traces = tile().traces.map((x) => x.probe);
out.dup = await act(r, "add_trace", t, { probe: "/in" });
out.mixed = await act(r, "add_trace", t, { probe: "R1", kind: "current" });
out.nope = await act(r, "add_trace", t, { probe: "/zzz" });
out.hide = await act(r, "hide_trace", t, { probe: "/in" });
out.hid = tile().traces[1].hidden;
out.hideAgain = await act(r, "hide_trace", t, { probe: "/in" });
out.show = await act(r, "show_trace", t, { probe: "/in" });
out.parts = await act(r, "show_ac_parts", t, { phase: false, probe: "/out" });
out.partFlags = tile().traces.map((x) => [x.showMag, x.showPhase]);
out.partsAll = await act(r, "show_ac_parts", t, { magnitude: false });
out.partFlags2 = tile().traces.map((x) => [x.showMag, x.showPhase]);
out.ohms = await act(r, "set_ac_units", t, { magnitude: "dbm", reference_ohms: 600, phase: "rad" });
out.ac = tile().ac;
out.xs = await act(r, "set_x_scale", t, { scale: "lin" });
out.xscale = tile().ac.xscale;
out.noTrace = await act(r, "remove_trace", t, { probe: "/zzz" });
out.rm1 = await act(r, "remove_trace", t, { probe: "/in" });
out.rm2 = await act(r, "remove_trace", t, { probe: "/out" });
out.tiles = W.allTiles(r.layout.trees.bode || { type: "area", tiles: [] }).length;
out.gone = await act(r, "fit", t);
out.missingStudy = await act(r, "select_study", "nope");
""")
    assert out["traces"] == ["/out", "/in"]  # the study's spelling
    assert out["dup"]["status"] == "applied" and "already" in out["dup"]["message"]
    assert out["mixed"]["status"] == "refused" and "voltage" in out["mixed"]["message"]
    assert out["nope"]["status"] == "not_found" and "/zzz" in out["nope"]["message"]
    assert out["hide"] == {"status": "applied"} and out["hid"] is True and "already" in out["hideAgain"]["message"]
    assert out["partFlags"] == [[None, False], [None, None]]
    assert out["partFlags2"] == [[False, False], [False, None]]
    assert out["ac"]["mag"] == "dbm" and out["ac"]["r"] == 600 and out["ac"]["phase"] == "rad"
    assert out["xscale"] == "lin"
    assert out["noTrace"]["status"] == "not_found"
    assert out["rm1"] == {"status": "applied"}
    assert out["rm2"]["status"] == "applied" and "closed" in out["rm2"]["message"] and out["tiles"] == 0
    assert out["gone"]["status"] == "not_found" and out["gone"]["message"] == f"no tile {out['t']}"
    assert out["missingStudy"]["status"] == "not_found"


def test_add_tile_rules(tmp_path):
    out = run(tmp_path, """
const r = rig();
out.opNoSweep = await act(r, "add_tile", "dc", { traces: [{ probe: "/out" }] });
out.opValues = await act(r, "add_tile", "dc", { kind: "values" });
out.valuesAgain = await act(r, "add_tile", "dc", { kind: "values" });
out.valuesTraces = await act(r, "add_tile", "dc", { kind: "values", traces: [{ probe: "/out" }] });
out.tranValues = await act(r, "add_tile", "step", { kind: "values" });
out.sweptValues = await act(r, "add_tile", "swp", { kind: "values" });
out.noTraces = await act(r, "add_tile", "step", {});
out.badProbe = await act(r, "add_tile", "step", { traces: [{ probe: "/x" }] });
out.bothKinds = await act(r, "add_tile", "bode", { traces: [{ probe: "/out" }, { probe: "R1", kind: "current" }] });
out.wrongKindTile = await act(r, "add_trace", out.opValues.tile, { probe: "/out" });
const ok = await act(r, "add_tile", "step", { traces: [{ probe: "/out" }] });
out.tabForward = r.layout.panes.active;
out.selected = r.state.selected;
const x = r.layout.trees.step;
out.group = W.allTiles(x)[0].group !== undefined;
out.closed = await act(r, "close_tile", ok.tile);
out.after = r.layout.trees.step;
const bad = await act(r, "set_x_scale", ok.tile, { scale: "log" });
out.badAfterClose = bad.status;
const t2 = (await act(r, "add_tile", "step", { traces: [{ probe: "/out" }] })).tile;
out.notAc = await act(r, "set_x_scale", t2, { scale: "log" });
out.fitValues = await act(r, "fit", out.opValues.tile);
""")
    assert out["opNoSweep"]["status"] == "refused"
    assert out["opValues"]["status"] == "applied" and out["valuesAgain"]["tile"] == out["opValues"]["tile"]
    assert out["valuesTraces"]["status"] == "refused"
    assert out["tranValues"]["status"] == "refused" and out["sweptValues"]["status"] == "applied"
    assert out["noTraces"]["status"] == "refused"
    assert out["badProbe"]["status"] == "not_found"
    assert out["bothKinds"]["status"] == "refused"
    assert out["wrongKindTile"]["status"] == "refused" and "waveform" in out["wrongKindTile"]["message"]
    assert out["tabForward"] == "step" and out["selected"] == "step" and out["group"] is True
    assert out["closed"] == {"status": "applied"} and out["after"] is None
    assert out["badAfterClose"] == "not_found"
    assert out["notAc"]["status"] == "refused" and "ac" in out["notAc"]["message"]
    assert out["fitValues"]["status"] == "refused"


def test_run_actions(tmp_path):
    out = run(tmp_path, """
const r = rig();
out.run = await act(r, "run", "step", {}, { agent: true });
r.state.unsaved = true;
out.unsaved = await act(r, "run", "step", {}, { agent: true });
out.userUnsaved = await act(r, "run", "step", {}, { agent: false });
r.state.unsaved = false; r.state.running = true;
out.busy = await act(r, "run", "step", {}, { agent: true });
r.state.running = false; r.state.status.step = "running";
out.already = await act(r, "run", "step", {}, { agent: true });
r.state.status.step = "idle";
out.noSweep = await act(r, "run_sweep", "step", {}, { agent: true });
out.big = await act(r, "run_sweep", "swp", {}, { agent: true });
out.forced = await act(r, "run_sweep", "swp", { force: true }, { agent: true });
out.nominal = await act(r, "run", "swp", {}, { agent: true });
out.cancelNone = await act(r, "cancel", "swp", {}, { agent: true });
r.state.sweeping.swp = true;
out.cancel = await act(r, "cancel", "swp", {}, { agent: true });
out.notRunnable = await act(r, "run", "nope", {}, { agent: true });
out.calls = r.calls;
""")
    assert out["run"] == {"status": "applied"}
    assert out["unsaved"]["status"] == "refused" and "unsaved" in out["unsaved"]["message"]
    assert out["userUnsaved"]["status"] == "applied"  # a user's click saves first, in the page
    assert out["busy"]["status"] == "refused" and out["already"]["status"] == "refused"
    assert out["noSweep"]["status"] == "refused"
    assert out["big"]["status"] == "refused" and "5000" in out["big"]["message"] and out["big"]["message"].count("1000")
    assert out["forced"]["status"] == "applied" and out["nominal"]["status"] == "applied"
    assert out["cancelNone"]["status"] == "refused" and out["cancel"]["status"] == "applied"
    assert out["notRunnable"]["status"] == "not_found"
    assert out["calls"] == [
        ["run", "step", {"nominal": True, "force": False, "fromAgent": True}],
        ["run", "step", {"nominal": True, "force": False, "fromAgent": False}],
        ["run", "swp", {"nominal": False, "force": True, "fromAgent": True}],
        ["run", "swp", {"nominal": True, "force": False, "fromAgent": True}],
        ["cancel", "swp"],
    ]


def test_catalogue_not_loaded_or_entry_missing(tmp_path):
    out = run(tmp_path, """
const r = rig();
const t = (await act(r, "add_tile", "step", { traces: [{ probe: "/out" }] })).tile;
r.ctx.catalogue = [];
out.empty = await act(r, "fit", t);
out.unknown = await act(r, "zoom_in", t);
r.ctx.catalogue = undefined;
out.undef = await act(r, "select_study", "step");
// an entry that does not check its target (as a missing one once did) must not crash a tile action
r.ctx.catalogue = [{ name: "close_tile", target: "workspace" }, { name: "add_trace", target: "workspace" }];
out.close = await act(r, "close_tile", "nope");
out.trace = await act(r, "add_trace", "nope", { probe: "/out" });
out.tiles = W.allTiles(r.layout.trees.step).length;
""")
    assert out["empty"] == {"status": "error", "message": "action catalogue unavailable"} == out["undef"]
    assert out["unknown"]["status"] == "error"
    assert out["close"] == {"status": "not_found", "message": "no tile nope"} == out["trace"]
    assert out["tiles"] == 1


def test_view_of_values_and_background_tabs(tmp_path):
    out = run(tmp_path, """
const r = rig();
await act(r, "add_tile", "dc", { kind: "values" });
await act(r, "add_tile", "step", { traces: [{ probe: "/out" }] });
out.view = M.viewOf("p", { studies }, r.layout, { dc: "ok" }, "dc", true);
""")
    view = out["view"]
    assert view["unsaved"] is True and [s["status"] for s in view["studies"]] == ["idle", "idle", "ok", "idle"]
    assert {(t["kind"], t["title"]) for t in view["tiles"]} == {("waveform", "/out"), ("values", "DC")}
    assert next(t for t in view["tiles"] if t["kind"] == "values")["traces"] is None
    assert view["panes"][0]["tabs"] == ["bode", "step", "dc", "swp"]
