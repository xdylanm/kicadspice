"""The web server's background kicad-cli check (issue #115)."""

import threading

from spiceanalyst.kicad import CHECKING
from spiceanalyst.web.cli_status import KicadCliMonitor

AVAILABLE = {"available": True, "version": "10.0.9"}
MISSING = {"available": False, "reason": "kicad-cli was not found"}
TIMED_OUT = {"available": False, "checking": True, "reason": CHECKING}


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class Check:
    """A check whose answers the test releases one at a time; counts the calls."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = 0
        self.release = threading.Event()
        self.entered = threading.Event()

    def __call__(self):
        self.calls += 1
        self.entered.set()
        assert self.release.wait(5), "the test never released the check"
        self.release.clear()
        return self.answers.pop(0)

    def finish(self, monitor: KicadCliMonitor) -> None:
        """Let the running check answer and wait until the monitor has taken it."""
        done = monitor.start()
        assert self.entered.wait(5)
        self.entered.clear()
        self.release.set()
        assert done.wait(5)


def test_checking_until_the_first_check_answers():
    check = Check(AVAILABLE)
    monitor = KicadCliMonitor(check, ttl=60, grace=0.05, clock=Clock())
    assert monitor.status() == {"available": False, "checking": True, "reason": CHECKING}
    check.finish(monitor)
    assert monitor.status() == AVAILABLE and check.calls == 1


def test_a_fast_check_answers_the_first_request():
    monitor = KicadCliMonitor(lambda: AVAILABLE, ttl=60, grace=2, clock=Clock())
    assert monitor.status() == AVAILABLE


def test_concurrent_requests_start_one_check():
    check = Check(AVAILABLE)
    monitor = KicadCliMonitor(check, ttl=60, grace=0.05, clock=Clock())
    monitor.start()
    assert check.entered.wait(5)
    results = []
    threads = [threading.Thread(target=lambda: results.append(monitor.status())) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(5)
    assert results == [monitor.status()] * 8 and results[0]["checking"] and check.calls == 1
    check.finish(monitor)
    assert monitor.status() == AVAILABLE and check.calls == 1


def test_a_timeout_is_not_cached_and_the_next_request_checks_again():
    check = Check(TIMED_OUT, AVAILABLE)
    monitor = KicadCliMonitor(check, ttl=60, grace=0.05, clock=Clock())
    monitor.start()
    check.finish(monitor)
    assert monitor.status()["checking"] is True  # starts the second check
    assert check.entered.wait(5) and check.calls == 2
    check.finish(monitor)
    assert monitor.status() == AVAILABLE


def test_unavailable_is_cached_for_the_ttl():
    clock = Clock()
    check = Check(MISSING, AVAILABLE)
    monitor = KicadCliMonitor(check, ttl=60, grace=0.05, clock=clock)
    monitor.start()
    check.finish(monitor)
    assert monitor.status() == MISSING
    clock.now += 59
    assert monitor.status() == MISSING and check.calls == 1
    clock.now += 2
    assert monitor.status() == MISSING  # stale answer returned at once while re-checking
    check.finish(monitor)
    assert check.calls == 2 and monitor.status() == AVAILABLE


def test_a_timeout_keeps_an_earlier_available_answer():
    clock = Clock()
    check = Check(AVAILABLE, TIMED_OUT, AVAILABLE)
    monitor = KicadCliMonitor(check, ttl=60, grace=0.05, clock=clock)
    monitor.start()
    check.finish(monitor)
    clock.now += 61
    assert monitor.status() == AVAILABLE
    check.finish(monitor)  # the re-check timed out
    assert monitor.status() == AVAILABLE  # still aged: checks again
    check.finish(monitor)
    assert check.calls == 3


def test_record_available_while_checking():
    check = Check(TIMED_OUT, {"available": True, "version": "9.9.9"})
    monitor = KicadCliMonitor(check, ttl=60, grace=0.05, clock=Clock())
    monitor.start()
    monitor.record_available()
    assert monitor.status() == {"available": True, "version": ""}
    check.finish(monitor)  # the first check times out: the export's answer stands
    assert monitor.status() == {"available": True, "version": ""}  # aged: fetches the version
    check.finish(monitor)
    assert monitor.status() == {"available": True, "version": "9.9.9"}


def test_record_available_keeps_a_known_version():
    monitor = KicadCliMonitor(lambda: AVAILABLE, ttl=60, grace=2, clock=Clock())
    assert monitor.status() == AVAILABLE
    monitor.record_available()
    assert monitor.status() == AVAILABLE


def test_record_unavailable():
    monitor = KicadCliMonitor(lambda: AVAILABLE, ttl=60, grace=2, clock=Clock())
    assert monitor.status() == AVAILABLE
    monitor.record_unavailable("gone")
    assert monitor.status() == {"available": False, "reason": "gone"}


def test_only_requests_right_after_a_check_starts_wait():
    import time

    check = Check(AVAILABLE)
    monitor = KicadCliMonitor(check, ttl=60, grace=0.3, clock=Clock())
    began = time.monotonic()
    assert monitor.status()["checking"] is True
    assert 0.2 <= time.monotonic() - began < 2
    began = time.monotonic()
    assert monitor.status()["checking"] is True  # the grace has passed: answers at once
    assert time.monotonic() - began < 0.5
    check.finish(monitor)
