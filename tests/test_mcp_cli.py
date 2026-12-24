"""`spiceanalyst mcp`: the CLI entry, the launcher integration of the link and the stdio protocol."""

import os
import subprocess
import sys

import anyio
import pytest
from mcp import Client, StdioServerParameters

from spiceanalyst import cli, launcher, mcp_server
from tests.mcp_support import copy_assets
from tests.test_launcher import cache, free_port, make_project, root_server, servers  # noqa: F401 - fixtures


def test_mcp_with_a_missing_path_exits_without_serving(capsys, monkeypatch):
    started = []
    monkeypatch.setattr(launcher, "start_server", lambda root: started.append(root))
    assert cli.main(["mcp", "missing/"]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "missing/" in captured.err and started == []


def test_mcp_missing_path_as_a_subprocess(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "spiceanalyst.cli", "mcp", str(tmp_path / "missing")],
        capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL,
    )
    assert result.returncode == 1 and result.stdout == "" and "missing" in result.stderr


def test_link_starts_a_server_and_finds_it_again(servers, tmp_path):  # noqa: F811
    root = make_project(tmp_path / "amp").parent.resolve()
    link = mcp_server.ServerLink(root)
    assert link.request("GET", "/projects") == [{"path": "amp.kicad_sch", "has_config": False, "has_netlist": False}]
    assert [r for r, _ in launcher.list_servers()] == [str(root)]
    assert len(servers) == 1
    launcher.stop_servers(str(root))
    assert launcher.list_servers() == []
    assert link.request("GET", "/projects")  # the cached port refuses; a new server is started
    assert [r for r, _ in launcher.list_servers()] == [str(root)] and len(servers) == 2


async def _stdio(root, env, steps):
    params = StdioServerParameters(command=sys.executable, args=["-m", "spiceanalyst.cli", "mcp", str(root)], env=env)
    async with Client(params) as client:
        return await steps(client)


def test_stdio_end_to_end(root_server):  # noqa: F811
    root = root_server["root"]
    before = launcher.read_registry()["servers"]
    env = {**os.environ}  # PYTHONPATH and the private SPICEANALYST_CACHE_DIR are inherited

    async def steps(client):
        tools = [tool.name for tool in (await client.list_tools()).tools]
        listed = await client.call_tool("list_projects", {})
        failed = await client.call_tool("run_study", {"study_id": "nope"})
        again = await client.call_tool("list_projects", {})
        return tools, listed, failed, again

    tools, listed, failed, again = anyio.run(_stdio, root, env, steps)
    assert len(tools) == 14 and "run_study" in tools
    assert not listed.is_error and listed.structured_content["default_project"] == "amp.kicad_sch"
    assert listed.structured_content["projects"][0]["path"] == "amp.kicad_sch"
    assert failed.is_error and not again.is_error
    assert launcher.read_registry()["servers"] == before and len(before) == 1


def test_get_config_after_the_server_stopped(servers, tmp_path):  # noqa: F811
    root = make_project(tmp_path / "amp").parent.resolve()
    (root / "amp.json").write_text('{"project": "amp.kicad_sch", "studies": [{"id": "op", "name": "DC", "type": "op", "probes": ["/a"]}]}')
    server = mcp_server.build_server(root, "amp.kicad_sch")
    from tests.mcp_support import call

    assert not call(server, "get_config")[0]
    launcher.stop_servers(str(root))
    error, result = call(server, "get_config")
    assert not error and result["config"]["studies"][0]["id"] == "op" and len(servers) == 2
