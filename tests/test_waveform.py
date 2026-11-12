"""Windowing and min/max decimation of waveforms."""

import pytest

from kicadspice.waveform import window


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
