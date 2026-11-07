"""Reader for real-valued ngspice ASCII raw files."""

from pathlib import Path


class RawReadError(Exception):
    """A raw file could not be read or is not in a supported form."""


class RawData:
    """Variables of a raw file, keyed case-insensitively by name."""

    def __init__(self, traces: dict[str, list[float]]) -> None:
        self._traces = {name.lower(): values for name, values in traces.items()}

    def get_wave(self, name: str) -> list[float]:
        try:
            return self._traces[name.lower()]
        except KeyError:
            raise KeyError(name) from None

    def names(self) -> list[str]:
        return list(self._traces)


def read_raw(path: Path) -> RawData:
    """Parse an ngspice ASCII raw file with real-valued data."""
    try:
        lines = Path(path).read_text(errors="replace").splitlines()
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

    if "complex" in flags:
        raise RawReadError("Complex-valued raw files are not supported.")
    if n_vars is None or n_points is None or len(names) != n_vars:
        raise RawReadError("Raw file header is incomplete.")

    tokens = [token for line in lines[index:] for token in line.split()]
    expected = n_points * (n_vars + 1)
    if len(tokens) < expected:
        raise RawReadError("Raw file is truncated: fewer values than the header declares.")

    columns: list[list[float]] = [[] for _ in range(n_vars)]
    position = 0
    try:
        for _ in range(n_points):
            position += 1  # point index
            for column in columns:
                column.append(float(tokens[position]))
                position += 1
    except ValueError as error:
        raise RawReadError(f"Raw file contains a non-numeric value: {error}") from error
    return RawData(dict(zip(names, columns)))


def _to_int(text: str, label: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise RawReadError(f"Raw file header has an invalid '{label}' value.") from None
