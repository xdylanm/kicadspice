"""Basic version tests."""

import re
import tomllib
from pathlib import Path

import kicadspice

ROOT = Path(__file__).resolve().parent.parent


def test_version_is_string():
    assert isinstance(kicadspice.__version__, str)


def test_version_value():
    assert kicadspice.__version__ == "0.1.0"


def test_version_has_one_source():
    """pyproject.toml reads the version from __init__.py; it must not declare one itself."""
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert "version" not in config["project"]
    assert "version" in config["project"]["dynamic"]
    assert config["tool"]["hatch"]["version"]["path"] == "src/kicadspice/__init__.py"
    source = (ROOT / "src/kicadspice/__init__.py").read_text(encoding="utf-8")
    assert len(re.findall(r"^__version__ = ", source, re.M)) == 1


def test_metadata_has_no_email_and_declares_license():
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert config["authors"] == [{"name": "xdylanm"}]
    assert config["license"] == "MIT"
    assert not any(c.startswith("License ::") for c in config["classifiers"])
    assert {"Homepage", "Source", "Issues", "Documentation", "Changelog"} <= set(config["urls"])
