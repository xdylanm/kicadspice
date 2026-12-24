"""Raw-file reader tests."""

from pathlib import Path

import pytest

from spiceanalyst.rawfile import RawReadError, read_raw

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


def test_reads_complex_ac():
    raw = read_raw(RAW_DIR / "rc_ac.raw")
    assert raw.is_complex
    frequency = [f.real for f in raw.get_wave("frequency")]
    assert frequency == pytest.approx([10, 100, 1e3, 1e4, 1e5])
    out = raw.get_wave("v(out)")
    assert len(out) == 5
    assert out[2] == pytest.approx(complex(0.5004870050222732, -0.499999762826052))
    assert raw.get_wave("v(in)")[0] == complex(1, 0)


def test_real_file_is_not_complex():
    raw = read_raw(RAW_DIR / "bjt_op.raw")
    assert not raw.is_complex
    assert isinstance(raw.get_wave("v(vcc)")[0], float)


def test_lone_real_in_complex_file_reads_as_real_part(tmp_path):
    """ngspice writes device vectors such as @q1[ic] as one real number in an AC plot."""
    text = (RAW_DIR / "rc_ac.raw").read_text().replace(
        "-9.979542742438036e-08,-9.989267655685867e-06", "3.645851197021850e-05", 1
    )
    path = tmp_path / "c.raw"
    path.write_text(text)
    assert read_raw(path).get_wave("i(vin)")[0] == complex(3.645851197021850e-05, 0)


def test_rejects_malformed_complex_pair(tmp_path):
    text = (RAW_DIR / "rc_ac.raw").read_text().replace("5.004870050222732e-01,-4.999997628260520e-01", "0.5,abc")
    path = tmp_path / "m.raw"
    path.write_text(text)
    with pytest.raises(RawReadError, match="non-numeric"):
        read_raw(path)


def test_rejects_truncated_complex(tmp_path):
    lines = (RAW_DIR / "rc_ac.raw").read_text().splitlines()
    path = tmp_path / "t.raw"
    path.write_text("\n".join(lines[:-3]))
    with pytest.raises(RawReadError, match="truncated"):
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
