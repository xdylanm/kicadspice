"""The preview request body (static/stimulus.js), run under Node."""

from tests.test_web_family import _node


def test_preview_key_carries_the_params_in_scope(tmp_path):
    out = _node(tmp_path, """
const stim = { type: "SIN", params: { vo: "{offset}", va: 1 } };
const items = [{ name: "offset", value: "0.5" }, { name: "blank", value: "  " }, { name: "n", value: 3 }];
out.body = JSON.parse(M.previewKey(stim, undefined, 96, items));
out.same = M.previewKey(stim, 0, 96, items) === M.previewKey(stim, 0, 96, JSON.parse(JSON.stringify(items)));
out.changed = M.previewKey(stim, 0, 96, items) !== M.previewKey(stim, 0, 96, [{ name: "offset", value: "1" }]);
out.none = JSON.parse(M.previewKey(stim, 0, 96, undefined)).params;
out.empty = M.previewKey(null, 0, 96, items);
""", module="stimulus.js")
    assert out["body"] == {"stimulus": {"type": "SIN", "params": {"vo": "{offset}", "va": 1}}, "DC": None, "width": 96,
                           "params": {"offset": "0.5", "n": "3"}}
    assert out["same"] and out["changed"] and out["none"] == {} and out["empty"] == ""
