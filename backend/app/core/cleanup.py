"""Per-instrument note cleanup before notation."""

from __future__ import annotations

from collections.abc import Iterable

from app.core.monophonic import to_monophonic
from app.core.types import MonoRule, Note

MIN_NOTE_S = 0.05


def clean_notes(
    notes: Iterable[Note], pitch_range: tuple[int, int], monophonic: MonoRule | None
) -> list[Note]:
    """Drop blips and out-of-range notes (bleed from other stems), then reduce to one line."""
    low, high = pitch_range
    kept = [n for n in notes if low <= n.pitch <= high and n.duration >= MIN_NOTE_S]
    return to_monophonic(kept, monophonic) if monophonic else sorted(kept, key=lambda n: n.onset)
