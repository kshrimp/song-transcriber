/** Verovio rendering and extraction of the layout the cursor needs. */

import type { VerovioToolkit } from "verovio/esm";
import type { LayoutPoint, ScoreLayout, SystemBox } from "./cursor";

const SCALE = 40; // percent

/** Written transposition for each viewer option (concert pitch -> written). */
export const TRANSPOSITIONS = { concert: "", bb: "M2", eb: "M6" } as const;
export type Transposition = keyof typeof TRANSPOSITIONS;

interface TimemapEntry {
  qstamp: number;
  on?: string[];
  restsOn?: string[];
  measureOn?: string;
}

export interface RenderedScore {
  layout: ScoreLayout;
  /** Written position (quarter notes) of each clickable note/rest id. */
  qById: Map<string, number>;
}

let toolkitPromise: Promise<VerovioToolkit> | null = null;

/** Verovio is several MB of WASM: load it on first render, not with the upload page. */
function toolkit(): Promise<VerovioToolkit> {
  toolkitPromise ??= Promise.all([import("verovio/wasm"), import("verovio/esm")]).then(
    async ([wasm, esm]) => new esm.VerovioToolkit(await wasm.default()),
  );
  return toolkitPromise;
}

/** Render every page into `container`, stacked vertically, and measure the layout. */
export async function renderScore(
  container: HTMLElement,
  musicxml: string,
  transposition: Transposition,
): Promise<RenderedScore> {
  const tk = await toolkit();
  tk.setOptions({
    scale: SCALE,
    pageWidth: Math.max(800, Math.floor((container.clientWidth * 100) / SCALE)),
    pageHeight: 2970,
    adjustPageHeight: true,
    breaks: "auto",
    header: "none",
    footer: "none",
    transpose: TRANSPOSITIONS[transposition],
  });
  tk.loadData(musicxml);

  const pages: string[] = [];
  for (let page = 1; page <= tk.getPageCount(); page++) pages.push(tk.renderToSVG(page));
  container.querySelectorAll(".page").forEach((el) => el.remove());
  for (const svg of pages) {
    const page = document.createElement("div");
    page.className = "page";
    page.innerHTML = svg;
    container.appendChild(page);
  }

  const timemap = tk.renderToTimemap({ includeMeasures: true, includeRests: true }) as unknown;
  return measure(container, timemap as TimemapEntry[]);
}

function measure(container: HTMLElement, timemap: TimemapEntry[]): RenderedScore {
  const origin = container.getBoundingClientRect();
  const toLocal = (r: DOMRect) => ({
    top: r.top - origin.top + container.scrollTop,
    bottom: r.bottom - origin.top + container.scrollTop,
    left: r.left - origin.left + container.scrollLeft,
    right: r.right - origin.left + container.scrollLeft,
  });

  const systemEls = [...container.querySelectorAll<SVGGElement>("g.system")];
  const systems: SystemBox[] = systemEls.map((el) => systemBox(el, toLocal));
  const systemIndex = new Map(systemEls.map((el, i) => [el, i]));

  const qById = new Map<string, number>();
  const points: LayoutPoint[] = [];
  for (const entry of timemap) {
    const ids = [...(entry.on ?? []), ...(entry.restsOn ?? [])];
    ids.forEach((id) => qById.set(id, entry.qstamp));
    // Prefer a note or rest at this position; fall back to the barline for empty bars.
    const anchorId = ids.find((id) => document.getElementById(id)) ?? entry.measureOn;
    const el = anchorId ? document.getElementById(anchorId) : null;
    const system = el?.closest<SVGGElement>("g.system");
    if (!el || !system) continue;
    const head = el.querySelector(".notehead") ?? el;
    points.push({
      q: entry.qstamp,
      x: toLocal(head.getBoundingClientRect()).left,
      system: systemIndex.get(system)!,
    });
  }
  points.sort((a, b) => a.q - b.q);
  return { layout: { points: dedupe(points), systems }, qById };
}

function systemBox(el: SVGGElement, toLocal: (r: DOMRect) => SystemBox): SystemBox {
  // Staff lines give the musical extent; the whole <g> also includes text above the staff.
  const staves = [...el.querySelectorAll("g.staff")].map((s) => toLocal(s.getBoundingClientRect()));
  const box = toLocal(el.getBoundingClientRect());
  if (staves.length === 0) return box;
  return {
    top: Math.min(...staves.map((s) => s.top)),
    bottom: Math.max(...staves.map((s) => s.bottom)),
    left: box.left,
    right: Math.max(...staves.map((s) => s.right)),
  };
}

function dedupe(points: LayoutPoint[]): LayoutPoint[] {
  return points.filter((p, i) => i === 0 || p.q !== points[i - 1]!.q);
}

/** Find the written position of a clicked score element, walking up to a known id. */
export function qForClick(target: EventTarget | null, qById: Map<string, number>): number | null {
  let el = target instanceof Element ? target : null;
  while (el && !(el instanceof SVGSVGElement)) {
    const q = el.id ? qById.get(el.id) : undefined;
    if (q !== undefined) return q;
    el = el.parentElement;
  }
  return null;
}
