"""Test-harness generation: declared sources wrapped around a circuit netlist (DUT).

The harness is a separate netlist authored here; the DUT netlist is only ever
edited through netlistmod and is pulled into the harness with ``.include``.
"""

from pathlib import Path
from typing import Any

SUPPORTED_SOURCE_TYPES = ("V",)

# stimulus type -> (required params, optional params), in SPICE argument order.
STIMULI: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "SIN": (("vo", "va", "f"), ("td", "theta", "phase")),
    "PULSE": (("v1", "v2"), ("td", "tr", "tf", "pw", "per")),
}

GROUND_NAMES = {"0", "gnd"}


class SourceError(ValueError):
    """A harness source declaration that is malformed."""


def validate_sources(study_id: str, sources: Any) -> None:
    """Validate a study's `sources` list, raising SourceError with an actionable message."""
    where = f"Study {study_id!r}"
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
        if name in seen:
            raise SourceError(f"{where} has duplicate source name {name!r}.")
        seen.add(name)
        if source.get("type") not in SUPPORTED_SOURCE_TYPES:
            raise SourceError(f"{label} has unsupported type {source.get('type')!r}; only 'V' is supported.")
        nets = source.get("nets")
        if not (isinstance(nets, list) and len(nets) == 2 and all(isinstance(n, str) and n for n in nets)):
            raise SourceError(f"{label} must have a 'nets' list of exactly two node names.")
        if "DC" in source and (isinstance(source["DC"], bool) or not isinstance(source["DC"], (int, float))):
            raise SourceError(f"{label} has a non-numeric 'DC' value.")
        if "stimulus" in source:
            _validate_stimulus(label, source["stimulus"])


def _validate_stimulus(label: str, stimulus: Any) -> None:
    if not isinstance(stimulus, dict):
        raise SourceError(f"{label} has a 'stimulus' that must be an object.")
    kind = stimulus.get("type")
    if kind not in STIMULI:
        raise SourceError(
            f"{label} has unsupported stimulus type {kind!r}; supported types are {', '.join(STIMULI)}."
        )
    params = stimulus.get("params", {})
    if not isinstance(params, dict):
        raise SourceError(f"{label} has stimulus 'params' that must be an object.")
    required, optional = STIMULI[kind]
    for key in required:
        if key not in params:
            raise SourceError(f"{label} {kind} stimulus is missing the required parameter {key!r}.")
    for key, value in params.items():
        if key not in required and key not in optional:
            raise SourceError(f"{label} {kind} stimulus has unknown parameter {key!r}.")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SourceError(f"{label} {kind} stimulus parameter {key!r} must be numeric.")


def render_source(source: dict[str, Any]) -> str:
    """Render one declared source as a SPICE element line."""
    positive, negative = source["nets"]
    line = f"V{source['name']} {positive} {negative} DC {source.get('DC', 0)}"
    stimulus = source.get("stimulus")
    if stimulus:
        required, optional = STIMULI[stimulus["type"]]
        params = stimulus.get("params", {})
        # Optional parameters are positional: emit up to the last one given, defaulting gaps to 0.
        given_optional = [k for k in optional if k in params]
        keep = optional[: optional.index(given_optional[-1]) + 1] if given_optional else ()
        values = [params[k] for k in required] + [params.get(k, 0) for k in keep]
        line += f" {stimulus['type']}({' '.join(str(v) for v in values)})"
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
    lines = [".title kicadspice test harness", f'.include "{dut_netlist.resolve()}"']
    lines += [render_source(source) for source in sources]
    lines += [directive, ".end"]
    return "\n".join(lines) + "\n"
