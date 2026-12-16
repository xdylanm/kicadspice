"""Windowing and min/max decimation of a sampled waveform, for plotting at a given pixel width."""

import math
from bisect import bisect_left, bisect_right
from collections.abc import Sequence
from typing import NamedTuple


class Window(NamedTuple):
    time: list[float]
    values: list[float]
    decimated: bool
    points: int  # samples of the run inside [t0, t1]


class WindowMany(NamedTuple):
    time: list[float]
    series: list[list[float]]  # one list per input series, each the same length as ``time``
    decimated: bool
    points: int  # samples of the run inside [t0, t1]


def window(times: Sequence[float], values: Sequence[float], t0: float, t1: float, width: int) -> Window:
    """The samples of ``values`` to draw for ``t0 <= t <= t1`` on a plot ``width`` pixels wide.

    At most ``2 * width`` samples inside the window are returned as they are. More than that are
    reduced to each pixel column's smallest and largest sample, in the order they occur, so peaks
    survive. The last sample before ``t0`` and the first after ``t1`` are added when they exist, so a
    line through the samples reaches both edges. ``times`` must be non-decreasing.
    """
    result = window_many(times, [values], t0, t1, width)
    return Window(result.time, result.series[0], result.decimated, result.points)


def window_many(
    times: Sequence[float], series: Sequence[Sequence[float]], t0: float, t1: float, width: int, log: bool = False
) -> WindowMany:
    """Like ``window`` for several series sampled at ``times``, on one shared time array.

    When decimating, each series keeps its own per-column minimum and maximum, and the returned
    samples are the sorted union of those indices, so every series keeps its extremes and every
    value is a recorded sample. With ``log`` the columns are equal in log10 of the x value (for a
    logarithmic frequency axis), which needs ``0 < t0``.
    """
    if width < 1:
        raise ValueError("width must be at least 1")
    if not t0 < t1:
        raise ValueError("t0 must be less than t1")
    if log and t0 <= 0:
        raise ValueError("a logarithmic window must start above 0")
    start = bisect_left(times, t0)
    stop = bisect_right(times, t1)
    points = stop - start
    if points <= 2 * width:
        indices = list(range(start, stop))
        decimated = False
    else:
        union: set[int] = set()
        for values in series:
            union.update(_min_max_indices(times, values, start, stop, t0, t1, width, log))
        indices = sorted(union)
        decimated = True
    if start > 0:
        indices.insert(0, start - 1)
    if stop < len(times):
        indices.append(stop)
    return WindowMany(
        [float(times[i]) for i in indices], [[float(values[i]) for i in indices] for values in series], decimated, points
    )


def _min_max_indices(
    times: Sequence[float],
    values: Sequence[float],
    start: int,
    stop: int,
    t0: float,
    t1: float,
    width: int,
    log: bool = False,
) -> list[int]:
    x = math.log10 if log else float
    x0 = x(t0)
    scale = width / (x(t1) - x0)
    last = width - 1
    indices: list[int] = []
    column = -1
    low = high = start
    for i in range(start, stop):
        c = min(int((x(times[i]) - x0) * scale), last)
        if c != column:
            if column >= 0:
                indices.extend(_ordered(low, high))
            column, low, high = c, i, i
            continue
        v = values[i]
        if v < values[low]:
            low = i
        elif v > values[high]:
            high = i
    if column >= 0:
        indices.extend(_ordered(low, high))
    return indices


def _ordered(a: int, b: int) -> tuple[int, ...]:
    return (a,) if a == b else (min(a, b), max(a, b))


class Resampled(NamedTuple):
    x: list[float]
    curves: list[list[list[float | None]]]  # per curve, one list per series, each as long as ``x``
    decimated: bool  # whether any column held more than two samples of a curve


def resample_curves(
    curves: Sequence[tuple[Sequence[float], Sequence[Sequence[float]]]],
    x0: float,
    x1: float,
    width: int,
    log: bool = False,
) -> Resampled:
    """Several curves, each sampled at its own x values, on one shared x array for a plot ``width`` pixels wide.

    ``curves`` holds ``(xs, series)`` pairs, ``xs`` non-decreasing and each series as long as ``xs``.
    The window ``[x0, x1]`` is split into ``width`` equal columns (equal in log10 with ``log``). The
    shared array is ``x0``, then two entries per column at a quarter and three quarters of its width,
    then ``x1``. In a column where a curve has more than one sample, its two values are that column's
    smallest and largest sample, the earlier one first, so peaks survive. A column with one sample keeps
    it in the slot nearer to it and interpolates the other, so a smooth curve sampled about once per
    column does not turn into steps. In a column with no samples, the values
    are interpolated linearly between the neighbouring samples (in log10(x) with ``log``). Outside a
    curve's own first and last sample its values are None.
    """
    if width < 1:
        raise ValueError("width must be at least 1")
    if not x0 < x1:
        raise ValueError("x0 must be less than x1")
    if log and x0 <= 0:
        raise ValueError("a logarithmic window must start above 0")
    fwd = math.log10 if log else float
    back = (lambda u: 10.0**u) if log else float
    a = fwd(x0)
    step = (fwd(x1) - a) / width
    shared = [float(x0)]
    for c in range(width):
        shared.append(back(a + (c + 0.25) * step))
        shared.append(back(a + (c + 0.75) * step))
    shared.append(float(x1))
    decimated = False
    out: list[list[list[float | None]]] = []
    for xs, series in curves:
        start = bisect_left(xs, x0)
        stop = bisect_right(xs, x1)
        columns = _columns_of(xs, start, stop, a, step, width, fwd)
        out_series = []
        for values in series:
            values_out, dense = _resample_series(xs, values, start, stop, columns, shared, width, log)
            decimated = decimated or dense
            out_series.append(values_out)
        out.append(out_series)
    return Resampled(shared, out, decimated)


def _columns_of(xs, start, stop, a, step, width, fwd) -> list[int]:
    last = width - 1
    return [min(max(int((fwd(xs[i]) - a) / step), 0), last) for i in range(start, stop)]


def _resample_series(xs, values, start, stop, columns, shared, width, log) -> tuple[list[float | None], bool]:
    lows: list[int | None] = [None] * width
    highs: list[int | None] = [None] * width
    counts = [0] * width
    for offset, c in enumerate(columns):
        i = start + offset
        counts[c] += 1
        low, high = lows[c], highs[c]
        if low is None:
            lows[c] = highs[c] = i
            continue
        v = values[i]
        if v < values[low]:
            lows[c] = i
        elif v > values[high]:
            highs[c] = i
    result: list[float | None] = [_interp(xs, values, shared[0], log)]
    for c in range(width):
        low, high = lows[c], highs[c]
        if low is None:
            result.append(_interp(xs, values, shared[1 + 2 * c], log))
            result.append(_interp(xs, values, shared[2 + 2 * c], log))
        elif counts[c] == 1:
            left, right = shared[1 + 2 * c], shared[2 + 2 * c]
            here = float(values[low])
            if abs(xs[low] - left) <= abs(xs[low] - right):
                result.append(here)
                result.append(_interp(xs, values, right, log))
            else:
                result.append(_interp(xs, values, left, log))
                result.append(here)
        else:
            first, second = (low, high) if low <= high else (high, low)
            result.append(float(values[first]))
            result.append(float(values[second]))
    result.append(_interp(xs, values, shared[-1], log))
    return result, any(n > 2 for n in counts)


def _interp(xs, values, x: float, log: bool) -> float | None:
    """The value at ``x`` on the straight line between neighbouring samples; None outside the samples."""
    if not len(xs) or x < xs[0] or x > xs[-1]:
        return None
    i = bisect_right(xs, x)
    if i == len(xs) or xs[i - 1] == x:
        return float(values[i - 1])
    xa, xb = xs[i - 1], xs[i]
    va, vb = values[i - 1], values[i]
    if log and xa > 0:
        t = (math.log10(x) - math.log10(xa)) / (math.log10(xb) - math.log10(xa))
    else:
        t = (x - xa) / (xb - xa)
    return float(va + (vb - va) * t)
