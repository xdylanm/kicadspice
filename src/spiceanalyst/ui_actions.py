"""The UI action catalogue: what an agent may ask the web page to do, shared by page, server and MCP.

The catalogue is ``web/static/actions.json`` (served to the page as ``/actions.json``). This module
loads it and checks an action request against it; whether a study, tile or probe exists is the
page's business.
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

CATALOGUE = Path(__file__).parent / "web" / "static" / "actions.json"
TARGETS = ("workspace", "study", "tile")
DELIVERIES = ("all", "one")
TILE_KINDS = ("waveform", "values")
STUDY_TYPES = ("op", "tran", "ac")


@lru_cache(maxsize=1)
def load() -> dict[str, Any]:
    """The catalogue: ``{"version", "actions": [...]}``."""
    return json.loads(CATALOGUE.read_text(encoding="utf-8"))


def find(name: str) -> dict[str, Any] | None:
    return next((a for a in load()["actions"] if a["name"] == name), None)


def names() -> list[str]:
    return [a["name"] for a in load()["actions"]]


def _path(error: Any) -> str:
    return ".".join(str(p) for p in error.absolute_path)


def _message(error: Any) -> str:
    where = _path(error)
    label = f"'{where}'" if where else "params"
    schema = error.schema if isinstance(error.schema, dict) else {}
    if error.validator == "enum":
        allowed = ", ".join(repr(v) for v in error.validator_value)
        return f"{label} must be one of {allowed} (got {error.instance!r})"
    if error.validator == "required":
        return f"{error.message.split(' is a required')[0]} is required in params"
    if error.validator == "additionalProperties":
        extra = ", ".join(sorted(set(error.instance) - set(schema.get("properties", {}))))
        known = ", ".join(schema.get("properties", {})) or "none"
        return f"unknown parameter {extra} (this action takes: {known})"
    if error.validator == "anyOf":
        options = [s["required"][0] for s in schema.get("anyOf", []) if s.get("required")]
        return "params need at least one of: " + ", ".join(options)
    if error.validator == "type":
        return f"{label} must be of type {error.validator_value} (got {error.instance!r})"
    if error.validator in ("exclusiveMinimum", "minimum"):
        return f"{label} must be greater than {error.validator_value} (got {error.instance!r})"
    return f"{label}: {error.message}"


def validate(action: Any, study: Any = None, tile: Any = None, params: Any = None) -> str | None:
    """The problem with a request, or None when it is valid."""
    entry = find(action) if isinstance(action, str) else None
    if entry is None:
        return f"Unknown action {action!r}; the actions are: {', '.join(names())}."
    target = entry["target"]
    for label, value, needed in (("study", study, target == "study"), ("tile", tile, target == "tile")):
        if needed and not (isinstance(value, str) and value):
            return f"Action {action} needs a {label} id."
        if not needed and value not in (None, ""):
            return f"Action {action} does not take a {label}."
    if params is None:
        params = {}
    if not isinstance(params, dict):
        return "params must be an object."
    errors = sorted(Draft202012Validator(entry["params"]).iter_errors(params), key=lambda e: list(e.absolute_path))
    return f"Action {action}: {_message(errors[0])}." if errors else None


def _params_text(schema: dict[str, Any]) -> str:
    required = set(schema.get("required", []))
    parts = []
    for key, spec in schema.get("properties", {}).items():
        if "enum" in spec:
            kind = "|".join(str(v) for v in spec["enum"])
        elif spec.get("type") == "array":
            kind = "list of {probe, kind}"
        else:
            kind = {"string": "text", "boolean": "bool", "number": "number"}.get(spec.get("type"), "value")
        parts.append(f"{key}{'' if key in required else '?'}: {kind}")
    return "{" + ", ".join(parts) + "}" if parts else "no params"


def describe() -> str:
    """One line per action, for the ``ui_action`` tool's description."""
    lines = []
    for a in load()["actions"]:
        scope = [a["target"] + " id"]
        if "tile_kind" in a:
            scope.append(f"{a['tile_kind']} tile")
        if "study_types" in a:
            scope.append("study type " + "/".join(a["study_types"]))
        lines.append(f"- {a['name']} ({', '.join(scope)}) {_params_text(a['params'])}: {a['description']}")
    return "\n".join(lines)
