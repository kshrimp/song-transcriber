"""Probe and decode the upload with ffmpeg."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from app.fileio import atomic_path
from app.pipeline.errors import PipelineError

SAMPLE_RATE = 44100


def probe_duration(path: Path) -> float:
    """Duration in seconds of the first audio stream. Raises PipelineError if there is none."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=codec_type:format=duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    info = json.loads(result.stdout or "{}")
    if result.returncode != 0 or not info.get("streams"):
        raise PipelineError("decoding", "no decodable audio stream in this file")
    try:
        return float(info["format"]["duration"])
    except (KeyError, ValueError) as exc:
        raise PipelineError("decoding", "could not read the audio duration") from exc


def decode(src: Path, stereo_out: Path, mono_out: Path) -> None:
    """Decode to 44.1 kHz 16-bit WAV: stereo for the separator, mono for everything else."""
    for out, channels in ((stereo_out, 2), (mono_out, 1)):
        with atomic_path(out) as tmp:
            _ffmpeg(
                [
                    "-i",
                    str(src),
                    "-vn",
                    "-ac",
                    str(channels),
                    "-ar",
                    str(SAMPLE_RATE),
                    "-c:a",
                    "pcm_s16le",
                    str(tmp),
                ]
            )


def _ffmpeg(args: list[str]) -> None:
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise PipelineError("decoding", result.stderr.strip()[-500:] or "ffmpeg failed")
