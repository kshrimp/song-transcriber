/** The score screen: rendering, cursor, auto-scroll, click-to-seek, instrument switching. */

import {
  addPart,
  getBeats,
  getMusicXml,
  urls,
  type BeatGrid,
  type Instrument,
  type JobStatus,
  type ScoreMeta,
} from "./api";
import { audioTimeToQ, cursorAt, qToAudioTime, swingToWritten, writtenToSwing } from "./cursor";
import { $, formatTime, segmented, setPressed } from "./dom";
import { Player, type Source } from "./player";
import { stageLabel, waitForPart } from "./progress";
import { qForClick, renderScore, type RenderedScore, type Transposition } from "./score";

const MANUAL_SCROLL_PAUSE_MS = 3000;
const CURSOR_OVERHANG_PX = 8;

function absent(status: JobStatus): Set<string> {
  const detected = status.shared.detected ?? {};
  return new Set(Object.keys(detected).filter((id) => !detected[id]));
}

export class ScoreView {
  private readonly score = $("score");
  private readonly cursor = $("cursor");
  private readonly seek = $<HTMLInputElement>("seek");
  private readonly playButton = $<HTMLButtonElement>("play");
  private readonly transpose = $<HTMLSelectElement>("transpose");
  private readonly player: Player;

  private instrument = "";
  private meta: ScoreMeta | null = null;
  private xml = "";
  private rendered: RenderedScore | null = null;
  private lastSystem = -1;
  private lastManualScroll = 0;
  private tabs: HTMLButtonElement[] = [];

  constructor(
    private readonly job: string,
    private readonly beats: BeatGrid,
    private readonly instruments: Instrument[],
    private readonly onInstrumentChange: (instrument: string) => void,
  ) {
    this.player = new Player(urls.mix(job), "", (t) => this.tick(t));
    this.bindControls();
  }

  static async open(
    job: string,
    status: JobStatus,
    instrument: string,
    instruments: Instrument[],
    onInstrumentChange: (instrument: string) => void,
  ): Promise<ScoreView> {
    const view = new ScoreView(job, await getBeats(job), instruments, onInstrumentChange);
    $("filename").textContent = status.filename;
    view.tabs = segmented(
      $("instrument-tabs"),
      instruments,
      instrument,
      (id) => void view.switchTo(id),
      { ids: absent(status), reason: "Not playing in this recording" },
    );
    await view.load(instrument, status.parts[instrument]!.meta!);
    return view;
  }

  private async switchTo(instrument: string): Promise<void> {
    if (instrument === this.instrument) return;
    const label = this.label(instrument);
    const statusEl = $("part-status");
    try {
      await addPart(this.job, instrument);
      const { part } = await waitForPart(this.job, instrument, (s) => {
        statusEl.textContent = stageLabel(s, instrument, label);
      });
      if (part.state === "failed" || !part.meta) {
        statusEl.textContent = `Couldn't transcribe the ${label.toLowerCase()}: ${part.error}`;
        setPressed(this.tabs, this.instrument);
        return;
      }
      statusEl.textContent = "";
      await this.load(instrument, part.meta);
      this.onInstrumentChange(instrument);
    } catch (err) {
      statusEl.textContent = String(err instanceof Error ? err.message : err);
      setPressed(this.tabs, this.instrument);
    }
  }

  private async load(instrument: string, meta: ScoreMeta): Promise<void> {
    this.instrument = instrument;
    this.meta = meta;
    const spec = this.instruments.find((i) => i.id === instrument);
    $("transpose-control").hidden = !spec?.transposable;
    if (!spec?.transposable) this.transpose.value = "concert";

    const feel = meta.feel === "swing" ? "Swing" : "Straight";
    $("meta").textContent = `${feel} ♩=${meta.bpm} · ${meta.beats_per_bar}/4 · ${meta.key}`;
    $<HTMLAnchorElement>("download-xml").href = urls.musicxml(this.job, instrument);
    $<HTMLAnchorElement>("download-midi").href = urls.midi(this.job, instrument);
    this.player.setIsolatedUrl(urls.isolated(this.job, instrument));

    this.xml = await getMusicXml(this.job, instrument);
    await this.render();
  }

  private async render(): Promise<void> {
    this.rendered = await renderScore(this.score, this.xml, this.transpose.value as Transposition);
    this.lastSystem = -1;
    this.tick(this.player.time);
  }

  private tick(time: number): void {
    this.seek.value = String(this.player.duration ? (time / this.player.duration) * 1000 : 0);
    $("time").textContent = formatTime(time);
    $("duration").textContent = formatTime(this.player.duration);
    this.playButton.textContent = this.player.playing ? "❚❚" : "▶";
    this.playButton.setAttribute("aria-label", this.player.playing ? "Pause" : "Play");

    if (!this.rendered) return;
    const performed = audioTimeToQ(time, this.beats.beat_times);
    const q = this.meta?.feel === "swing" ? swingToWritten(performed) : performed;
    const pos = cursorAt(q, this.rendered.layout);
    this.cursor.hidden = !pos;
    if (!pos) return;
    this.cursor.style.transform = `translate(${pos.x}px, ${pos.system.top - CURSOR_OVERHANG_PX}px)`;
    this.cursor.style.height = `${pos.system.bottom - pos.system.top + 2 * CURSOR_OVERHANG_PX}px`;
    if (pos.systemIndex !== this.lastSystem) {
      this.lastSystem = pos.systemIndex;
      this.scrollIntoView(pos.system.top, pos.system.bottom);
    }
  }

  private scrollIntoView(top: number, bottom: number): void {
    if (Date.now() - this.lastManualScroll < MANUAL_SCROLL_PAUSE_MS) return;
    const viewTop = this.score.scrollTop;
    const viewBottom = viewTop + this.score.clientHeight;
    if (top >= viewTop && bottom <= viewBottom) return;
    this.score.scrollTo({ top: top - this.score.clientHeight / 3, behavior: "smooth" });
  }

  private seekToWritten(q: number): void {
    const performed = this.meta?.feel === "swing" ? writtenToSwing(q) : q;
    this.player.seek(qToAudioTime(performed, this.beats.beat_times));
  }

  private label(instrument: string): string {
    return this.instruments.find((i) => i.id === instrument)?.label ?? instrument;
  }

  private bindControls(): void {
    this.playButton.addEventListener("click", () => void this.player.toggle());
    this.seek.addEventListener("input", () => {
      this.player.seek((Number(this.seek.value) / 1000) * this.player.duration);
    });
    document.querySelectorAll<HTMLButtonElement>("[data-source]").forEach((button, _, all) => {
      button.addEventListener("click", () => {
        void this.player.setSource(button.dataset.source as Source);
        all.forEach((b) => b.setAttribute("aria-pressed", String(b === button)));
      });
    });
    this.transpose.addEventListener("change", () => void this.render());
    this.score.addEventListener("click", (event) => {
      const q = this.rendered && qForClick(event.target, this.rendered.qById);
      if (q !== null && q !== undefined) this.seekToWritten(q);
    });
    for (const type of ["wheel", "touchmove"]) {
      this.score.addEventListener(type, () => (this.lastManualScroll = Date.now()), {
        passive: true,
      });
    }
    document.addEventListener("keydown", (event) => {
      const typing =
        event.target instanceof HTMLInputElement || event.target instanceof HTMLSelectElement;
      if (event.code === "Space" && !typing) {
        event.preventDefault();
        void this.player.toggle();
      }
    });
    let resizeTimer = 0;
    new ResizeObserver(() => {
      clearTimeout(resizeTimer);
      resizeTimer = window.setTimeout(() => void this.render(), 200);
    }).observe(this.score);
  }
}
