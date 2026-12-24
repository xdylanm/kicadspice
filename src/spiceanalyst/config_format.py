"""The study configuration's format: its version, schema URL and the keys known at each level.

One module owns these so the validators and the published JSON Schema (``schemas/``) read the
same lists; a test keeps the schema in step with them.
"""

import difflib
import json
from typing import Any

CONFIG_FORMAT = 1
SCHEMA_URL_PREFIX = "https://raw.githubusercontent.com/xdylanm/spiceanalyst/main/src/spiceanalyst/schemas/config-v"
SCHEMA_URL_SUFFIX = ".schema.json"
SCHEMA_FILE = f"config-v{CONFIG_FORMAT}{SCHEMA_URL_SUFFIX}"  # in the package's schemas/ folder

TOP_LEVEL_KEYS = ("$schema", "format_version", "project", "description", "simulator", "studies")
STUDY_KEYS = ("id", "name", "type", "description", "sheet", "probes", "analysis", "parameters", "sources", "sweep")
TRAN_ANALYSIS_KEYS = ("tstep", "tstop", "tstart", "uic")
AC_ANALYSIS_KEYS = ("variation", "points", "fstart", "fstop")
# `parameters` entries: a part (``dc`` and ``ac`` in any case), a model or a ``.param``.
PART_ENTRY_KEYS = ("ref", "value", "params", "dc", "ac")
MODEL_ENTRY_KEYS = ("model", "params")
PARAM_ENTRY_KEYS = ("param", "value")
SOURCE_KEYS = ("name", "type", "nets", "DC", "AC", "stimulus")
STIMULUS_KEYS = ("type", "params", "points")
SWEEP_AXIS_KEYS = ("targets", "enabled", "start", "stop", "step", "num", "scale", "values")
SWEEP_TARGET_KEYS = ("name", "label", "ref", "field", "param", "model")


class ConfigError(Exception):
    """A problem with the study configuration itself, found before any study runs."""


def schema_url(fmt: int = CONFIG_FORMAT) -> str:
    """The URL of the JSON Schema for config format ``fmt`` (also that schema's ``$id``)."""
    return f"{SCHEMA_URL_PREFIX}{fmt}{SCHEMA_URL_SUFFIX}"


def is_own_schema_url(url: Any) -> bool:
    """True when ``url`` is spiceanalyst's schema URL for some format."""
    if not isinstance(url, str) or not url.startswith(SCHEMA_URL_PREFIX) or not url.endswith(SCHEMA_URL_SUFFIX):
        return False
    return url[len(SCHEMA_URL_PREFIX) : -len(SCHEMA_URL_SUFFIX)].isdigit()


def check_format_version(data: dict[str, Any]) -> None:
    """Refuse a config whose ``format_version`` is invalid or newer than this spiceanalyst supports."""
    if "format_version" not in data:
        return
    value = data["format_version"]
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ConfigError(
            f"Config field 'format_version' must be a whole number of at least 1, not {json.dumps(value)}."
        )
    if value > CONFIG_FORMAT:
        raise ConfigError(
            f"Config is format {value}, but this spiceanalyst supports up to format {CONFIG_FORMAT}; "
            "update spiceanalyst to use it."
        )


def check_keys(
    subject: str,
    obj: dict[str, Any],
    known: tuple[str, ...],
    place: str | None = None,
    error: type[Exception] = ConfigError,
    fold_case: bool = False,
) -> None:
    """Raise ``error`` for the first key of ``obj`` not in ``known``, suggesting the closest known key.

    ``subject`` names what holds the key ("Config", "Study 'Step'"), ``place`` the object inside it
    ("analysis"). With ``fold_case`` the keys match case-insensitively (a part entry's ``dc``/``ac``).
    """
    accepted = {key.lower(): key for key in known} if fold_case else {key: key for key in known}
    for key in obj:
        if (key.lower() if fold_case else key) in accepted:
            continue
        where = f" in '{place}'" if place else ""
        close = difflib.get_close_matches(key, known, n=1, cutoff=0.6)
        if close:
            advice = f"did you mean {close[0]!r}?"
        else:
            advice = "the accepted keys are " + ", ".join(repr(k) for k in known) + "."
        raise error(f"{subject} has an unknown key {key!r}{where}; {advice}")
