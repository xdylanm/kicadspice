"""Shared test helpers."""

import shutil
from pathlib import Path

import pytest


def library_available() -> bool:
    return Path("~/Source/openjellybean/jellybean.lib").expanduser().is_file() and shutil.which("ngspice") is not None


needs_sim = pytest.mark.skipif(not library_available(), reason="ngspice or the openjellybean library is unavailable")
