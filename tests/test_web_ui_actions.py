"""UI action delivery: POST /api/ui/actions, /api/ui/state and /api/ui/replies with fake pages."""

import threading
import time

import pytest

from tests.test_web_events import DIVIDER, RC, LiveServer, _config, _report, _waiting_for_a_page, root  # noqa: F401

P1, P2, P3 = "page0001", "page0002", "page0003"


class FakePage:
    """A page: an open stream, a reported project, and a thread that answers each request with ``answer``."""

    def __init__(self, live, page, project, answer=None, reply=True, stream=True):
        self.live, self.page, self.events = live, page, []
        self.answer = answer or (lambda name, data: {"status": "applied", "message": "ok"})
        self.reply = reply
        _report(live.http, page, project, _config(live.http, project)["version"])
        if stream:
            self.stream = live.stream(page)
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
            deadline = time.monotonic() + 5
            while not self.events and time.monotonic() < deadline:
                time.sleep(0.01)
            assert self.events and self.events[0][0] == "hello"
            _report(live.http, page, project, _config(live.http, project)["version"])

    def _run(self):
        try:
            while True:
                name, data = self.stream.next()
                self.events.append((name, data))
                if name in ("action", "state") and self.reply:
                    body = self.answer(name, data)
                    self.live.http.post(f"/api/ui/replies/{data['id']}", json=body, headers={"X-Spiceanalyst-Page": self.page})
        except Exception:
            return

    def of(self, name):
        return [d for n, d in self.events if n == name]

    def wait(self, name, count=1, seconds=5.0):
        end = time.monotonic() + seconds
        while len(self.of(name)) < count and time.monotonic() < end:
            time.sleep(0.01)
        return self.of(name)


@pytest.fixture
def live(root):  # noqa: F811
    with LiveServer(root) as server:
        yield server


def post(live, action, project=DIVIDER, **kw):
    return live.http.post("/api/ui/actions", json={"project": project, "action": action, **kw})


def test_two_pages_follow_and_other_project_does_not(live):
    p1, p2, p3 = (FakePage(live, P1, DIVIDER), FakePage(live, P2, DIVIDER), FakePage(live, P3, RC))
    answer = post(live, "fit", tile="t1")
    assert answer.status_code == 200
    body = answer.json()
    assert body["action"] == "fit" and body["project"] == DIVIDER
    assert [(e["page_id"], e["status"]) for e in body["pages"]] == [(P1, "applied"), (P2, "applied")]
    assert p1.of("action")[0] == {"id": body["id"], "project": DIVIDER, "action": "fit", "study": None, "tile": "t1", "params": {}}
    assert len(p2.of("action")) == 1 and p3.of("action") == []


def test_run_goes_to_one_page(live):
    p1, p2 = FakePage(live, P1, DIVIDER), FakePage(live, P2, DIVIDER)
    _report(live.http, P2, DIVIDER, _config(live.http, DIVIDER)["version"])  # P2 reported last
    body = post(live, "run", study="s").json()
    assert len(body["pages"]) == 1 and body["pages"][0]["page_id"] == P2
    assert len(p2.of("action")) == 1 and p1.of("action") == []


def test_page_that_never_replies_is_no_answer(live, monkeypatch):
    hub = live.app.state.events
    original = hub.send_action
    monkeypatch.setattr(hub, "send_action", lambda *a, **k: original(*a, **{**k, "timeout": 0.5}))
    FakePage(live, P1, DIVIDER, reply=False)
    pages = post(live, "fit", tile="t1").json()["pages"]
    assert [(e["page_id"], e["status"]) for e in pages] == [(P1, "no_answer")]


def test_no_page_and_other_project(live):
    FakePage(live, P3, RC)
    assert post(live, "select_study", study="s").json()["pages"] == []


def test_waiting_for_a_new_page(live):
    def open_later():
        time.sleep(1.0)
        FakePage(live, P1, DIVIDER, answer=lambda n, d: {"status": "applied", "message": "late", "tile": "t5"})
    opener = threading.Thread(target=open_later, daemon=True)
    opener.start()
    body = post(live, "add_tile", study="s", wait_for_page=10, params={"traces": [{"probe": "/out"}]}).json()
    opener.join(10)  # it reports the page once more after answering; let it finish before the server stops
    assert not opener.is_alive()
    assert [(e["page_id"], e["status"], e.get("tile")) for e in body["pages"]] == [(P1, "applied", "t5")]


def test_invalid_requests(live):
    assert post(live, "zoom_in").status_code == 400
    assert "zoom_in" in post(live, "zoom_in").text and "select_study" in post(live, "zoom_in").text
    bad = post(live, "set_ac_units", tile="t1", params={"magnitude": "dbu"})
    assert bad.status_code == 400 and "magnitude" in bad.text and "db" in bad.text
    assert "tile id" in post(live, "fit").text
    assert post(live, "fit", tile="t", wait_for_page=99).status_code == 400
    assert post(live, "fit", project="../x.kicad_sch", tile="t").status_code == 400


def test_background_page_queues_viewing_actions_and_refuses_run(live):
    page = FakePage(live, P1, DIVIDER, stream=False)  # a record without a stream
    first = post(live, "add_tile", study="s", params={"traces": [{"probe": "/out"}]}).json()
    second = post(live, "set_x_scale", tile="t1", params={"scale": "lin"}).json()
    assert [e["status"] for e in first["pages"] + second["pages"]] == ["queued", "queued"]
    run = post(live, "run", study="s").json()["pages"]
    assert [e["status"] for e in run] == ["refused"] and "background" in run[0]["message"]
    # The page comes back: hello, then the two queued actions in order, and nothing for the run.
    stream = live.stream(P1)
    names = [stream.next() for _ in range(3)]
    assert names[0][0] == "hello"
    assert [(n, d["action"]) for n, d in names[1:]] == [("action", "add_tile"), ("action", "set_x_scale")]
    assert page.events == []


def test_replies_are_checked(live):
    FakePage(live, P1, DIVIDER, reply=False)
    # unknown request, missing header, wrong page
    headers = {"X-Spiceanalyst-Page": P1}
    assert live.http.post("/api/ui/replies/nope", json={"status": "applied"}, headers=headers).status_code == 404
    assert live.http.post("/api/ui/replies/nope", json={"status": "applied"}).status_code == 400
    assert live.http.post("/api/ui/replies/nope", content=b"x" * 300000, headers=headers).status_code == 400


def test_reply_status_must_be_known(live):
    FakePage(live, P1, DIVIDER, reply=False)
    headers = {"X-Spiceanalyst-Page": P1}
    bad = live.http.post("/api/ui/replies/nope", json={"status": "queued"}, headers=headers)
    assert bad.status_code == 400 and "applied" in bad.text
    for status in ("applied", "not_found", "refused", "error"):  # known ones reach the request lookup
        assert live.http.post("/api/ui/replies/nope", json={"status": status}, headers=headers).status_code == 404


def test_params_must_be_an_object(live):
    for params in ([], "x", 3):
        bad = post(live, "fit", tile="t1", params=params)
        assert bad.status_code == 400 and "params must be an object" in bad.text


def test_state_lists_views_and_background_pages(live):
    view = {"project": DIVIDER, "selected_study": "s", "tiles": []}
    FakePage(live, P1, DIVIDER, answer=lambda n, d: {"status": "applied", "view": view})
    FakePage(live, P2, DIVIDER, stream=False)
    FakePage(live, P3, RC, answer=lambda n, d: {"status": "applied", "view": {"project": RC}})
    one = live.http.post("/api/ui/state", json={"project": DIVIDER}).json()["pages"]
    assert one == [
        {"page_id": P1, "project": DIVIDER, "connected": True, "status": "applied", "view": view},
        {"page_id": P2, "project": DIVIDER, "connected": False, "status": "background", "view": None}]
    every = live.http.post("/api/ui/state", json={}).json()["pages"]
    assert [p["page_id"] for p in every] == [P1, P2, P3]


def test_foreign_origin_is_refused(live):
    FakePage(live, P1, DIVIDER)
    refused = live.http.post("/api/ui/actions", json={"project": DIVIDER, "action": "fit", "tile": "t"},
                             headers={"Origin": "http://evil.example"})
    assert refused.status_code == 403


def test_shutdown_with_a_waiting_request_is_prompt(live):
    done = []
    waiting = _waiting_for_a_page(live.app.state.events)
    client = threading.Thread(target=lambda: done.append(post(live, "select_study", study="s", wait_for_page=30)), daemon=True)
    client.start()
    assert waiting.wait(5)
    began = time.monotonic()
    live.server.should_exit = True
    live.thread.join(5)
    assert not live.thread.is_alive() and time.monotonic() - began < 5
    client.join(5)  # the waiting request is answered before the server stops
    assert not client.is_alive() and done[0].status_code == 200
