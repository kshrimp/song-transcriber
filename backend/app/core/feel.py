"""Swing vs straight feel, from where off-beat onsets fall inside the beat."""

from __future__ import annotations

from collections.abc import Iterable

from app.core.types import Feel

MIN_OFFBEATS = 20
SWING_RATIO = 1.5


def detect_feel(onset_beats: Iterable[float]) -> Feel:
    """`onset_beats` are fractional beat positions (see `timegrid.time_to_beat`).

    Straight eighths land near phase 0.5, swung eighths near 0.67.
    """
    phases = [q % 1.0 for q in onset_beats]
    offbeats = [p for p in phases if 0.3 <= p <= 0.85]
    if len(offbeats) < MIN_OFFBEATS:
        return Feel.STRAIGHT
    straight = sum(1 for p in offbeats if 0.42 <= p < 0.58)
    swung = sum(1 for p in offbeats if 0.58 <= p <= 0.78)
    return Feel.SWING if swung >= SWING_RATIO * max(straight, 1) else Feel.STRAIGHT
