import { describe, expect, it } from "vitest";
import {
  audioTimeToQ,
  cursorAt,
  qToAudioTime,
  swingToWritten,
  writtenToSwing,
  type ScoreLayout,
} from "../src/cursor";

const BEATS = [1.0, 2.0, 2.5, 3.5];

describe("audio time <-> q", () => {
  it("interpolates between beats and extrapolates at the ends", () => {
    expect(audioTimeToQ(1.5, BEATS)).toBeCloseTo(0.5);
    expect(audioTimeToQ(2.25, BEATS)).toBeCloseTo(1.5);
    expect(audioTimeToQ(0, BEATS)).toBeCloseTo(-1);
    expect(audioTimeToQ(4.5, BEATS)).toBeCloseTo(4);
  });

  it("round-trips", () => {
    for (const q of [-0.5, 0, 1.25, 2.9, 3.7]) {
      expect(audioTimeToQ(qToAudioTime(q, BEATS), BEATS)).toBeCloseTo(q);
    }
  });
});

describe("swing warp", () => {
  it("puts the swung off-beat on the written eighth", () => {
    expect(swingToWritten(3 + 2 / 3)).toBeCloseTo(3.5);
    expect(swingToWritten(3)).toBeCloseTo(3);
    expect(swingToWritten(3.999)).toBeCloseTo(4, 2);
  });

  it("inverts", () => {
    for (const q of [0.1, 0.5, 0.66, 0.9, 5.3]) {
      expect(writtenToSwing(swingToWritten(q))).toBeCloseTo(q);
    }
  });
});

describe("cursorAt", () => {
  const layout: ScoreLayout = {
    systems: [
      { top: 0, bottom: 100, left: 0, right: 500 },
      { top: 150, bottom: 250, left: 0, right: 500 },
    ],
    points: [
      { q: 0, x: 50, system: 0 },
      { q: 2, x: 250, system: 0 },
      { q: 4, x: 450, system: 0 },
      { q: 8, x: 60, system: 1 },
      { q: 10, x: 300, system: 1 },
    ],
  };

  it("interpolates inside a system", () => {
    expect(cursorAt(1, layout)).toMatchObject({ x: 150, systemIndex: 0 });
  });

  it("runs to the right edge before a system break, through long rests", () => {
    expect(cursorAt(6, layout)).toMatchObject({ x: 475, systemIndex: 0 });
    expect(cursorAt(8, layout)).toMatchObject({ x: 60, systemIndex: 1 });
  });

  it("clamps before the first and after the last point", () => {
    expect(cursorAt(-3, layout)).toMatchObject({ x: 50, systemIndex: 0 });
    expect(cursorAt(99, layout)).toMatchObject({ x: 300, systemIndex: 1 });
  });

  it("handles an empty layout", () => {
    expect(cursorAt(1, { points: [], systems: [] })).toBeNull();
  });
});
