"""Source separation: full mix -> named stems."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol

import numpy as np
import soundfile as sf

CHUNK_S = 60
CONTEXT_S = 5


class Separator(Protocol):
    stems: tuple[str, ...]

    def separate(self, stereo_wav: Path, out_dir: Path) -> None:
        """Write one mono WAV per stem (`<out_dir>/<stem>.wav`), same length as the input."""
        ...


class DemucsSeparator:
    """Demucs htdemucs_6s: drums, bass, other, vocals, guitar, piano."""

    stems: tuple[str, ...] = ("drums", "bass", "other", "vocals", "guitar", "piano")

    def __init__(self, device: str) -> None:
        self._device = device
        self._model: Any = None

    def separate(self, stereo_wav: Path, out_dir: Path) -> None:
        """Separate in chunks and stream stems to disk, so memory stays flat with track length.

        Each chunk is processed with `CONTEXT_S` of extra audio on both sides, which is then
        trimmed, so chunk edges never show up in the stems.
        """
        model = self._load()
        with sf.SoundFile(stereo_wav) as src:
            if src.samplerate != model.samplerate or src.channels != 2:
                raise ValueError(f"expected stereo {model.samplerate} Hz input")
            sr, total = src.samplerate, src.frames
            mean, std = _mono_mean_std(src)
            chunk, context = CHUNK_S * sr, CONTEXT_S * sr
            writers = {
                name: sf.SoundFile(out_dir / f"{name}.wav", "w", sr, 1, subtype="PCM_16")
                for name in model.sources
            }
            try:
                for start in range(0, total, chunk):
                    lo, hi = max(0, start - context), min(total, start + chunk + context)
                    src.seek(lo)
                    audio = src.read(hi - lo, dtype="float32", always_2d=True)
                    stems = self._separate_chunk(model, audio, mean, std)
                    keep = slice(start - lo, start - lo + min(chunk, total - start))
                    for name, stem in zip(model.sources, stems, strict=True):
                        writers[name].write(np.clip(stem[keep], -1.0, 1.0))
            finally:
                for writer in writers.values():
                    writer.close()

    def _separate_chunk(
        self, model: Any, audio: np.ndarray, mean: float, std: float
    ) -> list[np.ndarray]:
        """(samples, 2) stereo -> one mono array per model source."""
        import torch
        from demucs.apply import apply_model

        wav = torch.from_numpy(audio.T.copy())
        wav.sub_(mean).div_(std)
        with torch.inference_mode():
            sources = apply_model(
                model,
                wav[None],
                device=self._device,
                shifts=1,
                split=True,
                overlap=0.25,
                progress=False,
            )[0]
        mono = sources.mean(1).mul_(std).add_(mean)  # (sources, samples)
        return [m.cpu().numpy() for m in mono]

    def _load(self) -> Any:
        if self._model is None:
            from demucs.pretrained import get_model

            model = get_model("htdemucs_6s").eval()
            if set(model.sources) != set(self.stems):
                raise RuntimeError(f"unexpected Demucs stems: {model.sources}")
            self._model = model
        return self._model


def _mono_mean_std(src: sf.SoundFile, block: int = 1 << 20) -> tuple[float, float]:
    """Mean and std of the mono downmix, streamed (Demucs normalizes its input by these)."""
    n, total, total_sq = 0, 0.0, 0.0
    src.seek(0)
    for data in src.blocks(blocksize=block, dtype="float64", always_2d=True):
        mono = data.mean(axis=1)
        n += mono.size
        total += float(mono.sum())
        total_sq += float((mono**2).sum())
    mean = total / max(n, 1)
    return mean, max((total_sq / max(n, 1) - mean**2) ** 0.5, 1e-8)
