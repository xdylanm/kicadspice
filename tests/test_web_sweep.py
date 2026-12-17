"""The config editor's sweep helpers (web/static/sweep.js), run under Node."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from kicadspice import sweep
from kicadspice.web import projects

STATIC = Path(projects.__file__).parent / "static"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


def _run(tmp_path, body, module="sweep.js"):
    """Run `body` (JS, with `m` = the module) under Node and return what it prints as JSON."""
    script = tmp_path / "t.mjs"
    script.write_text("const m = await import(process.argv[2]);\n" + body)
    result = subprocess.run(["node", str(script), (STATIC / module).as_uri()], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


# Axes that both implementations expand: the JS values must equal sweep.axis_values exactly.
SHARED_AXES = [
    {"targets": [{"param": "a"}], "start": 0, "stop": 1, "step": 0.1},
    {"targets": [{"param": "a"}], "start": 1, "stop": 0, "step": -0.25},
    {"targets": [{"param": "a"}], "start": 0, "stop": 1.0000000001, "step": 0.1},
    {"targets": [{"param": "a"}], "start": 0, "stop": 0.99999999999, "step": 0.1},
    {"targets": [{"param": "a"}], "start": "1k", "stop": "3.5k", "step": "1k"},
    {"targets": [{"param": "a"}], "start": "1m", "stop": "1Meg", "num": 4, "scale": "log"},
    {"targets": [{"param": "a"}], "start": "1k", "stop": "1Meg", "num": 4, "scale": "log"},
    {"targets": [{"param": "a"}], "start": -1, "stop": -1000, "num": 7, "scale": "log"},
    {"targets": [{"param": "a"}], "start": "100", "stop": "1Meg", "num": 5, "scale": "log"},
    {"targets": [{"param": "a"}], "start": 0, "stop": 1, "num": 11},
    {"targets": [{"param": "a"}], "start": -5, "stop": 5, "num": 7, "scale": "lin"},
    {"targets": [{"param": "a"}], "start": 1e-9, "stop": 3e-9, "num": 3},
    {"targets": [{"param": "a"}], "start": 0, "stop": 1e15, "num": 3},
    {"targets": [{"param": "a"}], "start": "10u", "stop": "100mil", "num": 3},
    {"targets": [{"param": "a"}], "values": [0, "10k", "{2*R}", -5, 2.5]},
    {"targets": [{"param": "a"}, {"param": "b"}], "values": [[1, "2k"], ["{x}", 4]]},
]


@needs_node
def test_js_expansion_matches_python(tmp_path):
    expected = [[list(item) for item in sweep.axis_values(axis)] for axis in SHARED_AXES]
    got = _run(tmp_path, f"console.log(JSON.stringify({json.dumps(SHARED_AXES)}.map(m.axisValues)));")
    assert got == expected


@needs_node
def test_js_rejects_what_python_rejects(tmp_path):
    bad = [
        {"targets": [{"param": "a"}], "start": 0, "stop": 1, "step": 0},
        {"targets": [{"param": "a"}], "start": 0, "stop": 1, "step": -1},
        {"targets": [{"param": "a"}], "start": 0, "stop": 1, "num": 1},
        {"targets": [{"param": "a"}], "start": 0, "stop": 1, "num": 2, "scale": "log"},
        {"targets": [{"param": "a"}], "start": "x", "stop": 1, "num": 2},
        {"targets": [{"param": "a"}], "start": 0, "stop": 1, "num": "3"},
    ]
    assert _run(tmp_path, f"console.log(JSON.stringify({json.dumps(bad)}.map(m.axisLength)));") == [None] * len(bad)


@needs_node
def test_point_summary(tmp_path):
    a3 = {"targets": [{"param": "a"}], "values": [1, 2, 3]}
    a11 = {"targets": [{"param": "b"}], "start": 0, "stop": 1, "num": 11}
    bad = {"targets": [{"param": "c"}], "start": 0, "stop": 1, "step": 0}
    one = {"targets": [{"param": "d"}], "values": [1]}
    cases = [None, [], [{**a3, "enabled": False}], [a11], [one], [a3, a11], [a3, bad], [a11, {**a11, "targets": [{"param": "x"}]}]]
    got = _run(tmp_path, f"console.log(JSON.stringify({json.dumps(cases)}.map(m.pointSummary)));")
    assert [(g["text"], g["warn"]) for g in got] == [
        ("(none)", False), ("(none)", False), ("off", False), ("11 points", False), ("1 point", False),
        ("3 × 11 = 33 points", False), ("3 × ? = ? points", False), ("11 × 11 = 121 points", True),
    ]


@needs_node
def test_line_keys_match_target_keys(tmp_path):
    out = _run(tmp_path, """
const lines = [
  ["P", "Vin", { slot: "value", name: "value" }],
  ["M", "__RV1", { slot: "param", name: "Position" }],
  ["E", "R5", { slot: "value", name: "value" }],
  ["E", "V1", { slot: "dc", name: "dc" }],
  ["E", "V1", { slot: "ac", name: "ac" }],
  ["E", "XRV1", { slot: "param", name: "pos" }],
  ["E", "R5", { slot: "param", name: "value" }],
];
const targets = [{ param: "vin" }, { model: "__rv1", param: "position" }, { ref: "r5", field: "value" },
  { ref: "V1", field: "dc" }, { ref: "V1", field: "ac" }, { ref: "XRV1", param: "POS", name: "p" }, { ref: "R5", param: "value" }];
console.log(JSON.stringify({
  lines: lines.map(([k, t, l]) => m.lineKey(k, t, l)),
  targets: targets.map(m.targetKey),
  forLine: lines.map(([k, t, l]) => m.targetForLine(k, t, l)),
}));
""")
    assert out["lines"] == out["targets"] == [
        "p:vin", "m:__rv1:position", "e:r5:=value", "e:v1:=dc", "e:v1:=ac", "e:xrv1:pos", "e:r5:value",
    ]
    assert out["forLine"][2] == {"ref": "R5", "field": "value"}
    assert out["forLine"][6] == {"ref": "R5", "param": "value"}


@needs_node
def test_column_names_and_clashes(tmp_path):
    study = {
        "type": "op", "probes": {"voltage": ["/YA"], "current": ["R1"]},
        "sweep": [
            {"targets": [{"model": "__RV1", "param": "position", "name": "pos"}], "values": [0]},
            {"targets": [{"model": "__RV2", "param": "position", "name": "pos"}], "values": [0], "enabled": False},
            {"targets": [{"param": "time"}, {"ref": "R2", "field": "value", "name": "/YA"}], "values": [[1, 2]]},
            {"targets": [{"ref": "R3", "param": "tc", "name": "I(R1)"}, {"ref": "V1", "field": "dc"}], "values": [[1, 2]]},
        ],
    }
    out = _run(tmp_path, f"""
const s = {json.dumps(study)};
console.log(JSON.stringify({{ clashes: m.nameClashes(s), names: s.sweep.flatMap((a) => a.targets.map(m.columnName)),
  generated: s.sweep.flatMap((a) => a.targets.map(m.generatedName)) }}));
""")
    assert out["names"] == ["pos", "pos", "time", "/YA", "I(R1)", "V1.dc"]
    assert out["generated"] == ["__RV1.position", "__RV2.position", "time", "R2", "R3.tc", "V1.dc"]
    assert set(out["clashes"]) == {"0:0", "1:0", "2:0", "2:1", "3:0"}
    assert "unique" in out["clashes"]["0:0"] and "reserved" in out["clashes"]["2:0"] and "probe" in out["clashes"]["2:1"]


@needs_node
def test_assign_lines(tmp_path):
    out = _run(tmp_path, """
const s = {};
const steps = [];
m.assignLine(s, { param: "vin" }, "new", "1"); steps.push(structuredClone(s.sweep));
m.assignLine(s, { model: "__RV1", param: "position" }, "new", "0.2");
m.assignLine(s, { model: "__RV1", param: "tol" }, "new", "0.05"); steps.push(structuredClone(s.sweep));
m.assignLine(s, { model: "__RV1", param: "position" }, null, "0.2"); steps.push(structuredClone(s.sweep));
// zip onto a step range
s.sweep[0] = { targets: [{ ref: "R5", field: "value" }], start: "1k", stop: "3k", step: "1k" };
m.assignLine(s, { ref: "R6", field: "value" }, 0, "10k"); steps.push(structuredClone(s.sweep[0]));
// move R6 to axis 1, keeping its name
s.sweep[0].targets[1].name = "low"; s.sweep[0].targets[1].label = "Low R";
m.assignLine(s, { ref: "R6", field: "value" }, 1, "10k"); steps.push(structuredClone(s.sweep));
m.assignLine(s, { ref: "R5", field: "value" }, null); m.assignLine(s, { model: "__RV1", param: "tol" }, null);
m.assignLine(s, { ref: "R6", field: "value" }, null);
steps.push("sweep" in s);
console.log(JSON.stringify(steps));
""")
    assert out[0] == [{"targets": [{"param": "vin"}], "values": [1]}]
    assert [axis["targets"] for axis in out[1]] == [
        [{"param": "vin"}], [{"model": "__RV1", "param": "position"}], [{"model": "__RV1", "param": "tol"}],
    ]
    assert [axis["targets"][0] for axis in out[2]] == [{"param": "vin"}, {"model": "__RV1", "param": "tol"}]
    assert out[3] == {"targets": [{"ref": "R5", "field": "value"}, {"ref": "R6", "field": "value"}],
                      "values": [[1000, "10k"], [2000, "10k"], [3000, "10k"]]}
    assert out[4][0] == {"targets": [{"ref": "R5", "field": "value"}], "values": [1000, 2000, 3000]}
    assert out[4][1] == {"targets": [{"model": "__RV1", "param": "tol"}, {"ref": "R6", "field": "value", "name": "low", "label": "Low R"}],
                         "values": [[0.05, "10k"]]}
    assert out[5] is False


@needs_node
def test_modes_rows_and_enabled(tmp_path):
    out = _run(tmp_path, """
const a = { targets: [{ param: "a" }], start: 0, stop: 1, num: 3 };
const steps = [];
m.setMode(a, "list"); steps.push(structuredClone(a));
m.setMode(a, "step"); steps.push(structuredClone(a));
m.setMode(a, "log"); steps.push(structuredClone(a));
m.setMode(a, "lin"); steps.push(structuredClone(a));
const b = { targets: [{ param: "b" }], values: [0, "10k"] };
m.setTargetName(b.targets[0], "B"); steps.push(structuredClone(b));
m.setItem(b, 1, 0, " 2.5 "); m.addRow(b, ["{x}"]); m.addRow(b); m.removeRow(b, 0); steps.push(structuredClone(b));
m.setEnabled(b, false); steps.push(b.enabled); m.setEnabled(b, true); steps.push("enabled" in b);
m.setTargetName(b.targets[0], ""); steps.push(b.targets[0]);
const c = { targets: [{ param: "c" }], start: 1, stop: 100, step: "x" };
m.setMode(c, "list"); steps.push(c);
m.setRangeField(a, "num", "7"); m.setRangeField(a, "start", "1k"); m.setRangeField(a, "stop", "2"); steps.push(structuredClone(a));
console.log(JSON.stringify(steps));
""")
    assert out[0] == {"targets": [{"param": "a"}], "values": [0, 0.5, 1]}
    assert out[1] == {"targets": [{"param": "a"}], "start": 0, "stop": 1, "step": 0.5}
    assert out[2] == {"targets": [{"param": "a"}], "start": 0, "stop": 1, "num": 3, "scale": "log"}
    assert out[3] == {"targets": [{"param": "a"}], "start": 0, "stop": 1, "num": 3}
    assert out[4] == {"targets": [{"param": "b", "name": "B"}], "values": [0, "10k"]}
    assert out[5]["values"] == [2.5, "{x}", "{x}"]
    assert out[6] is False and out[7] is False
    assert out[8] == {"param": "b"}
    assert out[9] == {"targets": [{"param": "c"}], "values": []}
    assert out[10] == {"targets": [{"param": "a"}], "start": "1k", "stop": 2, "num": 7}


@needs_node
def test_retarget_and_untarget(tmp_path):
    out = _run(tmp_path, """
const s = { sweep: [
  { targets: [{ ref: "R5", field: "value", name: "Rtop", label: "Top" }], values: [1, 2] },
  { targets: [{ model: "__RV1", param: "tol" }, { param: "vin" }], values: [[0.1, 1], [0.2, 2]] },
] };
const steps = [];
steps.push(m.retarget(s, "e:r5:=value", { ref: "R7", field: "value" })); steps.push(structuredClone(s.sweep[0].targets));
steps.push(m.retarget(s, "e:nope:=value", { ref: "R8", field: "value" }));
steps.push(m.untarget(s, "m:__rv1:tol")); steps.push(structuredClone(s.sweep[1]));
steps.push(m.untarget(s, "e:r7:=value")); steps.push(structuredClone(s.sweep));
const keys = m.unlinkedTargets(s.sweep, ["p:other"]);
console.log(JSON.stringify([...steps, keys]));
""")
    assert out[0] is True and out[1] == [{"ref": "R7", "field": "value", "name": "Rtop", "label": "Top"}]
    assert out[2] is False
    assert out[3] is True and out[4] == {"targets": [{"param": "vin"}], "values": [1, 2]}
    assert out[5] is True and out[6] == [{"targets": [{"param": "vin"}], "values": [1, 2]}]
    assert out[7] == [{"axis": 0, "target": 0, "key": "p:vin"}]


# --- the parameter grid's edits keep the sweep linked (editors.js) --------------------------------


@needs_node
def test_grid_paths_keep_sweep_linked(tmp_path):
    out = _run(tmp_path, """
const results = {};
const fresh = () => ({
  parameters: [
    { ref: "R5", value: "10k" },
    { model: "__RV1", params: { position: "0.2", tol: "0.05" } },
    { param: "vin", value: "1" },
  ],
  sweep: [
    { targets: [{ ref: "R5", field: "value", name: "Rtop", label: "Top" }], values: [1, 2] },
    { targets: [{ model: "__RV1", param: "position" }], values: [0, 1] },
    { targets: [{ model: "__RV1", param: "tol" }, { param: "vin" }], values: [[0.1, 1], [0.2, 2]] },
  ],
});
// 1. committing a new target (the text changed as it was typed; `was` is its text on focus)
let s = fresh();
let before = m.sweepSnapshot(s.parameters[0], "R5");
s.parameters[0].ref = "R7";
m.syncSweepLines(s, s.parameters[0], before);
results.target = s.sweep[0].targets[0];
// 2. renaming a setting
s = fresh();
let entry = s.parameters[1];
before = m.sweepSnapshot(entry);
m.renameSetting(entry, m.entrySettings(entry).find((l) => l.name === "position"), "pos");
m.syncSweepLines(s, entry, before, { position: "pos" });
results.rename = s.sweep[1].targets[0];
// 3. changing the kind (a model becomes a part: its params carry over)
s = fresh();
entry = s.parameters[1];
before = m.sweepSnapshot(entry);
m.convertEntry(entry, "E");
m.syncSweepLines(s, entry, before);
results.kind = [s.sweep[1].targets[0], s.sweep[2].targets[0]];
// .param -> part: its value line becomes the part's value
s = fresh();
entry = s.parameters[2];
before = m.sweepSnapshot(entry);
m.convertEntry(entry, "E");
m.syncSweepLines(s, entry, before);
results.paramToPart = s.sweep[2].targets[1];
// 4. removing a setting
s = fresh();
entry = s.parameters[1];
const line = m.entrySettings(entry).find((l) => l.name === "tol");
before = m.sweepSnapshot(entry).filter((l) => l.name === "tol");
m.removeSetting(entry, line);
m.syncSweepLines(s, entry, before);
results.removeSetting = s.sweep[2];
// 5. removing an entry
s = fresh();
before = m.sweepSnapshot(s.parameters[1]);
s.parameters.splice(1, 1);
m.syncSweepLines(s, null, before);
results.removeEntry = s.sweep;
// a duplicate entry still setting the key keeps the target
s = fresh();
s.parameters.push({ ref: "R5", value: "22k" });
before = m.sweepSnapshot(s.parameters[0]);
s.parameters.splice(0, 1);
m.syncSweepLines(s, null, before);
results.duplicate = s.sweep[0].targets[0];
console.log(JSON.stringify(results));
""", module="editors.js")
    assert out["target"] == {"ref": "R7", "field": "value", "name": "Rtop", "label": "Top"}
    assert out["rename"] == {"model": "__RV1", "param": "pos"}
    assert out["kind"] == [{"ref": "__RV1", "param": "position"}, {"ref": "__RV1", "param": "tol"}]
    assert out["paramToPart"] == {"ref": "vin", "field": "value"}
    assert out["removeSetting"] == {"targets": [{"param": "vin"}], "values": [1, 2]}
    assert [axis["targets"][0] for axis in out["removeEntry"]] == [{"ref": "R5", "field": "value", "name": "Rtop", "label": "Top"}, {"param": "vin"}]
    assert out["duplicate"] == {"ref": "R5", "field": "value", "name": "Rtop", "label": "Top"}


@needs_node
def test_copy_parameters_leaves_sweep(tmp_path):
    out = _run(tmp_path, """
const sweep = [{ targets: [{ param: "vin" }], values: [1, 2] }];
const s = { parameters: [{ param: "vin", value: "1" }], sweep: structuredClone(sweep) };
m.mergeParameters(s.parameters, [{ param: "vin", value: "3" }, { ref: "R1", value: "1k" }], "overwrite");
console.log(JSON.stringify({ same: JSON.stringify(s.sweep) === JSON.stringify(sweep), params: s.parameters }));
""", module="editors.js")
    assert out["same"] and out["params"][0] == {"param": "vin", "value": "3"}


@needs_node
def test_swept_blank_blocks_save(tmp_path):
    out = _run(tmp_path, """
const cfg = { studies: [
  { id: "a", name: "A", parameters: [{ param: "gain", value: "" }], sweep: [] },
  { id: "b", name: "B", parameters: [{ param: "vin", value: "" }, { ref: "V1", ac: { mag: "", phase: "90" } }, { model: "__RV1", params: { tol: "" } }],
    sweep: [{ targets: [{ param: "vin" }, { ref: "V1", field: "ac" }], values: [[1, 2]] }] },
] };
const ok = { studies: [{ id: "c", parameters: [{ param: "vin", value: "1" }], sweep: [{ targets: [{ param: "vin" }], values: [1] }] }] };
console.log(JSON.stringify([m.sweptBlankError(cfg), m.sweptBlank(cfg.studies[1]), m.sweptBlankError(ok)]));
""", module="editors.js")
    assert out[0].startswith("Study B: vin, V1 ac are swept")
    assert out[1] == ["vin", "V1 ac"]
    assert out[2] == ""


@needs_node
def test_display_value_uses_scientific_below_1e_2(tmp_path):
    values = [0, 0.01, 0.0099, 0.0001, -0.00025, 1e-7, 0.5, 100, "100u", "{2*R}", None]
    got = _run(tmp_path, f"console.log(JSON.stringify({json.dumps(values)}.map(m.displayValue)));")
    assert got == ["0", "0.01", "9.9e-3", "1e-4", "-2.5e-4", "1e-7", "0.5", "100", "100u", "{2*R}", ""]


@needs_node
def test_range_written_as_list_shows_scientific(tmp_path):
    axis = {"targets": [{"param": "a"}], "start": "100u", "stop": "300u", "num": 3}
    got = _run(tmp_path, f"const a = {json.dumps(axis)}; m.setMode(a, 'list'); console.log(JSON.stringify([a.values, m.listText(a)]));")
    assert got == [[0.0001, 0.0002, 0.0003], "1e-4, 2e-4, 3e-4"]


@needs_node
def test_list_text_round_trip(tmp_path):
    body = """
const a = {targets: [{param: "a"}], values: ["10", 0.0001, "1Meg"]};
const out = [m.listText(a)];
m.setListText(a, "1Meg, 10, 1e-4, 2.5, 4.7k, , ");   // reordered and extended; empty items dropped
out.push(a.values);
m.setListText(a, "   ");
out.push(a.values);
console.log(JSON.stringify(out));
"""
    assert _run(tmp_path, body) == ["10, 1e-4, 1Meg", ["1Meg", "10", 0.0001, 2.5, "4.7k"], []]


@needs_node
def test_split_top_level(tmp_path):
    cases = ["1k, {max(n,m)*1k}, 4k", "{a, {b, c}}, d", "max(1,2), 3", "1}, 2, 3", "", "a,,b"]
    got = _run(tmp_path, f"console.log(JSON.stringify({json.dumps(cases)}.map(m.splitTopLevel)));")
    assert got == [
        ["1k", " {max(n,m)*1k}", " 4k"],
        ["{a, {b, c}}", " d"],
        ["max(1,2)", " 3"],
        ["1}", " 2", " 3"],  # a stray closer does not hide the commas after it
        [""],
        ["a", "", "b"],
    ]


@needs_node
def test_list_text_keeps_commas_inside_expressions(tmp_path):
    # Issue #88: a comma inside {...} is part of its item, and the shown text reads back the same.
    body = """
const a = {targets: [{param: "a"}], values: [1]};
m.setListText(a, "1k, {max(n,m)*1k}, 4k");
const out = [a.values, m.listText(a)];
m.setListText(a, m.listText(a));
out.push(a.values);
m.setListText(a, "{if(x, 1, 2)}, {f(a,(b,c))},5");
out.push(a.values);
console.log(JSON.stringify(out));
"""
    assert _run(tmp_path, body) == [
        ["1k", "{max(n,m)*1k}", "4k"],
        "1k, {max(n,m)*1k}, 4k",
        ["1k", "{max(n,m)*1k}", "4k"],
        ["{if(x, 1, 2)}", "{f(a,(b,c))}", 5],
    ]


@needs_node
def test_range_field_bad(tmp_path):
    body = """
const t = [{param: "a"}];
const cases = [
  [{targets: t, start: 0, stop: 1, num: 2.5}, "num"],
  [{targets: t, start: 0, stop: 1, num: "x"}, "num"],
  [{targets: t, start: 0, stop: 1, num: 1}, "num"],
  [{targets: t, start: 0, stop: 1, num: 7}, "num"],
  [{targets: t, start: "100u", stop: 1, num: 7}, "start"],
  [{targets: t, start: "abc", stop: 1, num: 7}, "start"],
  [{targets: t, start: 0, stop: "", step: 1}, "stop"],
  [{targets: t, start: 0, stop: 1, num: 7}, "step"],
];
const a = {targets: t, start: 0, stop: 1, num: 3};
m.setRangeField(a, "num", "2.5");
cases.push([a, "num"]);
console.log(JSON.stringify(cases.map(([axis, key]) => m.rangeFieldBad(axis, key))));
"""
    assert _run(tmp_path, body) == [True, True, True, False, False, True, True, False, True]


@needs_node
def test_axis_summary(tmp_path):
    t = [{"param": "a"}]
    axes = [
        {"targets": t, "start": "100m", "stop": 2, "num": 7},
        {"targets": t, "start": 1, "stop": "1k", "num": 4, "scale": "log"},
        {"targets": t, "start": 0, "stop": 1, "step": 0.25},
        {"targets": t, "values": [1, 2, 5]},
        {"targets": t, "values": [1, 2, 5, 10, 20]},
        {"targets": t, "values": [0.001]},
        {"targets": t, "start": 0, "stop": 1, "num": 2.5},
        {"targets": [{"param": "a"}, {"param": "b"}], "values": [[1, 2], [3, 4], [5, 6]]},
    ]
    assert _run(tmp_path, f"console.log(JSON.stringify({json.dumps(axes)}.map(m.axisSummary)));") == [
        "lin: 100m..2 7pts", "log: 1..1k 4pts", "step: 0..1 by 0.25 5pts", "list: 1, 2, 5 3pts",
        "list: 1, 2, 5, … 5pts", "list: 1e-3 1pt", "lin: 0..1 ?pts", "list: (1, 2), (3, 4), (5, 6) 3pts",
    ]
    zipped = {"targets": [{"param": "a"}, {"param": "b"}], "values": [[1, 2], [3, 4], [5, 6], ["1k", 8]]}
    assert _run(tmp_path, f"console.log(JSON.stringify(m.axisSummary({json.dumps(zipped)})));") == (
        "list: (1, 2), (3, 4), (5, 6), … 4pts")



@needs_node
def test_display_name_and_set_label_match_python(tmp_path):
    targets = [
        {"param": "a", "label": "  Gain pot "},
        {"model": "__RV8", "param": "position"},
        {"param": "a", "name": "vin", "label": "Input"},
        {"ref": "R1", "field": "value", "name": "Rtop"},
    ]
    out = _run(tmp_path, f"""
const t = {json.dumps(targets)};
const b = {{ param: "b" }};
m.setTargetLabel(b, "  Wiper "); const set = {{ ...b }};
m.setTargetLabel(b, "   "); const cleared = {{ ...b }};
console.log(JSON.stringify([t.map(m.displayName), set, cleared]));
""")
    assert out[0] == [sweep.display_name(t) for t in targets]
    assert out[1] == {"param": "b", "label": "Wiper"} and out[2] == {"param": "b"}


@needs_node
def test_label_edit_saves_with_other_fields_unchanged(tmp_path):
    root = tmp_path / "proj"
    shutil.copytree(Path(__file__).parent / "assets" / "basic_R_divider", root / "basic_R_divider")
    path = "basic_R_divider/basic_R_divider.kicad_sch"
    loaded = projects.load_project_config(root, path)
    study = loaded["config"]["studies"][0]
    study["sweep"] = [
        {"targets": [{"ref": "R1", "field": "value", "name": "Rtop"}], "values": ["1k", "2k"], "enabled": False},
    ]
    projects.save_project_config(root, path, loaded["config"], loaded["version"])
    loaded = projects.load_project_config(root, path)
    before = json.loads(json.dumps(loaded["config"]["studies"][0]["sweep"]))
    script = tmp_path / "e.mjs"
    script.write_text(
        "const m = await import(process.argv[2]);\nconst s = JSON.parse(process.argv[3]);\n"
        'm.setTargetLabel(s[0].targets[0], "  Top resistor "); console.log(JSON.stringify(s));\n')
    run = subprocess.run(["node", str(script), (STATIC / "sweep.js").as_uri(), json.dumps(before)],
                         capture_output=True, text=True, check=True)
    loaded["config"]["studies"][0]["sweep"] = json.loads(run.stdout)
    projects.save_project_config(root, path, loaded["config"], loaded["version"])
    saved = projects.load_project_config(root, path)["config"]["studies"][0]["sweep"]
    expected = json.loads(json.dumps(before))
    expected[0]["targets"][0]["label"] = "Top resistor"
    assert saved == expected


@needs_node
def test_label_edit_does_not_mark_results_stale(tmp_path):
    study = {"id": "s", "type": "tran", "sweep": [
        {"targets": [{"ref": "R1", "field": "value", "label": "Load"}, {"param": "g"}], "values": [["1k", 1], ["2k", 2]]}]}
    out = _run(tmp_path, f"""
const ran = {json.dumps(study)};
const ranWith = m.canonical(ran);
const edit = (f) => {{ const s = structuredClone(ran); f(s); return m.ranWithIsStale(ranWith, s); }};
console.log(JSON.stringify({{
  same: edit(() => {{}}),
  relabel: edit((s) => {{ s.sweep[0].targets[0].label = "Rload"; }}),
  cleared: edit((s) => {{ delete s.sweep[0].targets[0].label; }}),
  added: edit((s) => {{ s.sweep[0].targets[1].label = "Gain"; }}),
  name: edit((s) => {{ s.sweep[0].targets[1].name = "gg"; }}),
  value: edit((s) => {{ s.sweep[0].values[0][0] = "3k"; }}),
  other: edit((s) => {{ s.type = "ac"; }}),
}}));
""", module="workspace.js")
    assert out == {"same": False, "relabel": False, "cleared": False, "added": False,
                   "name": True, "value": True, "other": True}
