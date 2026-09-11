"""Basic version tests."""

import kicadspice


def test_version_is_string():
    assert isinstance(kicadspice.__version__, str)


def test_version_value():
    assert kicadspice.__version__ == "0.1"
