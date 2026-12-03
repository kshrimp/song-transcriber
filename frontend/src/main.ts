/** Entry point: routes between upload, processing and score screens via ?job=&inst=. */

import "./styles.css";
import { addPart, listInstruments, type Instrument } from "./api";
import { $, showError, showScreen } from "./dom";
import { stageLabel, waitForPart } from "./progress";
import { ScoreView } from "./scoreView";
import { setupUpload } from "./upload";

async function main(): Promise<void> {
  const instruments = await listInstruments();
  setupUpload(instruments, (job, instrument) => {
    setUrl(job, instrument);
    void openJob(job, instrument, instruments);
  });

  const params = new URLSearchParams(location.search);
  const job = params.get("job");
  const instrument = params.get("inst") ?? instruments[0]?.id;
  if (job && instrument) await openJob(job, instrument, instruments);
  else showScreen("upload-screen");
}

async function openJob(job: string, instrument: string, instruments: Instrument[]): Promise<void> {
  showScreen("processing-screen");
  const label = instruments.find((i) => i.id === instrument)?.label ?? instrument;
  const stage = $("stage-label");
  const error = $("processing-error");
  showError(error, null);
  setWorking(true);
  try {
    await addPart(job, instrument); // idempotent: queues the part only if it isn't done
    const { status, part } = await waitForPart(job, instrument, (s) => {
      stage.textContent = stageLabel(s, instrument, label);
    });
    if (part.state === "failed") {
      showAlternatives(job, status.shared.detected, instruments);
      throw new Error(part.error ?? "processing failed");
    }
    showScreen("score-screen");
    await ScoreView.open(job, status, instrument, instruments, (inst) => setUrl(job, inst));
  } catch (err) {
    showScreen("processing-screen");
    setWorking(false);
    stage.textContent = "Couldn't transcribe this.";
    showError(error, err instanceof Error ? err.message : String(err));
    $("restart").hidden = false;
  }
}

/** After a failure, offer the instruments that are actually in the recording. */
function showAlternatives(
  job: string,
  detected: Record<string, boolean> | null,
  instruments: Instrument[],
): void {
  const container = $("alternatives");
  const found = instruments.filter((i) => detected?.[i.id]);
  container.replaceChildren(
    ...found.map((i) => {
      const link = document.createElement("a");
      link.className = "button";
      link.href = `?job=${job}&inst=${i.id}`;
      link.textContent = `Open ${i.label}`;
      return link;
    }),
  );
  container.hidden = found.length === 0;
}

function setWorking(working: boolean): void {
  $("spinner").hidden = !working;
  $("processing-hint").hidden = !working;
}

function setUrl(job: string, instrument: string): void {
  history.replaceState(null, "", `?job=${job}&inst=${instrument}`);
}

void main();
