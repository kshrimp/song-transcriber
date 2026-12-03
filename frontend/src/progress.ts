/** Poll a part until it finishes, reporting human-readable stage labels. */

import { getJob, type JobStatus, type PartStatus } from "./api";

const POLL_MS = 1000;

const SHARED_LABELS: Record<string, string> = {
  queued: "Waiting in the queue…",
  decoding: "Decoding audio…",
  separating: "Separating the instruments (the slow part)…",
  detecting: "Checking which instruments are playing…",
  tracking_beats: "Finding the beat…",
};

const PART_LABELS: Record<string, (instrument: string) => string> = {
  queued: () => "Waiting in the queue…",
  isolating: (i) => `Isolating the ${i}…`,
  transcribing: (i) => `Transcribing the ${i}…`,
  notating: () => "Writing the score…",
};

export function stageLabel(status: JobStatus, instrument: string, label: string): string {
  if (status.shared.state !== "done") return SHARED_LABELS[status.shared.state] ?? "Working…";
  const part = status.parts[instrument];
  return PART_LABELS[part?.state ?? "queued"]?.(label.toLowerCase()) ?? "Working…";
}

/** Resolves with the final part status (done or failed). */
export async function waitForPart(
  job: string,
  instrument: string,
  onProgress: (status: JobStatus) => void,
): Promise<{ status: JobStatus; part: PartStatus }> {
  for (;;) {
    const status = await getJob(job);
    onProgress(status);
    const part = status.parts[instrument];
    if (part && (part.state === "done" || part.state === "failed")) return { status, part };
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
  }
}
