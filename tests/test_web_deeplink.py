"""The `?project=` deep link helpers in static/deeplink.js."""

import json

from tests.test_web_family import _node

PROJECTS = [{"path": "amp.kicad_sch"}, {"path": "sub/filter.kicad_sch"}]


def test_deep_link_target(tmp_path):
    out = _node(tmp_path, f"""
const projects = {json.dumps(PROJECTS)};
out.listed = M.deepLinkTarget("?project=amp.kicad_sch", projects);
out.nested = M.deepLinkTarget("?x=1&project=sub%2Ffilter.kicad_sch", projects);
out.missing = M.deepLinkTarget("?project=missing.kicad_sch", projects);
out.none = M.deepLinkTarget("", projects);
out.other = M.deepLinkTarget("?x=1", projects);
out.empty = M.deepLinkTarget("?project=", projects);
""", "deeplink.js")
    assert out["listed"] == {"action": "open", "path": "amp.kicad_sch"}
    assert out["nested"] == {"action": "open", "path": "sub/filter.kicad_sch"}
    assert out["missing"] == {"action": "missing", "path": "missing.kicad_sch"}
    assert out["none"] == out["other"] == out["empty"] == {"action": "none"}


def test_address_without_project(tmp_path):
    out = _node(tmp_path, """
out.only = M.addressWithoutProject("/", "?project=a.kicad_sch", "");
out.kept = M.addressWithoutProject("/ui/", "?x=1&project=a.kicad_sch&y=2", "#h");
out.nothing = M.addressWithoutProject("/", "", "");
""", "deeplink.js")
    assert out == {"only": "/", "kept": "/ui/?x=1&y=2#h", "nothing": "/"}
