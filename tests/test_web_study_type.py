"""Copying a study and changing its type: the pure helpers (static/editors.js, workspace.js), run under Node."""

import json

import pytest

from tests.test_web_family import _node


def _editors(tmp_path, body):
    return _node(tmp_path, body, module="editors.js")


@pytest.mark.parametrize(
    ("name", "taken", "expected"),
    [
        ("B", ["B"], "B (copy)"),
        ("B", ["B", "B (copy)"], "B (copy 2)"),
        ("B", ["B", "B (copy)", "B (copy 2)"], "B (copy 3)"),
        ("B", ["B", "B (copy)", "B (copy 3)"], "B (copy 2)"),
        ("B (copy)", ["B", "B (copy)"], "B (copy 2)"),
        ("B (copy 4)", ["B (copy 4)"], "B (copy)"),
        ("B (copy 4)", ["B", "B (copy)", "B (copy 4)"], "B (copy 2)"),
        ("", [""], "Untitled (copy)"),
        ("X (copyedit)", ["X (copyedit)"], "X (copyedit) (copy)"),
        ("X(copy)", ["X(copy)"], "X(copy) (copy)"),
        ("b", ["B", "B (copy)"], "b (copy)"),  # exact comparison
    ],
)
def test_copy_name(tmp_path, name, taken, expected):
    out = _editors(tmp_path, f"out.r = M.copyName({json.dumps(name)}, {json.dumps(taken)});")
    assert out["r"] == expected


def test_op_summary_and_unchanged_others(tmp_path):
    out = _editors(tmp_path, """
out.op = M.analysisSummary({ type: "op" });
out.tran = M.analysisSummary({ type: "tran", analysis: { tstep: "1u", tstop: "1m", uic: true } });
out.ac = M.analysisSummary({ type: "ac", analysis: { variation: "dec", points: 20, fstart: "10", fstop: "1Meg" } });
""")
    assert out == {"op": ".op", "tran": ".tran 1u 1m uic", "ac": ".ac dec 20 10 1Meg"}


NETLIST = {
    "available": True,
    "currents": ["V1", "L1", "R1", "Q1:c", "Q1:b"],
    "branch_currents": ["V1", "L1"],
}


def _invalid(tmp_path, study, netlist=NETLIST):
    out = _editors(tmp_path, f"out.r = M.invalidAcCurrents({json.dumps(study)}, {json.dumps(netlist)});")
    return out["r"]


def test_invalid_ac_currents(tmp_path):
    study = {"probes": {"voltage": ["/out"], "current": ["V1", "R1", "L1", "Q1:c", "R99"]}}
    assert _invalid(tmp_path, study) == ["R1", "Q1:c"]


def test_invalid_ac_currents_case_insensitive_and_harness(tmp_path):
    assert _invalid(tmp_path, {"probes": {"current": ["r1", "v1"]}}) == ["r1"]
    assert _invalid(tmp_path, {"probes": {"current": ["Vin"]}, "sources": [{"name": "in"}]}) == []


def test_invalid_ac_currents_without_netlist(tmp_path):
    study = {"probes": {"current": ["R1"]}}
    assert _invalid(tmp_path, study, {"available": False, "reason": "x"}) == []
    assert _invalid(tmp_path, study, None) == []
    assert _invalid(tmp_path, {}) == []


@pytest.mark.parametrize(
    ("study", "expected"),
    [
        ({"sources": [{"name": "in", "AC": "1"}]}, True),
        ({"sources": [{"name": "in", "ac": 1}]}, True),
        ({"sources": [{"name": "in", "ac": {"mag": "1", "phase": 90}}]}, True),
        ({"sources": [{"name": "in", "AC": ""}]}, False),
        ({"sources": [{"name": "in", "DC": "1"}]}, False),
        ({"parameters": [{"ref": "V1", "ac": "1"}]}, True),
        ({"parameters": [{"ref": "i1", "AC": 2}]}, True),
        ({"parameters": [{"ref": "V1", "ac": {"mag": "1", "phase": "45"}}]}, True),
        ({"parameters": [{"ref": "V1", "ac": ""}]}, False),
        ({"parameters": [{"ref": "V1", "ac": {"phase": "45"}}]}, False),
        ({"parameters": [{"ref": "R1", "ac": "1"}]}, False),
        ({"parameters": [{"param": "ac", "value": "1"}]}, False),
        ({}, False),
    ],
)
def test_has_ac_source(tmp_path, study, expected):
    assert _editors(tmp_path, f"out.r = M.hasAcSource({json.dumps(study)});")["r"] is expected


def test_analysis_for_type(tmp_path):
    out = _editors(tmp_path, """
const memory = {};
const s = { id: "a", name: "N", type: "op", probes: { voltage: ["/out"], current: [] } };
M.withAnalysisForType(s, "tran", memory);
out.opToTran = JSON.parse(JSON.stringify(s));
s.analysis.tstop = "5m"; s.analysis.tstep = "10u";
M.withAnalysisForType(s, "ac", memory);
out.ac = { ...s.analysis };
s.analysis.fstop = "10Meg";
M.withAnalysisForType(s, "tran", memory);
out.tranBack = s.analysis;
M.withAnalysisForType(s, "ac", memory);
out.acBack = s.analysis;
M.withAnalysisForType(s, "op", memory);
out.op = JSON.parse(JSON.stringify(s));
M.withAnalysisForType(s, "tran", memory);
out.tranAfterOp = s.analysis;
out.other = memory.b ?? null;
""")
    assert out["opToTran"] == {"id": "a", "name": "N", "type": "tran", "probes": {"voltage": ["/out"], "current": []},
                               "analysis": {"tstep": "1u", "tstop": "1m"}}
    assert out["ac"] == {"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}
    assert out["tranBack"] == {"tstep": "10u", "tstop": "5m"}
    assert out["acBack"]["fstop"] == "10Meg"
    assert out["op"] == {"id": "a", "name": "N", "type": "op", "probes": {"voltage": ["/out"], "current": []}}
    assert out["tranAfterOp"] == {"tstep": "10u", "tstop": "5m"}
    assert out["other"] is None


def test_clear_tab_keeps_the_tab(tmp_path):
    out = _node(tmp_path, """
const layout = M.emptyLayout();
M.syncTabs(layout, [{ id: "a" }, { id: "b" }]);
M.addTile(layout, "a"); M.addTile(layout, "a"); M.addTile(layout, "b");
M.clearTab(layout, "a");
out.a = layout.trees.a;
out.b = layout.trees.b === null;
out.has = JSON.stringify(layout).includes('"a"');
""", module="workspace.js")
    assert out["a"] is None and out["b"] is False and out["has"] is True
