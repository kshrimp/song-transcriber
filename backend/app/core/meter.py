"""Infer beats per bar from beat and downbeat times."""

from __future__ import annotations

import itertools
from bisect import bisect_left
from collections import Counter

SUPPORTED_METERS = (3, 4)
DEFAULT_METER = 4


def infer_beats_per_bar(beats: tuple[float, ...], downbeats: tuple[float, ...]) -> int:
    """Mode of the beat count between consecutive downbeats: 3 or 4.

    Beat trackers often put a downbeat every 2 beats on 4/4 jazz; 2/4 is rare in jazz,
    so 2 is read as 4.
    """
    if len(beats) < 2 or len(downbeats) < 2:
        return DEFAULT_METER
    indices = [_nearest_index(beats, d) for d in sorted(downbeats)]
    counts = Counter(b - a for a, b in itertools.pairwise(indices) if b > a)
    if not counts:
        return DEFAULT_METER
    meter, _ = counts.most_common(1)[0]
    return meter if meter in SUPPORTED_METERS else DEFAULT_METER


def _nearest_index(sorted_times: tuple[float, ...], t: float) -> int:
    i = bisect_left(sorted_times, t)
    if i == 0:
        return 0
    if i == len(sorted_times):
        return i - 1
    return i if sorted_times[i] - t < t - sorted_times[i - 1] else i - 1
