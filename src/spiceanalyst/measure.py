"""Measurements on a sampled waveform, taken as the straight lines between consecutive samples."""

from bisect import bisect_left, bisect_right
from collections.abc import Sequence
from math import sqrt
from typing import NamedTuple


class GateStats(NamedTuple):
    t0: float  # the part of the requested gate that overlaps the run
    t1: float
    min: float | None
    max: float | None
    pp: float | None
    mean: float | None
    rms: float | None


def value_at(times: Sequence[float], values: Sequence[float], t: float) -> float | None:
    """The waveform's value at ``t``, interpolated linearly; None outside the run's time range.

    At a step (two samples at the same time) the later sample's value is returned.
    """
    if not times or t < times[0] or t > times[-1]:
        return None
    i = bisect_right(times, t)  # first sample after t
    if i == len(times) or times[i - 1] == t:
        return float(values[i - 1])
    ta, tb = times[i - 1], times[i]
    va, vb = values[i - 1], values[i]
    return float(va + (vb - va) * (t - ta) / (tb - ta))


def gate_stats(times: Sequence[float], values: Sequence[float], t0: float, t1: float) -> GateStats:
    """Min, max, peak-to-peak, time-weighted mean and RMS over ``t0 <= t <= t1``.

    The gate is clipped to the run; when the overlap has no width every statistic is None. Values
    at the gate edges are interpolated and count towards min and max. Mean and RMS integrate the
    piecewise-linear waveform exactly.
    """
    if not t0 < t1:
        raise ValueError("t0 must be less than t1")
    lo = max(t0, times[0]) if times else t0
    hi = min(t1, times[-1]) if times else t0
    if not times or not lo < hi:
        return GateStats(lo, max(lo, hi), None, None, None, None, None)
    start = bisect_right(times, lo)
    stop = bisect_left(times, hi)
    points = [(lo, value_at(times, values, lo))]
    points.extend((times[i], float(values[i])) for i in range(start, stop))
    points.append((hi, _value_before(times, values, hi)))
    low = min(v for _, v in points)
    high = max(v for _, v in points)
    area = 0.0
    square = 0.0
    for (ta, va), (tb, vb) in zip(points, points[1:]):
        dt = tb - ta
        area += (va + vb) / 2 * dt
        square += (va * va + va * vb + vb * vb) / 3 * dt
    span = hi - lo
    return GateStats(lo, hi, low, high, high - low, area / span, sqrt(max(square / span, 0.0)))


def _value_before(times: Sequence[float], values: Sequence[float], t: float) -> float:
    """The value at ``t`` approached from the left, so a step exactly at the gate end is excluded."""
    i = bisect_left(times, t)  # first sample at or after t
    if times[i] == t:
        return float(values[i])
    ta, tb = times[i - 1], times[i]
    va, vb = values[i - 1], values[i]
    return float(va + (vb - va) * (t - ta) / (tb - ta))
