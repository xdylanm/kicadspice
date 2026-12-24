"""Reader for ngspice ASCII raw files: real-valued (op, tran) and complex-valued (ac)."""

from pathlib import Path
from typing import Any


class RawReadError(Exception):
    """A raw file could not be read or is not in a supported form."""


class RawData:
    """Variables of a raw file, keyed case-insensitively by name.

    In a complex file (``is_complex``) every value is a ``complex``; otherwise every value is a ``float``.
    """

    def __init__(self, traces: dict[str, list[Any]], is_complex: bool = False) -> None:
        self._traces = {name.lower(): values for name, values in traces.items()}
        self.is_complex = is_complex

    def get_wave(self, name: str) -> list[Any]:
        try:
            return self._traces[name.lower()]
        except KeyError:
            raise KeyError(name) from None

    def names(self) -> list[str]:
        return list(self._traces)


def read_raw(path: Path) -> RawData:
    """Parse an ngspice ASCII raw file; a ``complex`` file gives each value as ``complex(re, im)``."""
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as error:
        raise RawReadError(f"Cannot read raw file {path}: {error}") from error

    n_vars: int | None = None
    n_points: int | None = None
    flags = ""
    names: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        index += 1
        key, _, rest = line.partition(":")
        key = key.strip().lower()
        rest = rest.strip()
        if key == "flags":
            flags = rest.lower()
        elif key == "no. variables":
            n_vars = _to_int(rest, "No. Variables")
        elif key == "no. points":
            n_points = _to_int(rest, "No. Points")
        elif key == "variables":
            if n_vars is None:
                raise RawReadError("Raw file header lacks 'No. Variables'.")
            for _ in range(n_vars):
                if index >= len(lines):
                    raise RawReadError("Raw file is truncated in the variable list.")
                parts = lines[index].split()
                index += 1
                if len(parts) < 3:
                    raise RawReadError("Raw file has a malformed variable entry.")
                names.append(parts[1])
        elif key == "values":
            break
    else:
        raise RawReadError("Raw file has no 'Values:' section.")

    is_complex = "complex" in flags
    if n_vars is None or n_points is None or len(names) != n_vars:
        raise RawReadError("Raw file header is incomplete.")

    tokens = [token for line in lines[index:] for token in line.split()]
    expected = n_points * (n_vars + 1)
    if len(tokens) < expected:
        raise RawReadError("Raw file is truncated: fewer values than the header declares.")

    columns: list[list[Any]] = [[] for _ in range(n_vars)]
    parse = _complex_value if is_complex else float
    position = 0
    try:
        for _ in range(n_points):
            position += 1  # point index
            for column in columns:
                column.append(parse(tokens[position]))
                position += 1
    except ValueError as error:
        raise RawReadError(f"Raw file contains a non-numeric value: {error}") from error
    return RawData(dict(zip(names, columns)), is_complex)


def _complex_value(token: str) -> complex:
    """One value of a complex raw file: ``re,im``, or a lone real (ngspice writes device vectors
    such as ``@q1[ic]`` that way in an AC plot), read as ``complex(re, 0)``."""
    real, comma, imaginary = token.partition(",")
    return complex(float(real), float(imaginary) if comma else 0.0)


def _to_int(text: str, label: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise RawReadError(f"Raw file header has an invalid '{label}' value.") from None
