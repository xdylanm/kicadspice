"""Live updates: the open pages, their event streams, and detection of config changes.

``EventHub`` keeps one record per open page (the project it shows, the config version it holds,
whether it has unsaved edits, and its stream's queue). Config changes and new results are sent to
the pages that show the project. Publishing may happen on any thread; delivery to a stream's queue
goes through the event loop that serves the streams.
"""

import asyncio
import json
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

PAGE_ID = re.compile(r"[0-9A-Za-z_-]{8,64}")
PAGE_EXPIRY = 300.0  # seconds a page with no stream and no report is kept
CLOSED = None  # queued to end a stream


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

    def listing(self) -> dict[str, Any]:
        return {"page_id": self.page_id, "project": self.project, "version": self.version,
                "unsaved": self.unsaved, "connected": self.queue is not None}


class EventHub:
    """Page records, and the rules that decide which page is sent which event.

    ``current_version(project)`` returns a project's config version (None when the file is gone) and
    may raise for a project that cannot be checked; such a project is skipped.
    """

    def __init__(self, current_version: Callable[[str], str | None], clock: Callable[[], float] = time.monotonic) -> None:
        self._current_version = current_version
        self._clock = clock
        self._lock = threading.Lock()
        # Held while a version is read and the pages are compared with it, so a save (which writes, then
        # notifies) and the watcher or a page report cannot interleave and send an old version.
        self._order = threading.RLock()
        self._pages: dict[str, PageRecord] = {}
        self.loop: asyncio.AbstractEventLoop | None = None
        self.closed = False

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

    def attach(self, page_id: str, queue: "asyncio.Queue[str | None]") -> None:
        """Open a page's stream; a stream the page already had is ended."""
        with self._lock:
            self.loop = asyncio.get_running_loop()
            record = self._record(page_id)
            old, record.queue = record.queue, queue
        self._deliver(old, CLOSED)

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
