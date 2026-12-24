"""Helpers for the MCP server tests: an in-process transport and a tool-calling shortcut."""

import shutil
from pathlib import Path
from typing import Any

import anyio
from fastapi.testclient import TestClient
from mcp import Client

from spiceanalyst import mcp_server
from spiceanalyst.web.server import create_app

ASSETS = Path(__file__).parent / "assets"


def testclient_transport(client: TestClient):
    """A ServerLink transport that sends the request to an in-process app."""

    def transport(port, method, path, query, body, timeout, sink=None):
        response = client.request(method, f"/api{path}", params=query, json=body)
        if sink is not None and response.status_code < 300:
            sink.write(response.content)
            return response.status_code, dict(response.headers), b""
        return response.status_code, dict(response.headers), response.content

    return transport


def call(server, name: str, arguments: dict[str, Any] | None = None) -> tuple[bool, Any]:
    """Call a tool through an in-process MCP client: (is_error, structured result or the error text)."""

    async def go():
        async with Client(server) as client:
            return await client.call_tool(name, arguments or {})

    result = anyio.run(go)
    if result.is_error:
        return True, " ".join(getattr(block, "text", "") for block in result.content)
    return False, result.structured_content


def list_tool_names(server) -> list[str]:
    async def go():
        async with Client(server) as client:
            return [tool.name for tool in (await client.list_tools()).tools]

    return anyio.run(go)


def copy_assets(destination: Path, *names: str, sweep: bool = False) -> Path:
    """Copy asset projects into ``destination`` (their folders keep their names) and return it."""
    for name in names:
        shutil.copytree(ASSETS / name, destination / name, dirs_exist_ok=True)
    if sweep:
        shutil.copy(destination / "rc_lowpass" / "rc_lowpass_sweep.json", destination / "rc_lowpass" / "rc_lowpass.json")
    return destination


class Env:
    """A root of copied assets, an in-process app over it, and an MCP server built on that link."""

    def __init__(self, root: Path, client: TestClient, default_project: str | None = None, wrap=None) -> None:
        self.root = root
        self.client = client
        transport = testclient_transport(client)
        self.link = mcp_server.ServerLink(root, wrap(transport) if wrap else transport)
        self.server = mcp_server.build_server(root, default_project, self.link)

    def call(self, name: str, **arguments: Any) -> tuple[bool, Any]:
        return call(self.server, name, arguments)


def make_env(root: Path, default_project: str | None = None, wrap=None):
    """Context manager over ``create_app(root)`` yielding an Env."""
    import contextlib

    @contextlib.contextmanager
    def manager():
        with TestClient(create_app(root)) as client:
            yield Env(root, client, default_project, wrap)

    return manager()
