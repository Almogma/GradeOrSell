import { describe, expect, it } from "vitest";
import { centeringFrom, type Borders, type Side } from "./centering";
import { compareWithLimit } from "./standards";
import { scan, tilted, upright, width } from "./test-photos";

describe("centering", () => {
  const borderSets: Borders[] = [
    { top: 3, right: 3, bottom: 3, left: 3 },
    { top: 2.2, right: 3.6, bottom: 3.8, left: 2.4 },
    { top: 4, right: 1.8, bottom: 2.5, left: 4.4 },
  ];
  it.each(borderSets)("measures %o within 0.12 mm in a tilted photo", (borders) => {
    const result = scan(tilted, { borders });
    for (const side of Object.keys(borders) as Side[]) {
      expect(Math.abs(width(result.borders[side]) - borders[side]), side).toBeLessThan(0.12);
    }
  });

  it("does not invent a border on full art", () => {
    const { borders } = scan(upright, { fullArt: true });
    expect(Object.values(borders).every((reading) => !reading.found)).toBe(true);
  });

  it("turns widths into shares with an error margin", () => {
    const error = { top: 0.1, right: 0.1, bottom: 0.1, left: 0.1 };
    const result = centeringFrom({ left: 3, right: 2, top: 2, bottom: 2 }, error);
    expect(result.horizontal.share).toBeCloseTo(60);
    expect(result.horizontal.wider).toBe("left");
    expect(result.vertical.share).toBeCloseTo(50);
    const thin = centeringFrom({ left: 0.6, right: 0.4, top: 2, bottom: 2 }, error);
    expect(thin.horizontal.margin).toBeGreaterThan(3 * result.horizontal.margin);
  });

  it("only calls a limit met or missed when the error allows it", () => {
    const error = { top: 0.05, right: 0.05, bottom: 0.05, left: 0.05 };
    const judge = (left: number, right: number) =>
      compareWithLimit(centeringFrom({ left, right, top: 3, bottom: 3 }, error), 55);
    expect(judge(3, 3)).toBe("within");
    expect(judge(3.3, 2.7)).toBe("borderline");
    expect(judge(4, 2)).toBe("outside");
  });
});
