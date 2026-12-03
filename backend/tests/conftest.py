from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf


@pytest.fixture(scope="session")
def tone_wav(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """12 s of a quiet stereo tone: decodable audio with no licensing questions."""
    sr = 44100
    t = np.arange(12 * sr) / sr
    tone = 0.2 * np.sin(2 * np.pi * 440 * t)
    path = tmp_path_factory.mktemp("audio") / "tone.wav"
    sf.write(path, np.stack([tone, tone], axis=1), sr)
    return path
