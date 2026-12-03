"""Real models end to end on a synthesized clip (no licensing questions).

Run with: scripts/test --slow
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from app.core.types import Note
from app.fileio import read_json
from app.jobs import JobStore
from app.pipeline.engines import default_engines
from app.pipeline.run import run_part, run_shared
from app.settings import Settings

pytestmark = pytest.mark.slow

SR = 44100
BPM = 120
ARPEGGIO = [60, 64, 67, 72]  # C major, one note per beat


def _synth_clip(path: Path, seconds: float = 16.0) -> None:
    """Piano-ish decaying tones on every beat plus a kick on beat 1 for the beat tracker."""
    beat = 60 / BPM
    t = np.arange(int(seconds * SR)) / SR
    mix = np.zeros_like(t)
    for i in range(int(seconds / beat)):
        start = int(i * beat * SR)
        tt = t[: len(t) - start][: int(beat * SR)]
        freq = 440 * 2 ** ((ARPEGGIO[i % 4] - 69) / 12)
        tone = sum(np.sin(2 * np.pi * freq * k * tt) / k**1.5 for k in range(1, 6))
        mix[start : start + len(tt)] += 0.25 * tone * np.exp(-3 * tt)
        if i % 4 == 0:
            mix[start : start + len(tt)] += 0.5 * np.sin(2 * np.pi * 55 * tt) * np.exp(-30 * tt)
    sf.write(path, np.stack([mix, mix], axis=1) / np.abs(mix).max() * 0.8, SR)


@pytest.fixture(scope="module")
def processed(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("slow")
    clip = root / "clip.wav"
    _synth_clip(clip)
    store = JobStore(root / "jobs")
    paths = store.paths(store.create_from_file(clip))
    engines = default_engines(Settings())
    run_shared(paths, engines, lambda _: None)
    return paths, engines


def test_beats_match_the_synthesized_tempo(processed):
    paths, _ = processed
    beats = read_json(paths.beats)
    intervals = np.diff(beats["beat_times"])
    assert np.median(intervals) == pytest.approx(60 / BPM, rel=0.05)


@pytest.mark.parametrize("instrument", ["piano", "bass", "horns", "other"])
def test_every_instrument_produces_a_score(processed, instrument):
    paths, engines = processed
    meta = run_part(paths, instrument, engines, lambda _: None)
    assert meta.beats_per_bar in (3, 4)
    assert b"<score-partwise" in paths.musicxml(instrument).read_bytes()


def test_piano_hears_the_arpeggio(processed):
    paths, engines = processed
    run_part(paths, "piano", engines, lambda _: None)
    notes = [Note(**n) for n in read_json(paths.notes("piano"))]
    heard = {n.pitch for n in notes}
    assert len(heard & set(ARPEGGIO)) >= 3
