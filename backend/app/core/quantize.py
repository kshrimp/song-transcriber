"""Snap performed notes to the score grid and group them into one voice per staff."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from fractions import Fraction

from app.core.timegrid import time_to_beat
from app.core.types import Feel, Layout, Note, QuantizedEvent

MIDDLE_C = 60
STRAIGHT_STEP = Fraction(1, 4)  # 16th notes
SWING_STEP = Fraction(1, 2)  # swung eighths, written straight

# Swing: performed phase within the beat -> written phase.
_SWING_TARGETS: tuple[tuple[float, Fraction], ...] = (
    (0.0, Fraction(0)),
    (2 / 3, Fraction(1, 2)),
    (1.0, Fraction(1)),
)


def grid_step(feel: Feel) -> Fraction:
    return SWING_STEP if feel is Feel.SWING else STRAIGHT_STEP


def snap(q: float, feel: Feel) -> Fraction:
    """Fractional beat position -> nearest written grid position."""
    if feel is Feel.STRAIGHT:
        return Fraction(round(q * 4), 4)
    beat = math.floor(q)
    phase = q - beat
    _, written = min(_SWING_TARGETS, key=lambda target: abs(phase - target[0]))
    return beat + written


def staff_for(pitch: int, layout: Layout) -> int:
    if layout is Layout.GRAND_STAFF:
        return 0 if pitch >= MIDDLE_C else 1
    return 0


def quantize(
    notes: Sequence[Note],
    beat_times: Sequence[float],
    feel: Feel,
    layout: Layout,
) -> list[QuantizedEvent]:
    """Returns events sorted by (staff, onset). Notes before bar 1 are dropped.

    Notes sharing a snapped onset on a staff become one chord. A chord lasts as long as its
    longest note, but never past the next onset on the same staff: one voice per staff.
    """
    step = grid_step(feel)
    chords: dict[tuple[int, Fraction], list[tuple[int, Fraction]]] = defaultdict(list)
    for note in notes:
        onset = snap(time_to_beat(note.onset, beat_times), feel)
        if onset < 0:
            continue
        offset = snap(time_to_beat(note.offset, beat_times), feel)
        duration = max(offset - onset, step)
        chords[(staff_for(note.pitch, layout), onset)].append((note.pitch, duration))

    events: list[QuantizedEvent] = []
    by_staff: dict[int, list[Fraction]] = defaultdict(list)
    for staff, onset in sorted(chords):
        by_staff[staff].append(onset)
    for staff, onsets in sorted(by_staff.items()):
        for onset, nxt in zip(onsets, [*onsets[1:], None], strict=True):
            members = chords[(staff, onset)]
            duration = max(d for _, d in members)
            if nxt is not None:
                duration = min(duration, nxt - onset)
            pitches = tuple(sorted({p for p, _ in members}))
            events.append(QuantizedEvent(staff, onset, duration, pitches))
    return events
