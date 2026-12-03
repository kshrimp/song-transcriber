"""Run the pipeline stages for a job. Each stage skips itself if its output already exists,
so re-runs resume where they stopped and switching instrument reuses the shared stages."""

from __future__ import annotations

import argparse
import logging
import shutil
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from app.core.meter import infer_beats_per_bar
from app.core.presence import is_present
from app.core.timegrid import build_grid
from app.core.types import BeatGrid, Feel, Note, ScoreMeta
from app.fileio import atomic_path, read_json, write_json
from app.instruments import INSTRUMENTS
from app.paths import JobPaths
from app.pipeline import detect, ingest, isolate, notate
from app.pipeline.engines import Engines
from app.pipeline.errors import PipelineError

Report = Callable[[str], None]  # called with the stage name before a stage runs

log = logging.getLogger(__name__)


def run_shared(paths: JobPaths, engines: Engines, report: Report) -> None:
    if not paths.audio.exists() or not paths.mix_stereo.exists():
        report("decoding")
        ingest.decode(paths.input, paths.mix_stereo, paths.audio)

    if not all(paths.stem(s).exists() for s in engines.separator.stems):
        report("separating")
        tmp_dir = paths.stems_dir.with_name("stems.tmp")
        shutil.rmtree(tmp_dir, ignore_errors=True)
        tmp_dir.mkdir(parents=True)
        engines.separator.separate(paths.mix_stereo, tmp_dir)
        shutil.rmtree(paths.stems_dir, ignore_errors=True)
        tmp_dir.rename(paths.stems_dir)

    if not paths.presence.exists():
        report("detecting")
        stems = {s: paths.stem(s) for s in engines.separator.stems}
        write_json(paths.presence, detect.presence(paths.audio, stems))

    if not paths.beats.exists():
        report("tracking_beats")
        raw = engines.beat_tracker.track(paths.audio)
        if len(raw.beats) < 2:
            raise PipelineError("tracking_beats", "no steady beat found in this recording")
        grid = build_grid(raw, infer_beats_per_bar(raw.beats, raw.downbeats))
        write_json(
            paths.beats, {"beats_per_bar": grid.beats_per_bar, "beat_times": list(grid.beat_times)}
        )


def run_part(paths: JobPaths, instrument: str, engines: Engines, report: Report) -> ScoreMeta:
    spec = INSTRUMENTS[instrument]
    if not detected(paths)[instrument]:
        found = [INSTRUMENTS[i].label for i, present in detected(paths).items() if present]
        raise PipelineError(
            "detecting",
            f"No {spec.label.lower()} found in this recording. "
            f"Found: {', '.join(found) if found else 'nothing we can transcribe'}.",
        )

    if not paths.source(instrument).exists():
        report("isolating")
        isolate.mix_stems([paths.stem(s) for s in spec.stems], paths.source(instrument))

    if not paths.notes(instrument).exists():
        report("transcribing")
        notes = engines.transcribers[spec.transcriber].transcribe(paths.source(instrument))
        write_json(paths.notes(instrument), [asdict(n) for n in notes])

    outputs = (paths.musicxml(instrument), paths.midi(instrument), paths.meta(instrument))
    if not all(p.exists() for p in outputs):
        report("notating")
        notes = [Note(**n) for n in read_json(paths.notes(instrument))]
        beats = read_json(paths.beats)
        grid = BeatGrid(beats["beats_per_bar"], tuple(beats["beat_times"]))
        duration_s = ingest.probe_duration(paths.audio)
        notation = notate.analyze(notes, grid, spec, duration_s)
        with atomic_path(outputs[0]) as xml, atomic_path(outputs[1]) as mid:
            notate.write_outputs(notation, spec.layout, xml, mid)
        write_json(outputs[2], asdict(notation.meta))

    return load_meta(paths, instrument)


def detected(paths: JobPaths) -> dict[str, bool]:
    """Instrument -> playing in this recording (written by the shared stages)."""
    return {i: is_present(f) for i, f in read_json(paths.presence).items()}


def load_meta(paths: JobPaths, instrument: str) -> ScoreMeta:
    data = read_json(paths.meta(instrument))
    return ScoreMeta(**{**data, "feel": Feel(data["feel"])})


def main() -> None:
    """CLI for the risk spike / debugging: run the full pipeline on one file, no server."""
    from app.jobs import JobStore
    from app.pipeline.engines import default_engines
    from app.settings import Settings

    parser = argparse.ArgumentParser(description="Transcribe one instrument from a recording.")
    parser.add_argument("file", type=Path)
    parser.add_argument("--instrument", choices=sorted(INSTRUMENTS), action="append")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    settings = Settings()
    store = JobStore(settings.data_dir)
    job_id = store.create_from_file(args.file)
    paths = store.paths(job_id)
    engines = default_engines(settings)
    run_shared(paths, engines, lambda stage: log.info("shared: %s", stage))
    for instrument in args.instrument or ["piano"]:
        meta = run_part(
            paths, instrument, engines, lambda s, i=instrument: log.info("%s: %s", i, s)
        )
        log.info("%s done: %s -> %s", instrument, meta, paths.musicxml(instrument))


if __name__ == "__main__":
    main()
