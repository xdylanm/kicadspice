"""Windowing and min/max decimation of waveforms."""

import math

import pytest

from spiceanalyst.waveform import resample_curves, window, window_many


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


# --- resample_curves ---


def test_resample_shares_one_x_array_of_two_per_column_plus_ends():
    a = ramp(1000)
    b = ([t * 1.3 for t in a[0][:700]], [[2.0] * 700])
    result = resample_curves([(a[0], [a[1]]), b], 0.0, 1e-3, 50)
    assert len(result.x) == 2 * 50 + 2
    assert result.x[0] == 0.0 and result.x[-1] == 1e-3
    assert result.x == sorted(result.x)
    assert all(len(series) == len(result.x) for curve in result.curves for series in curve)


def test_resample_keeps_a_one_sample_spike():
    n = 100_000
    times = [i * 1e-9 for i in range(n)]
    values = [0.0] * n
    values[54_321] = 5.0
    result = resample_curves([(times, [values])], times[0], times[-1], 200)
    assert result.decimated is True
    assert 5.0 in result.curves[0][0]


def test_resample_keeps_min_and_max_in_occurrence_order():
    times = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
    values = [0.0, 3.0, 1.0, -2.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0]
    result = resample_curves([(times, [values])], 0.0, 0.9, 2)
    first_column = result.curves[0][0][1:3]
    assert first_column == [3.0, -2.0]  # the max came first


def test_resample_has_no_steps_at_one_sample_per_column():
    times = [i * 1e-6 for i in range(1000)]
    values = [1 - math.exp(-t / 2e-4) for t in times]
    result = resample_curves([(times, [values])], 0.0, times[-1], 1000)
    curve = result.curves[0][0]
    # a rising curve stays rising: no column repeats its one sample in both slots
    assert all(b > a for a, b in zip(curve[1:-1], curve[2:-1]))


def test_resample_interpolates_when_zoomed_in():
    times = [0.0, 1.0, 2.0]
    values = [0.0, 10.0, 0.0]
    result = resample_curves([(times, [values])], 0.0, 2.0, 400)
    assert result.decimated is False
    curve = result.curves[0][0]
    assert None not in curve
    # columns holding no sample are on the straight lines between the samples
    for x, v in zip(result.x[3:-3], curve[3:-3]):
        if abs(x - 1.0) > 0.01:
            assert v == pytest.approx(10.0 * (1 - abs(x - 1.0)), abs=1e-9)
    assert 10.0 in curve  # the sample itself is kept


def test_resample_is_none_outside_a_curves_span():
    short = ([0.4, 0.5, 0.6], [[1.0, 2.0, 3.0]])
    result = resample_curves([short], 0.0, 1.0, 10)
    values = result.curves[0][0]
    for x, v in zip(result.x, values):
        if x < 0.4 or x > 0.6:
            assert v is None
    assert result.curves[0][0][0] is None and result.curves[0][0][-1] is None


def test_resample_log_columns_are_equal_in_log10():
    freqs = [10.0 ** (k / 10) for k in range(0, 61)]  # 1 Hz .. 1 MHz
    mags = [1.0] * len(freqs)
    result = resample_curves([(freqs, [mags, mags])], 1.0, 1e6, 6, log=True)
    quarters = result.x[1:-1:2]
    assert [math.log10(x) for x in quarters] == pytest.approx([0.25, 1.25, 2.25, 3.25, 4.25, 5.25])
    assert len(result.curves[0]) == 2


def test_resample_interpolates_in_log10_on_a_log_scale():
    freqs = [1.0, 100.0]
    values = [0.0, 2.0]  # 2 * log10(f) / 2 on a straight line in log10(f)
    result = resample_curves([(freqs, [values])], 2.0, 50.0, 1, log=True)
    for x, v in zip(result.x, result.curves[0][0]):
        assert v == pytest.approx(math.log10(x), abs=1e-12)


@pytest.mark.parametrize("x0, x1, width, log", [(1.0, 1.0, 10, False), (0.0, 1.0, 0, False), (0.0, 1.0, 10, True)])
def test_resample_rejects_bad_windows(x0, x1, width, log):
    with pytest.raises(ValueError):
        resample_curves([([0.0, 1.0], [[0.0, 1.0]])], x0, x1, width, log)
