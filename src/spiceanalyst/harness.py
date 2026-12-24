"""Test-harness generation: declared sources wrapped around a circuit netlist (DUT).

The harness is a separate netlist authored here; the DUT netlist is only ever
edited through netlistmod and is pulled into the harness with ``.include``.
"""

import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from netlistmod import Dialect, Netlist, SpiceNetlistError

from spiceanalyst.config_format import SOURCE_KEYS, STIMULUS_KEYS, check_keys

SUPPORTED_SOURCE_TYPES = ("V",)


@dataclass(frozen=True)
class Param:
    """One parameter of a source function, as ngspice names and orders it.

    ``default`` is the text the UI shows for an empty input. ``fill`` is written for a gap (this
    parameter empty while a later positional one is set); it reproduces ngspice's default, and
    ``None`` means no value does, so such a gap is invalid. ``assumed`` is written by the preview
    for an empty parameter whose default depends on the analysis (TSTOP = 1 ms, TSTEP = 1 µs).
    ``named`` parameters are written as ``name=value`` after the argument list instead.
    """

    name: str
    label: str
    required: bool = False
    default: str = ""
    fill: str | None = "0"
    assumed: str | None = None
    named: bool = False


@dataclass(frozen=True)
class StimulusFunction:
    """An ngspice independent-source function and how the preview frames it.

    ``window`` and ``step`` return ngspice expressions over ``p_<name>`` parameters (and ``kw``,
    the window) given the set of parameter names the stimulus sets.
    """

    name: str
    params: tuple[Param, ...]
    window: Callable[[set[str]], str]
    step: Callable[[set[str]], str] = lambda _: "kw/1000"
    points: bool = False
    random: bool = False

    @property
    def positional(self) -> tuple[Param, ...]:
        return tuple(p for p in self.params if not p.named)

    def param(self, name: str) -> Param | None:
        return next((p for p in self.params if p.name == name), None)


def _req(name: str, label: str) -> Param:
    return Param(name, label, required=True, default="", fill=None)


_CARRIER_STEP = lambda _: "max(min(kw/1000, 1/(20*p_fc)), kw/20000)"  # noqa: E731

STIMULUS_FUNCTIONS: dict[str, StimulusFunction] = {
    f.name: f
    for f in (
        StimulusFunction(
            "PULSE",
            (
                _req("v1", "Initial value"),
                _req("v2", "Pulsed value"),
                Param("td", "Delay", default="0"),
                Param("tr", "Rise time", default="TSTEP", assumed="1u"),
                Param("tf", "Fall time", default="TSTEP", assumed="1u"),
                Param("pw", "Pulse width", default="TSTOP", fill=None, assumed="1m"),
                Param("per", "Period", default="TSTOP", fill=None, assumed="1m"),
                Param("np", "Number of pulses", default="unlimited"),
            ),
            window=lambda given: "p_td + p_per" if "per" in given else "1.1*(p_td + p_tr + p_pw + p_tf)",
        ),
        StimulusFunction(
            "SIN",
            (
                _req("vo", "Offset"),
                _req("va", "Amplitude"),
                Param("f", "Frequency", default="1/TSTOP", assumed="1k"),
                Param("td", "Delay", default="0"),
                Param("theta", "Damping factor", default="0"),
                Param("phase", "Phase (deg)", default="0"),
            ),
            window=lambda _: "p_td + 1/p_f",
        ),
        StimulusFunction(
            "EXP",
            (
                _req("v1", "Initial value"),
                _req("v2", "Pulsed value"),
                Param("td1", "Rise delay", default="0"),
                Param("tau1", "Rise time constant", default="TSTEP", assumed="1u"),
                Param("td2", "Fall delay", default="td1+TSTEP", fill=None, assumed="{p_td1+1u}"),
                Param("tau2", "Fall time constant", default="TSTEP", assumed="1u"),
            ),
            window=lambda _: "p_td2 + 5*p_tau2",
        ),
        StimulusFunction(
            "PWL",
            (
                Param("r", "Repeat from", default="no repeat", named=True),
                Param("td", "Delay", default="0", named=True),
            ),
            window=lambda given: "p_td + p_tlast" + (" + (p_r >= 0 ? p_tlast - p_r : 0)" if "r" in given else ""),
            points=True,
        ),
        StimulusFunction(
            "SFFM",
            (
                _req("vo", "Offset"),
                _req("va", "Amplitude"),
                Param("fc", "Carrier frequency", default="500/TSTOP", fill=None, assumed="500k"),
                Param("mdi", "Modulation index", default="90", fill="90"),
                Param("fm", "Modulating frequency", default="5/TSTOP", fill=None, assumed="5k"),
                Param("td", "Delay", default="0"),
                Param("phasem", "Modulation phase (deg)", default="0"),
                Param("phasec", "Carrier phase (deg)", default="0"),
            ),
            window=lambda _: "p_td + 1/p_fm",
            step=_CARRIER_STEP,
        ),
        StimulusFunction(
            "AM",
            (
                _req("vo", "Overall offset"),
                _req("vmo", "Modulation offset"),
                Param("vma", "Modulation amplitude", default="1", fill="1"),
                Param("fm", "Modulation frequency", default="5/TSTOP", fill=None, assumed="5k"),
                Param("fc", "Carrier frequency", default="500/TSTOP", fill=None, assumed="500k"),
                Param("td", "Delay", default="0"),
                Param("phasem", "Modulation phase (deg)", default="0"),
                Param("phasec", "Carrier phase (deg)", default="0"),
            ),
            window=lambda _: "p_td + 1/p_fm",
            step=_CARRIER_STEP,
        ),
        StimulusFunction(
            "TRNOISE",
            (
                _req("na", "Rms amplitude"),
                _req("nt", "Time step"),
                Param("nalpha", "1/f exponent", default="", fill=None),
                Param("namp", "1/f amplitude", default="0"),
                Param("rtsam", "RTS amplitude", default="0"),
                Param("rtscapt", "RTS capture time", default="", fill=None),
                Param("rtsemt", "RTS emission time", default=""),
            ),
            window=lambda _: "max(200*p_nt, 10*(p_rtscapt + p_rtsemt))",
            random=True,
        ),
        StimulusFunction(
            "TRRANDOM",
            (
                _req("type", "Distribution (1-4)"),
                _req("ts", "Step duration"),
                Param("td", "Delay", default="0"),
                Param("param1", "Param 1", default="1", fill="1"),
                Param("param2", "Param 2", default="0"),
            ),
            window=lambda _: "p_td + 50*p_ts",
            random=True,
        ),
    )
}


def stimulus_functions_json() -> list[dict[str, Any]]:
    """The function table as the UI uses it: names, parameters in order, defaults and gap fills."""
    return [
        {
            "name": f.name,
            "points": f.points,
            "random": f.random,
            "params": [
                {"name": p.name, "label": p.label, "required": p.required, "default": p.default,
                 "fillable": p.fill is not None, "fill": p.fill, "named": p.named}
                for p in f.params
            ],
        }
        for f in STIMULUS_FUNCTIONS.values()
    ]


GROUND_NAMES = {"0", "gnd"}


class SourceError(ValueError):
    """A harness source declaration that is malformed."""


def validate_sources(study_name: str, sources: Any) -> None:
    """Validate a study's `sources` list, raising SourceError with an actionable message."""
    where = f"Study {study_name!r}"
    if not isinstance(sources, list):
        raise SourceError(f"{where} has a 'sources' field that must be a list.")
    seen: set[str] = set()
    for index, source in enumerate(sources):
        label = f"{where} has a malformed 'sources' entry at index {index}"
        if not isinstance(source, dict):
            raise SourceError(f"{label}: must be an object.")
        name = source.get("name")
        if not isinstance(name, str) or not name:
            raise SourceError(f"{label}: missing a non-empty 'name'.")
        label = f"{where} source {name!r}"
        check_keys(label, source, SOURCE_KEYS, error=SourceError)
        if name in seen:
            raise SourceError(f"{where} has duplicate source name {name!r}.")
        seen.add(name)
        if source.get("type") not in SUPPORTED_SOURCE_TYPES:
            raise SourceError(f"{label} has unsupported type {source.get('type')!r}; only 'V' is supported.")
        nets = source.get("nets")
        if not (isinstance(nets, list) and len(nets) == 2 and all(isinstance(n, str) and n for n in nets)):
            raise SourceError(f"{label} must have a 'nets' list of exactly two node names.")
        if "DC" in source:
            _validate_dc(label, source["DC"])
        if "AC" in source:
            _validate_ac(label, source["AC"])
        if "stimulus" in source:
            _validate_stimulus(label, source["stimulus"])


def _validate_dc(label: str, value: Any) -> None:
    """Accept a number, or a string that netlistmod reads as one bare DC value."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise SourceError(f"{label} has an invalid 'DC' value {value!r}: expected a number or a SPICE value.")
    if isinstance(value, str) and not is_bare_value(value):
        raise SourceError(f"{label} has an invalid 'DC' value {value!r}: not a single SPICE value.")


def _validate_ac(label: str, value: Any) -> None:
    """A magnitude (by the `DC` rule), or ``{"mag", "phase"}`` with a required `mag` and each a value by that rule."""
    if isinstance(value, dict):
        unknown = sorted(set(value) - {"mag", "phase"})
        if unknown:
            raise SourceError(f"{label} has an 'AC' with unknown key {unknown[0]!r}; it takes 'mag' and 'phase'.")
        if "mag" not in value:
            raise SourceError(f"{label} has an 'AC' object without the required 'mag'.")
        for key in ("mag", "phase"):
            if key in value and not _is_value(value[key]):
                raise SourceError(
                    f"{label} has an invalid 'AC.{key}' value {value[key]!r}: expected a number or a single SPICE value."
                )
        return
    if not _is_value(value):
        raise SourceError(
            f"{label} has an invalid 'AC' value {value!r}: expected a number, a single SPICE value, "
            "or an object with 'mag' and 'phase'."
        )


def render_ac(value: Any) -> str:
    """The ``AC <mag> [<phase>]`` part of a source line for a validated `AC`."""
    if isinstance(value, dict):
        phase = f" {value['phase']}" if "phase" in value else ""
        return f"AC {value['mag']}{phase}"
    return f"AC {value}"


_ready_lock = threading.Lock()
_ready = False


def netlistmod_ready() -> None:
    """Make netlistmod build its parser once, with other threads waiting for that build.

    The first parse in a process builds the grammar (about 10 s); threads that start parsing
    before it finishes each build their own, all competing for the CPU. Server request threads
    call this first so a burst of requests at startup waits for one build instead.
    """
    global _ready
    if _ready:
        return
    with _ready_lock:
        if not _ready:
            Netlist.from_text(".title t\nV1 a 0 DC 0\n.end\n", dialect=Dialect.NGSPICE)
            _ready = True


def is_bare_value(text: str) -> bool:
    """True when `V1 a 0 DC <text>` parses as one source with only a DC part (netlistmod decides)."""
    if not text.strip() or "\n" in text or "\r" in text:
        return False
    try:
        netlist = Netlist.from_text(f".title t\nV1 a 0 DC {text}\n.end\n", dialect=Dialect.NGSPICE)
        element = netlist.element("V1")
        only_dc = element.dc is not None and element.ac is None and element.stimulus is None
        return only_dc and len(netlist.elements()) == 1
    except (SpiceNetlistError, KeyError):
        return False


def _is_value(value: Any) -> bool:
    """A number (not a boolean), or a string netlistmod reads as one bare SPICE value."""
    if isinstance(value, bool):
        return False
    return isinstance(value, (int, float)) or (isinstance(value, str) and is_bare_value(value))


def _validate_stimulus(label: str, stimulus: Any) -> None:
    if not isinstance(stimulus, dict):
        raise SourceError(f"{label} has a 'stimulus' that must be an object.")
    check_keys(label, stimulus, STIMULUS_KEYS, "stimulus", error=SourceError)
    kind = stimulus.get("type")
    function = STIMULUS_FUNCTIONS.get(kind) if isinstance(kind, str) else None
    if function is None:
        raise SourceError(
            f"{label} has unsupported stimulus type {kind!r}; supported types are {', '.join(STIMULUS_FUNCTIONS)}."
        )
    params = stimulus.get("params", {})
    if not isinstance(params, dict):
        raise SourceError(f"{label} has stimulus 'params' that must be an object.")
    for param in function.params:
        if param.required and param.name not in params:
            raise SourceError(f"{label} {kind} stimulus is missing the required parameter {param.name!r}.")
    for key, value in params.items():
        if function.param(key) is None:
            raise SourceError(f"{label} {kind} stimulus has unknown parameter {key!r}.")
        if not _is_value(value):
            raise SourceError(
                f"{label} {kind} stimulus parameter {key!r} has an invalid value {value!r}: "
                "expected a number or a single SPICE value."
            )
    positional = function.positional
    given = [i for i, p in enumerate(positional) if p.name in params]
    for param in positional[: given[-1] if given else 0]:
        if param.name not in params and param.fill is None:
            later = next(p.name for p in positional[positional.index(param) + 1 :] if p.name in params)
            raise SourceError(
                f"{label} {kind} stimulus sets {later!r} but not {param.name!r}, "
                f"which has no default value it can be filled with; set {param.name!r}."
            )
    if function.points:
        _validate_points(label, kind, stimulus.get("points"))
    elif "points" in stimulus:
        raise SourceError(f"{label} {kind} stimulus does not take 'points'.")


def _validate_points(label: str, kind: str, points: Any) -> None:
    if not isinstance(points, list) or not points:
        raise SourceError(f"{label} {kind} stimulus needs 'points', a list of at least one [time, value] pair.")
    for i, point in enumerate(points):
        if not isinstance(point, list) or len(point) != 2:
            raise SourceError(f"{label} {kind} stimulus has a malformed 'points' entry {point!r} at index {i}: expected [time, value].")
        for j, value in enumerate(point):
            if not _is_value(value):
                raise SourceError(
                    f"{label} {kind} stimulus 'points[{i}][{j}]' has an invalid value {value!r}: "
                    "expected a number or a single SPICE value."
                )


def render_function(stimulus: dict[str, Any], assume: bool = False) -> str:
    """Render a validated stimulus as SPICE function text, e.g. ``PULSE(0 5 0 0 0 1m)``.

    Positional parameters are written up to the last one set; a gap gets its ``fill``. With
    ``assume`` (the preview), empty parameters with an ``assumed`` value are written too.
    """
    function = STIMULUS_FUNCTIONS[stimulus["type"]]
    params = dict(stimulus.get("params", {}))
    if assume:
        for param in function.params:
            if param.name not in params and param.assumed is not None:
                params[param.name] = param.assumed
    positional = function.positional
    last = max((i for i, p in enumerate(positional) if p.name in params), default=-1)
    values = [str(params[p.name]) if p.name in params else str(p.fill) for p in positional[: last + 1]]
    if function.points:
        values = [str(v) for point in stimulus["points"] for v in point]
    text = f"{function.name}({' '.join(values)})"
    for param in function.params:
        if param.named and param.name in params:
            text += f" {param.name}={params[param.name]}"
    return text


def render_source(source: dict[str, Any]) -> str:
    """Render one declared source as a SPICE element line."""
    positive, negative = source["nets"]
    line = f"V{source['name']} {positive} {negative} DC {source.get('DC', 0)}"
    if "AC" in source:
        line += " " + render_ac(source["AC"])
    stimulus = source.get("stimulus")
    if stimulus:
        line += " " + render_function(stimulus)
    return line


def missing_nets(sources: list[dict[str, Any]], known_nets: set[str]) -> list[str]:
    """Return source nets absent from the DUT (case-insensitive; GND/0 always present)."""
    known = {n.lower() for n in known_nets} | GROUND_NAMES
    absent: list[str] = []
    for source in sources:
        for net in source["nets"]:
            if net.lower() not in known and net not in absent:
                absent.append(net)
    return absent


def render_harness(dut_netlist: Path, sources: list[dict[str, Any]], directive: str) -> str:
    """Render the harness netlist text: include the DUT, declare sources, run the analysis."""
    lines = [".title spiceanalyst test harness", f'.include "{dut_netlist.resolve()}"']
    lines += [render_source(source) for source in sources]
    lines += [directive, ".end"]
    return "\n".join(lines) + "\n"
