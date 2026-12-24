"""Project-wide ngspice settings: the config's ``simulator`` object.

``compatibility`` becomes ``set ngbehavior=<mode>`` in the run directory's ``.spiceinit`` (ngspice
reads the mode only from an init file, before the netlist). ``options`` becomes one ``.options``
line added to the simulated netlist copy through netlistmod. netlistmod judges every option.
"""

import re
from typing import Any

from netlistmod import Dialect, Netlist, OptionsDirective, SpiceNetlistError

# ngspice's compatibility dialect flags (manual 12.11.1), each optionally followed by 'a' to apply
# to the whole netlist instead of only included files. ngspice ignores a mode it does not
# recognise without saying so, which is why only these exact spellings are accepted.
COMPAT_DIALECTS: tuple[tuple[str, str], ...] = (
    ("ps", "PSpice"),
    ("hs", "HSpice"),
    ("lt", "LTspice"),
    ("ltps", "LTspice + PSpice"),
    ("spe", "Spectre"),
    ("s3", "Spice3"),
    ("ki", "KiCad"),
    ("eg", "EAGLE"),
)
WHOLE_NETLIST = "a"
COMPATIBILITY_VALUES: tuple[str, ...] = tuple(
    [flag for flag, _ in COMPAT_DIALECTS] + [flag + WHOLE_NETLIST for flag, _ in COMPAT_DIALECTS] + [WHOLE_NETLIST]
)
SIMULATOR_KEYS = ("compatibility", "options")
_OPTION_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class SimulatorError(ValueError):
    """The config's ``simulator`` object is invalid."""


def compatibility_json() -> dict[str, Any]:
    """The compatibility choices for the UI."""
    return {"dialects": [{"flag": flag, "label": label} for flag, label in COMPAT_DIALECTS], "whole": WHOLE_NETLIST}


def _option_text(value: Any) -> str | None:
    """The text written after ``name=``, or None for a flag (``true``)."""
    return None if value is True else str(value)


def _parses_as_one_option(name: str, value: Any) -> bool:
    """True when netlistmod reads ``.options <item>`` as exactly this one option."""
    text = _option_text(value)
    if text is not None and (not text.strip() or "\n" in text or "\r" in text):
        return False
    item = name if text is None else f"{name}={text}"
    try:
        netlist = Netlist.from_text(f".title t\n.options {item}\n.end\n", dialect=Dialect.NGSPICE)
    except SpiceNetlistError:
        return False
    found = [line.item for line in netlist.lines if isinstance(line.item, OptionsDirective)]
    if len(found) != 1 or len(found[0].options) != 1:
        return False
    option = found[0].options[0]
    return option.name.lower() == name.lower() and (option.value is None) == (text is None)


def _validate_option(name: Any, value: Any) -> None:
    label = f"simulator.options.{name}"
    if not isinstance(name, str) or not _OPTION_NAME.match(name):
        raise SimulatorError(
            f"Config has an invalid option name {name!r} in 'simulator.options': "
            "use a letter or underscore followed by letters, digits or underscores."
        )
    if value is True:
        ok = True
    elif isinstance(value, bool) or value is None:
        ok = False
    elif isinstance(value, (int, float, str)):
        ok = True
    else:
        ok = False
    if not ok or not _parses_as_one_option(name, value):
        raise SimulatorError(
            f"Config has an invalid '{label}' value {value!r}: expected a number, a single SPICE value "
            "such as '1e-4', 'gear' or '{tol}', or true for an option that takes no value."
        )


def validate_simulator(simulator: Any) -> None:
    """Validate a config's ``simulator`` object (absent means None), raising SimulatorError."""
    if simulator is None:
        return
    if not isinstance(simulator, dict):
        raise SimulatorError("Config has a 'simulator' field that must be an object.")
    for key in simulator:
        if key not in SIMULATOR_KEYS:
            raise SimulatorError(
                f"Config has an unknown setting 'simulator.{key}'; the accepted keys are "
                f"{', '.join(repr(k) for k in SIMULATOR_KEYS)}."
            )
    if "compatibility" in simulator and simulator["compatibility"] not in COMPATIBILITY_VALUES:
        raise SimulatorError(
            f"Config has an invalid 'simulator.compatibility' value {simulator['compatibility']!r}; "
            f"accepted values are {', '.join(COMPATIBILITY_VALUES)}."
        )
    if "options" in simulator:
        options = simulator["options"]
        if not isinstance(options, dict):
            raise SimulatorError("Config has a 'simulator.options' field that must be an object of option names to settings.")
        for name, value in options.items():
            _validate_option(name, value)


def simulator_init(simulator: dict[str, Any] | None) -> str:
    """The ``.spiceinit`` lines for validated settings: the compatibility mode, or nothing."""
    mode = (simulator or {}).get("compatibility")
    return f"set ngbehavior={mode}\n" if mode else ""


def options_line(simulator: dict[str, Any] | None) -> str | None:
    """The ``.options`` line for validated settings, or None when there are no options."""
    options = (simulator or {}).get("options") or {}
    if not options:
        return None
    items = [name if (text := _option_text(value)) is None else f"{name}={text}" for name, value in options.items()]
    return ".options " + " ".join(items)
