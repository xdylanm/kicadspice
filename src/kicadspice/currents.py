"""Current probes: which elements can be probed, and the ngspice vector that holds each current.

An entry is a designator (``R1``) or, for a transistor, a designator and terminal (``Q1:c``). The
element's type comes from netlistmod; nothing here reads netlist text. Currents are never measured
with an inserted sense source: they are ngspice's own vectors, either a branch current saved by
default (``i(v1)``) or a device current that a ``.save`` line asks for (``@r1[i]``).
"""

from dataclasses import dataclass

from netlistmod import (
    BehavioralSource,
    BipolarTransistor,
    Capacitor,
    Cccs,
    Ccvs,
    Component,
    CurrentSource,
    Diode,
    Inductor,
    Jfet,
    Mosfet,
    Netlist,
    Resistor,
    SubcktInstance,
    Vccs,
    Vcvs,
    VoltageSource,
)

TERMINAL_SEPARATOR = ":"

# Two-terminal elements: the vector for "<ref>" ("{ref}" is the lowercased designator).
_BRANCH = "{ref}"  # saved by default as i(<ref>)
_TWO_TERMINAL: tuple[tuple[type, str], ...] = (
    (VoltageSource, _BRANCH),
    (Inductor, _BRANCH),
    (Vcvs, _BRANCH),
    (Ccvs, _BRANCH),
    (Resistor, "@{ref}[i]"),
    (Capacitor, "@{ref}[i]"),
    (BehavioralSource, "@{ref}[i]"),
    (Cccs, "@{ref}[i]"),
    (Vccs, "@{ref}[i]"),
    (CurrentSource, "@{ref}[current]"),
    (Diode, "@{ref}[id]"),
)
# Transistors: terminal letter -> ngspice device parameter, in the order entries are listed.
_TERMINALS: tuple[tuple[type, str, dict[str, str]], ...] = (
    (BipolarTransistor, "bipolar transistor", {"c": "ic", "b": "ib", "e": "ie"}),
    (Mosfet, "MOSFET", {"d": "id", "g": "ig", "s": "is", "b": "ib"}),
    (Jfet, "JFET", {"d": "id", "g": "ig", "s": "is"}),
)


class CurrentProbeError(LookupError):
    """A current probe entry names no element, or one that cannot be probed as written."""


@dataclass(frozen=True)
class CurrentVector:
    entry: str  # as the config spells it
    vector: str  # ngspice vector name: "v1" or "@q1[ic]"

    @property
    def needs_save(self) -> bool:
        return self.vector.startswith("@")

    @property
    def raw_name(self) -> str:
        """The variable name in the raw file."""
        return f"i({self.vector})"


def label(entry: str) -> str:
    """How a current probe is shown and named: ``I(R1)``, ``I(Q1:c)``."""
    return f"I({entry})"


def split_entry(entry: str) -> tuple[str, str | None]:
    ref, separator, terminal = entry.partition(TERMINAL_SEPARATOR)
    return ref, (terminal if separator else None)


def harness_designator(source_name: str) -> str:
    """The element name a harness source is rendered with (see harness.render_source)."""
    return f"V{source_name}"


def _terminal_entries(designator: str, terminals: dict[str, str]) -> list[str]:
    return [f"{designator}{TERMINAL_SEPARATOR}{t}" for t in terminals]


def _resolve_element(entry: str, element: Component) -> CurrentVector:
    ref, terminal = split_entry(entry)
    name = element.designator.lower()
    for kind, pattern in _TWO_TERMINAL:
        if isinstance(element, kind):
            if terminal is not None:
                raise CurrentProbeError(
                    f"Current probe {entry!r}: {element.designator} has one current; write {element.designator!r} without a terminal."
                )
            return CurrentVector(entry, pattern.format(ref=name))
    for kind, description, terminals in _TERMINALS:
        if isinstance(element, kind):
            valid = ", ".join(repr(e) for e in _terminal_entries(element.designator, terminals))
            if terminal is None:
                raise CurrentProbeError(
                    f"Current probe {entry!r}: {element.designator} is a {description}; probe one of its terminals: {valid}."
                )
            parameter = terminals.get(terminal.lower())
            if parameter is None:
                raise CurrentProbeError(
                    f"Current probe {entry!r}: a {description} has no terminal {terminal!r}; use one of {valid}."
                )
            return CurrentVector(entry, f"@{name}[{parameter}]")
    if isinstance(element, SubcktInstance):
        raise CurrentProbeError(
            f"Current probe {entry!r}: {element.designator} is a subcircuit instance; subcircuit instances cannot be probed for current."
        )
    raise CurrentProbeError(
        f"Current probe {entry!r}: {element.designator} ({type(element).__name__}) cannot be probed for current."
    )


def resolve(netlist: Netlist, entries: list[str], source_names: list[str] | None = None) -> list[CurrentVector]:
    """The vector for each entry, against the circuit's top-level elements and its harness sources."""
    harness = {harness_designator(name).lower() for name in source_names or []}
    resolved: list[CurrentVector] = []
    for entry in entries:
        ref, terminal = split_entry(entry)
        if ref.lower() in harness:
            if terminal is not None:
                raise CurrentProbeError(
                    f"Current probe {entry!r}: harness source {ref} has one current; write {ref!r} without a terminal."
                )
            resolved.append(CurrentVector(entry, ref.lower()))
            continue
        try:
            element = netlist.element(ref)
        except KeyError:
            raise CurrentProbeError(f"Current probe {entry!r}: the circuit has no element {ref!r}.") from None
        resolved.append(_resolve_element(entry, element))
    return resolved


def save_line(vectors: list[CurrentVector]) -> str | None:
    """A ``.save`` line keeping ngspice's default vectors and adding the device currents, or None."""
    extra = list(dict.fromkeys(v.vector for v in vectors if v.needs_save))
    return ".save all " + " ".join(extra) if extra else None


def probe_entries(netlist: Netlist) -> list[str]:
    """Every current probe entry the netlist's top-level elements support, in source order."""
    entries: list[str] = []
    for element in netlist.elements():
        if any(isinstance(element, kind) for kind, _ in _TWO_TERMINAL):
            entries.append(element.designator)
            continue
        for kind, _, terminals in _TERMINALS:
            if isinstance(element, kind):
                entries.extend(_terminal_entries(element.designator, terminals))
                break
    return entries


def branch_entries(netlist: Netlist) -> list[str]:
    """The probe entries whose current is a branch current (voltage sources, inductors, E and H sources).

    A subset of :func:`probe_entries`, in the same order. These are the only currents an AC study can probe.
    """
    branch = tuple(kind for kind, pattern in _TWO_TERMINAL if pattern == _BRANCH)
    return [element.designator for element in netlist.elements() if isinstance(element, branch)]
