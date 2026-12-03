/** The upload screen: instrument picker + file drop. */

import { createJob, type Instrument } from "./api";
import { $, segmented, showError } from "./dom";

const MAX_UPLOAD_MB = 100;

export function setupUpload(
  instruments: Instrument[],
  onCreated: (job: string, instrument: string) => void,
): void {
  let instrument = instruments[0]?.id ?? "piano";
  segmented($("instrument-picker"), instruments, instrument, (id) => (instrument = id));

  const dropzone = $("dropzone");
  const input = $<HTMLInputElement>("file-input");
  const error = $("upload-error");

  const submit = async (file: File | undefined) => {
    if (!file) return;
    if (file.size > MAX_UPLOAD_MB * 1024 * 1024) {
      showError(error, `That file is larger than ${MAX_UPLOAD_MB} MB.`);
      return;
    }
    showError(error, null);
    dropzone.classList.add("busy");
    try {
      onCreated(await createJob(file, instrument), instrument);
    } catch (err) {
      showError(error, err instanceof Error ? err.message : String(err));
    } finally {
      dropzone.classList.remove("busy");
      input.value = "";
    }
  };

  input.addEventListener("change", () => void submit(input.files?.[0]));
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("over");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("over"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("over");
    void submit(e.dataTransfer?.files[0]);
  });
}
