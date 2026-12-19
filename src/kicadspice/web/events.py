"""Live updates: the open pages, their event streams, and detection of config changes.

``EventHub`` keeps one record per open page (the project it shows, the config version it holds,
whether it has unsaved edits, and its stream's queue). Config changes and new results are sent to
the pages that show the project. Publishing may happen on any thread; delivery to a stream's queue
goes through the event loop that serves the streams.
"""

import asyncio
import json
import re
import secrets
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

PAGE_ID = re.compile(r"[0-9A-Za-z_-]{8,64}")
# Seconds a page with no stream and no report is kept. A hidden tab reports every 60 s (timers in a
# background tab may run up to a minute late), so a record silent for longer is a tab that closed
# without its beacon; keeping it would make UI actions queue for a page that no longer exists.
PAGE_EXPIRY = 150.0
CLOSED = None  # queued to end a stream
ACTION_WAIT = 5.0  # seconds to wait for the pages an action or state request was sent to
WAIT_FOR_PAGE_MAX = 30.0  # longest wait for a page to show a project
PENDING_MAX = 50  # actions kept for a page whose stream is closed


def valid_page_id(page_id: Any) -> bool:
    return isinstance(page_id, str) and PAGE_ID.fullmatch(page_id) is not None


def frame(event: str, data: dict[str, Any]) -> str:
    """One server-sent event."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@dataclass
class PageRecord:
    page_id: str
    project: str | None = None
    version: str | None = None
    unsaved: bool = False
    queue: "asyncio.Queue[str | None] | None" = None
    last_seen: float = 0.0
    pending: "deque[str]" = field(default_factory=lambda: deque(maxlen=PENDING_MAX))  # frames for a closed stream

    def listing(self) -> dict[str, Any]:
        return {"page_id": self.page_id, "project": self.project, "version": self.version,
                "unsaved": self.unsaved, "connected": self.queue is not None}


@dataclass
class UiRequest:
    """An action or state request in flight: the pages it was sent to and their replies."""

    id: str
    kind: str  # "action" | "state"
    project: str | None
    targets: set[str]
    replies: dict[str, dict[str, Any]] = field(default_factory=dict)
    done: threading.Event = field(default_factory=threading.Event)


class EventHub:
    """Page records, and the rules that decide which page is sent which event.

    ``current_version(project)`` returns a project's config version (None when the file is gone) and
    may raise for a project that cannot be checked; such a project is skipped.
    """

    def __init__(self, current_version: Callable[[str], str | None], clock: Callable[[], float] = time.monotonic) -> None:
        self._current_version = current_version
        self._clock = clock
        self._lock = threading.Lock()
        self._cond = threading.Condition(self._lock)  # notified when a page reports or opens its stream
        self._requests: dict[str, UiRequest] = {}
        # Held while a version is read and the pages are compared with it, so a save (which writes, then
        # notifies) and the watcher or a page report cannot interleave and send an old version.
        self._order = threading.RLock()
        self._pages: dict[str, PageRecord] = {}
        self.loop: asyncio.AbstractEventLoop | None = None
        self.closed = False
        # Set by the server: true once it is shutting down, so a request waiting on pages ends at once
        # (the server finishes in-flight requests before the hub is closed).
        self.stopping: Callable[[], bool] = lambda: False

    # --- records ---------------------------------------------------------------------------------

    def _record(self, page_id: str) -> PageRecord:
        record = self._pages.get(page_id)
        if record is None:
            record = self._pages[page_id] = PageRecord(page_id)
        record.last_seen = self._clock()
        return record

    def saving(self) -> "threading.RLock":
        """A context manager around reading a config's version and notifying pages of it."""
        return self._order

    def report(self, page_id: str, project: str | None, version: str | None, unsaved: bool) -> None:
        """Record a page's state; a version that is already stale is sent a ``config`` event at once."""
        with self._lock:
            record = self._record(page_id)
            record.project, record.version, record.unsaved = project, version, bool(unsaved)
            self._cond.notify_all()
        if project is not None:
            with self._order:
                try:
                    current = self._current_version(project)
                except Exception:
                    return
                self.notify_config(project, current)

    def forget(self, page_id: str) -> None:
        with self._lock:
            record = self._pages.pop(page_id, None)
        if record is not None:
            self._deliver(record.queue, CLOSED)

    def pages(self) -> list[dict[str, Any]]:
        with self._lock:
            return [record.listing() for record in self._pages.values()]

    def shown_projects(self) -> list[str]:
        with self._lock:
            return sorted({r.project for r in self._pages.values() if r.project is not None})

    # --- streams ---------------------------------------------------------------------------------

    def attach(self, page_id: str, queue: "asyncio.Queue[str | None]") -> list[str]:
        """Open a page's stream; a stream the page already had is ended.

        Returns the frames queued for the page while it had no stream, to be sent after ``hello``.
        """
        with self._lock:
            self.loop = asyncio.get_running_loop()
            record = self._record(page_id)
            old, record.queue = record.queue, queue
            queued = list(record.pending)
            record.pending.clear()
            self._cond.notify_all()
        self._deliver(old, CLOSED)
        return queued

    def detach(self, page_id: str, queue: "asyncio.Queue[str | None]") -> None:
        with self._lock:
            record = self._pages.get(page_id)
            if record is not None and record.queue is queue:
                record.queue = None
                record.last_seen = self._clock()

    def close(self) -> None:
        """End every stream; no new one is served afterwards."""
        with self._lock:
            self.closed = True
            queues = [r.queue for r in self._pages.values()]
            for request in self._requests.values():
                request.done.set()
            self._cond.notify_all()
        for queue in queues:
            self._deliver(queue, CLOSED)

    def _deliver(self, queue: "asyncio.Queue[str | None] | None", item: str | None) -> None:
        loop = self.loop
        if queue is None or loop is None or loop.is_closed():
            return
        try:
            loop.call_soon_threadsafe(queue.put_nowait, item)
        except RuntimeError:  # the loop closed meanwhile
            pass

    # --- events ----------------------------------------------------------------------------------

    def notify_config(self, project: str, current: str | None, origin: str | None = None) -> int:
        """Send a ``config`` event to each page showing ``project`` whose version is not ``current``.

        The ``origin`` page (the one whose save made ``current``) is recorded with it first, so it is
        not sent its own save. Each notified page is recorded at ``current``, so a change is sent
        once. Returns how many notified pages had unsaved edits.
        """
        targets: list[tuple[PageRecord, "asyncio.Queue[str | None] | None"]] = []
        unsaved = 0
        with self._lock:
            saver = self._pages.get(origin) if origin else None
            if saver is not None:
                saver.project, saver.version, saver.unsaved = project, current, False
            for record in self._pages.values():
                if record.project != project or record.version == current or record is saver:
                    continue
                record.version = current
                unsaved += record.unsaved
                targets.append((record, record.queue))
        body = {"project": project, "version": current, "origin": origin}
        for _, queue in targets:
            self._deliver(queue, frame("config", body))
        return unsaved

    def publish_result(self, project: str, study: str, run_id: str, origin: str | None = None) -> None:
        """Send a ``result`` event to each page showing ``project`` except ``origin``."""
        body = {"project": project, "study": study, "run_id": run_id, "origin": origin}
        with self._lock:
            queues = [r.queue for r in self._pages.values() if r.project == project and r.page_id != origin]
        for queue in queues:
            self._deliver(queue, frame("result", body))

    # --- UI requests -----------------------------------------------------------------------------

    def _wait_for_page(self, project: str, seconds: float) -> None:
        """Wait (at most ``seconds``) until a page showing ``project`` has an open stream."""
        deadline = time.monotonic() + min(max(seconds, 0.0), WAIT_FOR_PAGE_MAX)
        with self._cond:
            while not self.closed and not self.stopping():
                if any(r.project == project and r.queue is not None for r in self._pages.values()):
                    return
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return
                self._cond.wait(min(remaining, 0.25))

    def _await(self, request: UiRequest, timeout: float) -> None:
        deadline = time.monotonic() + timeout
        while not request.done.is_set() and not self.closed and not self.stopping():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            request.done.wait(min(remaining, 0.25))

    def send_action(
        self, project: str, action: dict[str, Any], delivery: str, wait_for_page: float | None = None,
        timeout: float = ACTION_WAIT,
    ) -> dict[str, Any]:
        """Send an action to the pages showing ``project`` and collect their answers (see ui-actions)."""
        if wait_for_page:
            with self._lock:
                shown = any(r.project == project for r in self._pages.values())
            if not shown:
                self._wait_for_page(project, float(wait_for_page))
        request_id = secrets.token_urlsafe(9)
        body = {"id": request_id, "project": project, **action}
        entries: dict[str, dict[str, Any]] = {}
        sends: list[tuple["asyncio.Queue[str | None] | None", str]] = []
        with self._lock:
            records = sorted((r for r in self._pages.values() if r.project == project), key=lambda r: r.page_id)
            open_records = [r for r in records if r.queue is not None]
            background = [r for r in records if r.queue is None]
            if delivery == "one":
                chosen = [max(open_records, key=lambda r: r.last_seen)] if open_records else []
            else:
                chosen = open_records
            text = frame("action", body)
            for record in chosen:
                sends.append((record.queue, text))
            if delivery == "all":
                for record in background:
                    record.pending.append(text)
                    entries[record.page_id] = {"page_id": record.page_id, "status": "queued",
                                               "message": "the page is in a background tab; it applies the action when shown"}
            elif not chosen:
                for record in background:
                    entries[record.page_id] = {"page_id": record.page_id, "status": "refused",
                                               "message": "the page is in a background tab"}
            request = UiRequest(request_id, "action", project, {r.page_id for r in chosen})
            if chosen:
                self._requests[request_id] = request
        try:
            for queue, text in sends:
                self._deliver(queue, text)
            if chosen:
                self._await(request, timeout)
            with self._lock:
                replies = dict(request.replies)
        finally:
            self._requests.pop(request_id, None)
        for page_id in request.targets:
            reply = replies.get(page_id)
            entry = {"page_id": page_id, "status": "no_answer", "message": "the page did not answer in time"}
            if reply is not None:
                entry = {"page_id": page_id, "status": reply.get("status", "error"), "message": reply.get("message")}
                if reply.get("tile") is not None:
                    entry["tile"] = reply["tile"]
            entries[page_id] = entry
        return {"id": request_id, "action": action.get("action"), "project": project,
                "pages": [entries[k] for k in sorted(entries)]}

    def request_state(self, project: str | None, timeout: float = ACTION_WAIT) -> dict[str, Any]:
        """Ask the open pages (of ``project``, or all) what they show; background pages are listed, not asked."""
        request_id = secrets.token_urlsafe(9)
        sends: list[tuple["asyncio.Queue[str | None] | None", str]] = []
        listing: list[PageRecord] = []
        with self._lock:
            for record in sorted(self._pages.values(), key=lambda r: r.page_id):
                if project is not None and record.project != project:
                    continue
                listing.append(record)
            opened = [r for r in listing if r.queue is not None]
            text = frame("state", {"id": request_id})
            sends = [(r.queue, text) for r in opened]
            request = UiRequest(request_id, "state", project, {r.page_id for r in opened})
            if opened:
                self._requests[request_id] = request
        try:
            for queue, text in sends:
                self._deliver(queue, text)
            if opened:
                self._await(request, timeout)
            with self._lock:
                replies = dict(request.replies)
        finally:
            self._requests.pop(request_id, None)
        pages = []
        for record in listing:
            connected = record.page_id in request.targets
            reply = replies.get(record.page_id)
            if not connected:
                status, view = "background", None
            elif reply is None:
                status, view = "no_answer", None
            else:
                status, view = reply.get("status", "error"), reply.get("view")
            pages.append({"page_id": record.page_id, "project": record.project, "connected": connected,
                          "status": status, "view": view})
        return {"pages": pages}

    def reply(self, request_id: str, page_id: str, body: dict[str, Any]) -> bool:
        """Store a page's answer to a request; False when the request is unknown, finished, or not for it."""
        with self._lock:
            request = self._requests.get(request_id)
            if request is None or request.done.is_set() or page_id not in request.targets:
                return False
            request.replies[page_id] = body
            if request.targets <= set(request.replies):
                request.done.set()
        return True

    # --- watching --------------------------------------------------------------------------------

    def check(self) -> None:
        """One watcher tick: compare each shown project's config with the pages' versions, drop old records."""
        for project in self.shown_projects():
            with self._order:
                try:
                    current = self._current_version(project)
                except Exception:
                    continue
                self.notify_config(project, current)
        now = self._clock()
        with self._lock:
            for page_id in [p for p, r in self._pages.items() if r.queue is None and now - r.last_seen > PAGE_EXPIRY]:
                del self._pages[page_id]
