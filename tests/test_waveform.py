"""Windowing and min/max decimation of waveforms."""

import math

import pytest

from kicadspice.waveform import window, window_many


def ramp(n: int) -> tuple[list[float], list[float]]:
    times = [i * 1e-6 for i in range(n)]
    return times, [float(i) for i in range(n)]


def test_short_window_is_full_resolution_with_edge_neighbours():
    times, values = ramp(1000)
    result = window(times, values, times[100], times[399], 500)
    assert result.decimated is False
    assert result.points == 300
    assert result.time[0] == times[99] and result.time[-1] == times[400]
    assert result.values[1:-1] == values[100:400]


def test_window_at_run_edges_has_no_neighbour_beyond():
    times, values = ramp(50)
    result = window(times, values, times[0], times[-1], 100)
    assert result.time == times and result.values == values


def test_window_between_samples_still_reaches_edges():
    times, values = ramp(10)
    result = window(times, values, 2.5e-6, 2.6e-6, 100)
    assert result.points == 0
    assert result.time == [times[2], times[3]]


def test_long_window_is_decimated_and_keeps_extremes():
    n = 100_000
    times = [i * 1e-9 for i in range(n)]
    values = [0.0] * n
    values[54_321] = 5.0  # one-sample spike
    values[777] = -2.0
    result = window(times, values, times[0], times[-1], 500)
    assert result.decimated is True
    assert result.points == n
    assert len(result.time) <= 1002
    assert 5.0 in result.values and -2.0 in result.values
    assert times[54_321] in result.time
    assert result.time == sorted(result.time)


def test_decimated_column_emits_min_and_max_in_time_order():
    times = [i / 10 for i in range(10)]
    values = [0, 3, 1, -4, 2, 0, 0, 0, 0, 0]
    result = window(times, values, 0.0, 0.9, 2)  # 10 samples > 2 * 2 -> columns of 5
    assert result.decimated is True
    assert result.values == [3.0, -4.0, 0.0]  # max (t=0.1) before min (t=0.3); flat column -> one sample


@pytest.mark.parametrize(("t0", "t1", "width"), [(1.0, 1.0, 10), (2.0, 1.0, 10), (0.0, 1.0, 0)])
def test_invalid_window_rejected(t0, t1, width):
    with pytest.raises(ValueError):
        window([0.0, 1.0], [0.0, 1.0], t0, t1, width)


def test_window_many_keeps_extremes_of_every_series():
    n = 100_000
    times = [i * 1e-9 for i in range(n)]
    a = [0.0] * n
    b = [1.0] * n
    a[12_345] = 5.0  # spike in one series
    b[87_654] = -3.0  # dip in another
    result = window_many(times, [a, b], times[0], times[-1], 500)
    assert result.decimated is True
    assert result.points == n
    assert len(result.time) <= 2 * 2 * 500 + 2
    assert times[12_345] in result.time and times[87_654] in result.time
    assert 5.0 in result.series[0] and -3.0 in result.series[1]
    assert result.time == sorted(result.time)
    assert all(len(values) == len(result.time) for values in result.series)


def test_window_many_sample_count_bound():
    n = 50_000
    times = [i * 1e-9 for i in range(n)]
    series = [[float((i * k) % 97) for i in range(n)] for k in (1, 3, 7)]
    result = window_many(times, series, times[10_000], times[40_000], 200)
    inside = [t for t in result.time if times[10_000] <= t <= times[40_000]]
    assert len(inside) <= 3 * 2 * 200
    assert len(result.time) <= 3 * 2 * 200 + 2


def test_window_many_full_resolution_keeps_every_sample():
    times, values = ramp(1000)
    other = [-v for v in values]
    result = window_many(times, [values, other], times[100], times[399], 500)
    assert result.decimated is False
    assert result.points == 300
    assert result.time == times[99:401]
    assert result.series[0] == values[99:401] and result.series[1] == other[99:401]


def test_log_columns_keep_a_narrow_peak():
    """Equal-ratio columns: a one-sample peak in the top decade survives decimation."""
    frequencies = [10 ** (k / 10000) for k in range(60001)]  # 1 Hz to 1 MHz, 10000 points per decade
    peak = 45000
    values = [1.0] * len(frequencies)
    values[peak] = 50.0
    result = window_many(frequencies, [values], frequencies[0], frequencies[-1], 300, log=True)
    assert result.decimated
    assert frequencies[peak] in result.time
    assert len(result.time) <= 2 * 300 + 2


def test_log_window_must_start_above_zero():
    with pytest.raises(ValueError):
        window_many([0.0, 1.0, 2.0], [[1.0, 2.0, 3.0]], 0.0, 2.0, 10, log=True)


def test_linear_columns_unchanged_by_the_log_flag_default():
    times = [i / 1000 for i in range(10001)]
    values = [math.sin(t * 50) for t in times]
    assert window_many(times, [values], 0, 10, 100) == window_many(times, [values], 0, 10, 100, log=False)
