"""In-memory results of UI tran runs, and the private scratch directory their working files use.

Only the latest run of each study (project path, study id) is kept. A run's samples are parsed
from the raw file once and held as ``array('d')``; the raw file itself is deleted after reading.
"""

import shutil
import tempfile
import threading
import uuid
from array import array
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from kicadspice.waveform import Window, window


class RunNotFound(LookupError):
    """No kept run has this id, or the run did not record this probe."""


@dataclass
class Run:
    run_id: str
    times: array
    probes: dict[str, tuple[str, array]] = field(default_factory=dict)  # lowercase name -> (name, values)

    def probe(self, name: str) -> tuple[str, array]:
        try:
            return self.probes[name.lower()]
        except KeyError:
            raise RunNotFound(f"Probe {name!r} is not in run {self.run_id}.") from None

    def summary(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "t0": self.times[0],
            "t1": self.times[-1],
            "points": len(self.times),
            "probes": {name: {"min": min(values), "max": max(values)} for name, values in self.probes.values()},
        }

    def waveform(self, name: str, t0: float | None, t1: float | None, width: int) -> dict[str, Any]:
        probe, values = self.probe(name)
        start = self.times[0] if t0 is None else t0
        stop = self.times[-1] if t1 is None else t1
        result: Window = window(self.times, values, start, stop, width)
        return {
            "run_id": self.run_id,
            "probe": probe,
            "t0": start,
            "t1": stop,
            "decimated": result.decimated,
            "points": result.points,
            "time": result.time,
            "values": result.values,
        }


def create_scratch(root: Path) -> Path:
    """A new private directory for run files; refuses one inside ``root``."""
    scratch = Path(tempfile.mkdtemp(prefix="kicadspice-")).resolve()
    if scratch.is_relative_to(Path(root).resolve()):
        shutil.rmtree(scratch, ignore_errors=True)
        raise RuntimeError(f"The scratch directory {scratch} would be inside the project root; set TMPDIR elsewhere.")
    return scratch


class RunStore:
    """The latest run per study, findable by run id. Safe to use from several threads."""

    def __init__(self, scratch: Path) -> None:
        self.scratch = scratch
        self._lock = threading.Lock()
        self._latest: dict[tuple[str, str], Run] = {}
        self._by_id: dict[str, Run] = {}

    def discard(self, key: tuple[str, str]) -> None:
        with self._lock:
            old = self._latest.pop(key, None)
            if old is not None:
                self._by_id.pop(old.run_id, None)

    def new_run_id(self) -> str:
        return uuid.uuid4().hex

    def work_dir(self, run_id: str) -> Path:
        path = self.scratch / run_id
        path.mkdir(parents=True)
        return path

    def add(self, key: tuple[str, str], run_id: str, times: list[float], voltages: dict[str, list[float]]) -> Run:
        if not times:
            raise LookupError("The transient results contain no time samples.")
        run = Run(run_id, array("d", times), {name.lower(): (name, array("d", values)) for name, values in voltages.items()})
        with self._lock:
            old = self._latest.pop(key, None)
            if old is not None:
                self._by_id.pop(old.run_id, None)
            self._latest[key] = run
            self._by_id[run_id] = run
        return run

    def get(self, run_id: str) -> Run:
        with self._lock:
            run = self._by_id.get(run_id)
        if run is None:
            raise RunNotFound(f"No run with id {run_id!r}; it may have been replaced by a newer run.")
        return run

    def close(self) -> None:
        with self._lock:
            self._latest.clear()
            self._by_id.clear()
        shutil.rmtree(self.scratch, ignore_errors=True)
