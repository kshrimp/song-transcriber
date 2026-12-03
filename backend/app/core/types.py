"""Plain data passed between pipeline stages. No I/O, no ML imports."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Note:
    """A transcribed note in audio time (seconds)."""

    pitch: int  # MIDI note number, sounding pitch
    onset: float
    offset: float
    velocity: int = 80  # 1..127

    @property
    def duration(self) -> float:
        return self.offset - self.onset


@dataclass(frozen=True, slots=True)
class RawBeats:
    """Beat tracker output, in seconds."""

    beats: tuple[float, ...]
    downbeats: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class BeatGrid:
    """`beat_times[q]` is the audio time of quarter note `q`; q = 0 is the downbeat of bar 1.

    This is the contract the frontend cursor depends on (written as beats.json).
    """

    beats_per_bar: int
    beat_times: tuple[float, ...]


class Feel(StrEnum):
    STRAIGHT = "straight"
    SWING = "swing"


class Layout(StrEnum):
    GRAND_STAFF = "grand_staff"  # treble + bass, split at middle C
    TREBLE = "treble"  # single treble staff
    BASS_8VA = "bass_8va"  # bass clef, written an octave above sounding pitch


class MonoRule(StrEnum):
    HIGHEST = "highest"  # keep the top note: lead lines (horns)
    LOUDEST = "loudest"  # keep the strongest note: suppresses harmonics (bass)


@dataclass(frozen=True, slots=True)
class QuantizedEvent:
    """A note or chord on the score grid. Positions are in quarter notes from bar 1."""

    staff: int  # 0 = top staff
    onset: Fraction
    duration: Fraction
    pitches: tuple[int, ...]  # sounding MIDI pitches, ascending


@dataclass(frozen=True, slots=True)
class Key:
    tonic_pc: int  # 0 = C
    mode: str  # "major" | "minor"
    fifths: int  # key signature: >0 sharps, <0 flats


@dataclass(frozen=True, slots=True)
class ScoreMeta:
    bpm: int
    beats_per_bar: int
    key: str  # human readable, e.g. "E♭ major"
    key_fifths: int
    feel: Feel
    duration_s: float
