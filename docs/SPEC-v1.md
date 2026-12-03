# Song Transcriber — v1 Spec

Status: draft · Last updated: 2026-12-03 · Roadmap: [ROADMAP.md](ROADMAP.md)

## 1. Goal

Prove the whole loop end to end on real jazz recordings:

> Upload a **jazz recording** (trio, quartet, quintet) → pick an instrument: **Piano, Bass, Horns or Other** → get a readable score of that instrument → press play and watch a **cursor move through the score in sync with the audio**, listening to the full mix or the isolated instrument.

v1 is a local, single-user app. It is deliberately small. Every later feature (finer instrument choices, editing, LLM features, hosting) plugs into the seams defined here without rewriting the core.

## 2. Scope

### In scope

| # | Feature |
|---|---|
| F1 | Upload one file: any audio or video format ffmpeg can decode (mp3, wav, m4a, flac, ogg, mp4, mov, webm). Max 100 MB, max 4 min of audio (longer files are rejected; see §10). |
| F2 | **Instrument picker** with 4 choices: Piano · Bass · Horns · Other. Chosen at upload time. After the score is shown, you can switch to another instrument; it processes only what's missing. |
| F3 | **Source separation** of the mix into stems, grouped into the 4 choices (§5.6). |
| F4 | Transcription of the selected instrument to notes (pitch, onset, offset, velocity). |
| F5 | Beat and downbeat tracking on the full mix → tempo, meter (3/4 or 4/4) and a beat grid. |
| F6 | **Feel detection**: swing or straight. Swing pieces are written in straight eighths with a "Swing" marking, as jazz charts are. |
| F7 | Notation per instrument (§5.7): grand staff for Piano and Other; bass clef for Bass (written an octave up, as is standard); a single treble line for Horns. Writes MusicXML. |
| F8 | **Horn transposition** in the viewer: Concert · B♭ (tenor sax, trumpet) · E♭ (alto/bari sax). |
| F9 | Score rendered in the browser with Verovio, as one continuous vertically scrolling page. |
| F10 | Audio player (play/pause, seek bar, current time) with a **Full mix / Isolated** source switch. |
| F11 | **Moving vertical cursor** over the score, synced to the audio; auto-scroll keeps it in view. |
| F12 | Click a note → audio seeks to that note's position. |
| F13 | Downloads: MusicXML and MIDI for the current instrument. |
| F14 | Same file uploaded twice → same job, no reprocessing. `/?job=<id>&inst=<instrument>` reopens a result. |

### Out of scope for v1 (see roadmap)

Choosing a specific horn (sax vs trumpet vs trombone) · separate parts for several horns playing at once (v1 writes the top line) · drums · automatic instrument detection (all 4 choices are always offered) · chord symbols · score editing · accounts, database, deployment · YouTube or URL input · LLM features · PDF export · triplets and 16th-note runs inside swing pieces · manual swing/straight override · compound meters (6/8, 12/8) · tempo/meter changes inside a piece · pickup measures as anacrusis (v1 pads with rests) · dynamics, articulations, pedal markings · more than one voice per staff · playback speed control, looping · mobile layout.

## 3. User flow

```
[Upload screen: drop file + pick Piano/Bass/Horns/Other]
        │
        ▼
[Processing screen: decoding → separating → tracking beats → transcribing → notating]
        │ done                                   │ failed
        ▼                                        ▼
[Score screen]                          [Error message + "try another file"]
   └─ instrument switcher ──▶ (only the instrument-specific stages run) ──▶ [Score screen]
```

Score screen layout:

```
┌──────────────────────────────────────────────────────────────────┐
│ blue-bossa.mp3   [Piano][Bass][Horns*][Other]   Swing ♩=168 · 4/4  │
│                  Transpose: [Concert|B♭|E♭]          [XML] [MIDI]  │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│      (scrollable Verovio score, vertical cursor line)             │
│                                                                  │
├──────────────────────────────────────────────────────────────────┤
│ ▶/❚❚  1:12 ━━━━━━●─────────────── 5:03     Source: [Mix|Isolated] │
└──────────────────────────────────────────────────────────────────┘
```

The Transpose control is shown for Horns only.

## 4. Architecture

```
frontend (Vite + TypeScript, no framework)
   │  HTTP JSON + static file fetches, polling every 1 s
backend (FastAPI, one process)
   ├── api.py           routes only, no logic
   ├── jobs.py          JobStore (filesystem) + JobRunner (1 worker thread)
   └── pipeline/
         shared stages (once per recording):        ingest → separate → beats
         part stages (once per recording × instrument): isolate → transcribe → notate
data/jobs/<job_id>/     every artifact for a job lives here
```

There is no database, queue or Redis. The filesystem is the job store and a single `ThreadPoolExecutor(max_workers=1)` runs tasks. Both are behind small interfaces, so v2 can swap them for Postgres/S3/queue workers.

### 4.1 Design rules (apply to all code)

1. **Pure core, thin adapters.** Quantization, feel detection, monophonic reduction, key spelling, meter inference and cursor mapping are pure functions over plain data. They hold the logic and the unit tests. ML models and ffmpeg sit behind adapters with no logic of their own.
2. **Models behind protocols.** `Separator`, `Transcriber` and `BeatTracker` are `typing.Protocol`s. Adding an instrument or swapping a model means adding a class and a registry entry, not editing the pipeline.
3. **Instruments are data.** One `INSTRUMENTS` registry (§5.6) says, for each choice, which stems to use, which transcriber, the pitch range, whether the line is monophonic, and the staff layout. The pipeline reads this table and never branches on instrument names.
4. **Typed data between stages.** Frozen dataclasses (`Note`, `BeatGrid`, `ScoreMeta`), serialized to JSON on disk. Each stage reads the previous stage's file and writes its own, so any stage can be re-run or inspected alone.
5. **No hidden state.** Config comes from one `Settings` object (pydantic-settings, env vars). There are no module-level globals except the model singletons, which load lazily once.
6. **Small modules.** Aim for < 300 lines per file and one responsibility per module.
7. **Fail loudly, per stage.** Each stage raises a `PipelineError(stage, message)`. The runner records it in `status.json`. The API never returns a 500 for a pipeline failure.

## 5. Backend

### 5.1 Stack

Python 3.12 · uv · FastAPI · pydantic v2 · music21 · numpy · soundfile · ffmpeg (system binary) · ruff (lint + format) · pyright (strict on `pipeline/` and `core/`) · pytest.

| Role | v1 choice | Why | Verify before building |
|---|---|---|---|
| Source separation | **Demucs `htdemucs_6s`** | One model gives piano, bass, guitar, vocals, drums and other stems. MIT licence. | Peak memory and time for a 4-min track; piano-stem quality (Demucs's authors warn its piano stem has bleed) |
| Piano transcription | `piano_transcription_inference` (ByteDance, Kong et al.) | Best open polyphonic piano model, pip-installable, runs on CPU | Licence of the checkpoint; accuracy on a *separated* piano stem |
| Bass, Horns, Other transcription | **Basic Pitch** (Spotify) | Works on any instrument, polyphonic, fast on CPU, Apache-2.0. Bass and Horns are reduced to one line afterwards (§5.7). | Accuracy on separated horn and bass stems |
| Beat / downbeat | `beat_this` (CPJKU, "Beat This!") | Current state of the art, gives downbeats, CPU inference | Licence of the checkpoint; downbeat accuracy on swing |
| Notation / MusicXML / MIDI | `music21` | Mature, writes MusicXML and MIDI, handles ties and rests | — |
| Decoding | `ffmpeg` CLI via `subprocess` | Handles every format, including video | — |

Avoid madmom in v1: some of its model files are licensed for non-commercial use only.

### 5.2 Directory layout

```
song-transcriber/
  docs/                    SPEC-v1.md, ROADMAP.md
  backend/
    app/
      main.py              FastAPI app factory, mounts routes, CORS for dev
      api.py               routes
      settings.py          Settings (data_dir, max_upload_mb, max_duration_s)
      jobs.py              JobStore, JobRunner, status models
      instruments.py       INSTRUMENTS registry (§5.6)
      core/                pure, no I/O, no ML imports
        types.py           Note, BeatGrid, ScoreMeta, QuantizedEvent, Feel
        timegrid.py        seconds ↔ beat position (piecewise linear)
        meter.py           downbeats → beats_per_bar
        feel.py            onsets + grid → SWING | STRAIGHT
        monophonic.py      overlapping notes → one line
        quantize.py        notes + grid + feel → per-staff events
        spelling.py        key → pitch spelling
      pipeline/
        run.py             run_shared(job), run_part(job, instrument)
        ingest.py          ffmpeg decode + probe
        separate.py        Separator protocol + DemucsSeparator
        beats.py           BeatTracker protocol + BeatThisTracker
        isolate.py         sum the instrument's stems → source.wav
        transcribe.py      Transcriber protocol + PianoTranscriber + BasicPitchTranscriber
        notate.py          core output → music21 Score → MusicXML / MIDI
    tests/
      unit/                core/* tests (fast, no models)
      api/                 API tests using fake separator / transcriber / beat tracker
      slow/                real models on a fixture clip (@pytest.mark.slow)
      fixtures/
  frontend/
    index.html
    src/
      main.ts              screen switching (upload / processing / score)
      api.ts               typed fetch wrappers
      upload.ts            file drop + instrument picker
      score.ts             Verovio load + render + transposition + layout extraction
      cursor.ts            PURE: audio time ↔ x position mapping
      player.ts            two <audio> sources (mix / isolated) kept in sync, rAF loop
      styles.css
    tests/cursor.test.ts
  scripts/                 setup, dev, test, lint, eval
  pyproject.toml
  .github/workflows/ci.yml
```

### 5.3 Job storage

`job_id` = first 16 hex characters of the SHA-256 of the uploaded bytes. Identical uploads therefore map to the same job (F14).

```
data/jobs/<job_id>/
  status.json                 see §5.4
  input.<ext>                 original upload
  audio.wav                   full mix: mono, 44.1 kHz, 16-bit PCM
  stems/                      Demucs output, mono 44.1 kHz, same length as audio.wav
    piano.wav bass.wav guitar.wav vocals.wav drums.wav other.wav
  beats.json                  BeatGrid (§5.7), shared by all instruments
  parts/<instrument>/         instrument ∈ piano | bass | horns | other
    source.wav                sum of this instrument's stems: the "Isolated" playback
    notes.json                raw transcription: [{"pitch":60,"onset":1.234,"offset":1.87,"velocity":72}, ...]
    score.musicxml
    score.mid
    meta.json                 ScoreMeta: {"bpm":168,"beats_per_bar":4,"key":"F major","feel":"swing","duration_s":303.0}
```

All playback uses WAV, not a compressed format. MP3/AAC encoders add a start delay of roughly 20–50 ms, which would shift the cursor. The mix and every stem share sample 0, so switching source never shifts the timing.

`status.json` is written atomically (write a temp file, then rename). The worker thread is its only writer.

### 5.4 API

| Method | Path | Body / response |
|---|---|---|
| `POST` | `/api/jobs` | multipart `file` + `instrument`. → `201 {"job_id"}`. An existing job → `200`, and the instrument is queued if it's new. `413` too large. `415` no decodable audio stream (checked by an `ffprobe` call before queuing). `422` unknown instrument or longer than 4 min. |
| `GET` | `/api/instruments` | `[{"id", "label", "transposable"}]` from the registry, so the frontend has no hard-coded instrument list. |
| `POST` | `/api/jobs/{id}/parts` | `{"instrument": "bass"}` → `202`. Queues the part (no-op if already done or queued). |
| `GET` | `/api/jobs/{id}` | status (below). `404` unknown id. |
| `GET` | `/api/jobs/{id}/audio.wav` | full mix |
| `GET` | `/api/jobs/{id}/beats.json` | beat grid |
| `GET` | `/api/jobs/{id}/parts/{instrument}/source.wav` | isolated audio |
| `GET` | `/api/jobs/{id}/parts/{instrument}/score.musicxml` | score |
| `GET` | `/api/jobs/{id}/parts/{instrument}/score.mid` | MIDI |

```json
// GET /api/jobs/{id}
{
  "filename": "blue-bossa.mp3",
  "shared": { "state": "done", "error": null },        // queued|decoding|separating|tracking_beats|done|failed
  "parts": {
    "horns": { "state": "done", "error": null, "meta": { "bpm": 168, "feel": "swing", "...": "..." } },
    "bass":  { "state": "transcribing", "error": null, "meta": null }   // queued|isolating|transcribing|notating|done|failed
  }
}
```

`id` must match `^[0-9a-f]{16}$` and `instrument` must be a registry key. Files are served only from inside the job directory (no path traversal).

### 5.5 Runner

- One task type, `(job_id, instrument)`, on a single-worker executor. `run_part` first calls `run_shared` and then runs its own stages. Every stage skips itself if its output file already exists. So:
  - Switching instrument re-runs only `isolate → transcribe → notate`. For a 4-min song that is seconds to a minute, versus minutes for separation.
  - Restarting after a crash resumes where it stopped. Deleting `score.musicxml` re-runs only notation, which is handy when iterating on the quantizer.
- On server start, parts left in non-terminal states are re-queued.
- Models load lazily on first use and are then kept in memory.

### 5.6 Instrument registry

```python
@dataclass(frozen=True)
class InstrumentSpec:
    label: str
    stems: tuple[str, ...]          # Demucs stems summed into source.wav
    transcriber: str                # key into the TRANSCRIBERS registry
    pitch_range: tuple[int, int]    # MIDI notes; anything outside is dropped
    monophonic: MonoRule | None     # None = keep polyphony
    layout: Layout                  # GRAND_STAFF | TREBLE | BASS_8VA
    transposable: bool              # show B♭/E♭ options in the viewer

INSTRUMENTS = {
    "piano": InstrumentSpec("Piano", ("piano",),           "piano",       (21, 108), None,          GRAND_STAFF, False),
    "bass":  InstrumentSpec("Bass",  ("bass",),            "basic_pitch", (28, 67),  MonoRule.LOUDEST, BASS_8VA, False),
    "horns": InstrumentSpec("Horns", ("vocals", "other"),  "basic_pitch", (40, 93),  MonoRule.HIGHEST, TREBLE,  True),
    "other": InstrumentSpec("Other", ("guitar", "other"),  "basic_pitch", (28, 100), None,          GRAND_STAFF, False),
}
```

Why these stem groupings: Demucs has no horn stem. In instrumental jazz, sax and trumpet end up mostly in the `vocals` and `other` stems, and guitar and vibraphone in `guitar` and `other`. **Horns and Other share the `other` stem.** In practice the horn's monophonic top line wins in Horns, and comping chords dominate in Other. This is the riskiest assumption in v1. Build step 3 (§9) checks it on the reference set before any notation work starts. If it fails, only this table changes.

### 5.7 Pipeline stages

**Shared stages**

1. **ingest**: `ffprobe` checks for an audio stream and duration ≤ `max_duration_s`. `ffmpeg -i input -vn -ac 2 -ar 44100 -c:a pcm_s16le` gives a stereo temp file for Demucs. Downmix it to mono `audio.wav`.

2. **separate**:
```python
class Separator(Protocol):
    def separate(self, wav_path: Path, out_dir: Path) -> dict[str, Path]: ...  # stem name → wav
```
`DemucsSeparator` runs `htdemucs_6s` on the stereo file and writes the 6 stems as mono WAV.

3. **beats**: run on the full mix. The drums and bass carry the pulse, so the mix gives better beats than any single stem.
```python
class BeatTracker(Protocol):
    def track(self, wav_path: Path) -> RawBeats: ...   # beat + downbeat times, seconds
```
   a. **Meter** (`core/meter.py`): count the beats between consecutive downbeats and take the mode: 3 or 4 (default 4). Beat trackers often mark a downbeat every 2 beats on 4/4 jazz, and 2/4 is rare in jazz, so a mode of 2 is read as 4. Each beat = one quarter note.

   b. **Beat grid** (`core/timegrid.py`): measure 1 starts at the first detected downbeat. If music starts earlier, extrapolate whole bars backward using the first beat interval, so the start is padded with rests, not a pickup bar. Write `beats.json`. The grid is shared, so all four instruments have identical bar numbers.

```json
// beats.json — the contract the frontend cursor depends on
{
  "beats_per_bar": 4,
  "beat_times": [0.512, 0.869, 1.226, ...]   // beat_times[q] = audio time of quarter-note q; q = 0 is the downbeat of bar 1
}
```
`time_to_beat(t)` interpolates linearly between neighbouring beats and extrapolates with the first or last interval at the ends. `beat_to_time(q)` is its inverse.

**Part stages** (per instrument, driven by `INSTRUMENTS[instrument]`)

4. **isolate**: sum `spec.stems` into `parts/<instrument>/source.wav`. Peak-normalize it for listening.

5. **transcribe**:
```python
class Transcriber(Protocol):
    def transcribe(self, wav_path: Path) -> list[Note]: ...
```
`PianoTranscriber` wraps the ByteDance model and drops pedal events. `BasicPitchTranscriber` wraps Basic Pitch with its default thresholds; tuning per instrument is a constructor argument, so it stays out of the pipeline. Both drop notes shorter than 50 ms and outside `spec.pitch_range`.

6. **notate**: pure core functions, then music21.

   a. **Monophonic reduction** (`core/monophonic.py`, only if `spec.monophonic` is set):
      - Sort by onset.
      - Notes whose onsets are within 40 ms of each other compete. Keep the highest pitch (`HIGHEST`, for Horns: the lead line) or the loudest (`LOUDEST`, for Bass: suppresses harmonics and bleed).
      - Every kept note is cut off at the next kept onset.

   b. **Feel detection** (`core/feel.py`): for each onset, compute its phase within its beat (0–1). Among off-beat onsets (phase 0.3–0.85), count those near 0.5 (0.42–0.58) against those near 0.67 (0.58–0.78). If the "near 0.67" group is ≥ 1.5× the "near 0.5" group, the feel is `SWING`; otherwise `STRAIGHT`. Fewer than 20 off-beat onsets → `STRAIGHT`.

   c. **Quantize** (`core/quantize.py`):
      1. Convert onset and offset to beat positions.
      2. Snap to the grid for the feel:
         - `STRAIGHT`: 16ths (0, ¼, ½, ¾).
         - `SWING`: swung eighths. Snap the phase to the nearest of {0, ⅔, 1} and write ⅔ as ½. The result is straight eighths on the page with a "Swing" marking, as in a jazz chart.
         - Minimum duration is one grid step.
      3. Assign the staff from `spec.layout`. `GRAND_STAFF`: pitch ≥ 60 → treble, otherwise bass. `TREBLE` / `BASS_8VA`: one staff.
      4. Per staff, group notes with the same snapped onset into a chord. Chord duration = min(longest note in the chord, distance to the next onset on that staff). This gives exactly one voice per staff.
      5. Output `list[QuantizedEvent(staff, onset_q, dur_q, pitches)]`. Rests are not emitted; music21 fills the gaps.

   d. **Key and spelling** (`core/spelling.py`): Krumhansl–Schmuckler key estimate over the duration-weighted pitch-class histogram, mapped to a key signature of at most 7 accidentals. Spell each pitch class with the name that is diatonic to the key if there is one. Otherwise use the spelling closest to the key's centre on the line of fifths (B♭ in C major, F♯ in G major); minor keys lean one step sharp so the leading tone reads correctly (C♯ in D minor). Jazz tunes modulate a lot, so this gives one global key signature and accidentals elsewhere. That is acceptable for v1.

   e. **Tempo**: BPM = 60 / median beat interval, rounded. Written as one marking at the start, prefixed with "Swing" when the feel is swing.

   f. **Write** (`pipeline/notate.py`): build a music21 `Score` with the layout's staves and clefs. `BASS_8VA` uses a bass clef with notes written one octave above sounding pitch (standard bass notation); the MIDI export keeps sounding pitch. Add the time signature, key signature and tempo. Call `makeNotation()` to split measures, add ties across barlines and fill rests. Export `score.musicxml` (concert pitch) and `score.mid`.

Only step f imports music21. Steps a–e are pure and unit-tested with plain lists.

## 6. Frontend

### 6.1 Stack

Vite · TypeScript (`strict: true`) · no UI framework (three screens don't need one) · `verovio` npm package (WASM toolkit) · ESLint + Prettier · Vitest.

### 6.2 Rendering (`score.ts`)

- Verovio options: `breaks: "auto"`, one very tall page (`adjustPageHeight: true`), width = container width, `scale` ≈ 40. Re-render on window resize, debounced.
- **Transposition (F8)** is a render option, not a backend job. Concert → no transposition. B♭ → `transpose: "M2"`. E♭ → `transpose: "M6"`. Verovio transposes notes and key signature. Rhythms and the timemap don't change, so the cursor logic is unaffected. Re-extract the layout after every re-render.
- After rendering, extract a **layout** from `renderToTimemap()` plus the SVG:

```ts
type LayoutPoint = { q: number; x: number; systemIndex: number }   // one per distinct onset + one per barline
type SystemBox  = { index: number; top: number; bottom: number; left: number; right: number }
type ScoreLayout = { points: LayoutPoint[]; systems: SystemBox[] }
```

  - `q` comes from the timemap's `qstamp`. `x` is the left edge of the bounding box of the first note or rest id at that qstamp. `systemIndex` is the index of the enclosing `g.system`.
  - Barline points make the cursor move smoothly through long rests. In jazz this matters: a horn part rests through every piano and bass solo.

### 6.3 Cursor (`cursor.ts`, pure, unit-tested)

```ts
export function audioTimeToQ(t: number, beatTimes: number[]): number          // inverse of the backend timegrid
export function qToAudioTime(q: number, beatTimes: number[]): number
export function cursorAt(q: number, layout: ScoreLayout): { x: number; system: SystemBox }
```

`cursorAt`:
- Find the last layout point with `point.q ≤ q` (binary search) and the one after it.
- If both points are in the same system, interpolate `x` linearly by `q`.
- If the next point is in a later system, interpolate from the current point toward that system's `right` edge.

Rendering: one absolutely positioned `<div class="cursor">` 2 px wide, spanning `system.top → system.bottom`. It is updated in a `requestAnimationFrame` loop while the audio plays, and also on `seeked`.

**Auto-scroll:** when the cursor's system is not fully visible, smooth-scroll so the system sits about one third from the top. Pause auto-scroll for 3 s after the user scrolls manually.

**Click-to-seek (F12):** clicking a note's SVG element looks up its qstamp, then seeks to `qToAudioTime(q, beatTimes)`.

### 6.4 Player (`player.ts`)

Two `<audio>` elements, the mix and the isolated source. Only one is unmuted.
- Switching source copies `currentTime` and swaps which one is muted.
- The inactive element stays paused, so the two never drift apart.

The cursor reads time from the active element.

### 6.5 Screens

- **Upload:** drag-and-drop area plus a file button. The 4 instrument buttons default to Piano. Checks size on the client side.
- **Processing:** shows the current stage label (shared stages, then part stages) and polls `GET /api/jobs/{id}` every 1 s. Puts `?job=<id>&inst=<instrument>` in the URL so a refresh keeps the result.
- **Score:** header (filename, instrument switcher, feel/BPM/meter/key, transpose control for Horns, download links), score, player bar. Switching to an instrument that hasn't been processed yet calls `POST /parts` and shows the processing state inline, keeping the audio playing. Space toggles play/pause.

## 7. Quality bar and acceptance criteria

**Reference set.** 8 recordings you own, kept local and never committed:
1. Piano trio, medium swing.
2. Piano trio ballad.
3. Quartet with tenor sax.
4. Quintet with trumpet + alto sax.
5. Up-tempo bebop (≥ 240 bpm).
6. Latin/bossa (straight feel).
7. Guitar trio.
8. A solo-piano track as a control.

**Eval datasets** (local only, check licences, don't commit):
- [Weimar Jazz Database](https://jazzomat.hfm-weimar.de/dbformat/dboverview.html): note-level annotations of horn solos on the original recordings. Used for Horns.
- [PiJAMA](https://almostimplemented.github.io/PiJAMA/): solo jazz piano with MIDI. Used for Piano.

v1 is done when all of these pass:

| # | Criterion | How it's checked |
|---|---|---|
| A1 | Pipeline succeeds for all 4 instruments on all 8 reference recordings | `tests/slow` + a manual run |
| A2 | Horns: onset+pitch note F1 ≥ 0.60 on 10 WJazzD solo excerpts (30 s each, real mixes) | `scripts/eval` with `mir_eval` |
| A3 | Piano: onset+pitch note F1 ≥ 0.85 on 5 PiJAMA excerpts (solo). Recordings 1–2 of the reference set are judged by hand. | `scripts/eval` + manual |
| A4 | Feel detection is correct on all 8 reference recordings | `scripts/eval` against a hand-labelled list |
| A5 | Cursor error: at every detected beat, cursor x is within ±1 grid position of the correct onset | `cursor.test.ts` on a fixture layout + manual check |
| A6 | On the dev machine (8 GB RAM, RTX 4060 laptop) a 4-min track: first instrument ≤ 4 min, switching instrument ≤ 1 min, peak RAM ≤ 3 GB | Timed during A1; record it in the README |
| A7 | Output MusicXML opens without errors in MuseScore 4, in all 4 layouts | Manual |
| A8 | Re-upload and instrument switch never redo finished stages | API tests with fakes (count calls) |
| A9 | Unsupported, too long or unknown-instrument input → clear error message, no crash | API tests |
| A10 | `scripts/lint` and `scripts/test` are clean; CI green | CI |

The F1 targets are starting points. Measure baselines in build step 3 and adjust the targets in this table then, deliberately, with a note.

Score readability is judged by playing the reference scores. If a typical bar needs more than 2 corrections for Piano or Horns, fix the notation stage before shipping. Bass and Other may ship with a "beta" label.

## 8. Testing strategy

| Layer | What | Speed |
|---|---|---|
| `tests/unit` | `timegrid`, `meter`, `feel`, `monophonic`, `quantize`, `spelling`: hand-built notes and beats with exact expected output. Swing cases are generated by placing off-beats at ⅔. | ms |
| `tests/api` | Upload → done flow per instrument, instrument switch, re-upload. Fake separator, transcriber and beat tracker are injected through FastAPI dependency overrides and count their calls. Error cases. | < 2 s |
| `tests/slow` | Real models on a 15-s fixture combo clip that you record and own, so its licence is clear; checks valid MusicXML for all 4 instruments | marked, run locally / nightly |
| `frontend/tests` | `cursor.ts` mapping: within a system, across system breaks, through long rests, before the first beat, after the last | ms |

CI (GitHub Actions) runs ruff, pyright, pytest without `slow`, ESLint, tsc and vitest.

## 9. Build order

Each step is independently demoable:

1. Repo skeleton, scripts, CI, `Settings`, empty FastAPI app, Vite page.
2. `core/` pure modules + unit tests (no models yet).
3. **Risk spike:** `ingest` + `separate` + `beats` + `isolate` via a CLI (`python -m app.pipeline.run file.mp3 --instrument horns`). Listen to every `source.wav` from the reference set and confirm the stem groupings in §5.6. Run `transcribe` on them and measure baseline F1 (A2, A3). **Adjust the registry or the model choices here, before building anything else.**
4. `notate` → MusicXML for all 4 layouts. Check by opening them in MuseScore.
5. JobStore / JobRunner + API + API tests.
6. Frontend: upload + instrument picker + processing screen.
7. Frontend: Verovio render + transposition + player with source switch.
8. Cursor + auto-scroll + click-to-seek.
9. Acceptance pass (§7), README with setup and known limitations.

## 10. Implementation notes (as built, 2026-12-03)

Decisions made while building, that the sections above don't spell out:

- **4-minute limit.** A 9-minute upload got the server killed by the OS (out of memory at 4 GB, on a dev machine with 7.5 GB). v1 caps uploads at 4 minutes. Measured on a 4-minute track (RTX 4060 laptop GPU): 77 s for the shared stages plus Piano and Bass, 2.4 GB peak RAM.
- **Instrument detection** (pulled forward from v2 in a simple form). After separation, each instrument's stems are compared with the mix one second at a time. An instrument counts as playing in a second if its stems are at least 25% of the mix's loudness (about −12 dB). It counts as present if that is true for at least 5% of the non-silent seconds. Absent instruments are refused with a clear message and greyed out in the viewer. On a solo-piano test recording, the other stems were about 0.1% of the mix, so they were never mistaken for a part. "Isolated" audio is no longer normalized, because normalizing made faint bleed sound like a real track.
- **Separation runs in 60-second chunks** with 5 s of extra audio on each side, trimmed afterwards. Stems stream to disk, so memory does not grow with track length.
- **Swing and the cursor.** On a swing piece the written eighth sits at ½ of the beat but sounds at ⅔. The cursor maps audio position to written position (and back, for click-to-seek), so it lands on swung notes on time.
- **Opening a link queues its part.** `/?job=&inst=` calls `POST /parts` first. It does nothing if the part is done, and otherwise starts it.
- **CLI for debugging:** `cd backend && python -m app.pipeline.run file.mp3 --instrument horns` runs the whole pipeline without the server.
- **Dependencies.** `torch` is pinned below 2.15, because 2.15 (CUDA 13.2) crashes on GPU start-up under WSL2. Basic Pitch runs its ONNX model through onnxruntime. Basic Pitch asks for TensorFlow, which has no Python 3.12 build, so it is left out with a uv override.
- **Bass pitch range is 28–60** (E1–C4), down from 28–67. Higher notes in the bass stem were mostly piano bleed and overtones.

## 11. Open questions

1. Do the Demucs stem groupings for Horns and Other hold up on real jazz combos? This is answered by build step 3. The fallback is a text-queried separator (AudioSep: "saxophone", "trumpet") behind the same `Separator` protocol, which was planned for v2 anyway.
2. Is Basic Pitch good enough on separated horns, or is a multi-instrument model (YourMT3+) needed? Also answered by step 3. Either way it's one new `Transcriber` class plus a registry change.
3. Licences of the piano and beat-tracker checkpoints. This blocks any later commercial use, not v1 itself.
4. CPU speed (A6). If separation is too slow, run `separate` on Modal (GPU) behind the same `Separator` protocol. This is already planned for v2.
