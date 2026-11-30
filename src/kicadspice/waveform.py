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
