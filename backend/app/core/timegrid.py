"""Beat grid construction and seconds <-> beat-position conversion."""

from __future__ import annotations

import itertools
from bisect import bisect_right
from collections.abc import Sequence
from statistics import median

from app.core.types import BeatGrid, RawBeats


def build_grid(raw: RawBeats, beats_per_bar: int) -> BeatGrid:
    """Anchor q = 0 at a downbeat and keep every detected beat after it.

    Bar 1 starts at the first detected downbeat. Detected beats before it (a pickup or an
    intro) are kept by prepending whole bars, extrapolating with the median beat interval
    where the tracker found nothing. The result: the score starts with rests, not a pickup bar.
    """
    beats = sorted(raw.beats)
    if len(beats) < 2:
        raise ValueError("need at least two beats to build a grid")
    ibi = median(b - a for a, b in itertools.pairwise(beats))

    first_db = min(raw.downbeats) if raw.downbeats else beats[0]
    anchor = min(range(len(beats)), key=lambda i: abs(beats[i] - first_db))
    before, after = beats[:anchor], beats[anchor:]

    prepended: list[float] = []  # descending
    bar_start = after[0]
    while before and before[0] < bar_start - ibi / 2:  # detected beats remain before bar 1
        for _ in range(beats_per_bar):
            idx = len(before) - len(prepended) - 1
            previous = prepended[-1] if prepended else after[0]
            prepended.append(before[idx] if idx >= 0 else previous - ibi)
        bar_start = prepended[-1]

    return BeatGrid(beats_per_bar, (*reversed(prepended), *after))


def time_to_beat(t: float, beat_times: Sequence[float]) -> float:
    """Audio time -> fractional quarter-note position.

    Linear between beats; extrapolated with the first/last interval outside them.
    """
    n = len(beat_times)
    i = bisect_right(beat_times, t) - 1
    i = max(0, min(i, n - 2))
    t0, t1 = beat_times[i], beat_times[i + 1]
    return i + (t - t0) / (t1 - t0)


def beat_to_time(q: float, beat_times: Sequence[float]) -> float:
    """Inverse of `time_to_beat`."""
    n = len(beat_times)
    i = max(0, min(int(q // 1), n - 2))
    t0, t1 = beat_times[i], beat_times[i + 1]
    return t0 + (q - i) * (t1 - t0)


def tempo_bpm(beat_times: Sequence[float]) -> int:
    intervals = [b - a for a, b in itertools.pairwise(beat_times)]
    return round(60 / median(intervals))
