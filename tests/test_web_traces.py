"""The Traces checklist of waveform tiles (trace-checklist): the pure helpers in static/workspace.js."""

from tests.test_web_family import _node

STUDY = """const study = { id: "tr", name: "Step", type: "tran", probes: { voltage: ["/in", "/out", "/out2"], current: ["L1"] } };
const tile = (keys) => ({ id: "t", kind: "waveform", study: "tr", group: "g",
  traces: keys.map((k) => { const [kind, probe] = k.split(/:(.*)/s); return { probe, kind, hidden: false }; }), selected: keys[0] });
const view = (entries) => entries.map((e) => (e.checked ? "+" : "-") + e.label + (e.disabled ? "!" : ""));
"""


def test_trace_choices_order_and_rules(tmp_path):
    out = _node(tmp_path, STUDY + """
out.order = view(M.traceChoices(tile(["voltage:/out", "current:L1"]), study));
out.single = view(M.traceChoices(tile(["voltage:/in"]), study));
out.filter = view(M.traceChoices(tile(["voltage:/in", "voltage:/out"]), study, "  OUT "));
const ac = { ...study, type: "ac" };
out.ac = view(M.traceChoices(tile(["voltage:/out"]), ac));
out.acCurrent = view(M.traceChoices(tile(["current:L1"]), ac));
out.noStudy = view(M.traceChoices(tile(["voltage:/out"]), null));
""", module="workspace.js")
    assert out["order"] == ["+/out", "+I(L1)", "-/in", "-/out2"]
    assert out["single"] == ["+/in!", "-/out", "-/out2", "-I(L1)"]
    assert out["filter"] == ["+/out", "-/out2"]
    assert out["ac"] == ["+/out!", "-/in", "-/out2"]
    assert out["acCurrent"] == ["+I(L1)!"]
    assert out["noStudy"] == ["+/out!"]


def test_snapshot_order_survives_toggles(tmp_path):
    out = _node(tmp_path, STUDY + """
const t = tile(["voltage:/out"]);
const order = M.traceChoices(t, study).map((e) => e.key);
out.added = M.toggleTraceKey(t, "current:L1");
out.held = view(M.traceChoices(t, study, "", order));
out.fresh = view(M.traceChoices(t, study));
out.removed = M.toggleTraceKey(t, "voltage:/out");
out.heldAfter = view(M.traceChoices(t, study, "", order));
t.traces.push({ probe: "/new", kind: "voltage", hidden: false });   // dragged in while open
out.appended = view(M.traceChoices(t, study, "", order)).at(-1);
""", module="workspace.js")
    assert out["added"] == "added"
    assert out["held"] == ["+/out", "-/in", "-/out2", "+I(L1)"]
    assert out["fresh"] == ["+/out", "+I(L1)", "-/in", "-/out2"]
    assert out["removed"] == "removed"
    assert out["heldAfter"] == ["-/out", "-/in", "-/out2", "+I(L1)!"]  # now the only trace
    assert out["appended"] == "+/new"


def test_toggle_trace_key(tmp_path):
    out = _node(tmp_path, STUDY + """
const t = tile(["voltage:/in", "voltage:/out", "current:L1"]);
t.selected = "voltage:/out";
out.remove = M.toggleTraceKey(t, "voltage:/out");
out.afterRemove = [t.traces.map((x) => x.probe), t.selected];
out.add = M.toggleTraceKey(t, "voltage:/out2");
out.afterAdd = [t.traces.map((x) => x.probe), t.selected, t.traces.at(-1).hidden];
const one = tile(["voltage:/in"]);
out.last = M.toggleTraceKey(one, "voltage:/in");
out.lastKept = one.traces.length;
out.bad = [M.toggleTraceKey(t, "nonsense"), M.toggleTraceKey(t, "power:/x")];
""", module="workspace.js")
    assert out["remove"] == "removed"
    assert out["afterRemove"] == [["/in", "L1"], "current:L1"]
    assert out["add"] == "added"
    assert out["afterAdd"] == [["/in", "L1", "/out2"], "current:L1", False]
    assert out["last"] is False
    assert out["lastKept"] == 1
    assert out["bad"] == [False, False]


def test_layout_keeps_the_traces_panel(tmp_path):
    out = _node(tmp_path, """
const study = { id: "s", name: "Step", type: "tran" };
const layout = M.emptyLayout();
const [open] = M.addWaveformTiles(layout, "s", [{ probe: "/out", kind: "voltage" }]);
open.tracesPanel = true;
const [closed] = M.addWaveformTiles(layout, "s", [{ probe: "/in", kind: "voltage" }]);
const [odd] = M.addWaveformTiles(layout, "s", [{ probe: "/x", kind: "voltage" }]);
odd.tracesPanel = "yes";
const read = M.parseLayout(JSON.parse(JSON.stringify(layout)), [study]);
const tiles = read.trees.s.tiles || read.trees.s.children.flatMap((c) => c.tiles);
out.panels = tiles.map((t) => t.tracesPanel ?? "absent");
""", module="workspace.js")
    assert out["panels"] == [True, "absent", "absent"]


def test_overflow_lists_traces_as_one_entry(tmp_path):
    from tests.test_web_xy import POINTS, _workspace
    out = _node(tmp_path, _workspace(POINTS) + """
M.addWaveformTiles(layout, "b", [{ probe: "/out", kind: "voltage" }]);
const tile = ws.tiles.find((t) => t.kind === "waveform");
const area = M.allAreas(layout.trees.b)[0];
ws.barHeights = { [tile.id]: 6 + 20 + 20 + 24 * 4 };   // room for the x-group badge, Fit and the X cursors only
ws.fits = {}; ws.ycursors = {};
out.items = ws.overflowItems(tile, area, 0).map(([value, label]) => [value, label]);
ws.focusPanel = null;
ws.overflowPick(tile, area, 0, "traces");
out.panel = [tile.tracesPanel, ws.focusPanel === tile.id];
ws.closePanel(tile);
out.closed = "tracesPanel" in tile;
""", module="workspace.js")
    traces = [item for item in out["items"] if item[0] == "traces"]
    assert traces == [["traces", "Traces…"]]
    assert not any(value.startswith("add") for value, _ in out["items"])
    assert out["panel"] == [True, True]
    assert out["closed"] is False
