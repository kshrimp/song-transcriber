"""Notes + beat grid -> engraved score (MusicXML) and quantized MIDI.

Steps a-e are pure functions in app.core; only this module touches music21.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from music21 import chord, clef, key, layout, meter, note, stream, tempo

from app.core.cleanup import clean_notes
from app.core.feel import detect_feel
from app.core.quantize import quantize
from app.core.spelling import estimate_key, key_label, pitch_name
from app.core.timegrid import tempo_bpm, time_to_beat
from app.core.types import BeatGrid, Feel, Key, Layout, Note, QuantizedEvent, ScoreMeta
from app.instruments import InstrumentSpec


@dataclass(frozen=True)
class Notation:
    events: list[QuantizedEvent]
    key: Key
    meta: ScoreMeta
    total_quarters: Fraction


def analyze(
    notes: Sequence[Note], grid: BeatGrid, spec: InstrumentSpec, duration_s: float
) -> Notation:
    """Pure: everything needed to engrave, without music21."""
    cleaned = clean_notes(notes, spec.pitch_range, spec.monophonic)
    feel = detect_feel(time_to_beat(n.onset, grid.beat_times) for n in cleaned)
    events = quantize(cleaned, grid.beat_times, feel, spec.layout)
    the_key = estimate_key((p, float(e.duration)) for e in events for p in e.pitches)

    bar = grid.beats_per_bar
    last_event = max((e.onset + e.duration for e in events), default=Fraction(0))
    audio_end = time_to_beat(duration_s, grid.beat_times)
    bars = max(1, math.ceil(max(float(last_event), audio_end) / bar))

    meta = ScoreMeta(
        bpm=tempo_bpm(grid.beat_times),
        beats_per_bar=bar,
        key=key_label(the_key),
        key_fifths=the_key.fifths,
        feel=feel,
        duration_s=duration_s,
    )
    return Notation(events, the_key, meta, Fraction(bars * bar))


def write_outputs(notation: Notation, layout_: Layout, musicxml: Path, midi: Path) -> None:
    written = _build_score(notation, layout_, octave_shift=1 if layout_ is Layout.BASS_8VA else 0)
    written.write("musicxml", fp=str(musicxml))
    sounding = _build_score(notation, layout_, octave_shift=0)
    sounding.write("midi", fp=str(midi))


def _build_score(notation: Notation, layout_: Layout, octave_shift: int) -> stream.Score:
    clefs: list[clef.Clef] = {
        Layout.GRAND_STAFF: [clef.TrebleClef(), clef.BassClef()],
        Layout.TREBLE: [clef.TrebleClef()],
        Layout.BASS_8VA: [clef.BassClef()],
    }[layout_]
    meta = notation.meta
    score = stream.Score()
    parts: list[stream.Part] = []
    for staff, staff_clef in enumerate(clefs):
        part: stream.Part = stream.PartStaff() if len(clefs) > 1 else stream.Part()
        part.insert(0, staff_clef)
        part.insert(0, key.KeySignature(meta.key_fifths))
        part.insert(0, meter.TimeSignature(f"{meta.beats_per_bar}/4"))
        if staff == 0:
            text = "Swing" if meta.feel is Feel.SWING else None
            part.insert(0, tempo.MetronomeMark(text=text, number=meta.bpm))
        for event in (e for e in notation.events if e.staff == staff):
            names = [pitch_name(p + 12 * octave_shift, notation.key) for p in event.pitches]
            element = note.Note(names[0]) if len(names) == 1 else chord.Chord(names)
            element.quarterLength = event.duration
            part.insert(event.onset, element)
        part.makeRests(
            refStreamOrTimeRange=[0, notation.total_quarters], fillGaps=True, inPlace=True
        )
        part.makeNotation(inPlace=True)
        parts.append(part)
        score.insert(0, part)
    if len(parts) > 1:
        score.insert(0, layout.StaffGroup(parts, symbol="brace", barTogether=True))
    return score
