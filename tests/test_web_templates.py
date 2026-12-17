"""Every Vue component template in the web UI compiles with the vendored Vue compiler.

Nothing else compiles the templates before a browser loads them, so a broken attribute binding
would otherwise pass the suite and only fail at runtime.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "src" / "kicadspice" / "web" / "static"
SCRIPT = Path(__file__).with_name("compile_templates.mjs")

# Components that must be found, so the check cannot pass by finding nothing.
KNOWN = {
    ("app.js", "App"),
    ("editors.js", "Combo"), ("editors.js", "ExprInput"), ("editors.js", "ParameterGrid"), ("editors.js", "SweepEditor"),
    ("icons.js", "Icon"),
    ("stimulus.js", "StimulusPreview"),
    ("workspace.js", "Workspace"), ("workspace.js", "WaveformPlot"),
}

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _compile(static):
    result = subprocess.run(["node", str(SCRIPT), str(static)], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def _describe(error):
    head = [error.get("kind", "error"), str(error.get("code", "")), error["message"]]
    lines = [f"{error['file']}:{error['line']} {error['name']}: " + " ".join(part for part in head if part)]
    if error.get("at"):
        lines.append(f"    at {error['at']}: {error.get('excerpt', '')}")
    return "\n".join(lines)


def test_templates_compile():
    out = _compile(STATIC)
    found = {(t["file"], t["name"]) for t in out["templates"]}
    assert KNOWN <= found, f"components not found: {sorted(KNOWN - found)}"
    assert not out["errors"], "Vue templates failed to compile:\n" + "\n".join(_describe(e) for e in out["errors"])


def test_broken_template_is_reported(tmp_path):
    # The class of bug the check exists for: a duplicated fragment in an attribute binding (seen in #87).
    static = tmp_path / "static"
    shutil.copytree(STATIC, static)
    editors = static / "editors.js"
    text = editors.read_text()
    good = """:style="maxWidth ? { maxWidth: maxWidth + 'px', maxHeight: maxHeight + 'px', left: shiftX + 'px' } : null\""""
    assert text.count(good) == 1
    editors.write_text(text.replace(good, good + """+ 'px' } : null\""""))
    errors = _compile(static)["errors"]
    assert errors and {e["name"] for e in errors} == {"ExprInput"}
    assert any("compiler-34" in e["message"] for e in errors)
