"""The config undo history, edit labels and edit coalescer (static/history.js), run under Node."""

import json

import pytest

from tests.test_web_family import _node


def _history(tmp_path, body):
    return _node(tmp_path, body, module="history.js")


def test_round_trip_and_reverse_order(tmp_path):
    out = _history(tmp_path, """
const h = M.createHistory();
h.record({ label: "a", before: "S0", side: 0 });
h.record({ label: "b", before: "S1", side: 1 });
out.canUndo = h.canUndo(); out.canRedo = h.canRedo();
const u1 = h.undo("S2", 2);
const u2 = h.undo("S1", 1);
out.undone = [u1, u2];
out.afterUndo = [h.canUndo(), h.canRedo(), h.undo("S0", 0)];
const r1 = h.redo("S0", 0);
const r2 = h.redo("S1", 1);
out.redone = [r1, r2];
out.afterRedo = [h.canRedo(), h.redo("S2", 2)];
out.undoAgain = h.undo("S2", 2);
""")
    assert out["canUndo"] is True and out["canRedo"] is False
    assert out["undone"] == [{"label": "b", "state": "S1", "side": 1}, {"label": "a", "state": "S0", "side": 0}]
    assert out["afterUndo"] == [False, True, None]
    # redo hands back the state that was current when each undo happened
    assert out["redone"] == [{"label": "a", "state": "S1", "side": 1}, {"label": "b", "state": "S2", "side": 2}]
    assert out["afterRedo"] == [False, None]
    assert out["undoAgain"] == {"label": "b", "state": "S1", "side": 1}


def test_new_record_clears_redo(tmp_path):
    out = _history(tmp_path, """
const h = M.createHistory();
h.record({ label: "a", before: "S0" });
h.undo("S1");
out.before = h.canRedo();
h.record({ label: "b", before: "S0" });
out.after = h.canRedo();
out.redo = h.redo("S1");
""")
    assert out == {"before": True, "after": False, "redo": None}


def test_cap_drops_oldest(tmp_path):
    out = _history(tmp_path, """
const h = M.createHistory({ cap: 100 });
for (let i = 0; i < 101; i++) h.record({ label: "s" + i, before: "S" + i });
let n = 0, last = null;
for (;;) { const s = h.undo("x"); if (!s) break; n++; last = s.label; }
out.n = n; out.last = last;
""")
    assert out == {"n": 100, "last": "s1"}


def test_clear_and_empty(tmp_path):
    out = _history(tmp_path, """
const h = M.createHistory();
out.emptyUndo = h.undo("x"); out.emptyRedo = h.redo("x");
h.record({ label: "a", before: "S0" });
h.undo("S1");
h.clear();
out.after = [h.canUndo(), h.canRedo(), h.undo("x"), h.redo("x")];
""")
    assert out == {"emptyUndo": None, "emptyRedo": None, "after": [False, False, None, None]}


CONFIG = {
    "studies": [
        {"id": "a", "name": "A", "type": "tran", "analysis": {"tstep": "1u", "tstop": "1m"},
         "probes": {"voltage": ["out"], "current": []}, "parameters": [{"ref": "R1", "params": {"value": "1k"}}]},
        {"id": "b", "name": "B", "type": "op"},
    ],
    "simulator": {"options": {"reltol": "1e-4"}},
}


def _edited(path, value):
    """JS statements making `after` from CONFIG with `value` set at `path` (None deletes)."""
    return f"""
const before = {json.dumps(CONFIG)};
const after = JSON.parse(JSON.stringify(before));
let node = after;
const path = {json.dumps(path)};
for (const k of path.slice(0, -1)) node = node[k];
if ({json.dumps(value is None)}) delete node[path[path.length - 1]]; else node[path[path.length - 1]] = {json.dumps(value)};
"""


@pytest.mark.parametrize(
    ("path", "value", "diff", "label"),
    [
        (["studies", 0, "analysis", "tstop"], "2m", ["studies", 0, "analysis", "tstop"], "edit tstop"),
        (["studies", 0, "name"], "Renamed", ["studies", 0, "name"], "edit name"),
        (["studies", 1, "description"], "d", ["studies", 1, "description"], "edit description"),
        (["studies", 0, "sheet"], "/a/", ["studies", 0, "sheet"], "edit sheet"),
        (["studies", 0, "analysis", "uic"], True, ["studies", 0, "analysis", "uic"], "edit uic"),
        (["studies", 0, "parameters", 0, "params", "value"], "2k", ["studies", 0, "parameters", 0, "params", "value"], "edit A"),
        (["studies", 0, "probes", "voltage"], ["out", "x"], ["studies", 0, "probes", "voltage", 1], "edit A"),
        (["studies", 1, "sources"], [{"name": "p"}], ["studies", 1, "sources"], "edit B"),
        (["simulator", "options", "reltol"], "1e-3", ["simulator", "options", "reltol"], "edit settings"),
        (["version"], 2, ["version"], "edit config"),
    ],
)
def test_first_diff_path_and_edit_label(tmp_path, path, value, diff, label):
    out = _history(tmp_path, _edited(path, value) + """
out.path = M.firstDiffPath(before, after);
out.label = M.editLabel(before, after);
out.same = M.firstDiffPath(before, before);
out.strings = M.firstDiffPath(JSON.stringify(before), JSON.stringify(after));
""")
    assert out["path"] == diff and out["strings"] == diff
    assert out["label"] == label
    assert out["same"] is None


def test_label_for_added_and_removed_study(tmp_path):
    out = _history(tmp_path, f"""
const before = {json.dumps(CONFIG)};
const added = {{ ...before, studies: [...before.studies, {{ id: "c", name: "New study", type: "op" }}] }};
const removed = {{ ...before, studies: [before.studies[0]] }};
out.added = [M.firstDiffPath(before, added), M.editLabel(before, added)];
out.removed = [M.firstDiffPath(before, removed), M.editLabel(before, removed)];
""")
    assert out["added"] == [["studies", 2], "edit New study"]
    assert out["removed"] == [["studies", 1], "edit B"]


def test_edit_coalescer(tmp_path):
    out = _history(tmp_path, """
const cfg = (tstop, name) => JSON.stringify({ studies: [{ name, analysis: { tstop } }] });
const e = M.createEdits();
const s0 = cfg("1", "A");
// typing 1 -> 15 -> 150 -> 150k in one field: one pending edit, nothing flushed
out.flush1 = [e.observe(s0, cfg("15", "A")), e.observe(s0, cfg("150", "A")), e.observe(s0, cfg("150k", "A"))];
out.taken = e.take();
out.after = e.pending();
// a change to another item flushes the pending one
const e2 = M.createEdits();
out.a = e2.observe(s0, cfg("2", "A"));
out.b = e2.observe(s0, cfg("2", "B"));
out.pendingLabel = e2.take();
// typing back to the original leaves no step
const e3 = M.createEdits();
e3.observe(s0, cfg("12", "A"));
out.revert = [e3.observe(s0, s0), e3.pending(), e3.take()];
// no change at all
out.none = [M.createEdits().observe(s0, s0)];
""")
    assert out["flush1"] == [None, None, None]
    assert out["taken"]["label"] == "edit tstop"
    assert out["taken"]["before"].count("150k") == 0 and out["taken"]["after"].count("150k") == 1
    assert out["after"] is None
    assert out["a"] is None
    assert out["b"]["label"] == "edit tstop" and out["b"]["after"].count('"tstop":"2"') == 1
    assert out["pendingLabel"]["label"] == "edit name"
    assert out["revert"] == [None, None, None]
    assert out["none"] == [None]


def test_restore_tab_in_its_pane_and_place(tmp_path):
    out = _node(tmp_path, """
const studies = [{ id: "a" }, { id: "b" }, { id: "c" }, { id: "d" }];
const layout = M.emptyLayout();
M.syncTabs(layout, studies);
M.addTile(layout, "b"); M.addTile(layout, "b");
// move c and d to a second pane
const second = M.newPane(["c", "d"]);
layout.panes.tabs = ["a", "b"];
layout.panes = { type: "split", id: "s", dir: "row", children: [layout.panes, second], sizes: [1, 1] };
const placement = M.tabPlacement(layout, "d");
const tree = JSON.parse(JSON.stringify(layout.trees.b));
out.placement = [placement.paneId === second.id, placement.index];
out.none = M.tabPlacement(layout, "zz");
// delete d (the pane stays), restore it at index 1 of the second pane
M.syncTabs(layout, studies.slice(0, 3));
out.deleted = [second.tabs.slice(), "d" in layout.trees];
M.restoreTab(layout, "d", placement, tree);
out.restored = [second.tabs.slice(), layout.trees.d === tree];
// a tab that exists keeps its place (only its tree is set)
M.restoreTab(layout, "d", { paneId: layout.panes.children[0].id, index: 0 }, null);
out.kept = [second.tabs.slice(), layout.trees.d];
// the pane is gone: the tab goes to the end of the active pane
M.syncTabs(layout, studies.slice(0, 2));
out.gone = layout.panes.type;
M.restoreTab(layout, "c", { paneId: second.id, index: 0 }, null);
out.fallback = M.activePaneOf(layout).tabs.slice();
""", module="workspace.js")
    assert out["placement"] == [True, 1] and out["none"] is None
    assert out["deleted"] == [["c"], False]
    assert out["restored"] == [["c", "d"], True]
    assert out["kept"] == [["c", "d"], None]
    assert out["gone"] == "pane"
    assert out["fallback"] == ["a", "b", "c"]
