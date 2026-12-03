"""Fast stand-ins for the ML models, with call counters."""

from __future__ import annotations

from pathlib import Path

import soundfile as sf

from app.core.types import Note, RawBeats
from app.pipeline.engines import Engines


class FakeSeparator:
    stems: tuple[str, ...] = ("drums", "bass", "other", "vocals", "guitar", "piano")

    def __init__(self, silent: frozenset[str] = frozenset()) -> None:
        self.calls = 0
        self.silent = silent  # stems that get only faint bleed, like a solo recording

    def separate(self, stereo_wav: Path, out_dir: Path) -> None:
        self.calls += 1
        audio, sr = sf.read(stereo_wav, dtype="float32", always_2d=True)
        for name in self.stems:
            level = 0.001 if name in self.silent else 0.5
            sf.write(out_dir / f"{name}.wav", audio.mean(axis=1) * level, sr, subtype="PCM_16")


class FakeBeatTracker:
    """120 bpm in 4/4, starting at 0.25 s."""

    def __init__(self) -> None:
        self.calls = 0

    def track(self, wav_path: Path) -> RawBeats:
        self.calls += 1
        duration = sf.info(wav_path).duration
        beats = tuple(0.25 + 0.5 * i for i in range(int(duration / 0.5)))
        return RawBeats(beats, beats[::4])


class FakeTranscriber:
    """An F-major arpeggio in swung eighths, octaves spread so every instrument keeps some."""

    def __init__(self) -> None:
        self.calls = 0

    def transcribe(self, wav_path: Path) -> list[Note]:
        self.calls += 1
        pitches = [41, 45, 48, 53, 57, 60, 65, 69, 72, 77]
        notes = []
        for i, pitch in enumerate(pitches * 4):
            beat = 0.25 + 0.5 * (i // 2)
            onset = beat + (0.0 if i % 2 == 0 else 0.33)  # swung off-beats at 2/3 of the beat
            notes.append(Note(pitch, onset, onset + 0.3, 80))
        return notes


def fake_engines(
    silent: frozenset[str] = frozenset(),
) -> tuple[Engines, FakeSeparator, FakeBeatTracker, FakeTranscriber]:
    separator, beats, transcriber = FakeSeparator(silent), FakeBeatTracker(), FakeTranscriber()
    engines = Engines(separator, beats, {"piano": transcriber, "basic_pitch": transcriber})
    return engines, separator, beats, transcriber
