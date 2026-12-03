"""Where every artifact of a job lives on disk (see SPEC-v1 §5.3)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class JobPaths:
    root: Path

    @property
    def status(self) -> Path:
        return self.root / "status.json"

    @property
    def input(self) -> Path:
        matches = sorted(self.root.glob("input.*"))
        if not matches:
            raise FileNotFoundError(f"no input file in {self.root}")
        return matches[0]

    @property
    def mix_stereo(self) -> Path:
        """Stereo decode, kept for the separator (which works best on stereo)."""
        return self.root / "mix_stereo.wav"

    @property
    def audio(self) -> Path:
        """Mono full mix: playback and beat tracking."""
        return self.root / "audio.wav"

    @property
    def stems_dir(self) -> Path:
        return self.root / "stems"

    def stem(self, name: str) -> Path:
        return self.stems_dir / f"{name}.wav"

    @property
    def presence(self) -> Path:
        """Instrument -> fraction of the recording in which it is playing."""
        return self.root / "presence.json"

    @property
    def beats(self) -> Path:
        return self.root / "beats.json"

    def part_dir(self, instrument: str) -> Path:
        return self.root / "parts" / instrument

    def source(self, instrument: str) -> Path:
        return self.part_dir(instrument) / "source.wav"

    def notes(self, instrument: str) -> Path:
        return self.part_dir(instrument) / "notes.json"

    def musicxml(self, instrument: str) -> Path:
        return self.part_dir(instrument) / "score.musicxml"

    def midi(self, instrument: str) -> Path:
        return self.part_dir(instrument) / "score.mid"

    def meta(self, instrument: str) -> Path:
        return self.part_dir(instrument) / "meta.json"
