/** Two audio elements (full mix / isolated instrument) sharing one timeline. */

export type Source = "mix" | "isolated";

export class Player {
  private readonly elements: Record<Source, HTMLAudioElement>;
  private active: Source = "mix";
  private frame = 0;

  constructor(
    mixUrl: string,
    isolatedUrl: string,
    private readonly onTick: (time: number) => void,
  ) {
    this.elements = { mix: audio(mixUrl), isolated: audio(isolatedUrl) };
    for (const el of Object.values(this.elements)) {
      el.addEventListener("seeked", () => this.onTick(this.time));
      el.addEventListener("ended", () => this.stopLoop());
    }
  }

  get time(): number {
    return this.current.currentTime;
  }

  get duration(): number {
    return this.elements.mix.duration || 0;
  }

  get playing(): boolean {
    return !this.current.paused;
  }

  get source(): Source {
    return this.active;
  }

  async toggle(): Promise<void> {
    if (this.playing) this.pause();
    else await this.play();
  }

  async play(): Promise<void> {
    await this.current.play();
    this.startLoop();
  }

  pause(): void {
    this.current.pause();
    this.stopLoop();
    this.onTick(this.time);
  }

  seek(time: number): void {
    this.current.currentTime = Math.max(0, Math.min(time, this.duration || time));
  }

  async setSource(source: Source): Promise<void> {
    if (source === this.active) return;
    const wasPlaying = this.playing;
    const time = this.time;
    this.current.pause();
    this.active = source;
    this.current.currentTime = time;
    if (wasPlaying) await this.play();
  }

  /** Switching instrument: new isolated track, same timeline. */
  setIsolatedUrl(url: string): void {
    const el = this.elements.isolated;
    const wasActive = this.active === "isolated";
    const time = this.time;
    const wasPlaying = this.playing;
    el.pause();
    el.src = url;
    if (wasActive) {
      el.currentTime = time;
      if (wasPlaying) void this.play();
    }
  }

  destroy(): void {
    this.stopLoop();
    for (const el of Object.values(this.elements)) {
      el.pause();
      el.removeAttribute("src");
      el.load();
    }
  }

  private get current(): HTMLAudioElement {
    return this.elements[this.active];
  }

  private startLoop(): void {
    this.stopLoop();
    const step = () => {
      this.onTick(this.time);
      this.frame = requestAnimationFrame(step);
    };
    this.frame = requestAnimationFrame(step);
  }

  private stopLoop(): void {
    cancelAnimationFrame(this.frame);
  }
}

function audio(url: string): HTMLAudioElement {
  const el = new Audio();
  if (url) el.src = url;
  el.preload = "auto";
  return el;
}
