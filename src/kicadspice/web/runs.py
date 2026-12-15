"""In-memory results of UI tran and ac runs and sweeps, and the private scratch directory their files use.

Only the latest run of each study (project path, study id) is kept: a single run, or a sweep with
one run per point. A run's samples are parsed from the raw file once and held as ``array('d')``;
the raw file itself is deleted after reading. A sweep runs in a background thread and keeps its
data files (as ``kicadspice run --sweep`` writes them) in its own scratch directory.
"""
import copy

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


class StudyRunning(RuntimeError):
    """The study already has a run in progress."""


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


@dataclass
class SweepJob:
    """A sweep run in the background: its progress, its finished points and, once ended, its files."""

    sweep_id: str
    key: tuple[str, str]
    study: dict[str, Any]  # the study as it was when the run started
    total: int
    columns: list[str]
    directory: Path
    cancel: threading.Event = field(default_factory=threading.Event)
    results: list[dict[str, Any]] = field(default_factory=list)
    point_runs: list[str] = field(default_factory=list)
    state: str = "running"  # running, done, cancelled or error
    status: str = "running"  # running, ok or error
    error: str | None = None
    files: dict[str, Path] = field(default_factory=dict)
    thread: threading.Thread | None = None

    @property
    def failed(self) -> int:
        return sum(1 for entry in self.results if entry["status"] != "ok")

    def head(self) -> dict[str, Any]:
        """The run request's response for this sweep."""
        study = self.study
        return {"id": study["id"], "name": study["name"], "status": "running", "type": study["type"],
                "sweep": {"sweep_id": self.sweep_id, "total": self.total}}


@dataclass
class Latest:
    """A study's latest result: its run (none for an ``op`` result or a failure), the run request's
    response and the study as it ran. ``response`` is None until the response is recorded."""

    run: "Run | AcRun | SweepJob | None"
    response: dict[str, Any] | None = None
    study: dict[str, Any] | None = None


def _identity(run: "Run | AcRun | SweepJob | None") -> str | None:
    if isinstance(run, SweepJob):
        return run.sweep_id
    return None if run is None else run.run_id


class RunStore:
    """The latest result per study, findable by run id. Safe to use from several threads."""

    def __init__(self, scratch: Path) -> None:
        self.scratch = scratch
        self._lock = threading.Lock()
        self._latest: dict[tuple[str, str], Latest] = {}
        self._by_id: dict[str, Run | AcRun] = {}
        self._sweeps: dict[str, SweepJob] = {}
        self._running: dict[tuple[str, str], SweepJob] = {}

    def _drop(self, entry: Latest | None) -> None:
        """Forget a replaced result (caller holds the lock); a sweep's point runs and files go with it."""
        old = None if entry is None else entry.run
        if isinstance(old, SweepJob):
            self._sweeps.pop(old.sweep_id, None)
            for run_id in old.point_runs:
                self._by_id.pop(run_id, None)
            shutil.rmtree(old.directory, ignore_errors=True)
        elif old is not None:
            self._by_id.pop(old.run_id, None)

    def check_idle(self, key: tuple[str, str]) -> None:
        """Refuse when the study has a run in progress."""
        with self._lock:
            if key in self._running:
                raise StudyRunning(f"Study {key[1]!r} is still running; cancel it or wait for it to finish.")

    def discard(self, key: tuple[str, str]) -> None:
        with self._lock:
            self._drop(self._latest.pop(key, None))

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
        run = _make_run(run_id, times, found, stem)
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
        run = _make_ac_run(run_id, frequencies, found, stem, variation)
        self._keep(key, run)
        return run

    def _keep(self, key: tuple[str, str], run: "Run | AcRun") -> None:
        with self._lock:
            self._drop(self._latest.pop(key, None))
            self._latest[key] = Latest(run)
            self._by_id[run.run_id] = run

    # --- sweeps -----------------------------------------------------------------------------------

    def start_sweep(
        self, key: tuple[str, str], study: dict[str, Any], netlist_path: Path, simulator: dict[str, Any] | None = None
    ) -> SweepJob:
        """Start running a validated study's sweep in the background; it becomes the study's latest run."""
        from kicadspice import sweep  # imports pyarrow lazily, but keep the web import light

        study = copy.deepcopy(study)
        sweep_id = uuid.uuid4().hex
        job = SweepJob(sweep_id, key, study, sweep.point_count(study["sweep"]),
                       [sweep.column_name(t) for t in sweep.sweep_targets(study["sweep"])], self.scratch / f"sweep-{sweep_id}")
        with self._lock:
            if key in self._running:
                raise StudyRunning(f"Study {key[1]!r} is still running; cancel it or wait for it to finish.")
            self._drop(self._latest.pop(key, None))
            job.directory.mkdir(parents=True)
            self._latest[key] = Latest(job, job.head(), job.study)
            self._sweeps[sweep_id] = job
            self._running[key] = job
        job.thread = threading.Thread(target=self._run_sweep, args=(job, netlist_path, simulator),
                                      name=f"sweep-{sweep_id[:8]}", daemon=True)
        job.thread.start()
        return job

    def _run_sweep(self, job: SweepJob, netlist_path: Path, simulator: dict[str, Any] | None) -> None:
        from kicadspice import sweep

        study = job.study
        stem = study_file_stem(study)

        def on_point(point: "sweep.PointResult") -> None:
            entry: dict[str, Any] = {"point": point.point, "values": dict(zip(job.columns, point.values)),
                                     "status": point.status}
            if point.error is not None:
                entry["error"] = point.error
            run: Run | AcRun | None = None
            if point.status == "ok":
                if study["type"] == "op":
                    entry["probes"] = point.data
                else:
                    axis, found = point.data
                    try:
                        run = (_make_ac_run(uuid.uuid4().hex, axis, found, stem, study["analysis"]["variation"])
                               if study["type"] == "ac" else _make_run(uuid.uuid4().hex, axis, found, stem))
                    except LookupError as error:
                        entry.update(status="error", error=str(error))
                    else:
                        entry.update(run.summary())
            with self._lock:
                if run is not None and job.sweep_id in self._sweeps:
                    self._by_id[run.run_id] = run
                    job.point_runs.append(run.run_id)
                job.results.append(entry)

        try:
            result = sweep.run_sweep_study(netlist_path, study, job.directory, simulator, stem,
                                           on_point=on_point, should_stop=job.cancel.is_set)
        except Exception as error:  # noqa: BLE001 - the thread must record any failure
            result = {"status": "error", "error": f"{type(error).__name__}: {error}"}
        with self._lock:
            job.files = {kind: Path(path) for kind, path in result.get("sweep", {}).get("files", {}).items()}
            if "sweep" in result and job.results and all(e["status"] != "ok" for e in job.results):
                job.status, job.error = "error", "Every point of the sweep failed."
            else:
                job.status, job.error = result["status"], result.get("error")
            job.state = "error" if "sweep" not in result else "cancelled" if result.get("cancelled") else "done"
            if self._running.get(job.key) is job:
                del self._running[job.key]

    def sweep(self, sweep_id: str) -> SweepJob:
        with self._lock:
            job = self._sweeps.get(sweep_id)
        if job is None:
            raise RunNotFound(f"No sweep with id {sweep_id!r}; it may have been replaced by a newer run.")
        return job

    def progress(self, sweep_id: str, since: int = 0) -> dict[str, Any]:
        """A sweep's state and its finished points from index ``since``."""
        job = self.sweep(sweep_id)
        with self._lock:
            out: dict[str, Any] = {
                "sweep_id": job.sweep_id, "state": job.state, "status": job.status, "total": job.total,
                "done": len(job.results), "failed": job.failed, "results": copy.deepcopy(job.results[max(since, 0):]),
            }
            if job.error is not None:
                out["error"] = job.error
            if job.state == "cancelled":
                out["cancelled"] = True
        return out

    def cancel(self, sweep_id: str) -> dict[str, Any]:
        """Stop a sweep after its current point; nothing changes for one that has ended."""
        self.sweep(sweep_id).cancel.set()
        return self.progress(sweep_id)

    def sweep_file(self, sweep_id: str, kind: str) -> Path:
        """One of an ended sweep's data files: 'parquet', 'sidecar' or 'csv' (op only)."""
        job = self.sweep(sweep_id)
        with self._lock:
            ended = job.state != "running"
            path = job.files.get(kind)
        if not ended:
            raise RunNotFound(f"Sweep {sweep_id!r} is still running; its files are written when it ends.")
        if path is None or not path.is_file():
            raise RunNotFound(f"Sweep {sweep_id!r} has no {kind!r} file.")
        return path

    # --- latest results ----------------------------------------------------------------------------

    def record(self, key: tuple[str, str], response: dict[str, Any], study: dict[str, Any]) -> bool:
        """Keep the run request's response and the study as it ran with the study's latest result.

        A response naming a run (``run_id``) or sweep (``sweep.sweep_id``) is kept only while that run
        is still the latest, so a newer run is never overwritten. Any other response (an ``op``
        result, a failure) replaces the study's latest result. Returns whether it was kept.
        """
        sweep = response.get("sweep")
        ident = response.get("run_id") or (sweep.get("sweep_id") if isinstance(sweep, dict) else None)
        with self._lock:
            if ident is not None:
                entry = self._latest.get(key)
                if entry is None or _identity(entry.run) != ident:
                    return False
                entry.response, entry.study = copy.deepcopy(response), copy.deepcopy(study)
            else:
                self._drop(self._latest.pop(key, None))
                self._latest[key] = Latest(None, copy.deepcopy(response), copy.deepcopy(study))
        return True

    def results(self, project: str) -> dict[str, dict[str, Any]]:
        """The project's latest results by study id: ``{"result", "study", "state"?}`` (state for sweeps)."""
        out: dict[str, dict[str, Any]] = {}
        with self._lock:
            for (owner, study_id), entry in self._latest.items():
                if owner != project or entry.response is None:
                    continue
                item: dict[str, Any] = {"result": copy.deepcopy(entry.response), "study": copy.deepcopy(entry.study)}
                if isinstance(entry.run, SweepJob):
                    item["state"] = entry.run.state
                out[study_id] = item
        return out

    def get(self, run_id: str) -> "Run | AcRun":
        with self._lock:
            run = self._by_id.get(run_id)
        if run is None:
            raise RunNotFound(f"No run with id {run_id!r}; it may have been replaced by a newer run.")
        return run

    def close(self, timeout: float = 10.0) -> None:
        """Cancel running sweeps (each stops after its current point), then forget every run."""
        with self._lock:
            jobs = list(self._running.values())
        for job in jobs:
            job.cancel.set()
        for job in jobs:
            if job.thread is not None:
                job.thread.join(timeout)
        with self._lock:
            self._latest.clear()
            self._by_id.clear()
            self._sweeps.clear()
            self._running.clear()
        shutil.rmtree(self.scratch, ignore_errors=True)


def _make_run(run_id: str, times: list[float], found: dict[str, dict[str, list[float]]], stem: str = "") -> Run:
    if not times:
        raise LookupError("The transient results contain no time samples.")
    probes = {
        (kind, name.lower()): (name, array("d", values))
        for kind, by_name in found.items()
        for name, values in by_name.items()
    }
    return Run(run_id, array("d", times), probes, stem=stem)


def _make_ac_run(
    run_id: str, frequencies: list[float], found: dict[str, dict[str, list[complex]]], stem: str = "", variation: str = "dec"
) -> AcRun:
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
    return AcRun(run_id, array("d", frequencies), probes, stem=stem, variation=variation)
