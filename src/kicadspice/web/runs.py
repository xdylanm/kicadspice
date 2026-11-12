"""In-memory results of UI tran runs, and the private scratch directory their working files use.

Only the latest run of each study (project path, study id) is kept. A run's samples are parsed
from the raw file once and held as ``array('d')``; the raw file itself is deleted after reading.
"""

import shutil
import tempfile
import threading
import uuid
from array import array
from bisect import bisect_left, bisect_right
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from kicadspice.cli import sanitize_probe_name
from kicadspice.measure import gate_stats, value_at
from kicadspice.waveform import Window, window


class RunNotFound(LookupError):
    """No kept run has this id, or the run did not record this probe."""


@dataclass
class Run:
    run_id: str
    times: array
    probes: dict[str, tuple[str, array]] = field(default_factory=dict)  # lowercase name -> (name, values)
    study: str = ""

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

    def measure(self, name: str, times: list[float], gate: tuple[float, float] | None) -> dict[str, Any]:
        """Interpolated values at ``times`` and, when a gate is given, its statistics."""
        probe, values = self.probe(name)
        stats = None
        if gate is not None:
            stats = gate_stats(self.times, values, *gate)._asdict()
        return {
            "run_id": self.run_id,
            "probe": probe,
            "values": [{"t": t, "value": value_at(self.times, values, t)} for t in times],
            "gate": stats,
            "markers": [],
        }

    def csv_name(self, name: str) -> str:
        probe, _ = self.probe(name)
        return f"{sanitize_probe_name(self.study)}.{sanitize_probe_name(probe)}.csv"

    def csv_rows(self, name: str, t0: float | None, t1: float | None) -> Iterator[str]:
        """The CSV text, header first, of the samples with ``t0 <= time <= t1``."""
        probe, values = self.probe(name)
        start = 0 if t0 is None else bisect_left(self.times, t0)
        stop = len(self.times) if t1 is None else bisect_right(self.times, t1)
        times = self.times

        def rows() -> Iterator[str]:
            yield f"time,{_csv_field(probe)}\r\n"
            chunk: list[str] = []
            for i in range(start, stop):
                chunk.append(f"{times[i]!r},{values[i]!r}\r\n")
                if len(chunk) == 4096:
                    yield "".join(chunk)
                    chunk.clear()
            if chunk:
                yield "".join(chunk)

        return rows()


def _csv_field(text: str) -> str:
    """Quote a CSV field the way ``csv.writer`` does by default."""
    if any(c in text for c in ',"\r\n'):
        return '"' + text.replace('"', '""') + '"'
    return text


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
        probes = {name.lower(): (name, array("d", values)) for name, values in voltages.items()}
        run = Run(run_id, array("d", times), probes, study=key[1])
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
