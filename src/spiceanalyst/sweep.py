"""Parameter sweeps: run one study at every point of a ``sweep`` and write the results as one table.

A sweep is a list of axes combined as an outer product (first axis outermost). Each point is a
separate run of the study's usual pipeline on its own edited copy of the netlist; the per-point
edits are ordinary one-key ``parameters`` entries, so netlistmod remains the only thing that
edits the netlist.
"""

from __future__ import annotations

import csv
import itertools
import json
import math
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from netlistmod import Netlist

from spiceanalyst import currents as current_probes
from spiceanalyst.cli import (
    STUDY_ERRORS,
    ConfigError,
    _apply_parameter,
    load_study_netlist,
    probe_lists,
    run_operating_point,
    sanitize_probe_name,
    simulate_ac,
    simulate_transient,
    spice_number,
    has_active_sweep,
    study_file_stem,
)
from spiceanalyst.config_format import SWEEP_AXIS_KEYS, check_keys
from spiceanalyst.harness import netlistmod_ready
from spiceanalyst.oserrors import describe_output_error

POINT_LIMIT = 100
RESERVED_COLUMNS = ("point", "time", "frequency")
VALUE_FORMS = ("step", "num", "values")
SCALES = ("lin", "log")
REF_FIELDS = ("value", "dc", "ac")
# Each target form: its required keys (``name`` is optional on every form).
TARGET_FORMS = (
    frozenset({"param"}),
    frozenset({"model", "param"}),
    frozenset({"ref", "field"}),
    frozenset({"ref", "param"}),
)
STEP_TOLERANCE = 1e-9


# --- validation ---------------------------------------------------------------------------------


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _is_value_item(value: Any) -> bool:
    """A ``values`` item: a JSON number, or a non-empty single-line string."""
    if _is_number(value):
        return True
    return isinstance(value, str) and bool(value.strip()) and "\n" not in value and "\r" not in value


def _target_problem(target: Any) -> str | None:
    if not isinstance(target, dict):
        return f"has a target {target!r} that must be an object"
    keys = set(target) - {"name", "label"}
    if frozenset(keys) not in TARGET_FORMS:
        return (
            f"has a target {target!r} that is not one of the target forms: {{\"param\"}}, {{\"model\", \"param\"}}, "
            "{\"ref\", \"field\"} or {\"ref\", \"param\"} (each with an optional \"name\" and \"label\")"
        )
    for key in keys:
        if not isinstance(target[key], str) or not target[key].strip():
            return f"has a target {target!r} whose '{key}' must be a non-empty string"
    if "field" in target and target["field"] not in REF_FIELDS:
        return f"has a target {target!r} whose 'field' must be 'value', 'dc' or 'ac'"
    if "name" in target and (not isinstance(target["name"], str) or not target["name"].strip()):
        return f"has a target {target!r} whose 'name' must be a non-empty string"
    if "label" in target and (
        not isinstance(target["label"], str) or not _is_value_item(target["label"])
    ):
        return f"has a target {target!r} whose 'label' must be a non-empty single-line string"
    return None


def column_name(target: dict[str, Any]) -> str:
    """A validated target's output column name: its ``name``, or one derived from what it sets."""
    if "name" in target:
        return target["name"]
    if "model" in target:
        return f"{target['model']}.{target['param']}"
    if "ref" not in target:
        return target["param"]
    if "param" in target:
        return f"{target['ref']}.{target['param']}"
    if target["field"] == "value":
        return target["ref"]
    return f"{target['ref']}.{target['field']}"


def display_name(target: dict[str, Any]) -> str:
    """A validated target's display name: its trimmed ``label``, or its column name."""
    if "label" in target:
        return target["label"].strip()
    return column_name(target)


def _range_number(axis: dict[str, Any], key: str) -> tuple[float | None, str | None]:
    value = axis[key]
    if _is_number(value):
        return float(value), None
    if isinstance(value, str):
        number = spice_number(value)
        if number is not None and math.isfinite(number):
            return number, None
    return None, f"has a '{key}' {value!r} that must be a number or a single SPICE number such as \"10k\""


def _axis_problem(axis: Any) -> str | None:
    """Why one axis can't be used, or None when it is fine."""
    if not isinstance(axis, dict):
        return "must be an object"
    targets = axis.get("targets")
    if not isinstance(targets, list) or not targets:
        return "needs a non-empty 'targets' list"
    for target in targets:
        if problem := _target_problem(target):
            return problem
    if "enabled" in axis and not isinstance(axis["enabled"], bool):
        return f"has an 'enabled' {axis['enabled']!r} that must be true or false"
    forms = [form for form in VALUE_FORMS if form in axis]
    if len(forms) != 1:
        found = f" (it has {', '.join(repr(f) for f in forms)})" if forms else ""
        return f"needs exactly one of 'step', 'num' or 'values'{found}"
    form = forms[0]
    if "scale" in axis and form != "num":
        return "has a 'scale', which only applies with 'num'"
    if form == "values":
        if "start" in axis or "stop" in axis:
            return "takes 'start' and 'stop' only with 'step' or 'num', not with 'values'"
        return _values_problem(axis["values"], len(targets))
    if len(targets) > 1:
        return "has several targets, so it needs 'values' (one list per point); 'step' and 'num' ranges need exactly one target"
    if "start" not in axis or "stop" not in axis:
        return f"needs both 'start' and 'stop' with '{form}'"
    start, problem = _range_number(axis, "start")
    if problem:
        return problem
    stop, problem = _range_number(axis, "stop")
    if problem:
        return problem
    if form == "step":
        step, problem = _range_number(axis, "step")
        if problem:
            return problem
        if step == 0:
            return "has a 'step' of zero"
        if (stop - start) * step < 0:
            return f"has a 'step' {axis['step']!r} that points away from 'stop' {axis['stop']!r}"
        return None
    num = axis["num"]
    if isinstance(num, bool) or not isinstance(num, int) or num < 2:
        return f"has a 'num' {num!r} that must be a whole number of at least 2"
    scale = axis.get("scale", "lin")
    if scale not in SCALES:
        return f"has a 'scale' {scale!r} that must be 'lin' or 'log'"
    if scale == "log" and (start == 0 or stop == 0 or (start < 0) != (stop < 0)):
        return "has a 'log' range whose 'start' and 'stop' must both be nonzero with the same sign"
    return None


def _values_problem(values: Any, target_count: int) -> str | None:
    if not isinstance(values, list) or not values:
        return "needs a non-empty 'values' list"
    for item in values:
        if target_count == 1:
            if not _is_value_item(item):
                return f"has a 'values' item {item!r} that must be a number or a non-empty single-line string"
            continue
        if not isinstance(item, list) or len(item) != target_count:
            return f"has a 'values' item {item!r} that must be a list of {target_count} values, one per target"
        for value in item:
            if not _is_value_item(value):
                return f"has a 'values' item {item!r} holding {value!r}, which must be a number or a non-empty single-line string"
    return None


def probe_columns(study: dict[str, Any]) -> list[str]:
    """The probe columns of a validated study's sweep table, in order (``_re``/``_im`` pairs for ``ac``)."""
    voltages, currents = probe_lists(study)
    labels = voltages + [current_probes.label(entry) for entry in currents]
    if study["type"] == "ac":
        return [f"{label}_{part}" for label in labels for part in ("re", "im")]
    return labels


def validate_sweep(label: str, study: dict[str, Any]) -> None:
    """Validate a study's ``sweep`` (its probes and type already validated); raise ConfigError naming the study."""
    sweep = study["sweep"]
    if not isinstance(sweep, list) or not sweep:
        raise ConfigError(f"Study {label!r} has a 'sweep' that must be a non-empty list of axes.")
    for index, axis in enumerate(sweep):
        if isinstance(axis, dict):
            check_keys(f"Study {label!r}", axis, SWEEP_AXIS_KEYS, f"sweep[{index}]")
        if problem := _axis_problem(axis):
            raise ConfigError(f"Study {label!r} has an invalid 'sweep' axis at index {index}: the axis {problem}.")
    seen: set[str] = set()
    probes = set(probe_columns(study))
    for axis in sweep:
        for target in axis["targets"]:
            name = column_name(target)
            if name in RESERVED_COLUMNS:
                raise ConfigError(
                    f"Study {label!r} has a sweep column named {name!r}, which is reserved "
                    "('point', 'time' and 'frequency' are output columns); give the target another 'name'."
                )
            if name in seen:
                raise ConfigError(
                    f"Study {label!r} has two sweep targets with the column name {name!r}; give one of them a different 'name'."
                )
            if name in probes:
                raise ConfigError(
                    f"Study {label!r} has a sweep column named {name!r}, the same as a probe column; give the target another 'name'."
                )
            seen.add(name)


# --- expansion ----------------------------------------------------------------------------------


def format_generated(value: float) -> str:
    """A generated value as netlist text: a decimal with up to 12 significant digits."""
    text = "%.12g" % value
    return "0" if text == "-0" else text


def format_given(value: Any) -> str:
    """A ``values`` item as netlist text: written as given."""
    if isinstance(value, str):
        return value
    if isinstance(value, int):
        return str(value)
    return repr(float(value))


def axis_values(axis: dict[str, Any]) -> list[tuple[str, ...]]:
    """A validated axis's values, each a tuple of netlist text, one item per target."""
    if "values" in axis:
        if len(axis["targets"]) == 1:
            return [(format_given(item),) for item in axis["values"]]
        return [tuple(format_given(value) for value in item) for item in axis["values"]]
    start = spice_number(axis["start"])
    stop = spice_number(axis["stop"])
    assert start is not None and stop is not None
    if "step" in axis:
        step = spice_number(axis["step"])
        assert step is not None
        count = math.floor((stop - start) / step + STEP_TOLERANCE) + 1
        return [(format_generated(start + k * step),) for k in range(count)]
    num = axis["num"]
    if axis.get("scale", "lin") == "log":
        sign = -1.0 if start < 0 else 1.0
        low, high = math.log10(abs(start)), math.log10(abs(stop))
        generated = [sign * 10 ** (low + (high - low) * i / (num - 1)) for i in range(num)]
    else:
        generated = [start + (stop - start) * i / (num - 1) for i in range(num)]
    return [(format_generated(value),) for value in generated]


def axis_length(axis: dict[str, Any]) -> int:
    return len(axis_values(axis))


def active_axes(sweep: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The axes of a validated sweep that take part in its points: those without ``"enabled": false``."""
    return [axis for axis in sweep if axis.get("enabled", True)]


def point_count(sweep: list[dict[str, Any]]) -> int:
    """The number of points of a validated sweep, counting its enabled axes only."""
    return math.prod(axis_length(axis) for axis in active_axes(sweep))


def sweep_targets(sweep: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every target of a validated sweep's enabled axes, in axis then target order."""
    return [target for axis in active_axes(sweep) for target in axis["targets"]]


def expand_points(sweep: list[dict[str, Any]]) -> list[tuple[str, ...]]:
    """Each point's netlist text for every target (in ``sweep_targets`` order), first axis outermost."""
    per_axis = [axis_values(axis) for axis in active_axes(sweep)]
    return [tuple(value for part in combination for value in part) for combination in itertools.product(*per_axis)]


def parameter_entry(target: dict[str, Any], value: str) -> dict[str, Any]:
    """The one-key ``parameters`` entry that sets ``target`` to ``value``."""
    if "model" in target:
        return {"model": target["model"], "params": {target["param"]: value}}
    if "ref" not in target:
        return {"param": target["param"], "value": value}
    if "param" in target:
        return {"ref": target["ref"], "params": {target["param"]: value}}
    return {"ref": target["ref"], target["field"]: value}


# --- running ------------------------------------------------------------------------------------


@dataclass
class PointResult:
    point: int
    values: tuple[str, ...]
    status: str = "ok"
    error: str | None = None
    # op: {"voltage": {net: V}, "current": {entry: A}}; tran/ac: (axis, {"voltage": {...}, "current": {...}})
    data: Any = None


@dataclass
class SweepRun:
    columns: list[str]
    targets: list[dict[str, Any]]
    points: list[PointResult] = field(default_factory=list)

    @property
    def failed(self) -> int:
        return sum(1 for point in self.points if point.status != "ok")


def _run_point(
    netlist_path: Path, base: Netlist, study: dict[str, Any], simulator: dict[str, Any] | None,
    targets: list[dict[str, Any]], index: int, values: tuple[str, ...],
) -> PointResult:
    sources = study.get("sources") or None
    try:
        netlist = base
        for target, value in zip(targets, values):
            netlist = _apply_parameter(netlist, parameter_entry(target, value))
        if study["type"] == "op":
            data: Any = run_operating_point(netlist_path, study["probes"], None, sources, simulator, netlist=netlist)
        else:
            simulate = simulate_transient if study["type"] == "tran" else simulate_ac
            with TemporaryDirectory(ignore_cleanup_errors=True) as work_dir:
                data = simulate(
                    netlist_path, study["probes"], study["analysis"], None, sources, Path(work_dir), simulator,
                    netlist=netlist,
                )
    except STUDY_ERRORS as error:
        return PointResult(index, values, "error", str(error))
    return PointResult(index, values, data=data)


def iter_points(
    netlist_path: Path, study: dict[str, Any], simulator: dict[str, Any] | None = None, jobs: int = 1,
):
    """Yield the study's ``PointResult`` in point order, running up to ``jobs`` points at once.

    Loading the netlist or applying the study's ``parameters`` raises (a study error) before any point runs.
    """
    base = load_study_netlist(netlist_path, study.get("parameters", []))
    targets = sweep_targets(study["sweep"])
    points = expand_points(study["sweep"])

    def run(item: tuple[int, tuple[str, ...]]) -> PointResult:
        return _run_point(netlist_path, base, study, simulator, targets, *item)

    if jobs <= 1:
        for item in enumerate(points):
            yield run(item)
        return
    netlistmod_ready()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        # map yields in submission order: a point that finishes early waits for the ones before it.
        yield from pool.map(run, enumerate(points))


# --- output -------------------------------------------------------------------------------------


def plan_sweep_stems(studies: list[dict[str, Any]]) -> dict[str, str]:
    """File stem of each swept study, keyed by id; a stem two studies would share gets ``_<id>`` on each."""
    swept = [study for study in studies if has_active_sweep(study)]
    counts: dict[str, int] = {}
    for study in swept:
        counts[study_file_stem(study)] = counts.get(study_file_stem(study), 0) + 1
    return {
        study["id"]: (
            f"{study_file_stem(study)}_{sanitize_probe_name(study['id'])}"
            if counts[study_file_stem(study)] > 1
            else study_file_stem(study)
        )
        for study in swept
    }


def _target_types(columns: list[str], points: list[tuple[str, ...]]):
    """Each target column's Arrow type: float64 when every value reads as a SPICE number, else string."""
    import pyarrow as pa

    numeric = [all(spice_number(point[i]) is not None for point in points) for i in range(len(columns))]
    return [pa.float64() if is_numeric else pa.string() for is_numeric in numeric], numeric


def _rows(study: dict[str, Any], point: PointResult, numeric: list[bool]) -> dict[str, list[Any]]:
    """The point's rows as columns (target values repeated on each sample row)."""
    voltages, currents = probe_lists(study)
    if study["type"] == "op":
        axis = None
        count = 1
        by_kind = point.data
        samples = {**{net: [v] for net, v in by_kind["voltage"].items()},
                   **{current_probes.label(e): [v] for e, v in by_kind["current"].items()}}
    else:
        axis, by_kind = point.data
        count = len(axis)
        samples = {**dict(by_kind["voltage"].items()),
                   **{current_probes.label(e): v for e, v in by_kind["current"].items()}}
    columns: dict[str, list[Any]] = {"point": [point.point] * count}
    for i, value in enumerate(point.values):
        columns[f"#target{i}"] = [spice_number(value) if numeric[i] else value] * count
    if study["type"] == "tran":
        columns["time"] = list(axis)
    elif study["type"] == "ac":
        columns["frequency"] = list(axis)
    labels = voltages + [current_probes.label(entry) for entry in currents]
    for label in labels:
        if study["type"] == "ac":
            columns[f"{label}_re"] = [value.real for value in samples[label]]
            columns[f"{label}_im"] = [value.imag for value in samples[label]]
        else:
            columns[label] = list(samples[label])
    return columns


def run_sweep_study(
    netlist_path: Path,
    study: dict[str, Any],
    output_dir: Path,
    simulator: dict[str, Any] | None = None,
    stem: str | None = None,
    jobs: int = 1,
    on_point: Callable[[PointResult], None] | None = None,
    should_stop: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Run every point of a validated study's sweep, write its data files, and return the study's result.

    ``on_point`` is called with each point, in order, once its rows are written. ``should_stop`` is
    checked before each point after the first: when it returns true no further point runs, the files
    hold the points that ran, and the result has ``"cancelled": True``.
    """
    import pyarrow as pa
    import pyarrow.parquet as pq

    stem = stem or study_file_stem(study)
    targets = sweep_targets(study["sweep"])
    columns = [column_name(target) for target in targets]
    points = expand_points(study["sweep"])
    target_types, numeric = _target_types(columns, points)
    axis_column = {"tran": ["time"], "ac": ["frequency"]}.get(study["type"], [])
    schema = pa.schema(
        [pa.field("point", pa.int64())]
        + [pa.field(name, kind) for name, kind in zip(columns, target_types)]
        + [pa.field(name, pa.float64()) for name in axis_column + probe_columns(study)]
    )
    internal = ["point"] + [f"#target{i}" for i in range(len(columns))] + axis_column + probe_columns(study)

    parquet_path = output_dir / f"{stem}.parquet"
    sidecar_path = output_dir / f"{stem}.sweep.json"
    csv_path = output_dir / f"{stem}.csv" if study["type"] == "op" else None
    run = SweepRun(columns, targets)
    try:
        point_iter = iter_points(netlist_path, study, simulator, jobs)
        first = next(point_iter, None)
    except STUDY_ERRORS as error:
        return {"id": study["id"], "name": study["name"], "status": "error", "error": str(error)}

    cancelled = False
    csv_handle = None
    opening = csv_path or parquet_path
    try:
        csv_handle = csv_path.open("w", encoding="utf-8", newline="") if csv_path else None
        opening = parquet_path
        parquet_writer = pq.ParquetWriter(parquet_path, schema)
    except OSError as error:
        if csv_handle:
            csv_handle.close()
        if hasattr(point_iter, "close"):
            point_iter.close()
        return _output_failure(study, error, opening)
    failure: dict[str, Any] | None = None

    def write(path: Path, action: Callable[[], Any]) -> bool:
        """Run one write; an OSError becomes the study's failure, naming ``path``."""
        nonlocal failure
        try:
            action()
        except OSError as error:
            failure = failure or _output_failure(study, error, path)
            return False
        return True

    try:
        csv_writer = csv.writer(csv_handle) if csv_handle else None
        if csv_writer is None or write(csv_path, lambda: csv_writer.writerow(schema.names)):
            point = first
            while point is not None:
                run.points.append(point)
                if point.status == "ok":
                    rows = _rows(study, point, numeric)
                    table = pa.table([pa.array(rows[key], type=schema.field(i).type) for i, key in enumerate(internal)],
                                     schema=schema)
                    if not write(parquet_path, lambda: parquet_writer.write_table(table)):
                        break
                    if csv_writer and not write(csv_path, lambda: csv_writer.writerows(zip(*(rows[key] for key in internal)))):
                        break
                if on_point:
                    on_point(point)
                if len(run.points) < len(points) and should_stop and should_stop():
                    cancelled = True
                    break
                point = next(point_iter, None)
    finally:
        write(parquet_path, parquet_writer.close)
        if csv_handle:
            write(csv_path, csv_handle.close)
        if hasattr(point_iter, "close"):
            point_iter.close()  # a stop leaves the generator (and any thread pool) part way
    if failure is not None:
        return failure

    sidecar = {
        "study": {"id": study["id"], "name": study["name"], "type": study["type"]},
        "sweep": study["sweep"],
        "columns": [_column_entry(name, target) for name, target in zip(columns, targets)],
        "points": [_point_entry(point, columns) for point in run.points],
    }
    try:
        sidecar_path.write_text(json.dumps(sidecar, indent=2) + "\n", encoding="utf-8", newline="\n")
    except OSError as error:
        return _output_failure(study, error, sidecar_path)

    files = {"parquet": str(parquet_path), "sidecar": str(sidecar_path)}
    if csv_path:
        files["csv"] = str(csv_path)
    result: dict[str, Any] = {"id": study["id"], "name": study["name"]}
    every_failed = bool(run.points) and run.failed == len(run.points)
    result["status"] = "error" if every_failed else "ok"
    if every_failed:
        result["error"] = "Every point of the sweep failed."
    if cancelled:
        result["cancelled"] = True
    result["sweep"] = {
        "points": len(run.points),
        "failed": run.failed,
        "files": files,
        "results": [_point_entry(point, columns) for point in run.points],
    }
    if study["type"] == "op":
        # Kept out of the JSON report; the text table shows it.
        result["_op_values"] = {point.point: point.data for point in run.points if point.status == "ok"}
    return result


def _output_failure(study: dict[str, Any], error: OSError, path: Path) -> dict[str, Any]:
    """The study's error result when one of its data files cannot be written."""
    return {"id": study["id"], "name": study["name"], "status": "error", "error": describe_output_error(error, path)}


def _column_entry(name: str, target: dict[str, Any]) -> dict[str, Any]:
    entry: dict[str, Any] = {"name": name}
    if "label" in target:
        entry["label"] = target["label"].strip()
    entry["target"] = {k: v for k, v in target.items() if k not in ("name", "label")}
    return entry


def _point_entry(point: PointResult, columns: list[str]) -> dict[str, Any]:
    entry: dict[str, Any] = {"point": point.point, "values": dict(zip(columns, point.values)), "status": point.status}
    if point.error is not None:
        entry["error"] = point.error
    return entry


# --- summary ------------------------------------------------------------------------------------


def render_sweep_text(result: dict[str, Any], study: dict[str, Any]) -> list[str]:
    """The lines of a swept study's text section (header included)."""
    sweep = result.get("sweep")
    if sweep is None:  # failed as a whole, before any point ran
        return [f"== {result['name']} ({study['type']}, sweep: {point_count(study['sweep'])} points) ==",
                f"ERROR: {result['error']}"]
    lines = [f"== {result['name']} ({study['type']}, sweep: {sweep['points']} points) =="]
    targets = sweep_targets(study["sweep"])
    if study["type"] == "op" and len(targets) == 1:
        lines.extend(_op_table(result, study, column_name(targets[0]), display_name(targets[0])))
    else:
        shown_names = {column_name(target): display_name(target) for target in targets}
        for entry in sweep["results"]:
            shown = ", ".join(f"{shown_names.get(name, name)}={value}" for name, value in entry["values"].items())
            status = "ok" if entry["status"] == "ok" else f"ERROR: {entry['error']}"
            lines.append(f"point {entry['point']}: {shown}  {status}")
    if result["status"] == "error" and "error" in result:
        lines.append(f"ERROR: {result['error']}")
    files = sweep["files"]
    for key, shown in (("csv", "CSV"), ("parquet", "Parquet"), ("sidecar", "Sidecar")):
        if key in files:
            lines.append(f"{shown}: {files[key]}")
    return lines


def _op_table(result: dict[str, Any], study: dict[str, Any], column: str, shown: str) -> list[str]:
    voltages, currents = probe_lists(study)
    header = [shown] + voltages + [current_probes.label(entry) for entry in currents]
    rows: list[list[str]] = []
    values = result.get("_op_values", {})
    for entry in result["sweep"]["results"]:
        row = [entry["values"][column]]
        if entry["status"] == "ok":
            data = values[entry["point"]]
            row += [f"{data['voltage'][net]:g} V" for net in voltages]
            row += [f"{data['current'][e]:g} A" for e in currents]
        else:
            row.append(f"ERROR: {entry['error']}")
        rows.append(row)
    # An error cell spans the probe columns, so it sets no probe column's width.
    ok_rows = [row for row, entry in zip(rows, result["sweep"]["results"]) if entry["status"] == "ok"]
    widths = [max(len(row[0]) for row in [header] + rows)]
    widths += [max(len(row[i]) for row in [header] + ok_rows) for i in range(1, len(header))]

    def line(cells: list[str]) -> str:
        return "  ".join(cell.ljust(widths[i]) for i, cell in enumerate(cells)).rstrip()

    return [line(header)] + [line(row) for row in rows]
