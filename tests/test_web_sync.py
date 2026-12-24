"""The pure live-sync decisions in static/sync.js."""

import json

from tests.test_web_family import _node

ME = "mypage0000000001"


def _config_action(tmp_path, **cases):
    body = "".join(f"out[{json.dumps(name)}] = M.configAction({json.dumps(args)});\n" for name, args in cases.items())
    return _node(tmp_path, body, "sync.js")


def _held(**extra):
    return {"pageId": ME, "project": "a.kicad_sch", "version": "1", "unsaved": False, **extra}


def _event(**extra):
    return {"project": "a.kicad_sch", "version": "2", "origin": None, **extra}


def test_config_actions(tmp_path):
    out = _config_action(
        tmp_path,
        reload={"event": _event(), **_held()},
        conflict={"event": _event(), **_held(unsaved=True)},
        own={"event": _event(origin=ME), **_held()},
        same={"event": _event(version="1"), **_held()},
        removed={"event": _event(version=None), **_held()},
        removed_dirty={"event": _event(version=None), **_held(unsaved=True)},
        other_project={"event": _event(project="b.kicad_sch"), **_held()},
        other_origin={"event": _event(origin="someoneelse0001"), **_held()},
    )
    assert out == {"reload": "reload", "conflict": "conflict", "own": "ignore", "same": "ignore", "removed": "removed",
                   "removed_dirty": "removed", "other_project": "ignore", "other_origin": "reload"}


def test_config_actions_without_a_loaded_config(tmp_path):
    unloaded = {"pageId": ME, "project": "a.kicad_sch", "version": None, "unsaved": False, "loaded": False}
    out = _config_action(
        tmp_path,
        created={"event": _event(), **unloaded},
        still_missing={"event": _event(version=None), **unloaded},
        other_project={"event": _event(project="b.kicad_sch"), **unloaded},
        own={"event": _event(origin=ME), **unloaded},
    )
    assert out == {"created": "load", "still_missing": "ignore", "other_project": "ignore", "own": "ignore"}


RESULT = {"event": {"project": "a.kicad_sch", "study": "s", "run_id": "r2", "origin": None}, "pageId": ME,
          "project": "a.kicad_sch", "entry": {"run_id": "r2", "study": {"type": "ac"}}, "shown": None,
          "studyType": "ac", "running": False}


def test_result_actions(tmp_path):
    cases = {
        "show": {},
        "replaces": {"shown": {"run_id": "r1"}},
        "same_run": {"shown": {"run_id": "r2"}},  # also the page's own run: its result_id is the entry's run_id
        "no_study": {"studyType": None},
        "other_type": {"studyType": "tran"},
        "running": {"running": True},
        "no_entry": {"entry": None},
        "newer_run_exists": {"entry": {"run_id": "r3", "study": {"type": "ac"}}},
        "own": {"event": {**RESULT["event"], "origin": ME}},
        "other_project": {"project": "b.kicad_sch"},
    }
    body = "".join(f"out[{json.dumps(n)}] = M.resultAction({json.dumps({**RESULT, **c})});\n" for n, c in cases.items())
    out = _node(tmp_path, body, "sync.js")
    assert {k for k, v in out.items() if v == "show"} == {"show", "replaces"}


def test_keep_on_reload(tmp_path):
    out = _node(tmp_path, """
out.r = M.keepOnReload([{id:"a",type:"op"},{id:"b",type:"tran"},{id:"c",type:"ac"}], [{id:"a",type:"op"},{id:"b",type:"ac"},{id:"d",type:"ac"}]);
""", "sync.js")
    assert out["r"] == {"keep": ["a"], "drop": ["b", "c"]}


def test_page_state(tmp_path):
    out = _node(tmp_path, """
out.clean = M.pageState({ project: "a.kicad_sch", version: "3", dirty: false, drafting: false });
out.dirty = M.pageState({ project: "a.kicad_sch", version: "3", dirty: true, drafting: false });
out.drafting = M.pageState({ project: "a.kicad_sch", version: "3", dirty: false, drafting: true });
out.none = M.pageState({ project: "", version: null, dirty: true, drafting: false });
out.unloaded = M.pageState({ project: "a.kicad_sch", version: null, dirty: false, drafting: false });
out.loading = M.pageState({ project: "a.kicad_sch", version: null, dirty: false, drafting: false, loading: true });
out.reloading = M.pageState({ project: "a.kicad_sch", version: "3", dirty: true, drafting: false, loading: true });
out.same = M.sameState(out.clean, { ...out.clean });
out.differs = M.sameState(out.clean, out.dirty);
out.id = M.newPageId();
out.ids = M.newPageId() !== M.newPageId();
""", "sync.js")
    assert out["clean"] == {"project": "a.kicad_sch", "version": "3", "unsaved": False}
    assert out["dirty"]["unsaved"] and out["drafting"]["unsaved"]
    assert out["none"] == {"project": None, "version": None, "unsaved": False}
    assert out["unloaded"] == {"project": "a.kicad_sch", "version": None, "unsaved": False}  # told when a config is created
    # still loading the project it opened: shows nothing yet, so a waiting action is not sent to it
    assert out["loading"] == out["reloading"] == {"project": None, "version": None, "unsaved": False}
    assert out["same"] and not out["differs"] and out["ids"]
    assert len(out["id"]) == 16 and out["id"].isalnum()


def _notices(tmp_path, **cases):
    body = "".join(f"out[{json.dumps(name)}] = M.serverNotice({json.dumps(args)});\n" for name, args in cases.items())
    return _node(tmp_path, body, "sync.js")


def test_server_notices(tmp_path):
    out = _notices(
        tmp_path,
        stopped={"state": "stopped", "project": "amp.kicad_pro"},
        stopped_unsaved={"state": "stopped", "unsaved": True, "project": "amp.kicad_pro"},
        lost={"state": "lost", "project": "amp.kicad_pro"},
        lost_unnamed={"state": "lost"},
        moved={"state": "moved", "root": "/work/other"},
        ok={"state": "ok"},
    )
    assert "has stopped" in out["stopped"] and "can be closed" in out["stopped"]
    assert "configs are kept" in out["stopped"] and "results shown here are not kept" in out["stopped"]
    assert "unsaved" not in out["stopped"] and "spiceanalyst ui amp.kicad_pro" in out["stopped"]
    assert "unsaved edits could not be saved and will be lost" in out["stopped_unsaved"]
    assert "configs are kept" not in out["stopped_unsaved"] and "can be closed" not in out["stopped_unsaved"]
    assert "connection to the spiceanalyst server was lost" in out["lost"] and "keeps trying to reconnect" in out["lost"]
    assert "spiceanalyst ui amp.kicad_pro" in out["lost"] and "KiCad plugin button" in out["lost"]
    assert "spiceanalyst ui <project>" in out["lost_unnamed"]
    assert "different folder (/work/other)" in out["moved"] and "Reload" in out["moved"]
    assert out["ok"] is None
    for text in out.values():  # never the browser's own network text
        assert not text or "NetworkError" not in text and "Failed to fetch" not in text


def test_same_root(tmp_path):
    out = _node(tmp_path, 'out.same = M.sameRoot("/a", "/a"); out.other = M.sameRoot("/a", "/b");'
                          'out.unknown = M.sameRoot("", "/b"); out.unseen = M.sameRoot("/a", null);', "sync.js")
    assert out == {"same": True, "other": False, "unknown": True, "unseen": True}


def test_restart_hint_names_the_full_project_path(tmp_path):
    cases = {
        "linux": ("/home/me/boards", "amp/amp.kicad_sch"),
        "windows": ("C:\\Users\\me\\boards", "amp/amp.kicad_sch"),
        "space": ("/home/me/my boards", "amp.kicad_sch"),
        "unknown": ("", "amp/amp.kicad_sch"),
        "none": ("/home/me", ""),
    }
    body = "".join(f"out[{json.dumps(k)}] = M.projectArgument({json.dumps(h)}, {json.dumps(p)});\n" for k, (h, p) in cases.items())
    out = _node(tmp_path, body, "sync.js")
    assert out == {"linux": "/home/me/boards/amp/amp.kicad_sch", "windows": "C:\\Users\\me\\boards\\amp\\amp.kicad_sch",
                   "space": '"/home/me/my boards/amp.kicad_sch"', "unknown": "amp/amp.kicad_sch", "none": "<project>"}
    notice = _notices(tmp_path, n={"state": "lost", "project": "amp.kicad_sch", "home": "/home/me"})["n"]
    assert "spiceanalyst ui /home/me/amp.kicad_sch or the KiCad plugin button" in notice and "`" not in notice
