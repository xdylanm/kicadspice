"""Shared fixtures."""

import shutil
from pathlib import Path

import pytest

from tests.support import library_path, localized_project

ASSETS_DIR = Path(__file__).parent / "assets"


@pytest.fixture
def clk_project(tmp_path):
    """Schematic path of a per-test copy of the clk_pulse asset with its model-library include resolved."""
    library = library_path()
    if library is None:
        pytest.skip("the openjellybean model library is unavailable")
    return localized_project(ASSETS_DIR / "clk_pulse", tmp_path / "clk_pulse_project", "clk_pulse", library)


@pytest.fixture
def sallen_project(tmp_path):
    """Schematic path of a per-test copy of the sallen_key asset (with its study config), library include resolved."""
    library = library_path()
    if library is None:
        pytest.skip("the openjellybean model library is unavailable")
    schematic = localized_project(ASSETS_DIR / "sallen_key", tmp_path / "sallen_key_project", "sallen_key", library)
    shutil.copy(ASSETS_DIR / "sallen_key" / "sallen_key.json", schematic.with_suffix(".json"))
    return schematic
