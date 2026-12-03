"""Audio -> notes. One class per model; instruments pick one via the registry."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any, Protocol

from app.core.types import Note


class Transcriber(Protocol):
    def transcribe(self, wav_path: Path) -> list[Note]: ...


class PianoTranscriber:
    """ByteDance high-resolution piano transcription (Kong et al.). Pedal events are ignored."""

    def __init__(self, device: str) -> None:
        self._device = device
        self._model: Any = None

    def transcribe(self, wav_path: Path) -> list[Note]:
        import librosa
        import torch
        from piano_transcription_inference import PianoTranscription, sample_rate

        if self._model is None:
            self._model = PianoTranscription(device=torch.device(self._device))
        # The package's own load_audio is broken on current librosa; load it ourselves.
        audio, _ = librosa.load(wav_path, sr=sample_rate, mono=True)
        with tempfile.TemporaryDirectory() as tmp:
            result = self._model.transcribe(audio, str(Path(tmp) / "out.mid"))
        return [
            Note(
                int(e["midi_note"]),
                float(e["onset_time"]),
                float(e["offset_time"]),
                int(e["velocity"]),
            )
            for e in result["est_note_events"]
        ]


class BasicPitchTranscriber:
    """Spotify Basic Pitch (instrument-agnostic, polyphonic), run through its ONNX model."""

    def __init__(self, onset_threshold: float = 0.5, frame_threshold: float = 0.3) -> None:
        self._onset_threshold = onset_threshold
        self._frame_threshold = frame_threshold
        self._model: Any = None

    def transcribe(self, wav_path: Path) -> list[Note]:
        from basic_pitch import ICASSP_2022_MODEL_PATH
        from basic_pitch.inference import Model, predict

        if self._model is None:
            self._model = Model(ICASSP_2022_MODEL_PATH)
        _, _, events = predict(
            wav_path,
            self._model,
            onset_threshold=self._onset_threshold,
            frame_threshold=self._frame_threshold,
        )
        return [
            Note(int(pitch), float(start), float(end), max(1, min(127, round(amp * 127))))
            for start, end, pitch, amp, _bends in events
        ]
