"""In-memory results of UI tran and ac runs, and the private scratch directory their working files use.

Only the latest run of each study (project path, study id) is kept. A run's samples are parsed
from the raw file once and held as ``array('d')``; the raw file itself is deleted after reading.
"""

import cmath
import math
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
    """A kept ``tran`` run."""

    run_id: str
    times: array
    # (kind, lowercase name) -> (name, values)
    probes: dict[tuple[str, str], tuple[str, array]] = field(default_factory=dict)
    stem: str = ""  # <kebab-name>_<type> of the study when it ran
    type = "tran"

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


def unwrap_degrees(values: list[complex]) -> list[float]:
    """The phase of each value in degrees, unwrapped over the sequence.

    The first phase lies in (-180, 180]; each later one adds the multiple of 360 that keeps its
    step from the previous phase within 180 degrees.
    """
    result: list[float] = []
    for value in values:
        wrapped = math.degrees(cmath.phase(value))
        if wrapped == -180.0:
            wrapped = 180.0
        if result:
            wrapped += 360.0 * round((result[-1] - wrapped) / 360.0)
        result.append(wrapped)
    return result


@dataclass
class AcProbe:
    name: str
    re: array
    im: array
    magnitude: array
    phase: array  # unwrapped, degrees


@dataclass
class AcRun:
    """A kept ``ac`` run: the complex response of each probe, plus its magnitude and unwrapped phase."""

    run_id: str
    frequency: array
    probes: dict[tuple[str, str], AcProbe] = field(default_factory=dict)  # (kind, lowercase name)
    stem: str = ""
    variation: str = "dec"
    type = "ac"

    def probe(self, name: str, kind: str = "voltage") -> AcProbe:
        try:
            return self.probes[(check_kind(kind), name.lower())]
        except KeyError:
            raise RunNotFound(f"{kind.capitalize()} probe {probe_label(name, kind)!r} is not in run {self.run_id}.") from None

    def summary(self) -> dict[str, Any]:
        probes: dict[str, dict[str, Any]] = {kind: {} for kind in PROBE_KINDS}
        for (kind, _), probe in self.probes.items():
            probes[kind][probe.name] = {"min": min(probe.magnitude), "max": max(probe.magnitude)}
        return {
            "run_id": self.run_id,
            "f0": self.frequency[0],
            "f1": self.frequency[-1],
            "points": len(self.frequency),
            "variation": self.variation,
            "probes": probes,
        }

    def waveforms(
        self, traces: list[tuple[str, str]], f0: float, f1: float, width: int, log: bool
    ) -> dict[str, Any]:
        """Several traces' magnitude and phase, windowed and decimated on one shared frequency array."""
        found = [(self.probe(name, kind), kind) for name, kind in traces]
        series = [s for probe, _ in found for s in (probe.magnitude, probe.phase)]
        result = window_many(self.frequency, series, f0, f1, width, log)
        return {
            "run_id": self.run_id,
            "f0": f0,
            "f1": f1,
            "scale": "log" if log else "lin",
            "decimated": result.decimated,
            "points": result.points,
            "frequency": result.time,
            "traces": [
                {"probe": probe.name, "kind": kind, "magnitude": result.series[2 * i], "phase": result.series[2 * i + 1]}
                for i, (probe, kind) in enumerate(found)
            ],
        }

    def measure(self, name: str, frequencies: list[float], log: bool, kind: str = "voltage") -> dict[str, Any]:
        """Magnitude and unwrapped phase at each frequency, interpolated linearly in log10(f) or in f."""
        probe = self.probe(name, kind)
        if log:
            axis = [math.log10(f) for f in self.frequency] if self.frequency[0] > 0 else None
        else:
            axis = list(self.frequency)

        def at(f: float) -> dict[str, Any]:
            if axis is None or (log and f <= 0):
                return {"f": f, "magnitude": None, "phase": None}
            x = math.log10(f) if log else f
            return {"f": f, "magnitude": value_at(axis, probe.magnitude, x), "phase": value_at(axis, probe.phase, x)}

        return {"run_id": self.run_id, "probe": probe.name, "kind": kind, "values": [at(f) for f in frequencies]}

    def csv_name(self, traces: list[tuple[str, str]]) -> str:
        labels = [sanitize_probe_name(probe_label(self.probe(name, kind).name, kind)) for name, kind in traces]
        return f"{self.stem}_{'_'.join(labels)}.csv"

    def csv_rows(self, traces: list[tuple[str, str]], f0: float | None, f1: float | None) -> Iterator[str]:
        """The CSV text, header first: frequency, then re and im of each trace, for ``f0 <= f <= f1``."""
        found = [(self.probe(name, kind), kind) for name, kind in traces]
        header = ",".join(
            f"{_csv_field(probe_label(probe.name, kind) + '_re')},{_csv_field(probe_label(probe.name, kind) + '_im')}"
            for probe, kind in found
        )
        start = 0 if f0 is None else bisect_left(self.frequency, f0)
        stop = len(self.frequency) if f1 is None else bisect_right(self.frequency, f1)
        frequency = self.frequency

        def rows() -> Iterator[str]:
            yield f"frequency,{header}\r\n"
            chunk: list[str] = []
            for i in range(start, stop):
                fields = [repr(frequency[i])]
                for probe, _ in found:
                    fields += [repr(probe.re[i]), repr(probe.im[i])]
                chunk.append(",".join(fields) + "\r\n")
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
        self._latest: dict[tuple[str, str], Run | AcRun] = {}
        self._by_id: dict[str, Run | AcRun] = {}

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
        self._keep(key, run)
        return run

    def add_ac(
        self,
        key: tuple[str, str],
        run_id: str,
        frequencies: list[float],
        found: dict[str, dict[str, list[complex]]],
        stem: str = "",
        variation: str = "dec",
    ) -> AcRun:
        """Keep an AC run; ``found`` maps each kind and probe to its complex response."""
        if not frequencies:
            raise LookupError("The AC results contain no frequencies.")
        probes = {
            (kind, name.lower()): AcProbe(
                name,
                array("d", (v.real for v in values)),
                array("d", (v.imag for v in values)),
                array("d", (abs(v) for v in values)),
                array("d", unwrap_degrees(values)),
            )
            for kind, by_name in found.items()
            for name, values in by_name.items()
        }
        run = AcRun(run_id, array("d", frequencies), probes, stem=stem, variation=variation)
        self._keep(key, run)
        return run

    def _keep(self, key: tuple[str, str], run: "Run | AcRun") -> None:
        with self._lock:
            old = self._latest.pop(key, None)
            if old is not None:
                self._by_id.pop(old.run_id, None)
            self._latest[key] = run
            self._by_id[run.run_id] = run

    def get(self, run_id: str) -> "Run | AcRun":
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
