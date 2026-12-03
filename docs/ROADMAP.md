# Song Transcriber — Roadmap

Last updated: 2026-12-03 · Current target: [v1 spec](SPEC-v1.md)

**Product:** upload any recording, pick an instrument, get an accurate, readable score with a cursor that follows the music.

**Strategy:** start with jazz combos and four coarse instrument choices (Piano · Bass · Horns · Other), then make the choices finer, the notation richer and the models better. Every release extends the v1 seams instead of replacing them:

| v1 seam | Extended by |
|---|---|
| `INSTRUMENTS` registry | new choices (tenor sax, trumpet, guitar, drums…) as new entries |
| `Separator` protocol | query-based separation for specific horns (v2) |
| `Transcriber` protocol | better or instrument-specific models (v2, v3, v5) |
| `BeatTracker` protocol | better rhythm and meter models |
| Shared vs part stages, one output file per stage | new stages inserted (detection, chords) without touching the others |
| `JobStore` / `JobRunner` | Postgres + object storage + queue workers (v2) |
| `beats.json` + `ScoreLayout` cursor contract | unchanged, reused by every instrument and by tabs |
| `core/` pure notation functions | grown (triplets, voices, chord symbols), never coupled to models |

Each release has an **exit criterion**. A release is not done until its criterion is met.

---

## v1: Jazz combos, 4 instrument choices, local MVP

See [SPEC-v1.md](SPEC-v1.md).

- Upload audio or video of a jazz recording → Demucs separation → pick Piano / Bass / Horns / Other.
- Transcription: the ByteDance model for piano, Basic Pitch for the rest. Bass and Horns are reduced to one line.
- Shared beat grid, swing/straight detection, MusicXML per instrument. Horn parts can be shown in concert pitch, B♭ or E♭.
- Verovio score, synced cursor, click-to-seek, Full mix / Isolated playback, MusicXML and MIDI download.
- Local only, single user, filesystem storage.

**Exit:** the acceptance criteria in SPEC-v1 §7 pass.

## v1.1: Make jazz notation good

Notation quality is the product, so this release fixes the limitations v1 accepted.

- Rhythm inside swing: triplets and 16th-note runs (bebop lines). The grid is chosen per beat, not per piece.
- Manual feel override (swing/straight) and a "re-notate" action. Only the notate stage re-runs.
- Pickup measures (anacrusis) instead of padding with rests.
- Two voices per staff for Piano and Other (keep held notes under moving lines).
- Smarter treble/bass split (hand-position tracking instead of the fixed middle-C rule).
- Key changes inside a tune (windowed key estimate → new key signatures at bar lines).
- Tempo changes inside a piece (beat-interval change points).
- Section markers from song-structure analysis (head / solos / trading fours), with rehearsal letters.
- Practice tools: playback speed 50–100% with pitch kept (SoundTouch/Rubber Band WASM), A–B loop, highlight of the notes now sounding.
- PDF export (Verovio SVG → PDF on the server).

**Exit:** on the reference set, Piano and Horns need ≤ 1 correction per bar on average, and the "beta" label is removed from Bass.

## v2: Hosted, specific horns, lead sheets

- **Infrastructure:** deploy it. GPU stages (separation, transcription) run on Modal workers. Storage moves to S3/R2, jobs to Postgres plus a queue. Upload directly to storage with presigned URLs. Progress via SSE. Accounts with email/OAuth. Private job list per user.
- **Finer instrument choice:** Horns splits into Tenor sax / Alto sax / Trumpet / Trombone. Query-based separation (AudioSep text queries) or an instrument-tagged multi-instrument transcriber (YourMT3+), whichever wins on the v1 eval harness. Separate parts when two horns play together, e.g. the head of a tune in harmony.
- **Instrument detection stage:** an AudioSet classifier (PANNs/AST) hides or greys out choices that aren't in the recording.
- **Guitar** as its own choice (Demucs already has the stem), with standard notation.
- **Chord symbols:** rule-based chord labels from the piano/guitar and bass parts over the shared beat grid. Lead-sheet view: horn melody + chord symbols.
- **Multi-part score:** several instruments from one recording in one score, sharing the bar numbers from `beats.json`.

**Exit:** each specific horn reaches note F1 ≥ 0.70 on WJazzD. Lead sheets for 10 jazz standards are rated usable by a jazz musician. The hosted app handles 10 concurrent jobs.

## v3: Beyond jazz + editing

- **Other genres:** pop, rock, funk, classical. Add genre-specific beat models or settings, and straight-feel notation defaults.
- **More instruments:** vocals (lead melody), violin, flute, clarinet. Each is a registry entry plus a pitch-tracker transcriber (CREPE/PESTO + note segmentation) where it beats Basic Pitch.
- **Drums:** drum transcription → percussion staff.
- **Guitar and bass tabs** via alphaTab, with its own cursor implementation fed by the same `beats.json`.
- **Score editor:** fix pitch, duration, staff and ties on the score or a piano roll. Edits are stored as diffs on the MusicXML. Every correction is logged: this is the training data for v5.

**Exit:** usable scores (≤ 2 corrections per bar) for the main instrument of 10 non-jazz recordings. Users finish a correction session in under 10 min for a 3-min part.

## v4: LLM features

The LLM works on the **symbolic score** (MusicXML, or a compact JSON/ABC form) and on analysis facts computed by music21. It never works on raw audio to produce notes.

- **Natural-language requests:** "transcribe the trumpet solo from 1:20 to 2:05, simplified" → structured job parameters (instrument, time range, difficulty).
- **Arrange and simplify:** beginner version, drop octaves, re-key for another instrument, voicings for a comping part. Every LLM edit is checked by music21 rules (instrument range, bar durations) before it is shown.
- **Explain:** chat about the solo or the harmony ("what's the ii–V in bar 9?", "which scale is he using over this chord?"), grounded in the computed chords and key analysis.
- **Correction hints:** flags unlikely passages (out-of-range notes, odd rhythms, notes that clash with the chord) for the user to review. Suggestions only, never automatic changes.

**Exit:** ≥ 90% of arrangement outputs pass validation without a retry. Users rate explanations as correct in ≥ 90% of sampled cases.

## v5: Own models (the moat)

- Data: user corrections from v3, plus jazz datasets (Weimar Jazz Database, Filosax for saxophone, PiJAMA for piano) and general ones (Slakh2100, MusicNet, URMP, GuitarSet, MAESTRO). Check every dataset licence before commercial training.
- Synthetic jazz data: render MIDI of walking bass, comping and horn lines through many sample libraries and mix them into combos. This gives perfectly labelled training data for separation and transcription.
- Fine-tune the separation for horns, and the transcription per instrument. Train a performance-to-score quantization model (ASAP and similar aligned data) to replace the rule-based quantizer, including swing.
- Evaluation harness with fixed test sets per instrument, run in CI on every model change.

**Exit:** better note F1 and fewer corrections per bar than the open-source baselines on our own test sets, for every supported instrument.

---

## Cross-cutting tracks (any time)

- **Legal:** audit model and dataset licences before v2 goes public. Keep uploads and results private by default. Get a review before adding URL/YouTube input.
- **Cost:** track GPU seconds per job from v2 onwards. Cache at every stage by content hash. Separation is the most expensive stage, so it always runs once per recording.
- **Quality dashboards:** corrections per bar and failure rate, per instrument, from v3 onwards.
