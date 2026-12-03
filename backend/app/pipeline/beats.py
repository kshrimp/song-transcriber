"""Beat and downbeat tracking on the full mix."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol

from app.core.types import RawBeats


class BeatTracker(Protocol):
    def track(self, wav_path: Path) -> RawBeats: ...


class BeatThisTracker:
    """CPJKU "Beat This!" (final0 checkpoint), minimal post-processing (no madmom)."""

    def __init__(self, device: str) -> None:
        self._device = device
        self._model: Any = None

    def track(self, wav_path: Path) -> RawBeats:
        if self._model is None:
            from beat_this.inference import File2Beats

            self._model = File2Beats(checkpoint_path="final0", device=self._device, dbn=False)
        beats, downbeats = self._model(str(wav_path))
        return RawBeats(tuple(float(b) for b in beats), tuple(float(d) for d in downbeats))
