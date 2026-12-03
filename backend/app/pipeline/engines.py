"""The set of models a pipeline run uses. Tests swap in fakes."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.pipeline.beats import BeatTracker
from app.pipeline.separate import Separator
from app.pipeline.transcribe import Transcriber
from app.settings import Settings


@dataclass(frozen=True)
class Engines:
    separator: Separator
    beat_tracker: BeatTracker
    transcribers: Mapping[str, Transcriber]


def default_engines(settings: Settings) -> Engines:
    """Real models. Each loads lazily on first use."""
    from app.pipeline.beats import BeatThisTracker
    from app.pipeline.device import resolve_device
    from app.pipeline.separate import DemucsSeparator
    from app.pipeline.transcribe import BasicPitchTranscriber, PianoTranscriber

    device = resolve_device(settings.device)
    return Engines(
        separator=DemucsSeparator(device),
        beat_tracker=BeatThisTracker(device),
        transcribers={"piano": PianoTranscriber(device), "basic_pitch": BasicPitchTranscriber()},
    )
