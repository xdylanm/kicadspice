"""Whether kicad-cli is available, learned in the background so status requests stay cheap.

``kicad-cli version`` can take many seconds the first time (a KiCad AppImage unpacks itself), so the
server never runs it inside a request. ``KicadCliMonitor`` runs it in one background thread at a
time and keeps the last *definitive* answer (available, or unavailable because kicad-cli can't be
found, started or exits with an error) for ``ttl`` seconds. A check that times out is not an answer:
the state stays "checking" (or the earlier "available") and the next request starts a new check.
"""

import threading
import time
from collections.abc import Callable
from typing import Any

from spiceanalyst.kicad import CHECKING

Info = dict[str, Any]


def checking() -> Info:
    return {"available": False, "checking": True, "reason": CHECKING}


class KicadCliMonitor:
    """Background ``kicad-cli version`` checks; see the module docstring.

    ``check`` returns a ``kicad_cli_info`` answer. While no answer is known yet, ``status()`` waits for
    the running check until ``grace`` seconds after it started, so a fast kicad-cli answers the first
    request; later polls during a slow check return at once.
    """

    def __init__(
        self,
        check: Callable[[], Info],
        ttl: float = 60.0,
        grace: float = 1.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._check = check
        self._ttl = ttl
        self._grace = grace
        self._clock = clock
        self._lock = threading.Lock()
        self._info: Info | None = None  # the last definitive answer
        self._at = 0.0  # when it was taken
        self._done: threading.Event | None = None  # set when the running check ends; None when idle
        # The grace wait is real time (an Event.wait), so it uses time.monotonic(); the TTL uses the
        # injected clock so tests can age answers without sleeping.
        self._started = 0.0  # time.monotonic() when the running check started

    def start(self) -> threading.Event:
        """Start a check unless one is running; returns the running check's done event."""
        with self._lock:
            return self._start_locked()

    def _start_locked(self) -> threading.Event:
        if self._done is None:
            self._done = threading.Event()
            self._started = time.monotonic()
            threading.Thread(target=self._run, args=(self._done,), daemon=True, name="kicad-cli-check").start()
        return self._done

    def _run(self, done: threading.Event) -> None:
        try:
            info = self._check()
        except Exception as error:  # a broken check must not leave the monitor "running" forever
            info = {"available": False, "reason": f"kicad-cli could not be checked: {error}"}
        with self._lock:
            if not info.get("checking"):
                self._info, self._at = info, self._clock()
            # A timeout keeps an earlier "available" (still aged, so the next request re-checks) or
            # leaves no answer, so status() reports checking and starts a new check.
            self._done = None
        done.set()

    def status(self) -> Info:
        """The current answer: available, unavailable, or checking. Waits at most ``grace`` after a check starts."""
        with self._lock:
            info = self._info
            if info is not None:
                if self._clock() - self._at > self._ttl:
                    self._start_locked()  # stale while revalidating
                return dict(info)
            done = self._start_locked()
            wait = self._started + self._grace - time.monotonic()
        if wait > 0:
            done.wait(wait)
        with self._lock:
            return dict(self._info) if self._info is not None else checking()

    def record_available(self) -> None:
        """An export just ran kicad-cli successfully."""
        with self._lock:
            if self._info is not None and self._info.get("available"):
                return
            # The version is unknown: record it as old, so the next status request fetches it.
            self._info, self._at = {"available": True, "version": ""}, self._clock() - self._ttl - 1

    def record_unavailable(self, reason: str) -> None:
        """An export could not find or start kicad-cli."""
        with self._lock:
            self._info, self._at = {"available": False, "reason": reason}, self._clock()
