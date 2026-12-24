"""The MCP UI tools: ui_actions, ui_state and ui_action, against a live server with fake pages."""

import threading
import time

import anyio
import httpx
import pytest
from mcp import Client

from spiceanalyst import launcher, mcp_server, ui_actions
from tests.mcp_support import call
from tests.test_web_events import DIVIDER, RC, LiveServer, root  # noqa: F401
from tests.test_web_ui_actions import FakePage

P1, P2 = "page0001", "page0002"


@pytest.fixture
def live(root):  # noqa: F811
    with LiveServer(root) as server:
        yield server


class Rig:
    """An MCP server on a live server, with a fake browser that opens a page after ``delay`` seconds."""

    def __init__(self, live, root):
        self.live, self.opened, self.pages, self.delay = live, [], [], 0.3
        self.connect = True
        self.can_open = True  # or a launcher.BrowserUnavailable to raise

        http = httpx.Client(base_url=live.url, timeout=60)  # its own client: pages use live.http on other threads

        def transport(port, method, path, query, body, timeout, sink=None):
            response = http.request(method, f"/api{path}", params=query, json=body, timeout=timeout)
            return response.status_code, dict(response.headers), response.content

        link = mcp_server.ServerLink(root, transport)
        self.server = mcp_server.build_server(root, DIVIDER, link, open_browser=self.open)

    def open(self, url):
        self.opened.append(url)
        if self.connect:
            def later():
                time.sleep(self.delay)
                try:
                    self.pages.append(FakePage(self.live, "opened001", DIVIDER))
                except Exception:  # the test ended first
                    pass
            threading.Thread(target=later, daemon=True).start()
        if isinstance(self.can_open, Exception):
            raise self.can_open
        return self.can_open

    def call(self, name, **arguments):
        return call(self.server, name, arguments)


@pytest.fixture
def rig(live, root):  # noqa: F811
    return Rig(live, root)


def test_catalogue_listed_without_a_page(rig):
    failed, result = rig.call("ui_actions")
    assert not failed and [a["name"] for a in result["actions"]] == ui_actions.names()
    assert rig.opened == []


def test_description_comes_from_the_catalogue(rig):
    async def go():
        async with Client(rig.server) as client:
            return {t.name: t for t in (await client.list_tools()).tools}

    tools = anyio.run(go)
    description = tools["ui_action"].description
    assert all(f"- {name} (" in description for name in ui_actions.names())
    assert "set_ac_units" in description and "reference_ohms" in description
    assert {"ui_actions", "ui_state"} <= tools.keys()


def test_invalid_arguments_send_nothing(rig, monkeypatch):
    sent = []
    original = httpx.Client.request
    monkeypatch.setattr(httpx.Client, "request", lambda self, *a, **k: sent.append(a) or original(self, *a, **k))
    failed, text = rig.call("ui_action", action="set_x_scale", tile="t1", params={"scale": "dB"})
    assert failed and "scale" in text and "'log'" in text and "'lin'" in text
    assert sent == [] and rig.opened == []
    failed, text = rig.call("ui_action", action="zoom_in")
    assert failed and "fit" in text


def test_shown_in_the_open_page(rig):
    FakePage(rig.live, P1, DIVIDER)
    failed, result = rig.call("ui_action", action="select_study", study="s")
    assert not failed and result["summary"] == "shown in 1 page" and rig.opened == []
    assert [(p["page_id"], p["status"]) for p in result["pages"]] == [(P1, "applied")]


def test_two_pages_and_failures_are_a_result_not_an_error(rig):
    FakePage(rig.live, P1, DIVIDER)
    FakePage(rig.live, P2, DIVIDER, answer=lambda n, d: {"status": "not_found", "message": "no tile t9"})
    failed, result = rig.call("ui_action", action="fit", tile="t9")
    assert not failed and result["summary"] == "shown in 1 page; not found in 1 page: no tile t9"
    failed, result = rig.call("ui_action", action="select_study", study="s")
    assert result["summary"].startswith("shown in 1 page")


def test_tile_id_for_later_actions(rig):
    tiles = []

    def answer(name, data):
        if name == "state":
            return {"status": "applied", "view": {"tiles": tiles}}
        tiles.append({"id": "t7", "kind": "waveform", "traces": data["params"]["traces"]})
        return {"status": "applied", "tile": "t7"}

    FakePage(rig.live, P1, DIVIDER, answer=answer)
    failed, added = rig.call("ui_action", action="add_tile", study="bode", params={"traces": [{"probe": "/out"}]})
    assert not failed and added["pages"][0]["tile"] == "t7"
    failed, state = rig.call("ui_state", project=DIVIDER)
    assert not failed and state["pages"][0]["view"]["tiles"][0]["id"] == "t7"
    assert state["pages"][0]["view"]["tiles"][0]["traces"] == [{"probe": "/out"}]


def test_a_browser_is_opened_when_no_page_shows_the_project(rig):
    failed, result = rig.call("ui_action", action="select_study", study="s")
    assert not failed and result["summary"] == "opened a browser; shown in 1 page"
    assert len(rig.opened) == 1 and rig.opened[0].endswith("/?project=" + DIVIDER.replace("/", "%2F"))
    # a second action finds the page now: nothing more is opened
    failed, again = rig.call("ui_action", action="select_study", study="s")
    assert again["summary"] == "shown in 1 page" and len(rig.opened) == 1


def test_another_project_is_not_switched(rig):
    other = FakePage(rig.live, P1, RC)
    failed, result = rig.call("ui_action", action="select_study", study="s")
    assert result["summary"] == "opened a browser; shown in 1 page" and len(rig.opened) == 1
    assert other.of("action") == []


def test_background_tab_queues_and_opens_no_browser(rig):
    FakePage(rig.live, P1, DIVIDER, stream=False)
    failed, result = rig.call("ui_action", action="fit", tile="t1")
    assert not failed and result["summary"] == "queued for 1 page in a background tab" and rig.opened == []
    failed, result = rig.call("ui_action", action="run", study="s")
    assert result["summary"].startswith("refused in 1 page: the page is in a background tab") and rig.opened == []


def test_no_page_connects(rig, monkeypatch):
    monkeypatch.setattr(mcp_server, "PAGE_WAIT", 1.0)
    rig.connect = False
    failed, result = rig.call("ui_action", action="select_study", study="s")
    assert not failed and result["pages"] == []
    assert result["summary"].startswith("opened a browser; no page connected within 1 seconds")
    # after PAGE_WAIT but inside OPEN_WINDOW another action waits for that tab instead of opening a second
    failed, again = rig.call("ui_action", action="select_study", study="s")
    assert len(rig.opened) == 1 and "no page connected" in again["summary"]


def test_browser_cannot_be_opened_answers_at_once(rig):
    rig.connect = False
    rig.can_open = False
    began = time.monotonic()
    failed, result = rig.call("ui_action", action="select_study", study="s")
    assert time.monotonic() - began < mcp_server.PAGE_WAIT / 2  # PAGE_WAIT is not waited
    assert not failed and result["pages"] == []
    assert result["summary"] == f"could not open a browser; open {rig.opened[0]} yourself"


def test_browser_failure_reason_is_in_the_summary(rig):
    rig.connect = False
    rig.can_open = launcher.BrowserUnavailable("no desktop session was found: DISPLAY and WAYLAND_DISPLAY are not set")
    began = time.monotonic()
    failed, result = rig.call("ui_action", action="select_study", study="s")
    assert time.monotonic() - began < mcp_server.PAGE_WAIT / 2
    assert not failed and result["pages"] == []
    assert result["summary"] == (
        "could not open a browser (no desktop session was found: DISPLAY and WAYLAND_DISPLAY are not set); "
        f"open {rig.opened[0]} yourself"
    )


def test_window_is_longer_than_the_wait():
    assert mcp_server.OPEN_WINDOW == 60.0 > mcp_server.PAGE_WAIT


def test_summary_lists_an_unexpected_status():
    pages = [{"page_id": "a", "status": "applied"}, {"page_id": "b", "status": "weird"}, {"page_id": "c", "status": "weird"}]
    assert mcp_server.action_summary(pages) == "shown in 1 page; weird in 2 pages"
