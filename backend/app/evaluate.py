"""Note-level F1 (onset ±50 ms + pitch, offsets ignored) of a transcription vs a reference MIDI."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import numpy as np

from app.core.cleanup import clean_notes
from app.core.types import Note
from app.fileio import read_json
from app.instruments import INSTRUMENTS
from app.jobs import JobStore
from app.pipeline.engines import default_engines
from app.pipeline.run import run_part, run_shared
from app.settings import Settings


def note_f1(estimated: list[Note], reference: list[Note]) -> tuple[float, float, float]:
    import mir_eval

    def arrays(notes: list[Note]) -> tuple[np.ndarray, np.ndarray]:
        intervals = np.array([[n.onset, max(n.offset, n.onset + 0.01)] for n in notes]).reshape(
            -1, 2
        )
        hz = np.array([440.0 * 2 ** ((n.pitch - 69) / 12) for n in notes])
        return intervals, hz

    ref_i, ref_p = arrays(reference)
    est_i, est_p = arrays(estimated)
    p, r, f, _ = mir_eval.transcription.precision_recall_f1_overlap(
        ref_i,
        ref_p,
        est_i,
        est_p,
        offset_ratio=None,  # pyright: ignore[reportArgumentType] (None = ignore offsets, per mir_eval docs)
    )
    return p, r, f


def load_midi(path: Path) -> list[Note]:
    import pretty_midi

    midi = pretty_midi.PrettyMIDI(str(path))
    return [
        Note(n.pitch, n.start, n.end, n.velocity)
        for inst in midi.instruments
        if not inst.is_drum
        for n in inst.notes
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("reference", type=Path, help="MIDI with the instrument's notes")
    parser.add_argument("--instrument", choices=sorted(INSTRUMENTS), required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING)

    settings = Settings()
    store = JobStore(settings.data_dir)
    paths = store.paths(store.create_from_file(args.recording))
    engines = default_engines(settings)
    run_shared(paths, engines, lambda _: None)
    run_part(paths, args.instrument, engines, lambda _: None)

    spec = INSTRUMENTS[args.instrument]
    estimated = clean_notes(
        (Note(**n) for n in read_json(paths.notes(args.instrument))),
        spec.pitch_range,
        spec.monophonic,
    )
    p, r, f = note_f1(estimated, load_midi(args.reference))
    print(
        f"{args.instrument}: precision={p:.3f} recall={r:.3f} F1={f:.3f} ({len(estimated)} notes)"
    )


if __name__ == "__main__":
    main()
