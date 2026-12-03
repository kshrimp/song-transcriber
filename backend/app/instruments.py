"""The instrument choices offered to users. The pipeline reads this table and never
branches on instrument names: adding a choice means adding a row."""

from __future__ import annotations

from dataclasses import dataclass

from app.core.types import Layout, MonoRule


@dataclass(frozen=True, slots=True)
class InstrumentSpec:
    label: str
    stems: tuple[str, ...]  # separator stems summed into the instrument's source.wav
    transcriber: str  # key into the engines' transcriber registry
    pitch_range: tuple[int, int]  # inclusive MIDI range; anything outside is dropped
    monophonic: MonoRule | None  # None keeps polyphony
    layout: Layout
    transposable: bool  # viewer offers B♭ / E♭ transposition


# Demucs htdemucs_6s has no horn stem. In instrumental jazz, sax and trumpet land mostly in
# "vocals" and "other"; guitar and vibes in "guitar" and "other". Horns and Other share
# "other": the monophonic top line dominates Horns, comping chords dominate Other.
INSTRUMENTS: dict[str, InstrumentSpec] = {
    "piano": InstrumentSpec(
        "Piano", ("piano",), "piano", (21, 108), None, Layout.GRAND_STAFF, False
    ),
    "bass": InstrumentSpec(
        "Bass", ("bass",), "basic_pitch", (28, 60), MonoRule.LOUDEST, Layout.BASS_8VA, False
    ),
    "horns": InstrumentSpec(
        "Horns", ("vocals", "other"), "basic_pitch", (40, 93), MonoRule.HIGHEST, Layout.TREBLE, True
    ),
    "other": InstrumentSpec(
        "Other", ("guitar", "other"), "basic_pitch", (28, 100), None, Layout.GRAND_STAFF, False
    ),
}
