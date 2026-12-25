import { describe, expect, it } from "vitest";
import type { SyntheticCard } from "./synthetic";
import { scan, tilted, upright } from "./test-photos";

describe("edge marks", () => {
  const dark: SyntheticCard = { border: [25, 45, 120], surface: [120, 122, 125] };

  it("points at light spots on a dark border", () => {
    const { wear } = scan(tilted, { ...dark, topWear: [{ from: 30, length: 1.5, depth: 0.5 }] });
    expect(wear.top.checked && wear.top.marks).toHaveLength(1);
    const mark = wear.top.checked ? wear.top.marks[0]! : null;
    expect(mark!.x / 20).toBeCloseTo(30, 0);
  });

  it("stays quiet on clean edges", () => {
    const { wear } = scan(tilted, dark);
    for (const reading of Object.values(wear))
      expect(reading).toEqual({ checked: true, marks: [] });
  });

  it("says when a light border hides whitening", () => {
    expect(scan(upright, {}).wear.left).toEqual({ checked: false, reason: "lightBorder" });
  });
});
