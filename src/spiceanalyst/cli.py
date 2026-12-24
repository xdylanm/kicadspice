"""Command-line interface for spiceanalyst."""

import argparse
import codecs
import csv
import json
import re
import sys
from importlib import resources
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from netlistmod import Dialect, Netlist, SpiceNetlistError

from spiceanalyst import __version__
from spiceanalyst import currents as current_probes
from spiceanalyst.config_format import (
    AC_ANALYSIS_KEYS,
    MODEL_ENTRY_KEYS,
    PARAM_ENTRY_KEYS,
    PART_ENTRY_KEYS,
    STUDY_KEYS,
    TOP_LEVEL_KEYS,
    TRAN_ANALYSIS_KEYS,
    SCHEMA_FILE,
    ConfigError,
    check_format_version,
    check_keys,
)
from spiceanalyst.harness import SourceError, is_bare_value, missing_nets, render_harness, validate_sources
from spiceanalyst.kicad import (
    SPICE_DIR,
    KicadCliError,
    NetlistExportError,
    canonical_sheet_path,
    export_netlist,
    missing_netlist_message,
    sheet_netlist_path,
)
from spiceanalyst.ngspice import old_ngspice_warning, run_ngspice
from spiceanalyst.oserrors import describe_output_error, output_error
from spiceanalyst.rawfile import RawReadError, read_raw
from spiceanalyst.simulator import SimulatorError, options_line, simulator_init, validate_simulator


def _is_text(item: Any) -> bool:
    return isinstance(item, str) and bool(item)


_SOURCE_SETTINGS = ("dc", "ac")


def _source_settings(parameter: dict[str, Any]) -> dict[str, Any]:
    """The entry's `dc`/`ac` settings, keys matched case-insensitively; the last spelling wins."""
    found: dict[str, Any] = {}
    for key, setting in parameter.items():
        if key.lower() in _SOURCE_SETTINGS:
            found[key.lower()] = setting
    return found


def _apply_parameter(netlist: Netlist, parameter: dict[str, Any]) -> Netlist:
    """Apply one `parameters` entry: its value, then dc, then ac, then each param in order.

    Whether the element supports the setting is netlistmod's call; its error is re-raised
    naming the ref and parameter so the study's error explains what failed.
    """
    if "param" in parameter:
        return _apply_param_entry(netlist, parameter)
    if "model" in parameter:
        return _apply_model_parameter(netlist, parameter)
    ref = parameter["ref"]
    if "value" in parameter:
        try:
            netlist = netlist.set_value(ref, parameter["value"])
        except SpiceNetlistError as error:
            raise type(error)(f"Cannot set value {parameter['value']!r} on {ref!r}: {error}") from error
    settings = _source_settings(parameter)
    for name in _SOURCE_SETTINGS:
        if name in settings:
            setting = settings[name]
            try:
                if name == "dc":
                    netlist = netlist.set_dc(ref, setting)
                elif isinstance(setting, dict):
                    netlist = netlist.set_ac(ref, setting["mag"], setting.get("phase"))
                else:
                    netlist = netlist.set_ac(ref, setting)
            except SpiceNetlistError as error:
                raise type(error)(f"Cannot set {name} {setting!r} on {ref!r}: {error}") from error
    # Subcircuit calls take per-instance overrides; every other line takes set_param.
    is_subcircuit_call = ref[:1].upper() == "X"
    for name, setting in parameter.get("params", {}).items():
        try:
            if is_subcircuit_call:
                netlist = netlist.set_instance_param(ref, name, setting)
            else:
                netlist = netlist.set_param(ref, name, setting)
        except SpiceNetlistError as error:
            raise type(error)(f"Cannot set parameter {name!r}={setting!r} on {ref!r}: {error}") from error
    return netlist


def _apply_param_entry(netlist: Netlist, parameter: dict[str, Any]) -> Netlist:
    """Apply a `.param` entry: netlistmod replaces the top-level `.param` or adds it (default placement)."""
    name, value = parameter["param"], parameter["value"]
    try:
        return netlist.params.set(name, value)
    except SpiceNetlistError as error:
        raise type(error)(f"Cannot set .param {name!r}={value!r}: {error}") from error


def _apply_model_parameter(netlist: Netlist, parameter: dict[str, Any]) -> Netlist:
    """Apply a model entry: each param in order on the model's `.model` card (netlistmod decides)."""
    model = parameter["model"]
    for name, setting in parameter["params"].items():
        try:
            netlist = netlist.set_model_param(model, name, setting)
        except SpiceNetlistError as error:
            raise type(error)(f"Cannot set parameter {name!r}={setting!r} on model {model!r}: {error}") from error
    return netlist


PROBE_KINDS = ("voltage", "current")


def probe_lists(study: dict[str, Any]) -> tuple[list[str], list[str]]:
    """A validated study's (voltage, current) probes; the older list form is all voltages."""
    probes = study.get("probes") or {}
    if isinstance(probes, list):
        return list(probes), []
    return list(probes.get("voltage", [])), list(probes.get("current", []))


def normalized_probes(probes: Any) -> dict[str, list[str]]:
    """``probes`` in the object form with both kinds present."""
    voltages, currents = probe_lists({"probes": probes})
    return {"voltage": voltages, "current": currents}


def _validate_probes(study_name: str, probes: Any) -> None:
    def is_names(value: Any) -> bool:
        return isinstance(value, list) and all(_is_text(item) for item in value)

    if isinstance(probes, list):
        if not is_names(probes):
            raise ConfigError(f"Study {study_name!r} has a 'probes' list that must contain only non-empty strings.")
        return
    if not isinstance(probes, dict):
        raise ConfigError(
            f"Study {study_name!r} has a 'probes' field that must be an object with 'voltage' and 'current' lists."
        )
    for key, value in probes.items():
        if key not in PROBE_KINDS:
            raise ConfigError(
                f"Study {study_name!r} has an unknown probe kind {key!r} in 'probes'; the accepted kinds are 'voltage' and 'current'."
            )
        if not is_names(value):
            raise ConfigError(f"Study {study_name!r} has a 'probes.{key}' that must be a list of non-empty strings.")


def _prepare_netlist(
    netlist_path: Path,
    directive: str,
    parameters: list[dict[str, Any]] | None,
    output_directory: str,
    sources: list[dict[str, Any]] | None = None,
    simulator: dict[str, Any] | None = None,
) -> Path:
    """Write a private edited copy of the netlist and return the netlist to simulate (see _prepare)."""
    return _prepare(netlist_path, directive, parameters, output_directory, sources, simulator)[0]


def load_study_netlist(netlist_path: Path, parameters: list[dict[str, Any]] | None = None) -> Netlist:
    """Load the netlist and apply each ``parameters`` entry in order (netlistmod makes every edit)."""
    netlist = Netlist.load(netlist_path, dialect=Dialect.NGSPICE)
    for parameter in parameters or []:
        netlist = _apply_parameter(netlist, parameter)
    return netlist


# The ASCII names of a run's working netlists in its private temporary directory (see _prepare).
# Prefixed so that a library's relative .include of, say, netlist.cir cannot pick up the working copy.
WORK_NETLIST = "spiceanalyst-netlist.cir"
WORK_HARNESS = "spiceanalyst-harness.cir"


def _prepare(
    netlist_path: Path,
    directive: str,
    parameters: list[dict[str, Any]] | None,
    output_directory: str,
    sources: list[dict[str, Any]] | None = None,
    simulator: dict[str, Any] | None = None,
    currents: list[str] | None = None,
    netlist: Netlist | None = None,
) -> tuple[Path, list[current_probes.CurrentVector]]:
    """Write a private edited copy of the netlist; return the netlist to simulate and the current vectors.

    ``netlist`` is the circuit already loaded from ``netlist_path`` and edited (see ``load_study_netlist``);
    when given, ``parameters`` is not applied again.

    The copy is ``WORK_NETLIST`` and the harness ``WORK_HARNESS`` in ``output_directory``, whatever
    ``netlist_path`` is called: ngspice on Windows reads its command line in the ANSI code page, so a
    file name it is given (and the raw and log named after it) must be ASCII (issue #153).

    Without sources the analysis directive is added to the copy and the copy is returned.
    With sources the copy is left as the bare circuit, and a generated harness netlist
    (including the copy, declaring the sources, running the analysis) is returned instead.
    The settings' ``.options`` line and, for device currents, a ``.save`` line go into the copy
    either way; neither changes the circuit's topology.
    """
    if netlist is None:
        netlist = load_study_netlist(netlist_path, parameters)
    vectors = current_probes.resolve(netlist, currents or [], [s["name"] for s in sources or []])
    options = options_line(simulator)
    if options:
        netlist = netlist.directives.add(options)
    save = current_probes.save_line(vectors)
    if save:
        netlist = netlist.directives.add(save)
    temporary_netlist = Path(output_directory) / WORK_NETLIST
    if not sources:
        netlist.directives.add(directive).save(temporary_netlist)
        return temporary_netlist, vectors
    known: set[str] = set()
    for net in netlist.nets():
        known.add(net.name)
        known.update(net.spellings)
    absent = missing_nets(sources, known)
    if absent:
        raise LookupError(f"Source net(s) not present in the netlist: {', '.join(repr(n) for n in absent)}.")
    netlist.save(temporary_netlist)
    harness_path = Path(output_directory) / WORK_HARNESS
    harness_path.write_text(render_harness(temporary_netlist, sources, directive), encoding="utf-8", newline="\n")
    return harness_path, vectors


def _read_probes(
    raw: Any, voltages: list[str], vectors: list[current_probes.CurrentVector], results: str, read: Any
) -> dict[str, dict[str, Any]]:
    """Each probe's data from the raw file as ``{"voltage": {net: …}, "current": {entry: …}}``."""
    found: dict[str, dict[str, Any]] = {"voltage": {}, "current": {}}
    for node_name in voltages:
        try:
            found["voltage"][node_name] = read(raw.get_wave(f"V({node_name})"))
        except (IndexError, KeyError):
            raise LookupError(f"Node {node_name!r} is not present in the {results} results.") from None
    for vector in vectors:
        try:
            found["current"][vector.entry] = read(raw.get_wave(vector.raw_name))
        except (IndexError, KeyError):
            raise LookupError(
                f"Current {current_probes.label(vector.entry)} is not present in the {results} results; "
                "the simulator did not produce it (the device's model may not provide that current)."
            ) from None
    return found


def run_operating_point(
    netlist_path: Path,
    probes: list[str] | dict[str, list[str]],
    parameters: list[dict[str, Any]] | None = None,
    sources: list[dict[str, Any]] | None = None,
    simulator: dict[str, Any] | None = None,
    netlist: Netlist | None = None,
) -> dict[str, dict[str, float]]:
    """Run an operating-point analysis: ``{"voltage": {net: V}, "current": {entry: A}}``.

    ``probes`` is a study's ``probes`` value, either form. ``netlist`` is an already loaded and
    edited circuit to simulate instead of loading ``netlist_path`` and applying ``parameters``.
    """
    voltages, currents = probe_lists({"probes": probes})
    with TemporaryDirectory(ignore_cleanup_errors=True) as output_directory:
        temporary_netlist, vectors = _prepare(
            netlist_path, ".op", parameters, output_directory, sources, simulator, currents, netlist
        )
        search_dir = netlist_path.parent.resolve()
        raw = read_raw(
            run_ngspice(
                temporary_netlist, "operating-point analysis", init=simulator_init(simulator), search_dir=search_dir
            )
        )
        return _read_probes(raw, voltages, vectors, "operating-point", lambda wave: float(wave[0]))


def tran_directive(analysis: dict[str, Any]) -> str:
    """The `.tran` line for a validated analysis object."""
    directive = f".tran {analysis['tstep']} {analysis['tstop']}"
    if analysis.get("tstart") is not None:
        directive += f" {analysis['tstart']}"
    if analysis.get("uic"):
        directive += " uic"
    return directive


def simulate_transient(
    netlist_path: Path,
    probes: list[str] | dict[str, list[str]],
    analysis: dict[str, Any],
    parameters: list[dict[str, Any]] | None,
    sources: list[dict[str, Any]] | None,
    work_dir: Path,
    simulator: dict[str, Any] | None = None,
    netlist: Netlist | None = None,
) -> tuple[list[float], dict[str, dict[str, list[float]]]]:
    """Run a transient analysis with its working files in ``work_dir``.

    ``netlist``, when given, is the loaded and edited circuit to simulate (``parameters`` is then not applied).

    Returns the time axis and ``{"voltage": {net: values}, "current": {entry: values}}``, read
    once from the raw file.
    """
    voltages, currents = probe_lists({"probes": probes})
    temporary_netlist, vectors = _prepare(
        netlist_path, tran_directive(analysis), parameters, str(work_dir), sources, simulator, currents, netlist
    )
    search_dir = netlist_path.parent.resolve()
    raw = read_raw(
        run_ngspice(temporary_netlist, "transient analysis", init=simulator_init(simulator), search_dir=search_dir)
    )
    try:
        times = [float(t) for t in raw.get_wave("time")]
    except KeyError:
        raise LookupError("The transient results contain no time axis.") from None
    return times, _read_probes(raw, voltages, vectors, "transient", lambda wave: [float(v) for v in wave])


def run_transient(
    netlist_path: Path,
    probes: list[str] | dict[str, list[str]],
    analysis: dict[str, Any],
    parameters: list[dict[str, Any]] | None = None,
    sources: list[dict[str, Any]] | None = None,
    simulator: dict[str, Any] | None = None,
) -> dict[str, dict[str, list[tuple[float, float]]]]:
    """Run a transient analysis: each probe's full (time, value) waveform, nested by kind."""
    with TemporaryDirectory(ignore_cleanup_errors=True) as output_directory:
        times, found = simulate_transient(
            netlist_path, probes, analysis, parameters, sources, Path(output_directory), simulator
        )
    return {kind: {name: list(zip(times, values)) for name, values in by_name.items()} for kind, by_name in found.items()}


def ac_directive(analysis: dict[str, Any]) -> str:
    """The `.ac` line for a validated analysis object."""
    return f".ac {analysis['variation']} {analysis['points']} {analysis['fstart']} {analysis['fstop']}"


def simulate_ac(
    netlist_path: Path,
    probes: list[str] | dict[str, list[str]],
    analysis: dict[str, Any],
    parameters: list[dict[str, Any]] | None,
    sources: list[dict[str, Any]] | None,
    work_dir: Path,
    simulator: dict[str, Any] | None = None,
    netlist: Netlist | None = None,
) -> tuple[list[float], dict[str, dict[str, list[complex]]]]:
    """Run an AC analysis with its working files in ``work_dir``.

    ``netlist``, when given, is the loaded and edited circuit to simulate (``parameters`` is then not applied).

    Returns the frequency axis in hertz and ``{"voltage": {net: values}, "current": {entry: values}}``,
    each value the probe's complex response at that frequency.
    """
    voltages, currents = probe_lists({"probes": probes})
    temporary_netlist, vectors = _prepare(
        netlist_path, ac_directive(analysis), parameters, str(work_dir), sources, simulator, currents, netlist
    )
    _check_ac_currents(vectors)
    search_dir = netlist_path.parent.resolve()
    raw = read_raw(run_ngspice(temporary_netlist, "AC analysis", init=simulator_init(simulator), search_dir=search_dir))
    if not raw.is_complex:
        raise LookupError("The AC results are not complex-valued.")
    try:
        frequencies = [complex(f).real for f in raw.get_wave("frequency")]
    except KeyError:
        raise LookupError("The AC results contain no frequency axis.") from None
    return frequencies, _read_probes(raw, voltages, vectors, "AC", lambda wave: [complex(v) for v in wave])


def _check_ac_currents(vectors: list[current_probes.CurrentVector]) -> None:
    """Refuse current probes that ngspice cannot give an AC response for.

    In an AC plot ngspice's device vectors (``@r1[i]``, ``@q1[ic]``, ...) hold zero or the DC
    operating point, never the small-signal current; only branch currents (``i(v1)``) are AC values.
    """
    device = [vector.entry for vector in vectors if vector.needs_save]
    if not device:
        return
    labels = ", ".join(current_probes.label(entry) for entry in device)
    raise current_probes.CurrentProbeError(
        f"Current {labels} cannot be probed in an AC study: ngspice gives an AC current only for a branch "
        "(a voltage source, a harness source, an inductor, or an E or H source); for other devices its AC "
        "results hold zero or the DC operating point. Add a 0 V voltage source in series in the schematic "
        "and probe that source's current instead."
    )


def run_ac(
    netlist_path: Path,
    probes: list[str] | dict[str, list[str]],
    analysis: dict[str, Any],
    parameters: list[dict[str, Any]] | None = None,
    sources: list[dict[str, Any]] | None = None,
    simulator: dict[str, Any] | None = None,
) -> dict[str, dict[str, list[tuple[float, complex]]]]:
    """Run an AC analysis: each probe's (frequency, complex value) response, nested by kind."""
    with TemporaryDirectory(ignore_cleanup_errors=True) as output_directory:
        frequencies, found = simulate_ac(
            netlist_path, probes, analysis, parameters, sources, Path(output_directory), simulator
        )
    return {
        kind: {name: list(zip(frequencies, values)) for name, values in by_name.items()} for kind, by_name in found.items()
    }


_UNSAFE_PROBE_CHARS = re.compile(r"[^A-Za-z0-9._-]")


def sanitize_probe_name(name: str) -> str:
    """Replace every character outside [A-Za-z0-9._-] with '_' for use in a filename."""
    return _UNSAFE_PROBE_CHARS.sub("_", name)


def kebab_name(name: str, fallback: str) -> str:
    """Lower-case ``name`` with each run of non-alphanumerics as one '-', trimmed; ``fallback`` if empty.

    Keep in step with ``kebabName`` in web/static/workspace.js.
    """
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or sanitize_probe_name(fallback)


def study_file_stem(study: dict[str, Any]) -> str:
    """The study's part of an output file name: ``<kebab-name>_<type>``."""
    return f"{kebab_name(study['name'], study['id'])}_{study['type']}"


def load_config(config_path: Path) -> dict[str, Any]:
    """Read and parse a study configuration file, raising ConfigError on failure."""
    try:
        text = config_path.read_text(encoding="utf-8-sig")  # editors on Windows may add a BOM
    except OSError as error:
        raise ConfigError(f"Cannot read config file {config_path}: {error}") from error
    except UnicodeDecodeError as error:
        raise ConfigError(f"Config file {config_path} is not UTF-8 text: {error}") from error
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise ConfigError(f"Cannot parse config file {config_path} as JSON: {error}") from error
    if not isinstance(data, dict):
        raise ConfigError(f"Config file {config_path} must contain a JSON object.")
    check_format_version(data)
    return data


REQUIRED_STUDY_FIELDS = ("id", "name", "type", "probes")
SUPPORTED_STUDY_TYPES = {"op", "tran", "ac"}
REQUIRED_TRAN_ANALYSIS_FIELDS = ("tstep", "tstop")
REQUIRED_AC_ANALYSIS_FIELDS = ("variation", "points", "fstart", "fstop")
AC_VARIATIONS = ("dec", "oct", "lin")


TRAN_TIME_FIELDS = ("tstep", "tstop", "tstart")


def _validate_tran_analysis(study_name: str, analysis: dict[str, Any]) -> None:
    """Time values go into the `.tran` line as written, so each must be one SPICE value (netlistmod decides)."""
    for field in TRAN_TIME_FIELDS:
        if field not in analysis:
            continue
        value = analysis[field]
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise ConfigError(
                f"Study {study_name!r} has an invalid 'analysis.{field}' value {value!r}: expected a number or a SPICE value."
            )
        if isinstance(value, str) and not is_bare_value(value):
            raise ConfigError(
                f"Study {study_name!r} has an invalid 'analysis.{field}' value {value!r}: not a single SPICE value."
            )
    if "uic" in analysis and not isinstance(analysis["uic"], bool):
        raise ConfigError(
            f"Study {study_name!r} has an invalid 'analysis.uic' value {analysis['uic']!r}: expected true or false."
        )


_SPICE_NUMBER = re.compile(r"([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)([A-Za-z]*)")
_SCALE = {"t": 1e12, "g": 1e9, "k": 1e3, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}


def spice_number(value: Any) -> float | None:
    """The number a value netlistmod accepted as one bare value stands for, or None if it is not a plain number.

    Applies the SPICE scale suffix (case-insensitive; ``meg`` and ``mil`` before ``m``) and ignores
    any unit letters after it, as ngspice does. This is not netlist parsing: netlistmod validates
    the text first (see ``is_bare_value``); this only turns an accepted value into a number.
    """
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if not isinstance(value, str):
        return None
    match = _SPICE_NUMBER.fullmatch(value.strip())
    if not match:
        return None
    number, suffix = float(match.group(1)), match.group(2).lower()
    if suffix.startswith("meg"):
        return number * 1e6
    if suffix.startswith("mil"):
        return number * 25.4e-6
    return number * _SCALE.get(suffix[:1], 1.0)


def _validate_ac_analysis(study_name: str, analysis: dict[str, Any]) -> None:
    """The `.ac` fields: a known variation, a positive integer point count, and an increasing frequency range."""
    def invalid(field: str, reason: str) -> ConfigError:
        return ConfigError(
            f"Study {study_name!r} has an invalid 'analysis.{field}' value {analysis[field]!r}: {reason}."
        )

    if analysis["variation"] not in AC_VARIATIONS:
        raise invalid("variation", "expected 'dec', 'oct' or 'lin'")
    points = analysis["points"]
    if isinstance(points, bool) or not isinstance(points, int) or points < 1:
        raise invalid("points", "expected a whole number of at least 1")
    for field in ("fstart", "fstop"):
        value = analysis[field]
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise invalid(field, "expected a number or a SPICE value")
        if isinstance(value, str) and not is_bare_value(value):
            raise invalid(field, "not a single SPICE value")
    fstart, fstop = spice_number(analysis["fstart"]), spice_number(analysis["fstop"])
    if fstart is not None:
        if analysis["variation"] != "lin" and fstart <= 0:
            raise invalid("fstart", f"a '{analysis['variation']}' sweep must start above 0 Hz")
        if fstart < 0:
            raise invalid("fstart", "must not be negative")
    if fstart is not None and fstop is not None and fstop <= fstart:
        raise invalid("fstop", f"must be greater than 'analysis.fstart' ({analysis['fstart']!r})")


def validate_config(data: dict[str, Any]) -> None:
    """Validate the structure of a parsed study configuration, raising ConfigError on failure."""
    check_format_version(data)  # first: a newer format may use keys this spiceanalyst does not know
    if "$schema" in data and not isinstance(data["$schema"], str):
        raise ConfigError(f"Config field '$schema' must be a string (a URL), not {data['$schema']!r}.")
    check_keys("Config", data, TOP_LEVEL_KEYS)
    if "project" not in data:
        raise ConfigError("Config is missing the required 'project' field.")
    if not isinstance(data["project"], str) or not data["project"].strip():
        raise ConfigError("Config field 'project' must be a non-empty project name, such as \"amp\" for amp.kicad_sch.")
    try:
        validate_simulator(data.get("simulator"))
    except SimulatorError as error:
        raise ConfigError(str(error)) from error
    studies = data.get("studies")
    if not isinstance(studies, list) or not studies:
        raise ConfigError("Config is missing a non-empty 'studies' list.")

    seen_ids: set[str] = set()
    for index, study in enumerate(studies):
        if not isinstance(study, dict):
            raise ConfigError(f"Study at index {index} must be a JSON object.")
        named = study["name"] if isinstance(study.get("name"), str) else None
        check_keys(f"Study {named!r}" if named is not None else f"Study at index {index}", study, STUDY_KEYS)
        for field in REQUIRED_STUDY_FIELDS:
            if field not in study:
                raise ConfigError(f"Study at index {index} is missing the required '{field}' field.")
        study_id = study["id"]
        if study_id in seen_ids:
            raise ConfigError(f"Duplicate study id {study_id!r}.")
        seen_ids.add(study_id)
        label = study["name"]  # messages name the study as the user sees it, even when names repeat
        if "sheet" in study and not isinstance(study["sheet"], str):
            raise ConfigError(
                f"Study {label!r} has a 'sheet' field that must be a hierarchical path string, such as \"/dut/\"."
            )
        _validate_probes(label, study["probes"])
        if study["type"] not in SUPPORTED_STUDY_TYPES:
            raise ConfigError(
                f"Study {label!r} has unsupported type {study['type']!r}; only 'op', 'tran' and 'ac' are supported."
            )
        if study["type"] == "op" and "analysis" in study:
            raise ConfigError(f"Study {label!r} is an 'op' study, which has no 'analysis'; remove it.")
        if study["type"] == "tran":
            analysis = study.get("analysis")
            if not isinstance(analysis, dict):
                raise ConfigError(f"Study {label!r} is missing the required 'analysis' object for a 'tran' study.")
            check_keys(f"Study {label!r}", analysis, TRAN_ANALYSIS_KEYS, "analysis")
            for analysis_field in REQUIRED_TRAN_ANALYSIS_FIELDS:
                if analysis_field not in analysis:
                    raise ConfigError(
                        f"Study {label!r} is missing the required 'analysis.{analysis_field}' field."
                    )
            _validate_tran_analysis(label, analysis)
        if study["type"] == "ac":
            analysis = study.get("analysis")
            if not isinstance(analysis, dict):
                raise ConfigError(f"Study {label!r} is missing the required 'analysis' object for an 'ac' study.")
            check_keys(f"Study {label!r}", analysis, AC_ANALYSIS_KEYS, "analysis")
            for analysis_field in REQUIRED_AC_ANALYSIS_FIELDS:
                if analysis_field not in analysis:
                    raise ConfigError(
                        f"Study {label!r} is missing the required 'analysis.{analysis_field}' field."
                    )
            _validate_ac_analysis(label, analysis)
        if "sources" in study:
            try:
                validate_sources(label, study["sources"])
            except SourceError as error:
                raise ConfigError(str(error)) from error
        if "parameters" in study:
            parameters = study["parameters"]
            if not isinstance(parameters, list):
                raise ConfigError(f"Study {label!r} has a 'parameters' field that must be a list.")
            for param_index, parameter in enumerate(parameters):
                if not isinstance(parameter, dict):
                    raise ConfigError(
                        f"Study {label!r} has a malformed 'parameters' entry at index {param_index}: "
                        "must be an object."
                    )
                prefix = (
                    f"Study {label!r} has a malformed 'parameters' entry at index {param_index}"
                    f"{_entry_name(parameter)}: "
                )
                if "param" in parameter:
                    _validate_param_entry(prefix, parameter)
                    check_keys(f"Study {label!r}", parameter, PARAM_ENTRY_KEYS, f"parameters[{param_index}]")
                elif "model" in parameter:
                    _validate_model_entry(prefix, parameter)
                    check_keys(f"Study {label!r}", parameter, MODEL_ENTRY_KEYS, f"parameters[{param_index}]")
                else:
                    check_keys(f"Study {label!r}", parameter, PART_ENTRY_KEYS, f"parameters[{param_index}]", fold_case=True)
                    _validate_ref_entry(prefix, parameter)
        if "sweep" in study:
            from spiceanalyst.sweep import validate_sweep  # sweep imports this module

            validate_sweep(label, study)


def _entry_name(parameter: dict[str, Any]) -> str:
    """" (ref 'R1')"-style text naming a parameters entry in errors, or "" when it has no name yet."""
    for key, shown in (("ref", "ref"), ("model", "model"), ("param", ".param")):
        if _is_text(parameter.get(key)):
            return f" ({shown} {parameter[key]!r})"
    return ""


def _params_problem(settings: Any) -> str | None:
    """Why a 'params' object can't be used, naming the param at fault, or None when it is fine."""
    if not isinstance(settings, dict) or not settings:
        return "'params' must be a non-empty object of param names to settings."
    for name, setting in settings.items():
        if not _is_text(name):
            if _is_text(setting):
                return f"a param with setting {setting!r} has no name."
            return "a param has neither a name nor a setting; remove it."
        if not _is_text(setting):
            return f"param {name!r} has no setting."
    return None


def _validate_ref_entry(prefix: str, parameter: dict[str, Any]) -> None:
    """Structural checks for a `{"ref", ...}` part entry."""
    if not parameter.get("ref"):
        raise ConfigError(prefix + "missing a non-empty 'ref'.")
    if "value" not in parameter and "params" not in parameter and not _source_settings(parameter):
        raise ConfigError(prefix + "needs a 'value', 'params', 'dc' or 'ac'.")
    if "value" in parameter and not _is_text(parameter["value"]):
        raise ConfigError(prefix + "'value' must be a non-empty string.")
    for key, setting in parameter.items():
        if key.lower() == "ac" and isinstance(setting, dict):
            if not (
                _is_text(setting.get("mag"))
                and set(setting) <= {"mag", "phase"}
                and ("phase" not in setting or _is_text(setting["phase"]))
            ):
                raise ConfigError(
                    prefix + f"{key!r} as an object must have a non-empty string 'mag', an optional "
                    "non-empty string 'phase' and no other key."
                )
        elif key.lower() in _SOURCE_SETTINGS and not _is_text(setting):
            raise ConfigError(prefix + f"{key!r} must be a non-empty string.")
    if "params" in parameter and (problem := _params_problem(parameter["params"])):
        raise ConfigError(prefix + problem)


def _validate_param_entry(prefix: str, parameter: dict[str, Any]) -> None:
    """Structural checks for a `{"param", "value"}` entry (the netlist is not consulted)."""
    if "ref" in parameter or "model" in parameter:
        raise ConfigError(prefix + "must name exactly one of 'ref', 'model' or 'param'.")
    if not _is_text(parameter["param"]):
        raise ConfigError(prefix + "'param' must be a non-empty string.")
    if not _is_text(parameter.get("value")):
        raise ConfigError(prefix + "a .param entry needs 'value': a non-empty string.")
    if "params" in parameter or _source_settings(parameter):
        raise ConfigError(prefix + "a .param entry takes only 'value', not 'params', 'dc' or 'ac'.")


def _validate_model_entry(prefix: str, parameter: dict[str, Any]) -> None:
    """Structural checks for a `{"model", "params"}` entry."""
    if "ref" in parameter:
        raise ConfigError(prefix + "must name exactly one of 'ref', 'model' or 'param'.")
    if not _is_text(parameter["model"]):
        raise ConfigError(prefix + "'model' must be a non-empty string.")
    if "value" in parameter or _source_settings(parameter):
        raise ConfigError(prefix + "a model entry takes only 'params', not 'value', 'dc' or 'ac'.")
    if "params" not in parameter:
        raise ConfigError(prefix + "a model entry needs 'params': at least one param name and setting.")
    if problem := _params_problem(parameter["params"]):
        raise ConfigError(prefix + problem)


def resolve_schematic(config_path: Path, project: str, must_exist: bool = True) -> Path:
    """The schematic of a config's 'project' (the project name), relative to the config's directory unless absolute.

    A value ending in ``.kicad_sch`` is used as it is. A value ending in ``.kicad_pro`` resolves to the
    sibling ``.kicad_sch``; any other value has ``.kicad_sch`` appended. For those two forms a missing
    schematic raises ConfigError, unless ``must_exist`` is false (the path alone, nothing is looked at).
    """
    path = Path(project)
    if not path.is_absolute():
        path = config_path.parent / path
    if project.endswith(".kicad_sch"):
        return path
    if project.endswith(".kicad_pro"):
        schematic = path.with_suffix(".kicad_sch")
    else:
        schematic = path.with_name(path.name + ".kicad_sch")
    if must_exist and not schematic.is_file():
        raise ConfigError(f"The project {project!r} has no schematic: {schematic} does not exist.")
    return schematic


def resolve_netlist(config_path: Path, project: str, must_exist: bool = True, sheet: str | None = None) -> Path:
    """Resolve a config's 'project' name to its ``_spice/`` .cir netlist, or to the netlist of ``sheet``.

    A netlist beside the schematic is never used; when the ``_spice/`` one is missing the error names it.
    """
    schematic = resolve_schematic(config_path, project)
    netlist_path = sheet_netlist_path(schematic, sheet)
    if must_exist and not netlist_path.is_file():
        raise ConfigError(
            f"Cannot resolve netlist for project {project!r}: {missing_netlist_message(netlist_path, schematic, sheet)}"
        )
    return netlist_path


def select_studies(
    studies: list[dict[str, Any]], name: str | None = None, study_id: str | None = None
) -> list[dict[str, Any]]:
    """Select the studies to run: all, every study named ``name``, or the one with ``study_id``."""
    if name is not None:
        found = [study for study in studies if study["name"] == name]
        if not found:
            raise ConfigError(f"No study named {name!r} in config.")
        return found
    if study_id is not None:
        for study in studies:
            if study["id"] == study_id:
                return [study]
        raise ConfigError(f"No study with id {study_id!r} in config.")
    return studies


def _write_tran_csv(output_dir: Path, file_name: str, probe: str, points: list[tuple[float, float]]) -> str:
    """Write one probe's waveform to ``output_dir/file_name`` and return the written path as a string."""
    csv_path = output_dir / file_name
    try:
        with csv_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["time", probe])
            writer.writerows(points)
    except OSError as error:
        raise output_error(error, csv_path) from error
    return str(csv_path)


def _write_ac_csv(output_dir: Path, file_name: str, probe: str, points: list[tuple[float, complex]]) -> str:
    """Write one probe's complex response to ``output_dir/file_name`` and return the written path as a string."""
    csv_path = output_dir / file_name
    try:
        with csv_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["frequency", f"{probe}_re", f"{probe}_im"])
            writer.writerows((frequency, value.real, value.imag) for frequency, value in points)
    except OSError as error:
        raise output_error(error, csv_path) from error
    return str(csv_path)


WAVEFORM_TYPES = ("tran", "ac")


def _csv_base(study: dict[str, Any], label: str) -> str:
    return f"{study_file_stem(study)}_{sanitize_probe_name(label)}"


def plan_csv_names(studies: list[dict[str, Any]]) -> dict[tuple[str, str, str], str]:
    """File name for every probe of the ``tran`` and ``ac`` studies, keyed (study id, kind, probe as configured).

    A name that two or more probes would share gets ``_<sanitized id>`` added to each of them.
    """
    planned: list[tuple[tuple[str, str, str], str, dict[str, Any]]] = []
    for study in studies:
        if study["type"] not in WAVEFORM_TYPES:
            continue
        voltage, current = probe_lists(study)
        for net in voltage:
            planned.append(((study["id"], "voltage", net), _csv_base(study, net), study))
        for entry in current:
            planned.append(((study["id"], "current", entry), _csv_base(study, current_probes.label(entry)), study))
    counts: dict[str, int] = {}
    for _, base, _ in planned:
        counts[base] = counts.get(base, 0) + 1
    return {
        key: f"{base}_{sanitize_probe_name(study['id'])}.csv" if counts[base] > 1 else f"{base}.csv"
        for key, base, study in planned
    }


# Failures that belong to one study's run (not to the config); reported as that study's error.
STUDY_ERRORS = (SpiceNetlistError, RawReadError, RuntimeError, LookupError)


def run_study(
    netlist_path: Path,
    study: dict[str, Any],
    output_dir: Path,
    simulator: dict[str, Any] | None = None,
    csv_names: dict[tuple[str, str, str], str] | None = None,
) -> dict[str, Any]:
    """Run one study with the config's simulator settings, isolating simulation/lookup failures to this study.

    ``csv_names`` is the plan from ``plan_csv_names``; without it each CSV is named from the study alone.
    """
    names = csv_names if csv_names is not None else plan_csv_names([study])
    parameters = study.get("parameters", [])
    sources = study.get("sources") or None
    try:
        if study["type"] in WAVEFORM_TYPES:
            if study["type"] == "tran":
                waveforms: dict[str, dict[str, Any]] = run_transient(
                    netlist_path, study["probes"], study["analysis"], parameters, sources, simulator
                )
                write = _write_tran_csv
            else:
                waveforms = run_ac(netlist_path, study["probes"], study["analysis"], parameters, sources, simulator)
                write = _write_ac_csv
            probes: dict[str, Any] = {
                "voltage": {
                    net: write(output_dir, names[(study["id"], "voltage", net)], net, points)
                    for net, points in waveforms["voltage"].items()
                },
                "current": {
                    entry: write(output_dir, names[(study["id"], "current", entry)], current_probes.label(entry), points)
                    for entry, points in waveforms["current"].items()
                },
            }
        else:
            probes = run_operating_point(netlist_path, study["probes"], parameters, sources, simulator)
    except STUDY_ERRORS as error:
        return {"id": study["id"], "name": study["name"], "status": "error", "error": str(error)}
    return {"id": study["id"], "name": study["name"], "status": "ok", "probes": probes}


def render_text(
    results: list[dict[str, Any]], types: dict[str, str], swept: dict[str, dict[str, Any]] | None = None
) -> str:
    """Grouped text; ``types`` maps study id to type, which the result entries don't carry.

    ``swept`` maps the id of each study that ran as a sweep to its study config.
    """
    lines = []
    for result in results:
        if swept and result["id"] in swept:
            from spiceanalyst.sweep import render_sweep_text

            lines.extend(render_sweep_text(result, swept[result["id"]]))
            continue
        lines.append(f"== {result['name']} ({types[result['id']]}) ==")
        if result["status"] == "ok":
            for kind, unit in (("voltage", "V"), ("current", "A")):
                for name, value in result["probes"][kind].items():
                    shown = current_probes.label(name) if kind == "current" else name
                    lines.append(f"{shown}: {value:g} {unit}" if isinstance(value, float) else f"{shown}: {value}")
        else:
            lines.append(f"ERROR: {result['error']}")
    return "\n".join(lines)


def render_json(results: list[dict[str, Any]]) -> str:
    # Keys starting with "_" are for the text output only.
    public = [{key: value for key, value in result.items() if not key.startswith("_")} for result in results]
    return json.dumps({"studies": public}, indent=2)


EXPORT_ERRORS = (KicadCliError, NetlistExportError, OSError)


def plan_netlists(config_path: Path, project: str, studies: list[dict[str, Any]]) -> dict[str, Path]:
    """Each distinct hierarchical path of ``studies`` (canonical, ``/`` for the whole design) to its netlist.

    Two different paths that would be written to the same netlist file are a config error.
    """
    netlists: dict[str, Path] = {}
    owners: dict[Path, str] = {}
    for study in studies:
        sheet = canonical_sheet_path(study.get("sheet"))
        if sheet in netlists:
            continue
        target = resolve_netlist(config_path, project, must_exist=False, sheet=sheet)
        if target in owners:
            raise ConfigError(
                f"The hierarchical paths {owners[target]} and {sheet} would both use the netlist {target.name}; "
                "rename one of the sheets."
            )
        owners[target] = sheet
        netlists[sheet] = target
    return netlists


def report_export(schematic: str, sheet: str | None = None) -> int:
    """`spiceanalyst export-netlist`: export the schematic's SPICE netlist (or one sheet's) into its _spice folder."""
    try:
        written = export_netlist(Path(schematic), sheet=sheet)
    except EXPORT_ERRORS as error:
        print(error, file=sys.stderr)
        return 1
    print(f"Exported {written}")
    return 0


def report_run(
    config: str,
    name: str | None,
    study_id: str | None,
    as_json: bool,
    output_dir: str | None = None,
    export: bool = False,
    sweep: bool = False,
    force_sweep: bool = False,
    jobs: int = 1,
) -> int:
    config_path = Path(config)

    try:
        data = load_config(config_path)
        validate_config(data)
        studies = select_studies(data["studies"], name, study_id)
        if sweep and not force_sweep:
            _check_point_limit(studies)
        netlists = plan_netlists(config_path, data["project"], studies)
        if export:
            schematic = resolve_schematic(config_path, data["project"])
            for sheet, target in netlists.items():
                try:
                    export_netlist(schematic, target, sheet=None if sheet == "/" else sheet)
                except EXPORT_ERRORS as error:
                    raise ConfigError(f"Netlist export failed, so no study was run: {error}") from error
                print(f"Exported {target}", file=sys.stderr)
        schematic = resolve_schematic(config_path, data["project"])
        missing = [(sheet, target) for sheet, target in netlists.items() if not target.is_file()]
        if missing:
            raise ConfigError(
                "\n".join(
                    f"Cannot resolve netlist for project {data['project']!r}: "
                    + missing_netlist_message(target, schematic, None if sheet == "/" else sheet)
                    for sheet, target in missing
                )
            )
    except ConfigError as error:
        print(error, file=sys.stderr)
        return 1

    effective_output_dir = (
        Path(output_dir)
        if output_dir
        else resolve_schematic(config_path, data["project"]).parent / SPICE_DIR / "data"
    )
    try:
        effective_output_dir.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        print(describe_output_error(error, effective_output_dir, folder=True), file=sys.stderr)
        return 1

    simulator = data.get("simulator")
    swept = {study["id"]: study for study in studies if sweep and has_active_sweep(study)}
    # Swept tran/ac studies write a Parquet table instead of per-probe CSVs.
    csv_names = plan_csv_names([study for study in studies if study["id"] not in swept])
    stems: dict[str, str] = {}
    if swept:
        from spiceanalyst.sweep import plan_sweep_stems, run_sweep_study

        stems = plan_sweep_stems(list(swept.values()))
    if warning := old_ngspice_warning():
        print(f"Warning: {warning}", file=sys.stderr, flush=True)
    results = []
    for study in studies:
        netlist_path = netlists[canonical_sheet_path(study.get("sheet"))]
        if study["id"] in swept:
            results.append(
                run_sweep_study(netlist_path, study, effective_output_dir, simulator, stems[study["id"]], jobs)
            )
        else:
            results.append(run_study(netlist_path, study, effective_output_dir, simulator, csv_names))
    types = {study["id"]: study["type"] for study in studies}

    print(render_json(results) if as_json else render_text(results, types, swept))

    failed_point = any(result.get("sweep", {}).get("failed") for result in results)
    return 1 if failed_point or any(result["status"] == "error" for result in results) else 0


def has_active_sweep(study: dict[str, Any]) -> bool:
    """Whether a validated study has a sweep with at least one enabled axis.

    A study whose axes are all disabled runs as if it had no ``sweep``, even with ``--sweep``.
    """
    return any(axis.get("enabled", True) for axis in study.get("sweep") or [])


def _check_point_limit(studies: list[dict[str, Any]]) -> None:
    """Refuse to run when a selected study's sweep has more points than the limit."""
    from spiceanalyst.sweep import POINT_LIMIT, point_count

    over = [(study, point_count(study["sweep"])) for study in studies if has_active_sweep(study)]
    over = [(study, count) for study, count in over if count > POINT_LIMIT]
    if over:
        listed = "\n".join(f"  {study['name']!r} ({study['id']}): {count} points" for study, count in over)
        raise ConfigError(
            f"These studies' sweeps have more than {POINT_LIMIT} points, so no study was run:\n{listed}\n"
            "Pass --force-sweep to run them anyway."
        )


def positive_int(text: str) -> int:
    """An argparse type: a whole number of at least 1."""
    try:
        value = int(text)
    except ValueError:
        value = 0
    if value < 1:
        raise argparse.ArgumentTypeError(f"must be a whole number of at least 1, not {text!r}")
    return value


DEFAULT_PORT = 8000
LOOPBACK = "127.0.0.1"


def serve(root: str, port: int) -> int:
    """Start the web UI on the loopback interface, serving projects under root."""
    root_path = Path(root)
    if not root_path.is_dir():
        print(f"Project root {root} is not an existing directory.", file=sys.stderr)
        return 1
    # Imported here so `spiceanalyst run` does not need the web dependencies.
    import atexit
    import signal
    import threading
    import time

    import uvicorn

    from spiceanalyst import launcher
    from spiceanalyst.web.server import create_app

    token = launcher.new_token()
    try:
        app = create_app(root_path, token)
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    server = uvicorn.Server(uvicorn.Config(app, host=LOOPBACK, port=port, log_level="warning", timeout_graceful_shutdown=3))
    app.state.server = server
    resolved = root_path.resolve()
    finished = threading.Event()

    def register_when_bound() -> None:
        # Record the server only once it accepts connections, so a record always names a live port.
        while not server.started:
            if finished.is_set():
                return
            time.sleep(0.05)
        try:
            launcher.register_server(resolved, port, token)
        except OSError as error:
            print(f"Could not record this server in the registry: {error}", file=sys.stderr, flush=True)

    def unregister() -> None:
        launcher.unregister_server(resolved, token)

    atexit.register(unregister)  # backstop for an exit that skips the finally below
    print(f"spiceanalyst UI: http://{LOOPBACK}:{port}/  (root: {resolved})", flush=True)
    threading.Thread(target=register_when_bound, daemon=True).start()
    # uvicorn re-raises SIGTERM (and Ctrl+Break's SIGBREAK on Windows) with the previous handler once it has
    # shut down; make that a normal exit (status 128 + signal) so the registry record is removed. A
    # default-handled signal would end the process without cleanup.
    signals = [getattr(signal, name) for name in ("SIGTERM", "SIGBREAK") if hasattr(signal, name)]
    previous = {sig: signal.signal(sig, lambda signum, _: sys.exit(128 + signum)) for sig in signals}
    try:
        server.run()
    except KeyboardInterrupt:
        pass  # Ctrl+C: uvicorn has already shut down; end quietly, as `uvicorn.run` did
    finally:
        for sig, handler in previous.items():
            if handler is not None:  # None: a handler not set from Python, which cannot be put back
                signal.signal(sig, handler)
        finished.set()
        unregister()
        atexit.unregister(unregister)
    return 0


def ui(args: argparse.Namespace) -> int:
    """The `ui` subcommand: launch, list or stop servers."""
    from spiceanalyst import launcher

    try:
        if args.list:
            for root, url in launcher.list_servers():
                print(f"{root}\t{url}")
            return 0
        if args.all and not args.stop:
            print("--all only applies to --stop.", file=sys.stderr)
            return 2
        if args.stop:
            if args.all and args.path:
                print("--stop takes a PATH or --all, not both.", file=sys.stderr)
                return 2
            return launcher.stop_servers(args.path, args.all)
        url = launcher.launch(args.path or ".", open_browser=not args.no_browser)
    except launcher.LauncherError as error:
        print(error, file=sys.stderr)
        return 1
    print(url, flush=True)
    print("Stop it with: spiceanalyst ui --stop [PATH]  (see running servers: spiceanalyst ui --list)", file=sys.stderr)
    return 0


def mcp(args: argparse.Namespace) -> int:
    """The `mcp` subcommand: serve the Model Context Protocol on stdin/stdout for a project root."""
    from spiceanalyst import launcher

    try:
        root, project = launcher.resolve_target(args.path or ".")
    except launcher.LauncherError as error:
        print(error, file=sys.stderr)
        return 1
    # Imported here so `spiceanalyst run` does not need the MCP SDK.
    from spiceanalyst import mcp_server

    mcp_server.serve_stdio(root, project)
    return 0


def _utf8_redirected_output() -> None:
    """Write stdout and stderr as UTF-8 when they go to a file or pipe rather than a console.

    Python otherwise encodes them with the platform's default (cp1252 on Windows), where printing a path
    or name with e.g. a Greek mu raises UnicodeEncodeError. A console is left alone: Windows writes it as
    Unicode already and reports it as utf-8, and a POSIX terminal expects its locale's encoding. On Windows
    only the encoding decides, since isatty() is also true for NUL and COM ports, which are still cp1252.
    Each stream keeps its errors handler. The MCP server is unaffected: it writes UTF-8 to stdout's buffer
    through its own wrapper."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            if codecs.lookup(stream.encoding).name == "utf-8" or (sys.platform != "win32" and stream.isatty()):
                continue
            reconfigure(encoding="utf-8", errors=stream.errors)
        except (ValueError, LookupError, OSError):  # a closed stream, or one that cannot be changed: as it is
            continue


def print_schema() -> int:
    """Write the packaged config schema to standard output, unchanged."""
    text = (resources.files("spiceanalyst") / "schemas" / SCHEMA_FILE).read_text(encoding="utf-8")
    sys.stdout.write(text)
    return 0


def main(argv: list[str] | None = None) -> int:
    _utf8_redirected_output()
    parser = argparse.ArgumentParser(
        prog="spiceanalyst",
        description="SPICE studies for KiCad schematics",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command")
    run_parser = subparsers.add_parser(
        "run",
        help="run simulation studies from a structured study configuration",
    )
    run_parser.add_argument("config", help="path to a JSON study configuration file")
    selection = run_parser.add_mutually_exclusive_group()
    selection.add_argument("--study", help="run only the studies with this name")
    selection.add_argument("--study-id", dest="study_id", help="run only the study with this id")
    run_parser.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="write results as a single JSON document instead of grouped text",
    )
    run_parser.add_argument(
        "--output-dir",
        dest="output_dir",
        help="directory to write study output artifacts to; defaults to _spice/data/ in the project schematic's directory",
    )
    run_parser.add_argument(
        "--export-netlist",
        dest="export_netlist",
        action="store_true",
        help="export the netlist of each selected study (its sheet's, or the whole design's) with kicad-cli before running",
    )
    run_parser.add_argument(
        "--sweep",
        action="store_true",
        help="run each selected study that has a 'sweep' once per point; without it such a study runs once, at its parameters",
    )
    run_parser.add_argument(
        "--force-sweep",
        dest="force_sweep",
        action="store_true",
        help="with --sweep, run sweeps of more than 100 points",
    )
    run_parser.add_argument(
        "--jobs",
        type=positive_int,
        default=1,
        metavar="N",
        help="with --sweep, run up to N points of a study at once (default 1)",
    )
    export_parser = subparsers.add_parser(
        "export-netlist",
        help="export a schematic's SPICE netlist (_spice/<name>.cir beside it) with kicad-cli",
    )
    export_parser.add_argument("schematic", help="path to a .kicad_sch file")
    export_parser.add_argument(
        "--sheet",
        help="hierarchical path of one sheet to export as the root, e.g. /dut/ (written as _spice/<name>.<sheet>.cir)",
    )
    serve_parser = subparsers.add_parser(
        "serve",
        help="serve the browser UI for creating, editing and running studies (127.0.0.1 only)",
    )
    serve_parser.add_argument("--root", required=True, help="directory containing the KiCad projects to work on")
    serve_parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"port to listen on (default {DEFAULT_PORT})")
    ui_parser = subparsers.add_parser(
        "ui",
        help="open the browser UI for a KiCad project, starting a background server if needed",
    )
    ui_parser.add_argument("path", nargs="?", help="a .kicad_pro or .kicad_sch file, or a folder (default: the current directory)")
    ui_parser.add_argument("--no-browser", dest="no_browser", action="store_true", help="print the URL without opening a browser")
    ui_parser.add_argument("--list", action="store_true", help="list the running servers (root and URL) and exit")
    ui_parser.add_argument("--stop", action="store_true", help="stop the server for PATH (default: the current directory)")
    ui_parser.add_argument("--all", action="store_true", help="with --stop, stop every running server")
    subparsers.add_parser(
        "schema",
        help="print the JSON Schema of the study configuration (for editors and other tools) and exit",
    )
    mcp_parser = subparsers.add_parser(
        "mcp",
        help="serve the Model Context Protocol on stdin/stdout so an agent can drive spiceanalyst for a project root",
    )
    mcp_parser.add_argument("path", nargs="?", help="a .kicad_pro or .kicad_sch file, or a folder (default: the current directory)")
    args = parser.parse_args(argv)
    if args.command == "schema":
        return print_schema()
    if args.command == "mcp":
        return mcp(args)
    if args.command == "ui":
        return ui(args)
    if args.command == "run":
        return report_run(
            args.config,
            args.study,
            args.study_id,
            args.as_json,
            args.output_dir,
            args.export_netlist,
            args.sweep,
            args.force_sweep,
            args.jobs,
        )
    if args.command == "export-netlist":
        return report_export(args.schematic, args.sheet)
    if args.command == "serve":
        return serve(args.root, args.port)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
