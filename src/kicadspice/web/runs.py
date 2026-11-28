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

from kicadspice.cli import PROBE_KINDS, sanitize_probe_name, study_file_stem
from kicadspice.currents import label
from kicadspice.measure import gate_stats, value_at
from kicadspice.waveform import Window, window, window_many


class RunNotFound(LookupError):
    """No kept run has this id, or the run did not record this probe."""


class InvalidKind(ValueError):
    """A probe kind other than 'voltage' or 'current'."""


def check_kind(kind: str) -> str:
    if kind not in PROBE_KINDS:
        raise InvalidKind(f"Unknown probe kind {kind!r}; use 'voltage' or 'current'.")
    return kind


def probe_label(name: str, kind: str) -> str:
    """How a probe is shown and named in files: the net, or ``I(<entry>)``."""
    return label(name) if kind == "current" else name


@dataclass
class Run:
    run_id: str
    times: array
    # (kind, lowercase name) -> (name, values)
    probes: dict[tuple[str, str], tuple[str, array]] = field(default_factory=dict)
    stem: str = ""  # <kebab-name>_<type> of the study when it ran

    def probe(self, name: str, kind: str = "voltage") -> tuple[str, array]:
        try:
            return self.probes[(check_kind(kind), name.lower())]
        except KeyError:
            raise RunNotFound(f"{kind.capitalize()} probe {probe_label(name, kind)!r} is not in run {self.run_id}.") from None

    def summary(self) -> dict[str, Any]:
        probes: dict[str, dict[str, Any]] = {kind: {} for kind in PROBE_KINDS}
        for (kind, _), (name, values) in self.probes.items():
            probes[kind][name] = {"min": min(values), "max": max(values)}
        return {
            "run_id": self.run_id,
            "t0": self.times[0],
            "t1": self.times[-1],
            "points": len(self.times),
            "probes": probes,
        }

    def waveform(self, name: str, t0: float | None, t1: float | None, width: int, kind: str = "voltage") -> dict[str, Any]:
        probe, values = self.probe(name, kind)
        start = self.times[0] if t0 is None else t0
        stop = self.times[-1] if t1 is None else t1
        result: Window = window(self.times, values, start, stop, width)
        return {
            "run_id": self.run_id,
            "probe": probe,
            "kind": kind,
            "t0": start,
            "t1": stop,
            "decimated": result.decimated,
            "points": result.points,
            "time": result.time,
            "values": result.values,
        }

    def waveforms(self, traces: list[tuple[str, str]], t0: float | None, t1: float | None, width: int) -> dict[str, Any]:
        """Several ``(probe, kind)`` traces windowed and decimated on one shared time array."""
        found = [(self.probe(name, kind), kind) for name, kind in traces]
        start = self.times[0] if t0 is None else t0
        stop = self.times[-1] if t1 is None else t1
        result = window_many(self.times, [values for (_, values), _ in found], start, stop, width)
        return {
            "run_id": self.run_id,
            "t0": start,
            "t1": stop,
            "decimated": result.decimated,
            "points": result.points,
            "time": result.time,
            "traces": [
                {"probe": probe, "kind": kind, "values": values}
                for ((probe, _), kind), values in zip(found, result.series)
            ],
        }

    def measure(
        self, name: str, times: list[float], gate: tuple[float, float] | None, kind: str = "voltage"
    ) -> dict[str, Any]:
        """Interpolated values at ``times`` and, when a gate is given, its statistics."""
        probe, values = self.probe(name, kind)
        stats = None
        if gate is not None:
            stats = gate_stats(self.times, values, *gate)._asdict()
        return {
            "run_id": self.run_id,
            "probe": probe,
            "kind": kind,
            "values": [{"t": t, "value": value_at(self.times, values, t)} for t in times],
            "gate": stats,
            "markers": [],
        }

    def csv_name(self, traces: list[tuple[str, str]]) -> str:
        """``<stem>_<sanitized probe>[_<sanitized probe>...].csv`` for ``(probe, kind)`` traces."""
        labels = [sanitize_probe_name(probe_label(self.probe(name, kind)[0], kind)) for name, kind in traces]
        return f"{self.stem}_{'_'.join(labels)}.csv"

    def csv_rows(self, traces: list[tuple[str, str]], t0: float | None, t1: float | None) -> Iterator[str]:
        """The CSV text, header first, of the samples with ``t0 <= time <= t1``, one column per trace."""
        found = [(self.probe(name, kind), kind) for name, kind in traces]
        header = ",".join(_csv_field(probe_label(probe, kind)) for (probe, _), kind in found)
        columns = [values for (_, values), _ in found]
        start = 0 if t0 is None else bisect_left(self.times, t0)
        stop = len(self.times) if t1 is None else bisect_right(self.times, t1)
        times = self.times

        def rows() -> Iterator[str]:
            yield f"time,{header}\r\n"
            chunk: list[str] = []
            for i in range(start, stop):
                chunk.append(",".join([repr(times[i]), *(repr(values[i]) for values in columns)]) + "\r\n")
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

    def add(
        self, key: tuple[str, str], run_id: str, times: list[float], found: dict[str, dict[str, list[float]]], stem: str = ""
    ) -> Run:
        """Keep a run; ``found`` is ``{"voltage": {net: values}, "current": {entry: values}}``.

        ``stem`` is ``study_file_stem`` of the study, used in the CSV download name.
        """
        if not times:
            raise LookupError("The transient results contain no time samples.")
        probes = {
            (kind, name.lower()): (name, array("d", values))
            for kind, by_name in found.items()
            for name, values in by_name.items()
        }
        run = Run(run_id, array("d", times), probes, stem=stem)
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
