"""Reduce overlapping notes to a single melodic line."""

from __future__ import annotations

from app.core.types import MonoRule, Note

CHORD_WINDOW_S = 0.04


def to_monophonic(notes: list[Note], rule: MonoRule) -> list[Note]:
    """Notes starting within `CHORD_WINDOW_S` of each other compete; one wins per group.

    Each winner is cut off at the next winner's onset, so the result never overlaps.
    """
    ordered = sorted(notes, key=lambda n: n.onset)
    winners: list[Note] = []
    group: list[Note] = []
    for note in ordered:
        if group and note.onset - group[0].onset > CHORD_WINDOW_S:
            winners.append(_pick(group, rule))
            group = []
        group.append(note)
    if group:
        winners.append(_pick(group, rule))

    line: list[Note] = []
    for i, current in enumerate(winners):
        nxt = winners[i + 1] if i + 1 < len(winners) else None
        offset = current.offset if nxt is None else min(current.offset, nxt.onset)
        if offset > current.onset:
            line.append(Note(current.pitch, current.onset, offset, current.velocity))
    return line


def _pick(group: list[Note], rule: MonoRule) -> Note:
    if rule is MonoRule.HIGHEST:
        return max(group, key=lambda n: (n.pitch, n.velocity))
    return max(group, key=lambda n: (n.velocity, n.duration))
