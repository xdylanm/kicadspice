"""Raw-file reader tests."""

from pathlib import Path

import pytest

from kicadspice.rawfile import RawReadError, read_raw

RAW_DIR = Path(__file__).parent / "assets" / "raw"


def test_reads_operating_point():
    raw = read_raw(RAW_DIR / "bjt_op.raw")
    assert raw.get_wave("v(/vout)") == [pytest.approx(4.999999899998003)]
    assert raw.get_wave("v(vcc)") == [5.0]


def test_reads_transient():
    raw = read_raw(RAW_DIR / "bjt_tran.raw")
    times = raw.get_wave("time")
    assert len(times) == 87
    assert times[0] == 0.0 and times[1] == pytest.approx(2e-11)
    assert len(raw.get_wave("v(/vin)")) == 87


def test_variable_lookup_is_case_insensitive():
    raw = read_raw(RAW_DIR / "bjt_op.raw")
    assert raw.get_wave("V(/Vout)") == raw.get_wave("v(/vout)")


def test_missing_variable_raises_keyerror():
    with pytest.raises(KeyError):
        read_raw(RAW_DIR / "bjt_op.raw").get_wave("v(nope)")


def test_rejects_complex(tmp_path):
    text = (RAW_DIR / "bjt_op.raw").read_text().replace("Flags: real", "Flags: complex")
    path = tmp_path / "c.raw"
    path.write_text(text)
    with pytest.raises(RawReadError, match="[Cc]omplex"):
        read_raw(path)


def test_rejects_truncated(tmp_path):
    lines = (RAW_DIR / "bjt_tran.raw").read_text().splitlines()
    path = tmp_path / "t.raw"
    path.write_text("\n".join(lines[:-10]))
    with pytest.raises(RawReadError, match="truncated"):
        read_raw(path)


def test_rejects_missing_values_section(tmp_path):
    path = tmp_path / "h.raw"
    path.write_text("Title: x\nFlags: real\nNo. Variables: 1\nNo. Points: 1\n")
    with pytest.raises(RawReadError):
        read_raw(path)


def test_rejects_unreadable_file(tmp_path):
    with pytest.raises(RawReadError):
        read_raw(tmp_path / "absent.raw")
