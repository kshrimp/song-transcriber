/**
 * Pure mapping between audio time, score position (quarter notes) and screen x.
 * No DOM access here, so it is fully unit-tested.
 */

export interface SystemBox {
  top: number;
  bottom: number;
  left: number;
  right: number;
}

/** A score position with a known x: one per distinct onset (notes or rests). */
export interface LayoutPoint {
  q: number;
  x: number;
  system: number; // index into ScoreLayout.systems
}

export interface ScoreLayout {
  points: LayoutPoint[]; // sorted by q
  systems: SystemBox[];
}

export interface CursorPosition {
  x: number;
  system: SystemBox;
  systemIndex: number;
}

/** Audio time -> fractional quarter-note position (mirror of backend core/timegrid.py). */
export function audioTimeToQ(t: number, beatTimes: readonly number[]): number {
  const i = clamp(lastIndexAtOrBelow(beatTimes, t), 0, beatTimes.length - 2);
  const t0 = beatTimes[i]!;
  const t1 = beatTimes[i + 1]!;
  return i + (t - t0) / (t1 - t0);
}

export function qToAudioTime(q: number, beatTimes: readonly number[]): number {
  const i = clamp(Math.floor(q), 0, beatTimes.length - 2);
  const t0 = beatTimes[i]!;
  const t1 = beatTimes[i + 1]!;
  return t0 + (q - i) * (t1 - t0);
}

/**
 * Swing is written as straight eighths but played long-short: the off-beat sounds at 2/3 of
 * the beat but sits at 1/2 on the page. Map performed position -> written position.
 */
export function swingToWritten(q: number): number {
  const beat = Math.floor(q);
  const phase = q - beat;
  const written = phase <= 2 / 3 ? phase * (3 / 4) : 0.5 + (phase - 2 / 3) * 1.5;
  return beat + written;
}

export function writtenToSwing(q: number): number {
  const beat = Math.floor(q);
  const phase = q - beat;
  const performed = phase <= 0.5 ? phase * (4 / 3) : 2 / 3 + (phase - 0.5) * (2 / 3);
  return beat + performed;
}

/** Where the cursor goes for written position q. Null for an empty layout. */
export function cursorAt(q: number, layout: ScoreLayout): CursorPosition | null {
  const { points, systems } = layout;
  if (points.length === 0) return null;
  const i = lastIndexAtOrBelow(
    points.map((p) => p.q),
    q,
  );
  if (i < 0) return position(points[0]!.x, points[0]!.system, systems);

  const cur = points[i]!;
  const next = points[i + 1];
  if (!next) return position(cur.x, cur.system, systems);

  const frac = (q - cur.q) / (next.q - cur.q);
  const endX = next.system === cur.system ? next.x : systems[cur.system]!.right;
  return position(cur.x + frac * (endX - cur.x), cur.system, systems);
}

function position(x: number, systemIndex: number, systems: SystemBox[]): CursorPosition {
  return { x, system: systems[systemIndex]!, systemIndex };
}

/** Largest index i with values[i] <= target, or -1. `values` must be ascending. */
function lastIndexAtOrBelow(values: readonly number[], target: number): number {
  let lo = 0;
  let hi = values.length - 1;
  let found = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (values[mid]! <= target) {
      found = mid;
      lo = mid + 1;
    } else {
      hi = mid - 1;
    }
  }
  return found;
}

function clamp(v: number, lo: number, hi: number): number {
  return Math.min(Math.max(v, lo), hi);
}
