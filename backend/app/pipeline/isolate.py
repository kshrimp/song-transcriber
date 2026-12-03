"""Sum an instrument's stems into its 'Isolated' playback / transcription source."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from app.fileio import atomic_path

CLIP = 0.99


def mix_stems(stems: list[Path], out: Path) -> None:
    """Summed at their real level: a quiet part stays quiet (no normalization), so 'Isolated'
    never turns separation bleed into something that sounds like a real track."""
    mix: np.ndarray | None = None
    sr = 0
    for path in stems:
        audio, sr = sf.read(path, dtype="float32")
        mix = audio if mix is None else mix + audio
    if mix is None:
        raise ValueError("no stems to mix")
    peak = float(np.max(np.abs(mix)))
    if peak > CLIP:  # only scale down, to avoid clipping when stems add up
        mix = mix * (CLIP / peak)
    with atomic_path(out) as tmp:
        sf.write(tmp, mix, sr, subtype="PCM_16")
