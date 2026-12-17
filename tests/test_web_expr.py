"""Parameter autocomplete helpers (static/expr.js), run under Node."""

import json

from tests.test_web_family import _node


def _run(tmp_path, body):
    return _node(tmp_path, body, module="expr.js")


def test_expr_context(tmp_path):
    cases = [
        ["{", 1], ["{n", 2], ["{2*", 3], ["{2*m", 4], ["{2", 2], ["{ ", 2],
        ["{n}", 3], ["5", 1], ["{a} + {b", 8], ["{nx*2}", 2], ["{*2}", 1], ["{n", 0],
    ]
    out = _run(tmp_path, f"out.r = {json.dumps(cases)}.map(([t, c]) => M.exprContext(t, c));")
    assert out["r"] == [
        {"start": 1, "end": 1, "prefix": ""},
        {"start": 1, "end": 2, "prefix": "n"},
        None,
        {"start": 3, "end": 4, "prefix": "m"},
        None,
        None,
        None,
        None,
        {"start": 7, "end": 8, "prefix": "b"},
        {"start": 1, "end": 3, "prefix": "n"},
        {"start": 1, "end": 1, "prefix": ""},
        None,
    ]


def test_match_names(tmp_path):
    out = _run(tmp_path, """
const names = [{ name: "n", value: "1" }, { name: "R_base", value: "1k" }, { name: "rx", value: "" }];
out.r = M.matchNames(names, "r").map((x) => x.name);
out.all = M.matchNames(names, "").map((x) => x.name);
out.none = M.matchNames(names, "z");
""")
    assert out["r"] == ["R_base", "rx"]
    assert out["all"] == ["n", "R_base", "rx"]
    assert out["none"] == []


def test_insert_name(tmp_path):
    out = _run(tmp_path, """
const go = (text, caret, name) => M.insertName(text, M.exprContext(text, caret), name);
out.a = go("{", 1, "n");
out.b = go("{2*m", 4, "m");
out.c = go("{*2}", 1, "m");
out.d = go("{nx*2}", 2, "m");
out.e = go("{a {b}", 2, "aa");
out.f = go("{a", 2, "a");
""")
    assert out["a"] == {"text": "{n}", "caret": 2}
    assert out["b"] == {"text": "{2*m}", "caret": 4}
    assert out["c"] == {"text": "{m*2}", "caret": 2}
    assert out["d"] == {"text": "{m*2}", "caret": 2}
    assert out["e"] == {"text": "{aa} {b}", "caret": 3}
    assert out["f"] == {"text": "{a}", "caret": 2}


def test_params_in_scope(tmp_path):
    out = _run(tmp_path, """
const study = { parameters: [
  { param: "n", value: "1" }, { ref: "R1", value: "2k" }, { param: " " , value: "x" },
  { param: "M", value: "2" }, { param: "n", value: "9" },
  { model: "__RV1", param: "position", value: "0.5" }, { ref: "R2", param: "x" }] };
const defs = { N: "5", R_base: "10k", m: "7" };
out.all = M.paramsInScope(study, defs);
out.excl = M.paramsInScope(study, defs, "m");
out.noDefs = M.paramsInScope(study, undefined);
out.noStudy = M.paramsInScope({}, defs);
out.nothing = M.paramsInScope(null, null);
""")
    assert out["all"] == [{"name": "n", "value": "9"}, {"name": "M", "value": "2"}, {"name": "R_base", "value": "10k"}]
    assert [i["name"] for i in out["excl"]] == ["n", "R_base"]
    assert [i["name"] for i in out["noDefs"]] == ["n", "M"]
    assert [i["name"] for i in out["noStudy"]] == ["N", "R_base", "m"]
    assert out["nothing"] == []
