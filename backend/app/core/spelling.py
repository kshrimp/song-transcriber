"""Key estimation (Krumhansl-Schmuckler) and pitch spelling."""

from __future__ import annotations

from collections.abc import Iterable

from app.core.types import Key

# Krumhansl-Kessler key profiles, index 0 = tonic.
_MAJOR = (6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88)
_MINOR = (6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17)

# Key signature for each major tonic pitch class. Enharmonic ties go to flats (jazz convention).
_MAJOR_FIFTHS = {0: 0, 7: 1, 2: 2, 9: 3, 4: 4, 11: 5, 6: -6, 1: -5, 8: -4, 3: -3, 10: -2, 5: -1}

_LETTERS_BY_FIFTH = "FCGDAEB"  # line of fifths, F = -1, C = 0, G = 1 ...
_LETTER_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def estimate_key(weighted_pitches: Iterable[tuple[int, float]]) -> Key:
    """`weighted_pitches`: (MIDI pitch, weight) pairs, typically weighted by duration."""
    histogram = [0.0] * 12
    for pitch, weight in weighted_pitches:
        histogram[pitch % 12] += weight
    if not any(histogram):
        return Key(0, "major", 0)

    best: tuple[float, int, str] = (-2.0, 0, "major")
    for tonic in range(12):
        for mode, profile in (("major", _MAJOR), ("minor", _MINOR)):
            rotated = [profile[(pc - tonic) % 12] for pc in range(12)]
            r = _pearson(histogram, rotated)
            if r > best[0]:
                best = (r, tonic, mode)
    _, tonic, mode = best
    relative_major = tonic if mode == "major" else (tonic + 3) % 12
    return Key(tonic, mode, _MAJOR_FIFTHS[relative_major])


def spell(pitch_class: int, key: Key) -> tuple[str, int]:
    """Pitch class -> (letter, alter) in a key.

    Diatonic notes get the key signature's spelling. Other notes take the spelling closest to
    the key's centre on the line of fifths (B♭ in C major, F♯ in G major). Minor keys lean one
    step sharp so the raised leading tone reads correctly (C♯ in D minor). Remaining ties go
    to sharps in sharp keys and flats otherwise.
    """
    fifths = key.fifths
    centre = fifths + (3 if key.mode == "minor" else 2)
    candidates = [k for k in range(-15, 20) if (7 * k) % 12 == pitch_class % 12]
    diatonic = [k for k in candidates if fifths - 1 <= k <= fifths + 5]
    if diatonic:
        k = diatonic[0]
    else:
        prefer_sharp = fifths > 0
        k = min(candidates, key=lambda c: (abs(c - centre), -c if prefer_sharp else c))
    return _LETTERS_BY_FIFTH[(k + 1) % 7], (k + 1) // 7


def pitch_name(midi: int, key: Key) -> str:
    """MIDI pitch -> music21-style name with octave, e.g. 'B-3', 'F#5'."""
    letter, alter = spell(midi % 12, key)
    octave = (midi - _LETTER_PC[letter] - alter) // 12 - 1
    accidental = "#" * alter if alter > 0 else "-" * -alter
    return f"{letter}{accidental}{octave}"


def key_label(key: Key) -> str:
    letter, alter = spell(key.tonic_pc, key)
    accidental = "♯" * alter if alter > 0 else "♭" * -alter
    return f"{letter}{accidental} {key.mode}"


def _pearson(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True))
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    return cov / (vx * vy) ** 0.5 if vx and vy else 0.0
