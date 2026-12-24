"""The MCP server: the link to the web server, project resolution, reads, config writes and run jobs.

Most tests run in-process: a ServerLink over a TestClient of the real app, called through an MCP client.
"""

import json
import os
import shutil
import threading
import time
from pathlib import Path

import pytest

from spiceanalyst import mcp_results, mcp_server
from spiceanalyst.mcp_server import ApiError, ServerLink
from tests.mcp_support import call, copy_assets, list_tool_names, make_env
from tests.support import fake_kicad_cli, symlink_or_skip

DIVIDER = "basic_R_divider/basic_R_divider.kicad_sch"
RC = "rc_lowpass/rc_lowpass.kicad_sch"

BODE = {
    "id": "bode2", "name": "Bode two", "type": "ac", "probes": {"voltage": ["/out"], "current": []},
    "analysis": {"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"},
}


@pytest.fixture
def root(tmp_path):
    return copy_assets(tmp_path / "root", "basic_R_divider", "rc_lowpass")


@pytest.fixture
def env(root):
    with make_env(root, DIVIDER) as environment:
        yield environment


def study_ids(root: Path, project: str = DIVIDER) -> list[str]:
    config = json.loads((root / project).with_suffix(".json").read_text())
    return [study["id"] for study in config["studies"]]


# --- the server and the link ------------------------------------------------------------------------


def test_server_lists_its_tools(env):
    assert list_tool_names(env.server) == [
        "list_projects", "get_config", "netlist_info", "export_netlist", "create_config", "upsert_study", "delete_study",
        "set_simulator", "run_study", "run_status", "measure", "ui_actions", "ui_state", "ui_action",
    ]


def fake_transport(handler):
    """A transport answering with ``handler(method, path, query, body) -> (status, payload, headers)``."""
    calls = []

    def transport(port, method, path, query, body, timeout, sink=None):
        calls.append((method, path))
        status, payload, headers = handler(method, path, query, body)
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        if sink is not None and status < 300:
            sink.write(data)
            data = b""
        return status, headers or {}, data

    transport.calls = calls
    return transport


def test_link_maps_errors(tmp_path):
    link = ServerLink(tmp_path, fake_transport(lambda *a: (404, {"error": "No study 'x'."}, None)))
    with pytest.raises(ApiError) as caught:
        link.request("GET", "/projects")
    assert (caught.value.status, caught.value.message) == (404, "No study 'x'.")
    link = ServerLink(tmp_path, fake_transport(lambda *a: (422, {"detail": [{"loc": ["body", "width"], "msg": "bad"}]}, None)))
    with pytest.raises(ApiError) as caught:
        link.request("GET", "/projects")
    assert "width: bad" in caught.value.message


def test_link_retries_only_a_refused_connection(tmp_path):
    attempts = []

    def refused_once(port, method, path, query, body, timeout, sink=None):
        attempts.append(1)
        if len(attempts) == 1:
            raise ConnectionRefusedError()
        return 200, {}, b"[]"

    assert ServerLink(tmp_path, refused_once).request("GET", "/projects") == []
    assert len(attempts) == 2

    attempts.clear()

    def always_refused(*args, **kwargs):
        attempts.append(1)
        raise ConnectionRefusedError()

    with pytest.raises(ConnectionRefusedError):
        ServerLink(tmp_path, always_refused).request("GET", "/projects")
    assert len(attempts) == 2

    attempts.clear()

    def reset(*args, **kwargs):
        attempts.append(1)
        raise ConnectionResetError()

    with pytest.raises(ConnectionResetError):
        ServerLink(tmp_path, reset).request("GET", "/projects")
    assert len(attempts) == 1


def test_download_is_atomic(tmp_path):
    headers = {"Content-Disposition": 'attachment; filename="../evil/step_tran.parquet"'}
    link = ServerLink(tmp_path, fake_transport(lambda *a: (200, b"DATA", headers)))
    target = link.download("/sweeps/s/files/parquet", None, tmp_path / "out")
    assert target == tmp_path / "out" / "step_tran.parquet" and target.read_bytes() == b"DATA"
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["step_tran.parquet"]

    failing = ServerLink(tmp_path, fake_transport(lambda *a: (404, {"error": "gone"}, None)))
    with pytest.raises(ApiError):
        failing.download("/runs/x/csv", None, tmp_path / "out2", "x.csv")
    assert list((tmp_path / "out2").iterdir()) == []


def test_link_round_trip_through_the_app(env):
    projects = env.link.request("GET", "/projects")
    assert {item["path"] for item in projects} == {DIVIDER, RC}


# --- projects and reads -------------------------------------------------------------------------------


def test_list_projects(env):
    error, result = env.call("list_projects")
    assert not error and result["default_project"] == DIVIDER and result["root"] == str(env.root)
    assert {p["path"]: (p["has_config"], p["has_netlist"]) for p in result["projects"]} == {DIVIDER: (True, True), RC: (True, True)}


def test_default_project_is_used(env):
    error, result = env.call("get_config")
    assert not error and result["project"] == DIVIDER
    assert [s["id"] for s in result["config"]["studies"]] == ["op"] and "version" not in result


def test_only_project_is_used(tmp_path):
    root = copy_assets(tmp_path / "one", "basic_R_divider")
    with make_env(root, None) as env:
        error, result = env.call("get_config")
    assert not error and result["project"] == DIVIDER


def test_ambiguous_project_lists_the_paths(root):
    with make_env(root, None) as env:
        error, message = env.call("get_config")
    assert error and DIVIDER in message and RC in message


def test_explicit_project(env):
    error, result = env.call("get_config", project=RC)
    assert not error and result["project"] == RC and [s["id"] for s in result["config"]["studies"]] == ["bode", "three"]


def test_get_config_reports_has_config(env):
    error, result = env.call("get_config", project=RC)
    assert not error and result["has_config"] is True and "hint" not in result


def test_get_config_without_a_config_is_not_an_error(root, env):
    config = root / "basic_R_divider" / "basic_R_divider.json"
    config.unlink()
    error, result = env.call("get_config")
    assert not error
    assert result["project"] == DIVIDER and result["has_config"] is False and result["config"] is None
    assert "upsert_study" in result["hint"] and "basic_R_divider.json" in result["hint"]
    assert not config.exists()


def test_get_config_unknown_project_fails(env):
    error, message = env.call("get_config", project="nothing/nothing.kicad_sch")
    assert error and "does not exist" in message


def test_get_config_outside_the_root_fails(root, env):
    outside = root.parent / "outside.kicad_sch"
    outside.write_text("(kicad_sch)")
    error, message = env.call("get_config", project="../outside.kicad_sch")
    assert error and "outside the project root" in message


def test_get_config_broken_config_stays_an_error(root, env):
    (root / "basic_R_divider" / "basic_R_divider.json").write_text("{not json")
    error, message = env.call("get_config")
    assert error and "basic_R_divider.json" in message


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0, reason="root reads any file")
def test_get_config_unreadable_config_stays_an_error(root, env):
    config = root / "basic_R_divider" / "basic_R_divider.json"
    config.chmod(0)
    try:
        error, message = env.call("get_config")
    finally:
        config.chmod(0o644)
    assert error and "Cannot read config file" in message


def test_get_config_directory_in_place_of_the_config_stays_an_error(root, env):
    config = root / "basic_R_divider" / "basic_R_divider.json"
    config.unlink()
    config.mkdir()
    error, message = env.call("get_config")
    assert error and "basic_R_divider.json" in message


def test_get_config_dangling_config_symlink_has_no_config(root, env):
    config = root / "basic_R_divider" / "basic_R_divider.json"
    config.unlink()
    symlink_or_skip(config, root / "missing.json")
    error, result = env.call("get_config")
    assert not error and result["has_config"] is False


def outside_config_link(root: Path, tmp_path: Path) -> tuple[Path, Path]:
    """The divider's config as a symlink to a JSON file outside the root (#128)."""
    outside = tmp_path / "secrets.json"
    outside.write_text('{"token": "s3cret"}')
    config = root / "basic_R_divider" / "basic_R_divider.json"
    config.unlink()
    symlink_or_skip(config, outside)
    return config, outside


def test_get_config_refuses_a_config_linked_outside(root, env, tmp_path):
    outside_config_link(root, tmp_path)
    error, result = env.call("get_config")
    assert error and "basic_R_divider.json resolves outside the project root" in str(result)
    assert "s3cret" not in str(result)
    assert "replace the link with a real file or folder" in str(result)
    listed = {p["path"]: p for p in env.call("list_projects")[1]["projects"]}
    assert listed[DIVIDER]["has_config"] is True  # present, like a broken config


def test_netlist_info_reports_an_outside_netlist_softly(root, env, tmp_path):
    outside = tmp_path / "elsewhere_spice"
    spice = root / "basic_R_divider" / "_spice"
    shutil.move(spice, outside)
    symlink_or_skip(spice, outside, target_is_directory=True)
    error, result = env.call("netlist_info")
    assert not error, result
    assert result["available"] is False and "resolves outside the project root" in result["reason"]
    assert result["status"] is None and "resolves outside the project root" in result["problem"]
    assert "nets" not in result


@pytest.mark.parametrize("tool, arguments", [
    ("upsert_study", {"study": BODE}), ("create_config", {}), ("delete_study", {"study_id": "op"}),
    ("set_simulator", {"simulator": {"compatibility": "lt"}}), ("run_study", {"study_id": "op"}),
])
def test_writes_refuse_a_config_linked_outside(root, env, tmp_path, tool, arguments):
    config, outside = outside_config_link(root, tmp_path)
    error, result = env.call(tool, **arguments)
    assert error and "resolves outside the project root" in str(result)
    assert config.is_symlink() and outside.read_text() == '{"token": "s3cret"}'


def test_data_dir_refuses_a_linked_data_folder(tmp_path):
    root = tmp_path / "root"
    (root / "a" / "_spice").mkdir(parents=True)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    symlink_or_skip(root / "a" / "_spice" / "data", elsewhere, target_is_directory=True)
    with pytest.raises(ApiError, match="a/_spice/data resolves outside the project root"):
        mcp_results.data_dir(root, "a/a.kicad_sch")
    assert list(elsewhere.iterdir()) == []


def test_schematic_inside(tmp_path):
    root = tmp_path / "root"
    (root / "a").mkdir(parents=True)
    (root / "a" / "a.kicad_sch").write_text("(kicad_sch)")
    (tmp_path / "out.kicad_sch").write_text("(kicad_sch)")
    symlink_or_skip(root / "link.kicad_sch", tmp_path / "out.kicad_sch")
    assert mcp_server.schematic_inside(root, "a/a.kicad_sch") == (root / "a" / "a.kicad_sch").resolve()
    assert mcp_server.schematic_inside(root, "../out.kicad_sch") is None
    assert mcp_server.schematic_inside(root, "link.kicad_sch") is None
    assert mcp_server.schematic_inside(root, "a") is None
    assert mcp_server.schematic_inside(root, "a/missing.kicad_sch") is None


def test_netlist_info_available(env):
    error, result = env.call("netlist_info")
    assert not error and result["available"] is True and "/Vout" in result["nets"]
    assert result["status"] in ("current", "stale") and result["netlist"].endswith("basic_R_divider.cir")


def test_netlist_info_missing_is_not_an_error(root):
    import shutil

    shutil.rmtree(root / "basic_R_divider" / "_spice")
    with make_env(root, DIVIDER) as env:
        error, result = env.call("netlist_info")
    assert not error and result["available"] is False and result["reason"] and result["status"] == "missing"


def with_kicad_cli(monkeypatch, tmp_path, available: bool) -> None:
    if available:
        monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    else:
        monkeypatch.delenv("KICAD_CLI", raising=False)
        monkeypatch.setenv("PATH", "")


def test_missing_netlist_hint_says_call_export_netlist(root, tmp_path, monkeypatch):
    import shutil

    shutil.rmtree(root / "basic_R_divider" / "_spice")
    with_kicad_cli(monkeypatch, tmp_path, available=True)
    with make_env(root, DIVIDER) as env:
        error, result = env.call("netlist_info")
    assert not error and result["status"] == "missing"
    assert "call export_netlist" in result["hint"] and "basic_R_divider/_spice/basic_R_divider.cir" in result["hint"]
    assert "KiCad" not in result["hint"] and "problem" not in result


def test_missing_netlist_without_a_config_drops_the_advice_for_people(tmp_path, monkeypatch):
    import shutil

    root = copy_assets(tmp_path / "bare", "basic_R_divider")
    shutil.rmtree(root / "basic_R_divider" / "_spice")
    (root / "basic_R_divider" / "basic_R_divider.json").unlink()
    with_kicad_cli(monkeypatch, tmp_path, available=True)
    with make_env(root, DIVIDER) as env:
        reason = env.client.get("/api/projects/netlist", params={"path": DIVIDER}).json()["reason"]
        error, result = env.call("netlist_info")
    assert reason.endswith("Export it from KiCad.")  # the web UI's wording is unchanged
    assert not error and result["reason"] == reason[: -len(" Export it from KiCad.")]
    assert "call export_netlist" in result["hint"]


def test_stale_netlist_hint(root, tmp_path, monkeypatch):
    import os

    schematic = root / DIVIDER
    netlist = root / "basic_R_divider" / "_spice" / "basic_R_divider.cir"
    os.utime(netlist, (1_000_000, 1_000_000))
    os.utime(schematic, (2_000_000, 2_000_000))
    with_kicad_cli(monkeypatch, tmp_path, available=True)
    with make_env(root, DIVIDER) as env:
        error, result = env.call("netlist_info")
    assert not error and result["available"] is True and result["status"] == "stale"
    assert "older than the schematic" in result["hint"] and "call export_netlist to export it again" in result["hint"]


def test_current_netlist_has_no_hint(root, tmp_path, monkeypatch):
    import os

    os.utime(root / DIVIDER, (1_000_000, 1_000_000))
    with_kicad_cli(monkeypatch, tmp_path, available=True)
    with make_env(root, DIVIDER) as env:
        error, result = env.call("netlist_info")
    assert not error and result["status"] == "current" and "hint" not in result


def test_missing_netlist_hint_without_kicad_cli(root, tmp_path, monkeypatch):
    import shutil

    shutil.rmtree(root / "basic_R_divider" / "_spice")
    with_kicad_cli(monkeypatch, tmp_path, available=False)
    with make_env(root, DIVIDER) as env:
        error, result = env.call("netlist_info")
    hint = result["hint"]
    assert not error and result["status"] == "missing"
    assert "export_netlist cannot export it" in hint and "kicad-cli is unavailable" in hint
    assert "Export › Netlist › SPICE" in hint and "basic_R_divider/_spice/basic_R_divider.cir" in hint
    assert hint.count("KICAD_CLI") == 1  # kicad-cli's own reason names it; the advice is not repeated


def test_netlist_info_with_a_sheet_that_does_not_resolve(env):
    error, result = env.call("netlist_info", sheet="/nope/")
    assert not error and result["status"] == "missing" and "nope" in result["problem"]
    assert result["hint"].startswith(result["problem"].rstrip("."))
    assert "Fix the sheet path (the `sheet` argument)" in result["hint"] and "call export_netlist" not in result["hint"]


def status_queries(seen: list, fail: bool = False, refusal: tuple[int, str] | None = None):
    """A transport wrapper recording netlist status queries; it can fail them or refuse every run."""

    def wrap(transport):
        def wrapped(port, method, path, query, *rest):
            if path == "/projects/netlist/status":
                seen.append(dict(query or {}))
                if fail:
                    return 500, {}, json.dumps({"error": "status broke"}).encode()
            if refusal and method == "POST" and path == "/projects/run":
                return refusal[0], {}, json.dumps({"error": refusal[1]}).encode()
            return transport(port, method, path, query, *rest)

        return wrapped

    return wrap


def test_run_of_a_study_with_a_bad_sheet_says_to_fix_the_sheet(root, tmp_path, monkeypatch):
    with_kicad_cli(monkeypatch, tmp_path, available=True)
    seen: list = []
    with make_env(root, DIVIDER, status_queries(seen)) as env:
        study = {"id": "sub", "name": "Sub", "type": "op", "sheet": "/nope/", "probes": {"voltage": ["/Vout"], "current": []}}
        assert not env.call("upsert_study", study=study)[0]
        error, message = env.call("run_study", study_id="sub")
    assert error and "does not exist" in message
    assert "Fix the sheet path (the study's `sheet`)" in message and "call export_netlist" not in message
    assert seen[-1] == {"path": DIVIDER, "sheet": "/nope/"}  # the study's sheet reaches the status query


def test_run_refused_for_an_invalid_config_has_no_hint_even_without_a_netlist(root, tmp_path, monkeypatch):
    import shutil

    shutil.rmtree(root / "basic_R_divider" / "_spice")
    with_kicad_cli(monkeypatch, tmp_path, available=True)
    with make_env(root, DIVIDER, status_queries([], refusal=(422, "studies[0].type: unknown type."))) as env:
        error, message = env.call("run_study", study_id="op")
    assert error and message.endswith("studies[0].type: unknown type.")


def test_run_refusal_is_plain_when_the_status_lookup_fails(root, tmp_path, monkeypatch):
    import shutil

    shutil.rmtree(root / "basic_R_divider" / "_spice")
    with_kicad_cli(monkeypatch, tmp_path, available=True)
    seen: list = []
    with make_env(root, DIVIDER, status_queries(seen, fail=True)) as env:
        error, message = env.call("run_study", study_id="op")
    assert seen and error and message.endswith("basic_R_divider.cir does not exist.")


def test_run_refused_for_a_missing_netlist_has_the_hint(root, tmp_path, monkeypatch):
    import shutil

    shutil.rmtree(root / "basic_R_divider" / "_spice")
    with_kicad_cli(monkeypatch, tmp_path, available=True)
    with make_env(root, DIVIDER) as env:
        error, message = env.call("run_study", study_id="op")
    assert error and "does not exist" in message and "call export_netlist to export it" in message


def test_run_refused_for_another_reason_has_no_hint(root, tmp_path, monkeypatch):
    def wrap(transport):
        def wrapped(port, method, path, *rest):
            if method == "POST" and path == "/projects/run":
                return 409, {}, json.dumps({"error": "Study 'op' is already running."}).encode()
            return transport(port, method, path, *rest)

        return wrapped

    with_kicad_cli(monkeypatch, tmp_path, available=True)
    with make_env(root, DIVIDER, wrap) as env:
        error, message = env.call("run_study", study_id="op")
    assert error and message.endswith("Study 'op' is already running.")


def test_netlist_hint_text():
    available = {"status": "missing", "netlist": "a/_spice/a.cir", "kicad_cli": {"available": True, "version": "9"}}
    assert mcp_results.netlist_hint(available) == "The netlist a/_spice/a.cir has not been exported: call export_netlist to export it."
    assert mcp_results.netlist_hint({**available, "status": "current"}) is None
    checking = {**available, "kicad_cli": {"available": False, "checking": True, "reason": "kicad-cli is starting."}}
    assert mcp_results.netlist_hint(checking) == mcp_results.netlist_hint(available)  # the export waits for the check
    named = {**available, "kicad_cli": {"available": False, "reason": "KICAD_CLI is set to 'x', which is not an executable file."}}
    assert mcp_results.netlist_hint(named).endswith("and save it as a/_spice/a.cir.")
    bad_sheet = {**available, "problem": "No sheet named 'nope' in a.kicad_sch."}
    assert mcp_results.netlist_hint(bad_sheet) == (
        "No sheet named 'nope' in a.kicad_sch. Fix the sheet path (the study's `sheet`);"
        " exporting the netlist cannot help until it resolves."
    )
    unavailable = {**available, "status": "stale", "kicad_cli": {"available": False, "reason": "kicad-cli was not found."}}
    assert mcp_results.netlist_hint(unavailable) == (
        "The netlist a/_spice/a.cir is older than the schematic, and export_netlist cannot export it: kicad-cli is"
        " unavailable (kicad-cli was not found). Ask the user to export it from KiCad (Export › Netlist › SPICE)"
        " and save it as a/_spice/a.cir, or to set KICAD_CLI to the kicad-cli executable."
    )
    assert mcp_results.agent_reason("x does not exist. Export it from KiCad.") == "x does not exist."
    assert mcp_results.agent_reason("other") == "other"


def test_export_netlist(root, tmp_path, monkeypatch):
    import shutil

    shutil.rmtree(root / "basic_R_divider" / "_spice")
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    with make_env(root, DIVIDER) as env:
        error, result = env.call("export_netlist")
    assert not error and result["status"] == "current" and result["netlist"].endswith("basic_R_divider.cir")
    assert (root / "basic_R_divider" / "_spice" / "basic_R_divider.cir").is_file()


def test_export_netlist_while_kicad_cli_is_slow_to_start(root, tmp_path, monkeypatch):
    import shutil

    shutil.rmtree(root / "basic_R_divider" / "_spice")
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, version_delay=2)))
    with make_env(root, DIVIDER) as env:
        error, info = env.call("netlist_info")
        assert not error and info["status"] == "missing"
        error, result = env.call("export_netlist")
    assert not error and result["status"] == "current"
    assert (root / "basic_R_divider" / "_spice" / "basic_R_divider.cir").is_file()


def test_export_netlist_without_kicad_cli(env, monkeypatch):
    monkeypatch.delenv("KICAD_CLI", raising=False)
    monkeypatch.setenv("PATH", "")
    error, message = env.call("export_netlist")
    assert error and "KICAD_CLI" in message


# --- study-level writes -------------------------------------------------------------------------------


def test_upsert_appends_a_study(env):
    error, result = env.call("upsert_study", study=BODE, project=RC)
    assert not error and result["action"] == "added" and result["study_id"] == "bode2" and "notice" not in result
    assert study_ids(env.root, RC) == ["bode", "three", "bode2"]


def test_upsert_replaces_in_place(env):
    changed = {**BODE, "id": "bode", "name": "Changed"}
    error, result = env.call("upsert_study", study=changed, project=RC)
    assert not error and result["action"] == "replaced"
    config = json.loads((env.root / "rc_lowpass" / "rc_lowpass.json").read_text())
    assert [s["id"] for s in config["studies"]] == ["bode", "three"] and config["studies"][0]["name"] == "Changed"


def test_invalid_study_names_the_field_and_leaves_the_file(env):
    path = env.root / "basic_R_divider" / "basic_R_divider.json"
    before = path.read_bytes()
    bad = {"id": "step", "name": "Step", "type": "tran", "probes": ["/Vout"], "analysis": {"tstep": "1u"}}
    error, message = env.call("upsert_study", study=bad)
    assert error and "tstop" in message and "step" in message.lower()
    assert path.read_bytes() == before


def test_upsert_needs_a_study_id(env):
    error, message = env.call("upsert_study", study={"name": "x"})
    assert error and "id" in message


def no_config_root(tmp_path):
    root = copy_assets(tmp_path / "r", "basic_R_divider")
    (root / "basic_R_divider" / "basic_R_divider.json").unlink()
    return root


def test_upsert_creates_a_config_holding_only_its_study(tmp_path):
    root = no_config_root(tmp_path)
    with make_env(root, DIVIDER) as env:
        error, result = env.call("upsert_study", study={"id": "o2", "name": "Second", "type": "op", "probes": ["/Vout"]})
    assert not error and result["created_config"] is True and result["action"] == "added"
    assert result["studies"] == ["o2"] and study_ids(root) == ["o2"]


def test_upsert_op_on_a_new_config(tmp_path):
    root = no_config_root(tmp_path)
    with make_env(root, DIVIDER) as env:
        error, result = env.call("upsert_study", study={"id": "op", "name": "Mine", "type": "op", "probes": ["/Vout"]})
    assert not error and result["studies"] == ["op"]
    config = json.loads((root / "basic_R_divider" / "basic_R_divider.json").read_text())
    assert config["studies"][0]["name"] == "Mine"


def test_refused_study_on_a_new_config_says_the_config_was_created(tmp_path):
    root = no_config_root(tmp_path)
    bad = {"id": "step", "name": "Step", "type": "tran", "probes": ["/Vout"], "analysis": {"tstep": "1u"}}
    with make_env(root, DIVIDER) as env:
        error, message = env.call("upsert_study", study=bad)
    assert error and "tstop" in message and "config was created" in message and "op" in message
    assert study_ids(root) == ["op"]


def test_create_config(tmp_path):
    root = no_config_root(tmp_path)
    with make_env(root, DIVIDER) as env:
        error, result = env.call("create_config")
        assert not error and result["created"] is True
        assert result["studies"] == [{"id": "op", "name": "Operating point", "type": "op"}]
        path = root / "basic_R_divider" / "basic_R_divider.json"
        before = path.read_bytes()
        error, again = env.call("create_config")
    assert not error and again["created"] is False and again["studies"] == result["studies"]
    assert path.read_bytes() == before


def test_create_config_writes_the_schema_and_format_and_get_config_shows_them(tmp_path):
    root = no_config_root(tmp_path)
    with make_env(root, DIVIDER) as env:
        env.call("create_config")
        error, result = env.call("get_config")
    assert not error
    assert list(result["config"])[:3] == ["$schema", "format_version", "project"]
    assert result["config"]["format_version"] == 1 and result["config"]["$schema"].endswith("config-v1.schema.json")


def test_create_config_when_one_exists_changes_nothing(env):
    path = env.root / "rc_lowpass" / "rc_lowpass.json"
    before = path.read_bytes()
    error, result = env.call("create_config", project=RC)
    assert not error and result["created"] is False and [s["id"] for s in result["studies"]] == ["bode", "three"]
    assert path.read_bytes() == before


def test_create_config_for_a_missing_schematic_fails(env):
    error, message = env.call("create_config", project="nope/nope.kicad_sch")
    assert error and "nope" in message


def test_measure_lists_valid_scale_and_magnitude(env):
    error, message = env.call("measure", run_id="x", probe="/out", frequencies=[1000], scale="db")
    assert error and "'log'" in message and "'lin'" in message and "magnitude" in message
    error, message = env.call("measure", run_id="x", probe="/out", frequencies=[1000], magnitude="dbm")
    assert error and "'abs'" in message and "'db'" in message


def test_delete_study(env):
    env.call("upsert_study", study=BODE, project=RC)
    error, result = env.call("delete_study", study_id="bode2", project=RC)
    assert not error and result["action"] == "deleted" and study_ids(env.root, RC) == ["bode", "three"]


def test_delete_unknown_study_lists_the_ids(env):
    path = env.root / "rc_lowpass" / "rc_lowpass.json"
    before = path.read_bytes()
    error, message = env.call("delete_study", study_id="nope", project=RC)
    assert error and "bode" in message and "three" in message and path.read_bytes() == before


def test_set_and_remove_simulator(env):
    error, result = env.call("set_simulator", simulator={"compatibility": "lt"})
    assert not error and result["action"] == "simulator set"
    config = json.loads((env.root / "basic_R_divider" / "basic_R_divider.json").read_text())
    assert config["simulator"] == {"compatibility": "lt"} and [s["id"] for s in config["studies"]] == ["op"]
    error, result = env.call("set_simulator", simulator=None)
    assert not error and result["action"] == "simulator removed"
    assert "simulator" not in json.loads((env.root / "basic_R_divider" / "basic_R_divider.json").read_text())


def test_invalid_simulator_gives_the_servers_message(env):
    error, message = env.call("set_simulator", simulator={"compatibility": "bogus"})
    assert error and "compatibility" in message


def saving_wrapper(client, project, edits):
    """Wrap a transport: before each of the first ``edits`` config PUTs, save another study through the app."""
    count = {"n": 0}

    def wrap(transport):
        def wrapped(port, method, path, query, body, timeout, sink=None):
            if method == "PUT" and path == "/projects/config" and count["n"] < edits:
                count["n"] += 1
                current = client.get("/api/projects/config", params={"path": project}).json()
                current["config"]["studies"].append({"id": f"user{count['n']}", "name": "User", "type": "op", "probes": ["/out"]})
                saved = client.put("/api/projects/config", params={"path": project}, json=current)
                assert saved.status_code == 200
            return transport(port, method, path, query, body, timeout, sink)

        wrapped.count = count
        return wrapped

    return wrap


def test_conflict_is_retried_and_both_edits_are_kept(root):
    from fastapi.testclient import TestClient

    from spiceanalyst.web.server import create_app

    with TestClient(create_app(root)) as client:
        wrap = saving_wrapper(client, RC, 1)
        env = make_env_with_client(root, client, wrap)
        error, result = env.call("upsert_study", study=BODE, project=RC)
    assert not error and result["action"] == "added"
    assert study_ids(root, RC) == ["bode", "three", "user1", "bode2"]


def test_conflict_gives_up_after_three_attempts(root):
    from fastapi.testclient import TestClient

    from spiceanalyst.web.server import create_app

    with TestClient(create_app(root)) as client:
        env = make_env_with_client(root, client, saving_wrapper(client, RC, 99))
        error, message = env.call("upsert_study", study=BODE, project=RC)
    assert error and "kept changing" in message
    assert "bode2" not in study_ids(root, RC)


def make_env_with_client(root, client, wrap):
    from tests.mcp_support import Env

    return Env(root, client, DIVIDER, wrap)


def _with_app(root):
    from fastapi.testclient import TestClient

    from spiceanalyst.web.server import create_app

    return TestClient(create_app(root))


O2 = {"id": "o2", "name": "Second", "type": "op", "probes": ["/Vout"]}


def before_wrapper(method_path, action, times=1):
    """Wrap a transport: run ``action()`` before each of the first ``times`` requests matching (method, path)."""
    count = {"n": 0}

    def wrap(transport):
        def wrapped(port, method, path, query, body, timeout, sink=None):
            if (method, path) == method_path and count["n"] < times:
                count["n"] += 1
                action()
            return transport(port, method, path, query, body, timeout, sink)

        return wrapped

    return wrap


def test_losing_the_create_race_reads_the_other_config(tmp_path):
    root = no_config_root(tmp_path)
    with _with_app(root) as client:
        wrap = before_wrapper(("POST", "/projects"), lambda: client.post("/api/projects", json={"path": DIVIDER}))
        error, result = make_env_with_client(root, client, wrap).call("upsert_study", study=O2)
    assert not error and result["action"] == "added" and "created_config" not in result
    assert study_ids(root) == ["op", "o2"]  # the other creator's starter study is theirs: kept


def test_starter_study_edited_before_the_save_is_kept(tmp_path):
    root = no_config_root(tmp_path)
    with _with_app(root) as client:
        def edit():
            current = client.get("/api/projects/config", params={"path": DIVIDER}).json()
            current["config"]["studies"][0]["name"] = "Edited"
            assert client.put("/api/projects/config", params={"path": DIVIDER}, json=current).status_code == 200

        wrap = before_wrapper(("PUT", "/projects/config"), edit)
        error, result = make_env_with_client(root, client, wrap).call("upsert_study", study=O2)
    assert not error and result["created_config"] is True and result["studies"] == ["op", "o2"]


def test_retry_after_create_still_drops_the_unchanged_starter(tmp_path):
    root = no_config_root(tmp_path)
    with _with_app(root) as client:
        error, result = make_env_with_client(root, client, saving_wrapper(client, DIVIDER, 1)).call("upsert_study", study=O2)
    assert not error and result["created_config"] is True and result["studies"] == ["user1", "o2"]
    assert study_ids(root) == ["user1", "o2"]


def test_starter_study_with_params_is_dropped(tmp_path):
    root = copy_assets(tmp_path / "r", "param_divider")
    (root / "param_divider" / "param_divider.json").unlink()
    project = "param_divider/param_divider.kicad_sch"
    with make_env(root, project) as env:
        _, created = env.call("create_config")
        starter = json.loads((root / "param_divider" / "param_divider.json").read_text())["studies"][0]
        assert created["created"] and starter.get("parameters")  # the netlist's .param entries
        (root / "param_divider" / "param_divider.json").unlink()
        error, result = env.call("upsert_study", study={"id": "o2", "name": "Second", "type": "op", "probes": ["/out"]})
    assert not error and result["studies"] == ["o2"] and study_ids(root, project) == ["o2"]


def test_kept_changing_after_a_create_says_the_config_was_created(tmp_path):
    root = no_config_root(tmp_path)
    with _with_app(root) as client:
        error, message = make_env_with_client(root, client, saving_wrapper(client, DIVIDER, 99)).call("upsert_study", study=O2)
    assert error and "kept changing" in message and "config was created" in message and "op" in message


def test_refused_save_without_a_readable_config_still_says_it_was_created(tmp_path):
    root = no_config_root(tmp_path)
    bad = {"id": "step", "name": "Step", "type": "tran", "probes": ["/Vout"], "analysis": {"tstep": "1u"}}
    refused = {"put": False}

    def wrap(transport):
        def wrapped(port, method, path, query, body, timeout, sink=None):
            if refused["put"] and method == "GET":
                return 500, {}, json.dumps({"error": "boom"}).encode()
            status, headers, data = transport(port, method, path, query, body, timeout, sink)
            if method == "PUT" and status >= 400:
                refused["put"] = True
            return status, headers, data

        return wrapped

    with _with_app(root) as client:
        error, message = make_env_with_client(root, client, wrap).call("upsert_study", study=bad)
    assert error and "tstop" in message and message.endswith("(The project's config was created.)")


def notice_wrapper(count):
    def wrap(transport):
        def wrapped(port, method, path, query, body, timeout, sink=None):
            status, headers, data = transport(port, method, path, query, body, timeout, sink)
            if method == "PUT" and status == 200:
                data = json.dumps({**json.loads(data), "unsaved_pages": count}).encode()
            return status, headers, data

        return wrapped

    return wrap


def test_unsaved_pages_adds_a_notice(root):
    with make_env(root, DIVIDER, notice_wrapper(2)) as env:
        error, result = env.call("upsert_study", study={"id": "o2", "name": "O2", "type": "op", "probes": ["/Vout"]})
        assert not error and "2 open page" in result["notice"] and "unsaved edits" in result["notice"]
        error, result = env.call("delete_study", study_id="o2")
        assert not error and result["action"] == "deleted" and "notice" in result


def test_no_notice_without_the_field_or_with_zero(root):
    with make_env(root, DIVIDER) as env:
        error, result = env.call("set_simulator", simulator={"compatibility": "lt"})
        assert not error and "notice" not in result
    with make_env(root, DIVIDER, notice_wrapper(0)) as env:
        error, result = env.call("set_simulator", simulator=None)
        assert not error and "notice" not in result


# --- runs (no simulation) -----------------------------------------------------------------------------


@pytest.mark.parametrize("wait", [True, False])
@pytest.mark.parametrize("status", [404, 409, 422])
def test_refused_run_is_a_tool_error(root, status, wait):
    def wrap(transport):
        def wrapped(port, method, path, *rest):
            if method == "POST" and path == "/projects/run":
                return status, {}, json.dumps({"error": f"refused with {status}"}).encode()
            return transport(port, method, path, *rest)

        return wrapped

    with make_env(root, DIVIDER, wrap) as env:
        error, message = env.call("run_study", study_id="op", wait=wait)
    assert error and f"refused with {status}" in message


def test_timeout_zero_returns_running_and_run_status_waits(root):
    gate = threading.Event()

    def wrap(transport):
        def wrapped(port, method, path, *rest):
            if method == "POST" and path == "/projects/run":
                assert gate.wait(30)
            return transport(port, method, path, *rest)

        return wrapped

    with make_env(root, DIVIDER, wrap) as env:
        error, result = env.call("run_study", study_id="op", timeout=0)
        assert not error and result["state"] == "running" and "values" not in result
        gate.set()
        error, done = env.call("run_status", run_id=result["run_id"], wait_seconds=30)
    assert not error and done["state"] in ("done",) and done["run_id"] == result["run_id"]


def test_unknown_run_id_mentions_the_session(env):
    for name, args in (("run_status", {}), ("measure", {"probe": "/out"})):
        error, message = env.call(name, run_id="deadbeef", **args)
        assert error and "session" in message


def test_error_then_success(env):
    error, message = env.call("run_study", study_id="nope")
    assert error and "nope" in message
    error, result = env.call("list_projects")
    assert not error and result["projects"]


def test_run_registry_is_capped():
    registry = mcp_server.JobRegistry()
    jobs = [mcp_server.Job("p", "s") for _ in range(mcp_server.MAX_JOBS + 5)]
    for job in jobs:
        registry.add(job)
    with pytest.raises(Exception):
        registry.get(jobs[0].run_id)
    assert registry.get(jobs[-1].run_id) is jobs[-1]


# --- summaries and data files -------------------------------------------------------------------------

TRAN = {"id": "step", "name": "Step response", "status": "ok", "type": "tran", "run_id": "r1", "t0": 0, "t1": 0.002, "points": 412,
        "probes": {"voltage": {"/out": {"min": 0, "max": 0.98}}, "current": {"Q1:c": {"min": 5e-12, "max": 4.9e-4}}}}
AC = {"id": "bode", "name": "Bode", "status": "ok", "type": "ac", "run_id": "r2", "f0": 10, "f1": 1e6, "points": 101, "variation": "dec",
      "probes": {"voltage": {"/out": {"min": 0.001, "max": 0.99}}, "current": {}}}


def has_long_list(value, limit=3):
    if isinstance(value, list):
        return len(value) > limit or any(has_long_list(v, limit) for v in value)
    if isinstance(value, dict):
        return any(has_long_list(v, limit) for v in value.values())
    return False


def test_tran_summary():
    summary = mcp_results.summarize_single(TRAN, "tran")
    assert summary["x"] == {"quantity": "time", "unit": "s", "start": 0, "stop": 0.002, "points": 412}
    assert summary["signals"] == [
        {"name": "/out", "kind": "voltage", "unit": "V", "min": 0, "max": 0.98},
        {"name": "I(Q1:c)", "entry": "Q1:c", "kind": "current", "unit": "A", "min": 5e-12, "max": 4.9e-4},
    ]
    assert not has_long_list(summary, 5)


def test_ac_and_op_and_error_summaries():
    ac = mcp_results.summarize_single(AC, "ac")
    assert ac["x"]["quantity"] == "frequency" and ac["x"]["unit"] == "Hz" and ac["x"]["variation"] == "dec"
    assert ac["signals"][0]["quantity"] == "magnitude"
    op = mcp_results.summarize_single({"id": "op", "name": "DC", "status": "ok", "probes": {"voltage": {"/mid": 2.5}, "current": {}}}, "op")
    assert op["values"] == [{"name": "/mid", "kind": "voltage", "unit": "V", "value": 2.5}] and "x" not in op
    err = mcp_results.summarize_single({"id": "s", "name": "S", "status": "error", "error": "boom"}, None)
    assert err["status"] == "error" and err["error"] == "boom"


def test_sweep_summary_reports_failed_points():
    results = [
        {"point": i, "values": {"R1": v}, "status": "ok", "run_id": f"p{i}", "t0": 0, "t1": 1e-3, "points": 10 + i,
         "probes": {"voltage": {"/out": {"min": 0, "max": 1 - i / 10}}, "current": {}}}
        for i, v in enumerate(["1k", "2k", "4k"])
    ] + [{"point": 3, "values": {"R1": "8k"}, "status": "error", "error": "no convergence"}]
    progress = {"total": 4, "done": 4, "failed": 1, "status": "ok", "results": results}
    head = {"id": "s", "name": "S", "type": "tran"}
    summary, point_runs = mcp_results.summarize_sweep(head, progress, "tran")
    assert summary["sweep"]["total"] == 4 and summary["sweep"]["done"] == 3 and summary["sweep"]["failed"] == 1
    assert summary["sweep"]["columns"] == {"R1": ["1k", "2k", "4k", "8k"]}
    assert summary["sweep"]["failed_points"] == [{"point": 3, "values": {"R1": "8k"}, "error": "no convergence"}]
    assert summary["signals"] == [{"name": "/out", "kind": "voltage", "unit": "V", "min": 0, "max": 1}]
    assert point_runs == {0: "p0", 1: "p1", 2: "p2"} and summary["x"]["points"] == 12
    assert not has_long_list(summary, 5)


def test_failed_points_are_capped():
    results = [{"point": i, "values": {"a": i}, "status": "error", "error": "x"} for i in range(30)]
    summary, _ = mcp_results.summarize_sweep({"id": "s", "name": "S"}, {"total": 30, "done": 30, "failed": 30, "status": "error", "results": results}, "op")
    assert len(summary["sweep"]["failed_points"]) == mcp_results.MAX_FAILED_POINTS and summary["sweep"]["failed"] == 30


def csv_link(tmp_path, status=200):
    def handler(method, path, query, body):
        if status != 200:
            return status, {"error": "No run with id"}, None
        if path.endswith("/csv") and path.startswith("/runs/"):
            return 200, b"time,/out,I(Q1:c)\n0,0,0\n", {"Content-Disposition": 'attachment; filename="long-name.csv"'}
        return 200, b"x", {"Content-Disposition": f'attachment; filename="{path.rsplit("/", 1)[1]}-file"'}

    transport = fake_transport(handler)
    return ServerLink(tmp_path, transport), transport


def test_run_csv_is_written_under_spice_data(tmp_path):
    link, transport = csv_link(tmp_path)
    study = {"id": "step", "name": "Step response", "type": "tran"}
    result = mcp_results.write_run_csv(link, tmp_path, "amp/amp.kicad_sch", "r1", study, TRAN["probes"])
    path = tmp_path / "amp" / "_spice" / "data" / "step-response_tran_step.csv"
    assert result == {"data_file": {"path": str(path), "format": "csv", "columns": ["time", "/out", "I(Q1:c)"]}}
    assert path.read_bytes().startswith(b"time,")


def test_unsaved_data_file_note_names_the_file_and_cause(tmp_path):
    link, _ = csv_link(tmp_path)
    target = tmp_path / "amp" / "_spice" / "data" / "step-response_tran_step.csv"
    target.mkdir(parents=True)  # a folder in the way: the download cannot replace it
    job = mcp_server.Job("amp/amp.kicad_sch", "step")
    mcp_server.finish_single(job, link, tmp_path, TRAN)
    assert job.summary["data_file"] is None
    assert job.summary["data_note"].startswith(f"The data file could not be saved: Cannot write {target}: ")
    assert "\n" not in job.summary["data_note"]


def test_unsaved_data_folder_note_names_the_folder(tmp_path):
    link, _ = csv_link(tmp_path)
    (tmp_path / "amp" / "_spice").mkdir(parents=True)
    (tmp_path / "amp" / "_spice" / "data").write_text("x")  # a file where the data folder goes
    job = mcp_server.Job("amp/amp.kicad_sch", "step")
    mcp_server.finish_single(job, link, tmp_path, TRAN)
    data = tmp_path / "amp" / "_spice" / "data"
    assert job.summary["data_note"] == (
        f"The data file could not be saved: Cannot create the output folder {data}: {data} is a file, not a folder."
    )


def test_replaced_run_gives_a_note_not_a_failure(tmp_path):
    link, _ = csv_link(tmp_path, status=404)
    study = {"id": "step", "name": "Step response", "type": "tran"}
    result = mcp_results.write_run_csv(link, tmp_path, "amp.kicad_sch", "r1", study, TRAN["probes"])
    assert result["data_file"] is None and "replaced" in result["data_note"]
    assert mcp_results.write_sweep_files(link, tmp_path, "amp.kicad_sch", "s1", "tran")["data_files"] == []


def test_sweep_files_use_the_servers_names(tmp_path):
    link, _ = csv_link(tmp_path)
    result = mcp_results.write_sweep_files(link, tmp_path, "amp/amp.kicad_sch", "s1", "op")
    folder = tmp_path / "amp" / "_spice" / "data"
    assert [(f["format"], Path(f["path"]).name) for f in result["data_files"]] == [
        ("parquet", "parquet-file"), ("json", "sidecar-file"), ("csv", "csv-file")]
    assert all(Path(f["path"]).parent == folder for f in result["data_files"])


def test_run_status_reports_sweep_progress(tmp_path):
    release = threading.Event()
    head = {"id": "s", "name": "S", "status": "running", "type": "op", "sweep": {"sweep_id": "sw", "total": 4}}
    points = [{"point": i, "values": {"a": str(i)}, "status": "ok", "probes": {"voltage": {"/o": float(i)}, "current": {}}} for i in range(4)]

    def handler(method, path, query, body):
        if path == "/projects/run":
            return 200, head, None
        if path == "/projects/config":
            return 200, {"config": {"studies": [{"id": "s"}]}, "version": "1"}, None
        if path == "/sweeps/sw":
            if not release.is_set():
                return 200, {"sweep_id": "sw", "state": "running", "status": "running", "total": 4, "done": 2, "failed": 0, "results": points[query["since"]:2]}, None
            return 200, {"sweep_id": "sw", "state": "done", "status": "ok", "total": 4, "done": 4, "failed": 0, "results": points[query["since"]:]}, None
        return 404, {"error": "no file"}, None

    link = ServerLink(tmp_path, fake_transport(handler))
    server = mcp_server.build_server(tmp_path, "p/p.kicad_sch", link)
    error, started = call(server, "run_study", {"study_id": "s", "wait": False})
    assert not error and started["state"] == "running"
    error, status = call(server, "run_status", {"run_id": started["run_id"]})
    assert status["state"] == "running" and status["progress"] == {"done": 2, "failed": 0, "total": 4} and "data_files" not in status
    release.set()
    error, done = call(server, "run_status", {"run_id": started["run_id"], "wait_seconds": 30})
    assert not error and done["state"] == "done" and done["sweep"]["done"] == 4
    assert [s["name"] for s in done["signals"]] == ["/o"] and (done["signals"][0]["min"], done["signals"][0]["max"]) == (0, 3)


# --- review fixes ---------------------------------------------------------------------------------------


def test_unknown_study_is_checked_before_the_run_starts(env):
    started = time.monotonic()
    error, message = env.call("run_study", study_id="nope", wait=False)
    assert error and "'nope'" in message and "op" in message and time.monotonic() - started < 5
    error, message = env.call("run_study", study_id="nope")
    assert error and "op" in message


def test_server_that_cannot_start_is_a_tool_error(tmp_path, monkeypatch):
    from spiceanalyst import launcher

    monkeypatch.setattr(launcher, "live_servers", lambda: {})

    def cannot_start(root):
        raise launcher.LauncherError("The server exited before it answered. See its log: /x/log")

    monkeypatch.setattr(launcher, "start_server", cannot_start)
    server = mcp_server.build_server(tmp_path, "p/p.kicad_sch")
    error, message = call(server, "run_study", {"study_id": "s"})
    assert error and "See its log" in message


def test_a_cached_port_is_dropped_when_another_root_answers(tmp_path, monkeypatch):
    from spiceanalyst import launcher

    ports = []

    def transport(port, method, path, query, body, timeout, sink=None):
        ports.append(port)
        return 200, {}, b"[]"

    serving = {7000: True}
    monkeypatch.setattr(mcp_server, "urllib_transport", transport)
    monkeypatch.setattr(launcher, "serves_root", lambda port, root: serving.get(port, False))
    records = {str(tmp_path): {"port": 7000}}
    monkeypatch.setattr(launcher, "live_servers", lambda: records)
    started = []
    monkeypatch.setattr(launcher, "start_server", lambda root: started.append(root) or 7001)
    serving[7001] = True

    link = ServerLink(tmp_path)
    server = mcp_server.build_server(tmp_path, "p/p.kicad_sch", link)
    assert not call(server, "list_projects")[0] and ports == [7000]
    serving[7000] = False  # the root's server stopped and another root's took its port
    records.clear()
    assert not call(server, "list_projects")[0]
    assert ports == [7000, 7001] and started == [tmp_path]


def test_cancelled_sweep_is_cancelled(tmp_path):
    head = {"id": "s", "name": "S", "status": "running", "type": "op", "sweep": {"sweep_id": "sw", "total": 4}}
    point = {"point": 0, "values": {"a": "1"}, "status": "ok", "probes": {"voltage": {"/o": 1.0}, "current": {}}}

    def handler(method, path, query, body):
        if path == "/projects/run":
            return 200, head, None
        if path == "/projects/config":
            return 200, {"config": {"studies": [{"id": "s"}]}, "version": "1"}, None
        if path == "/sweeps/sw":
            return 200, {"sweep_id": "sw", "state": "cancelled", "status": "ok", "total": 4, "done": 1, "failed": 0, "cancelled": True, "results": [point]}, None
        return 404, {"error": "No sweep with id 'sw'"}, None

    server = mcp_server.build_server(tmp_path, "p/p.kicad_sch", ServerLink(tmp_path, fake_transport(handler)))
    error, result = call(server, "run_study", {"study_id": "s", "timeout": 30})
    assert not error and result["state"] == "cancelled" and result["sweep"]["done"] == 1
    assert result["data_files"] == [] and "replaced" in result["data_note"]


def test_missing_sweep_file_is_not_always_called_replaced(tmp_path):
    link = ServerLink(tmp_path, fake_transport(lambda *a: (404, {"error": "Sweep 'sw' has no 'parquet' file."}, None)))
    result = mcp_results.write_sweep_files(link, tmp_path, "amp.kicad_sch", "sw", "tran")
    assert result["data_files"] == [] and result["data_note"].startswith("No data file was written") and "replaced" not in result["data_note"]


def test_csv_names_include_the_study_id(tmp_path):
    link, _ = csv_link(tmp_path)
    for study_id in ("a", "b"):
        study = {"id": study_id, "name": "Same name", "type": "tran"}
        mcp_results.write_run_csv(link, tmp_path, "amp.kicad_sch", "r1", study, TRAN["probes"])
    assert sorted(p.name for p in (tmp_path / "_spice" / "data").iterdir()) == ["same-name_tran_a.csv", "same-name_tran_b.csv"]


def test_csv_header_with_quoted_commas(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text('time,"/out R1=1,5k"\n0,0\n')
    assert mcp_results.csv_columns(path) == ["time", "/out R1=1,5k"]


def test_data_dir_is_canonical_and_confined(tmp_path):
    assert mcp_results.data_dir(tmp_path, "nonexist/../x.kicad_sch") == tmp_path.resolve() / "_spice" / "data"
    assert not (tmp_path / "nonexist").exists()
    with pytest.raises(ApiError):
        mcp_results.data_dir(tmp_path, "../x.kicad_sch")


def test_export_netlist_that_cannot_replace_fails_with_the_description(root, tmp_path, monkeypatch):
    """A netlist held open elsewhere fails the tool with the one line naming it, not the temporary file (#154)."""
    from spiceanalyst import oserrors

    class Denied(PermissionError):
        winerror = 5

    def refuse(source, target):
        raise Denied(13, "Access is denied", str(source), None, str(target))

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    monkeypatch.setattr(os, "replace", refuse)
    monkeypatch.setattr(oserrors, "WINDOWS", True)
    monkeypatch.setattr(oserrors, "_probe_write", lambda path: 32)
    with make_env(root, DIVIDER) as env:
        error, message = env.call("export_netlist")
    netlist = (root / DIVIDER).parent.resolve() / "_spice" / "basic_R_divider.cir"
    assert error
    assert message.endswith(f"Cannot write {netlist}: it is open in another program; close it there and run again.")
    assert ".spiceanalyst-tmp" not in message
