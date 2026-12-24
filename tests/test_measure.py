"""Gate statistics and interpolation on piecewise-linear waveforms."""

from math import isclose, sqrt

import pytest

from spiceanalyst.measure import gate_stats, value_at


def test_ramp_statistics():
    times = [0.0, 0.25e-3, 0.5e-3, 1e-3]
    values = [0.0, 0.25, 0.5, 1.0]
    stats = gate_stats(times, values, 0.0, 1e-3)
    assert (stats.t0, stats.t1) == (0.0, 1e-3)
    assert (stats.min, stats.max, stats.pp) == (0.0, 1.0, 1.0)
    assert isclose(stats.mean, 0.5)
    assert isclose(stats.rms, 1 / sqrt(3))


def test_non_uniform_steps_are_time_weighted():
    times = [i * 1e-6 for i in range(100)] + [0.1e-3, 1e-3]
    values = [0.0] * 100 + [1.0, 1.0]
    stats = gate_stats(times, values, 0.0, 1e-3)
    assert isclose(stats.mean, 0.9005, rel_tol=1e-9)
    assert sum(values) / len(values) < 0.02


def test_gate_edges_are_interpolated_and_count_for_min_and_max():
    times = [0.0, 1.0, 2.0, 3.0]
    values = [0.0, 2.0, 4.0, 3.0]
    stats = gate_stats(times, values, 0.5, 2.5)
    assert stats.min == 1.0  # interpolated at 0.5, lower than any sample inside
    assert stats.max == 4.0
    assert isclose(stats.mean, (1.5 * 0.5 + 3.0 + 3.75 * 0.5) / 2.0)


def test_gate_partly_outside_the_run_is_clipped():
    stats = gate_stats([0.0, 1.0], [0.0, 1.0], -1.0, 0.5)
    assert (stats.t0, stats.t1) == (0.0, 0.5)
    assert (stats.min, stats.max) == (0.0, 0.5)
    assert isclose(stats.mean, 0.25)


@pytest.mark.parametrize("gate", [(2.0, 3.0), (-2.0, -1.0), (1.0, 2.0)])
def test_gate_without_overlap_has_no_statistics(gate):
    stats = gate_stats([0.0, 1.0], [0.0, 1.0], *gate)
    assert stats.min is stats.max is stats.pp is stats.mean is stats.rms is None


def test_gate_must_be_ordered():
    with pytest.raises(ValueError):
        gate_stats([0.0, 1.0], [0.0, 1.0], 0.5, 0.5)


def test_constant_waveform():
    stats = gate_stats([0.0, 1.0, 2.0], [-2.0, -2.0, -2.0], 0.0, 2.0)
    assert (stats.pp, stats.mean, stats.rms) == (0.0, -2.0, 2.0)


def test_step_inside_gate():
    stats = gate_stats([0.0, 1.0, 1.0, 2.0], [0.0, 0.0, 1.0, 1.0], 0.0, 2.0)
    assert isclose(stats.mean, 0.5)
    assert isclose(stats.rms, sqrt(0.5))


def test_value_at():
    times = [0.0, 1.0, 1.0, 2.0]
    values = [0.0, 2.0, 5.0, 7.0]
    assert value_at(times, values, 0.0) == 0.0
    assert value_at(times, values, 0.5) == 1.0
    assert value_at(times, values, 1.0) == 5.0  # step: the later sample
    assert value_at(times, values, 1.5) == 6.0
    assert value_at(times, values, 2.0) == 7.0
    assert value_at(times, values, -0.1) is None
    assert value_at(times, values, 2.1) is None
    assert value_at([], [], 0.0) is None
