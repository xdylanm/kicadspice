"""Live updates: the event hub, the page and event endpoints, and result and config events."""

import asyncio
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from spiceanalyst import launcher
from spiceanalyst.web import events, projects
from spiceanalyst.web.server import create_app
from tests.support import needs_sim
from tests.test_web_sweep_runs import DIVIDER, DIVIDER_SWEEP, RC, _follow, _set_study, fake_points  # noqa: F401

ASSETS = Path(__file__).parent / "assets"
A, B = "a.kicad_sch", "b.kicad_sch"
P1, P2, P3 = "page0001", "page0002", "page0003"


class Rig:
    """A hub with a fake clock, queues on one event loop, and a settable current version per project."""

    def __init__(self):
        self.now = 0.0
        self.versions = {A: "1", B: "1"}
        self.hub = events.EventHub(lambda project: self.versions[project], lambda: self.now)
        self.loop = asyncio.new_event_loop()
        self.queues = {}

    def open(self, page, project=A, version="1", unsaved=False, drain=True):
        """Attach a stream for the page and report its project; with ``drain``, take and return what that delivered."""
        queue = asyncio.Queue()
        self.queues[page] = queue
        self.loop.run_until_complete(self._attach(page, queue))
        self.hub.report(page, project, version, unsaved)
        return self.drain(page) if drain else []

    async def _attach(self, page, queue):
        self.queued = self.hub.attach(page, queue)

    def drain(self, page):
        """The events delivered to the page's queue since the last drain, as (name, data)."""
        self.loop.run_until_complete(asyncio.sleep(0))
        queue, out = self.queues[page], []
        while not queue.empty():
            item = queue.get_nowait()
            out.append(None if item is None else _parse(item))
        return out


def _parse(frame):
    name, data = frame.strip().split("\n")
    return name.removeprefix("event: "), json.loads(data.removeprefix("data: "))


@pytest.fixture
def rig():
    r = Rig()
    yield r
    r.loop.close()


# --- the hub ----------------------------------------------------------------------------------------


def test_valid_page_ids():
    assert events.valid_page_id("abc12345") and events.valid_page_id("A_-" + "z" * 61)
    assert not any(events.valid_page_id(x) for x in ("short", "a/b/c/d/e/f", "x" * 65, "", None, "abc 12345"))


def test_save_notifies_other_pages_not_the_saver(rig):
    rig.open(P1)
    rig.open(P2)
    assert rig.hub.notify_config(A, "2", P1) == 0
    assert rig.drain(P1) == []
    assert rig.drain(P2) == [("config", {"project": A, "version": "2", "origin": P1})]
    assert rig.hub.notify_config(A, "2", None) == 0  # nobody holds an older version now
    assert rig.drain(P2) == []


def test_unsaved_pages_counted(rig):
    rig.open(P1, unsaved=True)
    rig.open(P2)
    rig.open(P3, project=B)
    assert rig.hub.notify_config(A, "2", None) == 1
    assert [len(rig.drain(p)) for p in (P1, P2, P3)] == [1, 1, 0]


def test_removed_config_is_sent_once_as_null(rig):
    rig.open(P1)
    rig.versions[A] = None
    rig.hub.check()
    rig.hub.check()
    assert rig.drain(P1) == [("config", {"project": A, "version": None, "origin": None})]


def test_stale_report_is_notified_at_once(rig):
    rig.open(P1)
    rig.versions[A] = "5"
    rig.hub.report(P1, A, "1", False)
    assert rig.drain(P1) == [("config", {"project": A, "version": "5", "origin": None})]


def test_result_goes_to_other_pages_showing_the_project(rig):
    rig.open(P1)
    rig.open(P2)
    rig.open(P3, project=B)
    rig.hub.publish_result(A, "s", "r1", P1)
    assert rig.drain(P1) == [] and rig.drain(P3) == []
    assert rig.drain(P2) == [("result", {"project": A, "study": "s", "run_id": "r1", "origin": P1})]
    rig.hub.publish_result(A, "s", "r2", None)
    assert [len(rig.drain(p)) for p in (P1, P2, P3)] == [1, 1, 0]


def test_records_expire_without_a_stream(rig):
    rig.open(P1)
    rig.hub.report("page0009", A, "1", False)  # never opened a stream
    rig.now = events.PAGE_EXPIRY + 1
    rig.hub.check()
    assert [p["page_id"] for p in rig.hub.pages()] == [P1]  # the connected page stays


def test_forget_and_new_stream_end_the_old_one(rig):
    rig.open(P1)
    queue = asyncio.Queue()
    rig.loop.run_until_complete(rig._attach(P1, queue))
    assert rig.drain(P1) == [None]  # the first stream was ended
    rig.hub.forget(P1)
    assert rig.hub.pages() == []
    rig.hub.close()


def test_watcher_tick_sees_a_rewritten_file(tmp_path):
    (tmp_path / "a.kicad_sch").write_text("")
    config = tmp_path / "a.json"
    config.write_text("{}")
    hub = events.EventHub(lambda project: projects.config_version(tmp_path, project))
    hub.report(P1, A, projects.config_version(tmp_path, A), False)
    seen = []
    hub._deliver = lambda queue, item: seen.append(item)
    hub._pages[P1].queue = object()
    hub.check()
    assert seen == []
    stamp = config.stat()
    config.write_text("{ }")
    os.utime(config, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))  # both writes within one file-clock step
    hub.check()
    hub.check()
    assert len(seen) == 1 and '"origin": null' in seen[0]
    os.utime(config, ns=(1, 1_234_567_890_000_000_000))  # a touch: same content, new mtime
    hub.check()
    assert len(seen) == 1


# --- the endpoints ----------------------------------------------------------------------------------


@pytest.fixture
def root(tmp_path):
    base = tmp_path / "root"
    for name in ("basic_R_divider", "rc_lowpass"):
        shutil.copytree(ASSETS / name, base / name)
    return base


@pytest.fixture
def client(root):
    with TestClient(create_app(root)) as c:
        yield c


class LiveServer:
    """The app under a real uvicorn on an ephemeral port: streams cannot be read through TestClient."""

    def __init__(self, root):
        self.app = create_app(root)
        self.server = uvicorn.Server(uvicorn.Config(self.app, host="127.0.0.1", port=0, log_level="error"))
        self.app.state.server = self.server
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self):
        self.thread.start()
        deadline = time.monotonic() + 10
        while not self.server.started and time.monotonic() < deadline:
            time.sleep(0.02)
        assert self.server.started
        port = self.server.servers[0].sockets[0].getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"
        self.http = httpx.Client(base_url=self.url, timeout=10)
        self.streams = []
        return self

    def __exit__(self, *exc):
        for stream in self.streams:
            stream.close()
        self.http.close()
        self.server.should_exit = True
        self.thread.join(10)
        assert not self.thread.is_alive()

    def stream(self, page):
        """Open a page's stream; returns an object with ``next()`` giving the next (event, data)."""
        stream = Stream(self.url, page)
        self.streams.append(stream)
        return stream


class Stream:
    def __init__(self, url, page):
        self.client = httpx.Client(base_url=url, timeout=10)
        self.context = self.client.stream("GET", "/api/events", params={"page": page})
        self.response = self.context.__enter__()
        self.lines = self.response.iter_lines()

    def next(self):
        event = data = None
        for line in self.lines:
            if line.startswith("event: "):
                event = line[7:]
            elif line.startswith("data: "):
                data = json.loads(line[6:])
            elif line == "" and event:
                return event, data
        raise AssertionError("stream ended")

    def close(self):
        self.context.__exit__(None, None, None)
        self.client.close()


@pytest.fixture
def live(root):
    with LiveServer(root) as server:
        yield server


def _report(http, page, project, version, unsaved=False):
    response = http.put(f"/api/pages/{page}", json={"project": project, "version": version, "unsaved": unsaved})
    assert response.status_code == 200, response.text


def _config(http, path):
    return http.get("/api/projects/config", params={"path": path}).json()


def _save(http, path, loaded, page=None, **extra):
    headers = {"X-Spiceanalyst-Page": page} if page else {}
    return http.put("/api/projects/config", params={"path": path}, json={"config": loaded["config"], "version": loaded["version"], **extra}, headers=headers)


def test_stream_opens_with_hello(live):
    stream = live.stream("abc12345")
    assert stream.response.headers["content-type"].startswith("text/event-stream")
    assert stream.next() == ("hello", {"page_id": "abc12345"})
    assert live.http.get("/api/pages").json() == [
        {"page_id": "abc12345", "project": None, "version": None, "unsaved": False, "connected": True}]


@pytest.mark.parametrize("query", ["", "?page=a/b", "?page=short"])
def test_bad_page_id_rejected(client, query):
    assert client.get("/api/events" + query).status_code == 400


def test_page_state_and_forgetting(client):
    version = _config(client, DIVIDER)["version"]
    assert client.put("/api/pages/page0001", json={"project": DIVIDER, "version": version, "unsaved": True}).status_code == 200
    assert client.get("/api/pages").json() == [
        {"page_id": "page0001", "project": DIVIDER, "version": version, "unsaved": True, "connected": False}]
    _report_via(client, "page0001", f"./{DIVIDER}", version, False)
    assert client.get("/api/pages").json()[0]["project"] == DIVIDER
    assert client.put("/api/pages/page0001", json={"project": "../x.kicad_sch"}).status_code == 400
    assert client.put("/api/pages/bad", json={}).status_code == 400
    assert client.post("/api/pages/page0001/close").status_code == 200
    assert client.get("/api/pages").json() == []
    client.put("/api/pages/page0002", json={"project": None})
    assert client.delete("/api/pages/page0002").status_code == 200
    assert client.get("/api/pages").json() == []


def _report_via(client, page, project, version, unsaved):
    assert client.put(f"/api/pages/{page}", json={"project": project, "version": version, "unsaved": unsaved}).status_code == 200


def _renamed(loaded, name):
    config = json.loads(json.dumps(loaded["config"]))
    config["studies"][0]["name"] = name
    return {**loaded, "config": config}


@pytest.fixture
def pinned_mtime(monkeypatch):
    """Every config write leaves the same mtime, as quick writes do on a coarse file clock (#126)."""
    replace = projects._replace

    def pinned(source, target):
        replace(source, target)
        os.utime(target, ns=(1, 1_234_567_890_000_000_000))

    monkeypatch.setattr(projects, "_replace", pinned)


def test_save_event_reaches_the_other_page_only(live, pinned_mtime):
    loaded = _config(live.http, DIVIDER)
    s1, s2, s3 = live.stream(P1), live.stream(P2), live.stream(P3)
    for s in (s1, s2, s3):
        assert s.next()[0] == "hello"
    _report(live.http, P1, DIVIDER, loaded["version"])
    _report(live.http, P2, DIVIDER, loaded["version"])
    _report(live.http, P3, RC, _config(live.http, RC)["version"])
    saved = _save(live.http, DIVIDER, _renamed(loaded, "first"), page=P1).json()
    assert saved["unsaved_pages"] == 0 and saved["version"] != loaded["version"]
    assert s2.next() == ("config", {"project": DIVIDER, "version": saved["version"], "origin": P1})
    # The saver and the other project got nothing: the next event on either is a later one. The second
    # write leaves the same mtime as the first, yet gets its own version and is announced.
    again = _config(live.http, DIVIDER)
    saved2 = _save(live.http, DIVIDER, _renamed(again, "second")).json()  # no page id
    assert saved2["version"] != again["version"]
    assert s1.next() == ("config", {"project": DIVIDER, "version": saved2["version"], "origin": None})
    assert s2.next()[1]["version"] == saved2["version"]
    # P3 shows another project: a marker sent to it is the first thing on its stream.
    live.app.state.events.publish_result(RC, "marker", "m1")
    assert s3.next() == ("result", {"project": RC, "study": "marker", "run_id": "m1", "origin": None})


def test_unsaved_pages_in_save_response(live):
    loaded = _config(live.http, DIVIDER)
    assert _save(live.http, DIVIDER, loaded).json()["unsaved_pages"] == 0  # no pages
    loaded = _config(live.http, DIVIDER)
    _report(live.http, P1, DIVIDER, loaded["version"], unsaved=True)
    _report(live.http, P2, DIVIDER, loaded["version"])
    # Each save changes the content: a save of the same bytes keeps the version and is not announced.
    assert _save(live.http, DIVIDER, _renamed(loaded, "first")).json()["unsaved_pages"] == 1
    loaded = _config(live.http, DIVIDER)
    _report(live.http, P1, DIVIDER, loaded["version"], unsaved=True)
    assert _save(live.http, DIVIDER, _renamed(loaded, "second"), page=P1).json()["unsaved_pages"] == 0  # the saver is not counted


def test_outside_edit_is_sent_within_two_seconds(live, root):
    loaded = _config(live.http, DIVIDER)
    stream = live.stream(P1)
    assert stream.next()[0] == "hello"
    _report(live.http, P1, DIVIDER, loaded["version"])
    path = (root / DIVIDER).with_suffix(".json")
    scratch = path.with_name("edit.tmp")
    scratch.write_text(path.read_text() + "\n")
    started = time.monotonic()
    os.replace(scratch, path)  # atomic, so the watcher cannot see a half-written file
    event, data = stream.next()
    assert time.monotonic() - started < 2.0
    assert event == "config" and data["origin"] is None and data["version"] == projects.config_version(root, DIVIDER)
    live.app.state.events.publish_result(DIVIDER, "marker", "m1")  # nothing else came before this
    assert stream.next()[0] == "result"
    path.unlink()
    assert stream.next() == ("config", {"project": DIVIDER, "version": None, "origin": None})


def test_page_without_a_config_is_told_when_one_is_created(live, root):
    (root / DIVIDER).with_suffix(".json").unlink()
    stream = live.stream(P1)
    assert stream.next()[0] == "hello"
    _report(live.http, P1, DIVIDER, None)  # the page shows the project and offers to create its config
    assert live.http.get("/api/pages").json()[0]["project"] == DIVIDER
    started = time.monotonic()
    created = live.http.post("/api/projects", json={"path": DIVIDER}).json()  # e.g. the MCP server's create_config
    event, data = stream.next()
    assert time.monotonic() - started < 2.0
    assert event == "config" and data == {"project": DIVIDER, "version": created["version"], "origin": None}


@needs_sim
def test_result_event_for_another_pages_run(live):
    s1, s2 = live.stream(P1), live.stream(P2)
    for s in (s1, s2):
        s.next()
    loaded = _config(live.http, DIVIDER)
    _report(live.http, P1, DIVIDER, loaded["version"])
    _report(live.http, P2, DIVIDER, loaded["version"])
    ran = live.http.post("/api/projects/run", json={"path": DIVIDER, "study_id": "op"}, headers={"X-Spiceanalyst-Page": P1})
    assert ran.status_code == 200
    kept = live.http.get("/api/projects/results", params={"path": DIVIDER}).json()["results"]["op"]
    assert s2.next() == ("result", {"project": DIVIDER, "study": "op", "run_id": kept["run_id"], "origin": P1})
    live.http.post("/api/projects/run", json={"path": DIVIDER, "study_id": "op"})  # no page: both get it
    assert s1.next()[1]["origin"] is None
    assert s2.next()[1]["origin"] is None


def test_sweep_start_sends_a_result_event(live, root, fake_points):
    s1, s2 = live.stream(P1), live.stream(P2)
    for s in (s1, s2):
        s.next()
    _set_study(root, DIVIDER, "op", sweep=DIVIDER_SWEEP)
    loaded = _config(live.http, DIVIDER)
    _report(live.http, P1, DIVIDER, loaded["version"])
    _report(live.http, P2, DIVIDER, loaded["version"])
    started = live.http.post("/api/projects/run", json={"path": DIVIDER, "study_id": "op"}, headers={"X-Spiceanalyst-Page": P1}).json()
    sweep_id = started["sweep"]["sweep_id"]
    assert s2.next() == ("result", {"project": DIVIDER, "study": "op", "run_id": sweep_id, "origin": P1})
    deadline = time.monotonic() + 30
    while live.http.get(f"/api/sweeps/{sweep_id}").json()["state"] == "running" and time.monotonic() < deadline:
        time.sleep(0.05)


def test_result_not_kept_is_not_published(client, monkeypatch):
    published = []
    monkeypatch.setattr(client.app.state.events, "publish_result", lambda *args: published.append(args))
    store = client.app.state.runs
    key = (DIVIDER, "op")

    def fake(response):
        monkeypatch.setattr(projects, "run_project_study", lambda *a, **k: response)
        return client.post("/api/projects/run", json={"path": DIVIDER, "study_id": "op"}, headers={"X-Spiceanalyst-Page": P1})

    assert fake({"status": "ok", "run_id": "stale"}).status_code == 200  # nothing recorded for the study
    store.record(key, {"id": "op", "status": "ok", "probes": {}}, {"id": "op"})
    assert fake({"status": "ok", "run_id": "stale"}).status_code == 200  # a different result is the latest
    assert published == []
    assert fake({"status": "ok", "probes": {}}).status_code == 200  # a kept (op) result
    assert published == [(DIVIDER, "op", store.result_id(key), P1)]


def test_save_and_watcher_cannot_interleave(rig):
    """A tick that reads the version during a save waits for the save's notification."""
    rig.open(P1)
    rig.open(P2, unsaved=True)
    ticked = threading.Thread(target=rig.hub.check)
    with rig.hub.saving():
        rig.versions[A] = "2"  # the save wrote the file
        ticked.start()
        ticked.join(0.3)
        assert ticked.is_alive()  # the tick is held back
        assert rig.hub.notify_config(A, "2", P1) == 1  # so the save still counts P2's unsaved edits
    ticked.join(5)
    assert not ticked.is_alive()
    assert rig.drain(P1) == []
    assert rig.drain(P2) == [("config", {"project": A, "version": "2", "origin": P1})]  # sent once, with its origin


# --- shutdown ---------------------------------------------------------------------------------------


def test_shutdown_with_open_stream_is_prompt(root):
    with LiveServer(root) as server:
        stream = server.stream(P1)
        assert stream.next()[0] == "hello"
        started = time.monotonic()
        server.server.should_exit = True
        server.thread.join(5)
        assert not server.thread.is_alive() and time.monotonic() - started < 5


def test_stopping_sends_stopped_on_an_open_stream(root):
    with LiveServer(root) as server:
        stream = server.stream(P1)
        assert stream.next()[0] == "hello"
        server.server.should_exit = True
        assert stream.next()[0] == "stopped"
        server.thread.join(5)
        assert not server.thread.is_alive()


def test_forgetting_a_page_ends_its_stream_without_stopped(root):
    with LiveServer(root) as server:
        stream = server.stream(P1)
        assert stream.next()[0] == "hello"
        server.http.delete(f"/api/pages/{P1}")
        with pytest.raises(AssertionError, match="stream ended"):  # ended, and no stopped event first
            stream.next()


def _free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def test_serve_exits_promptly_with_an_open_stream(root, tmp_path):
    port = _free_port()
    process = subprocess.Popen([sys.executable, "-m", "spiceanalyst.cli", "serve", "--root", str(root), "--port", str(port)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=os.environ.copy())
    sock = None
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                sock = socket.create_connection(("127.0.0.1", port), timeout=1)
                break
            except OSError:
                time.sleep(0.1)
        assert sock is not None
        sock.sendall(f"GET /api/events?page=abcdefgh HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n\r\n".encode())
        sock.settimeout(10)
        assert b"event: hello" in _read_until(sock, b"event: hello")
        token = next(r["token"] for r in launcher.read_registry()["servers"].values() if r["port"] == port)
        started = time.monotonic()
        response = httpx.post(f"http://127.0.0.1:{port}/api/shutdown", headers={"X-Spiceanalyst-Token": token})
        assert response.status_code == 200
        assert b"event: stopped" in _read_until(sock, b"event: stopped")
        process.wait(timeout=5)
        assert time.monotonic() - started < 5
    finally:
        if sock is not None:
            sock.close()
        if process.poll() is None:
            process.kill()
        process.wait()


def _read_until(sock, marker):
    data = b""
    while marker not in data:
        chunk = sock.recv(4096)
        assert chunk, "connection closed"
        data += chunk
    return data


# --- UI requests on the hub ---------------------------------------------------------------------------


def _ask(rig, call, *args, **kwargs):
    """Run a blocking hub call on a thread; returns (thread, result dict)."""
    out = {}
    thread = threading.Thread(target=lambda: out.update(call(*args, **kwargs)), daemon=True)
    thread.start()
    return thread, out


def _waiting_for_a_page(hub):
    """An event set once a request on ``hub`` starts waiting for a page to show its project."""
    waiting = threading.Event()
    wait_for_page = hub._wait_for_page

    def wrapped(*args):
        waiting.set()
        return wait_for_page(*args)

    hub._wait_for_page = wrapped
    return waiting


def _frames(rig, page, count=1, wait=3.0):
    got, end = [], time.monotonic() + wait
    while len(got) < count and time.monotonic() < end:
        got += rig.drain(page)
        time.sleep(0.01)
    return got


FIT = {"action": "fit", "study": None, "tile": "t1", "params": {}}


def test_all_delivery_goes_to_every_open_page_on_the_project(rig):
    for page, project in ((P1, A), (P2, A), (P3, B)):
        rig.open(page, project)
    thread, out = _ask(rig, rig.hub.send_action, A, FIT, "all", timeout=3)
    first, second = _frames(rig, P1)[0], _frames(rig, P2)[0]
    assert first[0] == "action" and first[1]["id"] == second[1]["id"]
    assert first[1]["tile"] == "t1" and first[1]["project"] == A
    assert rig.drain(P3) == []
    for page in (P1, P2):
        assert rig.hub.reply(first[1]["id"], page, {"status": "applied", "message": "ok"})
    thread.join(3)
    assert [(e["page_id"], e["status"]) for e in out["pages"]] == [(P1, "applied"), (P2, "applied")]


def test_one_delivery_picks_the_most_recent_open_page(rig):
    rig.open(P1)
    rig.now = 5
    rig.open(P2)
    thread, out = _ask(rig, rig.hub.send_action, A, {**FIT, "action": "run"}, "one", timeout=0.3)
    assert _frames(rig, P2)[0][0] == "action" and rig.drain(P1) == []
    thread.join(3)
    assert [(e["page_id"], e["status"]) for e in out["pages"]] == [(P2, "no_answer")]


def test_background_pages_queue_all_actions_and_flush_after_hello(rig):
    rig.open(P1)
    rig.hub.detach(P1, rig.queues[P1])
    first = rig.hub.send_action(A, FIT, "all", timeout=0.1)
    rig.hub.send_action(A, {**FIT, "tile": "t2"}, "all", timeout=0.1)
    assert [(e["page_id"], e["status"]) for e in first["pages"]] == [(P1, "queued")]
    queue = asyncio.Queue()
    rig.loop.run_until_complete(rig._attach(P1, queue))
    assert [_parse(f)[1]["tile"] for f in rig.queued] == ["t1", "t2"]
    rig.loop.run_until_complete(rig._attach(P1, asyncio.Queue()))
    assert rig.queued == []  # taken once


def test_hidden_page_that_keeps_reporting_stays_and_a_silent_one_goes(rig):
    """A hidden tab reports about once a minute; a tab that ended without its beacon goes silent."""
    rig.open(P1)
    rig.open(P2)
    rig.hub.detach(P1, rig.queues[P1])  # hidden: stream closed, still reporting
    rig.hub.detach(P2, rig.queues[P2])  # gone: the tab ended without reporting that it closes
    for minute in (1, 2, 3):
        rig.now = 60.0 * minute + 30  # reports may run late in a background tab
        rig.hub.report(P1, A, "1", False)
        rig.hub.check()
    assert events.PAGE_EXPIRY < 3 * 60 + 30
    assert [p["page_id"] for p in rig.hub.pages()] == [P1]
    out = rig.hub.send_action(A, FIT, "all", timeout=0.1)
    assert [(e["page_id"], e["status"]) for e in out["pages"]] == [(P1, "queued")]


def test_queue_is_bounded_and_dropped_with_the_record(rig):
    rig.open(P1)
    rig.hub.detach(P1, rig.queues[P1])
    for n in range(events.PENDING_MAX + 5):
        rig.hub.send_action(A, {**FIT, "tile": f"t{n}"}, "all", timeout=0.1)
    rig.loop.run_until_complete(rig._attach(P1, asyncio.Queue()))
    assert len(rig.queued) == events.PENDING_MAX and _parse(rig.queued[0])[1]["tile"] == "t5"
    rig.hub.forget(P1)
    assert rig.hub.send_action(A, FIT, "all", timeout=0.1)["pages"] == []


def test_one_delivery_is_not_queued_for_background_pages(rig):
    rig.open(P1)
    rig.hub.detach(P1, rig.queues[P1])
    answer = rig.hub.send_action(A, {**FIT, "action": "run"}, "one", timeout=0.1)
    assert [(e["page_id"], e["status"]) for e in answer["pages"]] == [(P1, "refused")]
    assert "background" in answer["pages"][0]["message"]
    rig.loop.run_until_complete(rig._attach(P1, asyncio.Queue()))
    assert rig.queued == []


def test_reply_from_a_non_target_or_unknown_request_is_refused(rig):
    rig.open(P1)
    rig.open(P3, project=B)
    thread, out = _ask(rig, rig.hub.send_action, A, FIT, "all", timeout=3)
    request = _frames(rig, P1)[0][1]["id"]
    assert not rig.hub.reply(request, P3, {"status": "applied"})
    assert not rig.hub.reply("nope", P1, {"status": "applied"})
    assert rig.hub.reply(request, P1, {"status": "applied", "tile": "t9"})
    thread.join(3)
    assert out["pages"] == [{"page_id": P1, "status": "applied", "message": None, "tile": "t9"}]
    assert not rig.hub.reply(request, P1, {"status": "applied"})  # finished


def test_state_lists_background_pages_without_waiting(rig):
    rig.open(P1)
    rig.open(P2)
    rig.hub.detach(P2, rig.queues[P2])
    thread, out = _ask(rig, rig.hub.request_state, A, timeout=3)
    frame_ = _frames(rig, P1)[0]
    assert frame_[0] == "state"
    rig.hub.reply(frame_[1]["id"], P1, {"status": "applied", "view": {"project": A}})
    thread.join(3)
    assert out["pages"] == [
        {"page_id": P1, "project": A, "connected": True, "status": "applied", "view": {"project": A}},
        {"page_id": P2, "project": A, "connected": False, "status": "background", "view": None},
    ]


def test_wait_for_a_page_and_close_releases_the_waiter(rig):
    waiting = _waiting_for_a_page(rig.hub)
    thread, out = _ask(rig, rig.hub.send_action, A, FIT, "all", 20, timeout=3)
    assert waiting.wait(3)
    rig.open(P1, drain=False)  # the action may arrive as soon as the page reports, before a drain
    first = _frames(rig, P1)[0]
    assert first[0] == "action", first
    request = first[1]["id"]
    rig.hub.reply(request, P1, {"status": "applied"})
    thread.join(3)
    assert out["pages"][0]["status"] == "applied"
    rig.hub.forget(P1)
    waiting.clear()
    thread, out = _ask(rig, rig.hub.send_action, A, FIT, "all", 20, timeout=3)
    assert waiting.wait(3)
    began = time.monotonic()
    rig.hub.close()
    thread.join(3)
    assert not thread.is_alive() and time.monotonic() - began < 2 and out["pages"] == []
