"""Measure which instruments are playing, from the separated stems."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from app.core.presence import active_fraction
from app.instruments import INSTRUMENTS

WINDOW_S = 1.0


def presence(mix: Path, stem_path: dict[str, Path]) -> dict[str, float]:
    """Instrument -> fraction of the recording in which it is audibly playing."""
    audio, sr = sf.read(mix, dtype="float32")
    mix_rms = _window_rms(audio, sr)
    fractions: dict[str, float] = {}
    for instrument, spec in INSTRUMENTS.items():
        summed = np.sum([sf.read(stem_path[s], dtype="float32")[0] for s in spec.stems], axis=0)
        fractions[instrument] = round(active_fraction(_window_rms(summed, sr), mix_rms), 4)
    return fractions


def _window_rms(audio: np.ndarray, sr: int) -> list[float]:
    window = int(WINDOW_S * sr)
    n = len(audio) // window
    frames = audio[: n * window].reshape(n, window)
    return np.sqrt((frames**2).mean(axis=1)).tolist()
