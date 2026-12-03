# Song Transcriber

A music transcriber. Upload a jazz recording, pick **Piano, Bass, Horns or Other**, and get a score of that instrument. Press play and a cursor follows the music through the score. Instruments that are not playing in the recording are detected and greyed out.

- Spec: [docs/SPEC-v1.md](docs/SPEC-v1.md)
- Roadmap: [docs/ROADMAP.md](docs/ROADMAP.md)

## How it works

```
upload ─▶ decode (ffmpeg) ─▶ separate (Demucs 6-stem) ─▶ beats (Beat This!)   ← once per recording
                                   │
              pick instrument ─▶ isolate stems ─▶ transcribe ─▶ notate (MusicXML)  ← once per instrument
                                                  piano: ByteDance piano model
                                                  others: Basic Pitch
browser: Verovio renders the MusicXML; beats.json maps audio time → score position → cursor x
```

Each stage writes one file into `data/jobs/<job_id>/` and skips itself if that file already exists. So switching instrument only re-runs the instrument stages, and a crashed job resumes where it stopped.

## Setup

Needs Python 3.12, [uv](https://docs.astral.sh/uv/), Node 22 and ffmpeg. An NVIDIA GPU is used if present; otherwise everything runs on the CPU, more slowly.

```sh
scripts/setup     # Python deps (including the ML models) + frontend deps
scripts/dev       # backend :8000 + Vite :5173 → open http://localhost:5173
scripts/serve     # production-style: one process on :8000 serving the built frontend
```

The model weights (Demucs, the piano model, Beat This!) download on first use, about 400 MB in total.

## Development

```sh
scripts/test          # fast tests: pytest with fake models + vitest (seconds)
scripts/test --slow   # also runs the real models on a synthesized clip (~30 s with a GPU)
scripts/lint          # ruff, pyright, tsc, eslint, prettier
scripts/eval rec.wav reference.mid --instrument horns   # note F1 against a reference MIDI
cd backend && ../.venv/bin/python -m app.pipeline.run song.mp3 --instrument piano   # pipeline without the server
```

Configuration is through environment variables with the `ST_` prefix, for example `ST_DATA_DIR`, `ST_DEVICE=cpu` or `ST_MAX_DURATION_S`. See [backend/app/settings.py](backend/app/settings.py).

### Where things live

| | |
|---|---|
| [backend/app/core/](backend/app/core/) | Pure logic, with no file access or ML: beat grid, meter, swing detection, quantization, key and spelling. Most unit tests live here. |
| [backend/app/pipeline/](backend/app/pipeline/) | One module per stage. Each ML model is wrapped behind a small interface (`Separator`, `BeatTracker`, `Transcriber`). |
| [backend/app/instruments.py](backend/app/instruments.py) | The instrument table. Adding a choice means adding a row. |
| [frontend/src/cursor.ts](frontend/src/cursor.ts) | Pure mapping between audio time, score position and screen x (unit-tested). |
| [frontend/src/scoreView.ts](frontend/src/scoreView.ts) | Score screen: cursor, auto-scroll, click-to-seek, instrument switching. |

## Measured on the dev machine

RTX 4060 laptop GPU, 7.5 GB RAM under WSL2, 4-minute recording:

- First instrument: about 65 s. Each further instrument: 5–45 s.
- Peak RAM: 2.4 GB.

## Known limitations (v1)

- **4-minute limit.** Longer files used too much memory on an 8 GB machine.
- **Horns are not yet validated.** None of the test recordings had horns. The stem grouping for Horns (Demucs `vocals` + `other`) still needs checking on real sax and trumpet recordings (SPEC §9, step 3).
- **Bass and Other are beta.** Expect bleed from other instruments and some rhythmic clutter.
- **Notation.** One voice per staff, no triplets inside swing, no pickup bars, one key signature for the whole piece. These are all planned for v1.1.
