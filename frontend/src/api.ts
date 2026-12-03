/** Typed wrappers around the backend API (SPEC-v1 §5.4). */

export interface Instrument {
  id: string;
  label: string;
  transposable: boolean;
}

export interface ScoreMeta {
  bpm: number;
  beats_per_bar: number;
  key: string;
  key_fifths: number;
  feel: "swing" | "straight";
  duration_s: number;
}

export interface PartStatus {
  state: "queued" | "isolating" | "transcribing" | "notating" | "done" | "failed";
  error: string | null;
  meta: ScoreMeta | null;
}

export interface JobStatus {
  filename: string;
  shared: {
    state: string;
    error: string | null;
    /** Instrument -> playing in this recording; set once the shared stages are done. */
    detected: Record<string, boolean> | null;
  };
  parts: Record<string, PartStatus>;
}

export interface BeatGrid {
  beats_per_bar: number;
  beat_times: number[];
}

const BASE = "/api";

export const urls = {
  mix: (job: string) => `${BASE}/jobs/${job}/audio.wav`,
  isolated: (job: string, inst: string) => `${BASE}/jobs/${job}/parts/${inst}/source.wav`,
  musicxml: (job: string, inst: string) => `${BASE}/jobs/${job}/parts/${inst}/score.musicxml`,
  midi: (job: string, inst: string) => `${BASE}/jobs/${job}/parts/${inst}/score.mid`,
};

export async function listInstruments(): Promise<Instrument[]> {
  return json(await fetch(`${BASE}/instruments`));
}

export async function createJob(file: File, instrument: string): Promise<string> {
  const body = new FormData();
  body.append("file", file);
  body.append("instrument", instrument);
  const res = await json<{ job_id: string }>(await fetch(`${BASE}/jobs`, { method: "POST", body }));
  return res.job_id;
}

export async function addPart(job: string, instrument: string): Promise<JobStatus> {
  return json(
    await fetch(`${BASE}/jobs/${job}/parts`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ instrument }),
    }),
  );
}

export async function getJob(job: string): Promise<JobStatus> {
  return json(await fetch(`${BASE}/jobs/${job}`));
}

export async function getBeats(job: string): Promise<BeatGrid> {
  return json(await fetch(`${BASE}/jobs/${job}/beats.json`));
}

export async function getMusicXml(job: string, instrument: string): Promise<string> {
  const res = await fetch(urls.musicxml(job, instrument));
  if (!res.ok) throw new ApiError(res.status, "score not available");
  return res.text();
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const detail = await res
      .json()
      .then((b: { detail?: unknown }) => (typeof b.detail === "string" ? b.detail : null))
      .catch(() => null);
    throw new ApiError(res.status, detail ?? `request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}
